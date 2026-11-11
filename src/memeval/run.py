"""Run an experiment: systems x questions x budgets -> raw outputs -> judge -> report.

    uv run python -m memeval.run configs/experiments/dev_smoke.yaml
    uv run python -m memeval.run configs/experiments/main_test.yaml --skip-judge

Raw outputs land in runs/<name>/ (answers.jsonl, judge.jsonl, ingest.jsonl,
usage.jsonl, run.json). Rows are keyed by a config hash, so reruns resume instead of
recomputing, and every number in results/ can be rebuilt from these files offline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, replace
from pathlib import Path

import yaml

from ledger import prompts as P
from ledger.config import load_dotenv, load_profile, repo_root
from ledger.embed import make_embedder
from ledger.llm import BudgetExceeded, LLMClient
from ledger.memory import Ledger, LedgerConfig
from ledger.store import Store

from .data import cap_haystack, load_longmemeval, select
from .judge import judge_one
from .systems import Ctx, make_system, strip_question_sessions


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_root(),
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def frozen(tag: str = "v-frozen") -> bool:
    try:
        out = subprocess.check_output(["git", "tag", "-l", tag], cwd=repo_root(), text=True)
        return out.strip() == tag
    except Exception:
        return False


def config_hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:12]


class JsonlWriter:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, rec: dict) -> None:
        with self.lock, self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_config(path: str, _top: bool = True) -> dict:
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    base = cfg.pop("extends", None)
    if base:
        parent = load_config(str(Path(base) if Path(base).is_absolute() else Path(path).parent / base),
                             _top=False)
        parent.update(cfg)
        cfg = parent
    if _top and cfg.get("ledger_file"):
        # Ledger defaults decided by scripts/keep_plan.py on dev; explicit `ledger:` keys win.
        kp = Path(path).parent / cfg["ledger_file"]
        if not kp.exists():
            kp = repo_root() / "configs" / "experiments" / cfg["ledger_file"]
        if kp.exists():
            kept = (yaml.safe_load(kp.read_text(encoding="utf-8")) or {}).get("ledger", {})
            cfg["ledger"] = {**kept, **(cfg.get("ledger") or {})}
    return cfg


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--split")
    ap.add_argument("--systems", help="comma-separated subset of system names")
    ap.add_argument("--profile", help="model profile instead of the config's (runs and stores "
                                      "get the profile name appended, so they never mix)")
    ap.add_argument("--skip-judge", action="store_true")
    ap.add_argument("--skip-report", action="store_true")
    ap.add_argument("--ingest-only", action="store_true",
                    help="build the stores (extraction included) and stop: no answers, no "
                         "judge. Allowed on the test split before freezing, since it reads "
                         "no labels and produces no scores")
    args = ap.parse_args(argv)

    load_dotenv()
    cfg = load_config(args.config)
    if args.limit is not None:
        cfg["limit"] = args.limit
    if args.split:
        cfg["split"] = args.split
    if args.profile and args.profile != cfg.get("profile"):
        cfg["profile"] = args.profile
        cfg["name"] = f"{cfg['name']}_{args.profile}"
        cfg["store_dir"] = f"{cfg.get('store_dir', 'stores/default')}_{args.profile}"
    root = repo_root()
    name = cfg["name"]
    run_dir = Path(os.environ.get("LEDGER_RUNS_DIR", root / "runs")) / name
    run_dir.mkdir(parents=True, exist_ok=True)

    split = cfg.get("split", "dev")
    if (split in ("test", "m_slice") and not args.ingest_only and not frozen()
            and os.environ.get("LEDGER_ALLOW_TEST") != "1"):
        sys.exit("refusing to run the test split before the git tag v-frozen exists "
                 "(tune on dev, freeze configs, then `git tag v-frozen`)")
    if (split == "test2" and not args.ingest_only and not frozen("test2-frozen")
            and os.environ.get("LEDGER_ALLOW_TEST2") != "1"):
        sys.exit("refusing to run test2 before the git tag test2-frozen exists "
                 "(decide on dev2, freeze the configs, then `git tag test2-frozen`)")

    profile = load_profile(cfg.get("profile"))
    llm = LLMClient(profile, root / cfg.get("cache", "cache/llm_cache.db"),
                    usage_log=run_dir / "usage.jsonl")
    embedder = make_embedder(profile.embedder, llm)
    lcfg = replace(LedgerConfig(), **cfg.get("ledger", {}))

    manifest = {}
    mpath = root / "data" / "manifest.json"
    if mpath.exists() and cfg.get("manifest_key"):
        manifest = json.loads(mpath.read_text(encoding="utf-8"))["files"].get(cfg["manifest_key"], {})
    questions = load_longmemeval(root / cfg["dataset"], manifest.get("sha256"))
    subset = json.loads((root / cfg["subset"]).read_text(encoding="utf-8")) if cfg.get("subset") else None
    qs = select(questions, subset, split, cfg.get("limit"))
    if cfg.get("haystack_fillers") is not None:
        qs = [cap_haystack(q, int(cfg["haystack_fillers"]), cfg.get("seed", 2026)) for q in qs]

    systems = [make_system(s) for s in cfg["systems"]]
    if args.systems:
        keep = set(args.systems.split(","))
        systems = [s for s in systems if s.name in keep]
    budgets = cfg.get("budgets", [8000])
    need_store = any(s.needs_store for s in systems)
    need_facts = any(s.needs_facts for s in systems)
    if args.ingest_only:
        need_store = need_facts = True
        systems = []

    base_hash = {"prompt_version": P.PROMPT_VERSION, "embedder": embedder.name,
                 "reader": profile.role("reader").model,
                 "extractor": profile.role("extractor").model, "ledger": asdict(lcfg)}
    sys_hash = {s.name: config_hash({**base_hash, "system": [type(s).__name__, s.params]})
                for s in systems}
    (run_dir / "run.json").write_text(json.dumps({
        "name": name, "config": cfg, "git_sha": git_sha(), "frozen": frozen(),
        "profile": profile.name, "system_hashes": sys_hash, "n_questions": len(qs),
        "started_at": time.time()}, indent=2, default=str), encoding="utf-8", newline="\n")

    answers_w = JsonlWriter(run_dir / "answers.jsonl")
    ingest_w = JsonlWriter(run_dir / "ingest.jsonl")
    err_w = JsonlWriter(run_dir / "errors.jsonl")
    done = {(r["qid"], r["system"], r["budget"], r["config_hash"])
            for r in read_jsonl(run_dir / "answers.jsonl")}
    store_dir = root / cfg.get("store_dir", "stores/default")
    stop = threading.Event()

    def run_question(q):
        if stop.is_set():
            return
        sessions = strip_question_sessions(q)
        store = ledger = None
        try:
            if need_store:
                store = Store(store_dir / f"{q.qid}.db")
                ledger = Ledger(store, llm, lcfg, embedder)
                if len(qs) <= 20:
                    print(f"[{name}] {q.qid}: memory for {len(sessions)} sessions ...", flush=True)
                st = ledger.ingest(q.qid, sessions, extract=need_facts,
                                   workers=cfg.get("extract_workers", 8))
                if st.sessions:
                    ingest_w.write({"qid": q.qid, **st.to_dict()})
                if len(qs) <= 20:
                    print(f"[{name}] {q.qid}: {st.sessions} sessions stored now, {st.skipped} "
                          f"already on disk, {st.facts} facts, {st.seconds:.0f}s", flush=True)
            ctx = Ctx(q, sessions, llm, store, ledger)
            for s in systems:
                sb = [None] if s.params.get("unbudgeted") else budgets
                for b in sb:
                    key = (q.qid, s.name, b, sys_hash[s.name])
                    if key in done:
                        continue
                    try:
                        t_ans = time.time()
                        a = s.answer(ctx, b)
                        if len(qs) <= 20:
                            print(f"[{name}] {q.qid}: {s.name} answered in "
                                  f"{time.time() - t_ans:.0f}s", flush=True)
                        answers_w.write({"qid": q.qid, "system": s.name, "budget": b,
                                         "config_hash": sys_hash[s.name], "answer": a.to_dict(),
                                         "ts": time.time()})
                    except BudgetExceeded:
                        stop.set()
                        raise
                    except Exception as e:
                        err_w.write({"qid": q.qid, "system": s.name, "budget": b,
                                     "error": repr(e), "trace": traceback.format_exc()})
        finally:
            if store:
                store.close()

    t0 = time.time()
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=cfg.get("question_workers", 4)) as ex:
        futs = {ex.submit(run_question, q): q.qid for q in qs}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                f.result()
            except BudgetExceeded as e:
                print(f"STOPPED: {e}", flush=True)
            except Exception as e:  # ingest-level failure
                err_w.write({"qid": futs[f], "error": repr(e), "trace": traceback.format_exc()})
                failed.append(f"{futs[f]}: {e!r}"[:200])
                print(f"[{name}] {futs[f]} FAILED: {e!r}"[:300], flush=True)
            if len(futs) <= 20 or i % 5 == 0 or i == len(futs):
                print(f"[{name}] {i}/{len(futs)} questions  {time.time() - t0:.0f}s  "
                      f"spend ${llm.total_spend():.2f}", flush=True)

    if LLMClient.truncated_calls:
        print(f"WARNING: {LLMClient.truncated_calls} prompts were cut short by the model "
              "server's context window; those answers saw partial context.", flush=True)
    if failed:
        print(f"WARNING: {len(failed)}/{len(qs)} questions failed and have no answers "
              f"(details in {run_dir / 'errors.jsonl'}). Rerun the same command to retry them; "
              "finished work is kept.", flush=True)
        if len(failed) == len(qs):
            sys.exit(f"every question failed, e.g. {failed[0]}")
    if args.ingest_only:
        print(f"ingest-only: stores ready in {store_dir}", flush=True)
        return run_dir
    if not args.skip_judge:
        run_judge(run_dir, qs, llm, cfg.get("judge_role", "dev_judge"))
    if not args.skip_report:
        from .report import build_report
        build_report(run_dir)
    return run_dir


def run_judge(run_dir: Path, qs, llm: LLMClient, role: str, workers: int = 8) -> None:
    by_id = {q.qid: q for q in qs}
    judge_model = llm.profile.role(role).model
    judged = {(r["qid"], r["system"], r["budget"], r["config_hash"], r["judge_model"])
              for r in read_jsonl(run_dir / "judge.jsonl")}
    w = JsonlWriter(run_dir / "judge.jsonl")
    todo = [r for r in read_jsonl(run_dir / "answers.jsonl")
            if r["qid"] in by_id and (r["qid"], r["system"], r["budget"], r["config_hash"],
                                      judge_model) not in judged]

    def one(r):
        q = by_id[r["qid"]]
        ok, label = judge_one(llm, role, q.qtype, q.is_abstention, q.question, q.answer,
                              r["answer"]["text"])
        w.write({"qid": r["qid"], "system": r["system"], "budget": r["budget"],
                 "config_hash": r["config_hash"], "judge_model": judge_model,
                 "correct": ok, "label": label})

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, todo))
    print(f"judged {len(todo)} answers with {judge_model}")


if __name__ == "__main__":
    main()
