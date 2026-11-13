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
import re
import sqlite3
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

from .data import cap_haystack, load_dataset, select
from .scoring import score_one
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


def copy_store(src: Path, dst: Path) -> None:
    """Copy a store file safely (SQLite's backup API reads a consistent snapshot even
    when the source has a write-ahead log), then move it into place."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".seeding")
    if tmp.exists():
        tmp.unlink()
    a = sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)
    b = sqlite3.connect(tmp)
    try:
        a.backup(b)
    finally:
        b.close()
        a.close()
    os.replace(tmp, dst)


# Ledger switches added after runs were recorded. Left out of the configuration hash while
# they are at their defaults, so earlier runs keep their hashes (and their cached answers).
LATER_SWITCHES = {"asof_markers": False, "subject_guard": False, "prefs_always": 0,
                  "focus_long_turns": False, "conflict_note": False,
                  "sleep_proj": "", "slot_timelines": False, "graph_vetoes": False,
                  "fast_path": False, "fast_tau": 0.0, "fast_margin": 0.05}


def ledger_hash_view(lcfg) -> dict:
    return {k: v for k, v in asdict(lcfg).items()
            if not (k in LATER_SWITCHES and v == LATER_SWITCHES[k])}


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
    if _top and cfg.get("systems_from"):
        # A shared system list (configs/experiments/sleep_systems.yaml), optionally narrowed.
        sp = Path(path).parent / cfg["systems_from"]
        if not sp.exists():                       # set in a parent config elsewhere
            sp = repo_root() / "configs" / "experiments" / cfg["systems_from"]
        cfg["systems"] = yaml.safe_load(sp.read_text(encoding="utf-8"))["systems"]
        if cfg.get("systems_only"):
            keep = set(cfg["systems_only"])
            cfg["systems"] = [s for s in cfg["systems"] if s["name"] in keep]
        if cfg.get("context_only"):               # same context as another system
            cfg["systems"] = [s for s in cfg["systems"] if not s.get("answering_only")]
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
        if cfg.get("seed_store_dir"):
            cfg["seed_store_dir"] = f"{cfg['seed_store_dir']}_{args.profile}"
    if cfg.get("name_with_embedder"):
        # Sleep runs may use another embedding model (LEDGER_EMBEDDER); keep their results apart.
        spec = load_profile(cfg.get("profile")).embedder
        cfg["name"] = f"{cfg['name']}__{re.sub(r'[^a-z0-9]+', '-', spec.lower()).strip('-')}"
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
    tag = cfg.get("freeze_tag")
    if (tag and not args.ingest_only and not frozen(tag)
            and os.environ.get("LEDGER_ALLOW_HARD") != "1"):
        sys.exit(f"refusing to run {name} before the git tag {tag} exists (check the "
                 f"adapters on the build sets, commit, then `git tag {tag}`)")

    profile = load_profile(cfg.get("profile"))
    llm = LLMClient(profile, root / cfg.get("cache", "cache/llm_cache.db"),
                    usage_log=run_dir / "usage.jsonl")
    embedder = make_embedder(profile.embedder, llm)
    if cfg.get("context_only"):
        llm.forbid_calls = ("context-only run: no model calls (turn query analysis off and "
                            "start from stores that already hold their facts)")
    lcfg = replace(LedgerConfig(), **cfg.get("ledger", {}))

    manifest = {}
    mpath = root / "data" / "manifest.json"
    if mpath.exists() and cfg.get("manifest_key"):
        manifest = json.loads(mpath.read_text(encoding="utf-8"))["files"].get(cfg["manifest_key"], {})
    questions = load_dataset(root / cfg["dataset"], manifest.get("sha256"))
    if cfg.get("where"):       # only questions whose metadata match, e.g. {hop: single}
        questions = [q for q in questions
                     if all(str(q.meta.get(k)) == str(v) for k, v in cfg["where"].items())]
    subset = json.loads((root / cfg["subset"]).read_text(encoding="utf-8")) if cfg.get("subset") else None
    qs = select(questions, subset, split, cfg.get("limit"))
    if cfg.get("haystack_fillers") is not None:
        qs = [cap_haystack(q, int(cfg["haystack_fillers"]), cfg.get("seed", 2026)) for q in qs]

    systems = [make_system(s) for s in cfg["systems"]]
    if args.systems:
        keep = set(args.systems.split(","))
        systems = [s for s in systems if s.name in keep]
    context_only = bool(cfg.get("context_only"))
    # Projections to put to sleep before a history's first question (one per spec).
    from ledger.sleep import SleepSpec, format_report, needs_sleep
    from ledger.sleep import sleep as do_sleep
    sleep_specs: dict[str, SleepSpec] = {}
    for s in systems:
        if s.params.get("sleep"):
            sp = SleepSpec.from_dict(s.params["sleep"])
            if sleep_specs.setdefault(sp.proj, sp) != sp:
                sys.exit(f"two systems put projection {sp.proj!r} to sleep differently; "
                         "give each sleep spec its own proj")
    budgets = cfg.get("budgets", [8000])
    need_store = any(s.needs_store for s in systems)
    need_facts = any(s.needs_facts for s in systems)
    if args.ingest_only:
        need_store = need_facts = True
        systems = []

    base_hash = {"prompt_version": P.PROMPT_VERSION, "embedder": embedder.name,
                 "reader": profile.role("reader").model,
                 "extractor": profile.role("extractor").model, "ledger": ledger_hash_view(lcfg)}
    from ledger.memory import GRAPH_READ_VERSION
    from ledger.sleep import SLEEP_VERSION
    sys_hash = {s.name: config_hash({**base_hash, "system": [type(s).__name__, s.params],
                                     **({"sleep_version": SLEEP_VERSION,
                                         "read_version": GRAPH_READ_VERSION}
                                        if s.params.get("sleep") else {})})
                for s in systems}
    (run_dir / "run.json").write_text(json.dumps({
        "name": name, "config": cfg, "git_sha": git_sha(), "frozen": frozen(tag or "v-frozen"),
        "profile": profile.name, "system_hashes": sys_hash, "n_questions": len(qs),
        "started_at": time.time()}, indent=2, default=str), encoding="utf-8", newline="\n")

    answers_w = JsonlWriter(run_dir / "answers.jsonl")
    ingest_w = JsonlWriter(run_dir / "ingest.jsonl")
    sleep_w = JsonlWriter(run_dir / "sleep.jsonl")
    err_w = JsonlWriter(run_dir / "errors.jsonl")
    done = {(r["qid"], r["system"], r["budget"], r["config_hash"])
            for r in read_jsonl(run_dir / "answers.jsonl")}
    store_dir = root / cfg.get("store_dir", "stores/default")
    seed_dir = root / cfg["seed_store_dir"] if cfg.get("seed_store_dir") else None
    stop = threading.Event()
    # Questions that share a history share a store: the first one to arrive builds it and
    # the others wait, then find every session already there.
    store_locks: dict[str, threading.Lock] = {}
    locks_guard = threading.Lock()
    verbose = len({q.store for q in qs}) <= 20

    def run_question(q):
        if stop.is_set():
            return
        sessions = strip_question_sessions(q)
        store = ledger = None
        try:
            if need_store:
                path = store_dir / f"{q.store}.db"
                with locks_guard:
                    lock = store_locks.setdefault(q.store, threading.Lock())
                with lock:
                    seeded = False
                    # seed_by_store: start from the store of the same name (a finished store
                    # of an earlier run), rather than from the history's base store.
                    seed_name = q.store if cfg.get("seed_by_store") else q.seed_store
                    if seed_name and seed_dir and not path.exists():
                        src = seed_dir / f"{seed_name}.db"
                        if src.exists():
                            copy_store(src, path)
                            seeded = True
                    # existing_stores_only: this run reads stores an earlier run built and
                    # never extracts (no model call); a missing store or session is an error.
                    if cfg.get("existing_stores_only") and not path.exists():
                        raise RuntimeError(
                            f"{q.store}: no store at {path}; build it with the original "
                            "experiment first (this run adds no extraction)")
                    store = Store(path)
                    if cfg.get("existing_stores_only"):
                        missing = [s.source_id for _, s in sessions
                                   if not store.has_source(q.namespace, s.source_id)]
                        if missing:
                            raise RuntimeError(
                                f"{q.store}: {len(missing)} sessions are not in the store "
                                "(this run adds no extraction); build the store with the "
                                "original experiment first")
                    ledger = Ledger(store, llm, lcfg, embedder)
                    # A store built with another embedding model gets this model's vectors
                    # first (embeddings only, no model call), so linking and retrieval see them.
                    ledger.ensure_embeddings(q.namespace)
                    st = ledger.ingest(q.namespace, sessions, extract=need_facts,
                                       workers=cfg.get("extract_workers", 8))
                    for sp in sleep_specs.values():
                        if needs_sleep(store, q.namespace, sp.proj, embedder.name):
                            rep = do_sleep(store, q.namespace, embedder, sp)
                            sleep_w.write({"qid": q.qid, "store": q.store, **rep})
                            if verbose:
                                print(format_report(rep), flush=True)
                if st.sessions:
                    ingest_w.write({"qid": q.qid, "store": q.store, "seeded": seeded,
                                    **st.to_dict()})
                    if verbose:
                        print(f"[{name}] {q.store}: {st.sessions} sessions stored now, "
                              f"{st.skipped} already on disk"
                              f"{' (copied from the base store)' if seeded else ''}, "
                              f"{st.facts} facts, {st.seconds:.0f}s", flush=True)
            ctx = Ctx(q, sessions, llm, store, ledger, context_only=context_only)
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
        # Hand out one question per store first, so the workers build different stores at
        # the same time instead of queueing on one store's lock (BEAM: 20 questions a store).
        rank: dict[str, int] = {}
        order = []
        for q in qs:
            rank[q.store] = rank.get(q.store, -1) + 1
            order.append((rank[q.store], q))
        futs = {ex.submit(run_question, q): q.qid
                for _, q in sorted(order, key=lambda x: x[0])}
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
    if context_only:
        if not args.skip_report:
            from .context_report import build_context_report
            build_context_report(run_dir)
        return run_dir
    if not args.skip_judge:
        run_judge(run_dir, qs, llm, cfg.get("judge_role", "dev_judge"),
                  scorer=cfg.get("scorer", "longmemeval"))
    if not args.skip_report:
        build_any_report(run_dir)
    return run_dir


def build_any_report(run_dir: Path) -> Path:
    """LongMemEval runs get the original report; runs with groups get the grouped one;
    context-only runs get the retrieval report. Sleep summaries are added when present."""
    meta = json.loads((Path(run_dir) / "run.json").read_text(encoding="utf-8"))
    if meta["config"].get("context_only"):
        from .context_report import build_context_report
        return build_context_report(run_dir)
    if (Path(run_dir) / "sleep.jsonl").exists():
        from .context_report import write_sleep_summary
        write_sleep_summary(run_dir)
    if meta["config"].get("report") == "grouped":
        from .grouped_report import build_grouped_report
        return build_grouped_report(run_dir)
    from .report import build_report
    return build_report(run_dir)


def run_judge(run_dir: Path, qs, llm: LLMClient, role: str, workers: int = 8,
              scorer: str = "longmemeval") -> None:
    by_id = {q.qid: q for q in qs}
    judge_model = llm.profile.role(role).model
    judged = {(r["qid"], r["system"], r["budget"], r["config_hash"], r["judge_model"])
              for r in read_jsonl(run_dir / "judge.jsonl")}
    w = JsonlWriter(run_dir / "judge.jsonl")
    todo = [r for r in read_jsonl(run_dir / "answers.jsonl")
            if r["qid"] in by_id and (r["qid"], r["system"], r["budget"], r["config_hash"],
                                      judge_model) not in judged]

    def one(r):
        s = score_one(llm, role, scorer, by_id[r["qid"]], r["answer"])
        row = {"qid": r["qid"], "system": r["system"], "budget": r["budget"],
               "config_hash": r["config_hash"], "judge_model": judge_model,
               "correct": bool(s["correct"]), "label": s["label"]}
        if scorer != "longmemeval":       # LongMemEval rows keep their original shape
            row.update(score=s["score"], how=s["how"], scorer=scorer)
            if s.get("detail"):
                row["detail"] = s["detail"]
        w.write(row)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, todo))
    by_rule = " (rule first, judge when unclear)" if scorer == "exact" else ""
    print(f"scored {len(todo)} answers with `{scorer}`{by_rule}; judge model {judge_model}")


if __name__ == "__main__":
    main()
