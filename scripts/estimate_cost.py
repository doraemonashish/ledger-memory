"""Project the money and wall-clock time of the paid experiments before running them.

    uv run python scripts/estimate_cost.py                       # the full paid plan
    uv run python scripts/estimate_cost.py --limits out/preflight_openai.json
    uv run python scripts/estimate_cost.py --calibrate runs/local_dev/usage.jsonl

Input tokens are counted exactly from the real questions (o200k, the gpt-4o tokenizer):
the real extraction prompt for every session, the real rendered history for B1 and the
oracle, budgets for retrieval systems. Requests that are identical across experiments
are counted once, because the LLM cache makes repeats free. Output lengths are
assumptions (shown below) unless calibrated from the usage log of an earlier run.

Time is the larger of two limits: your account's tokens-per-minute (OpenAI counts each
request's prompt plus its max_tokens against it) and how fast the configured number of
workers can go given model latency.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger import prompts as P
from ledger.assemble import Packed, render_excerpts
from ledger.config import load_profile, repo_root
from ledger.llm import strictify
from ledger.memory import EXTRACT_MAX_TOKENS, LedgerConfig, extract_messages
from ledger.reader import READ_MAX_TOKENS
from ledger.tokens import count_tokens
from memeval.data import cap_haystack, load_longmemeval, select
from memeval.judge import judge_prompt
from memeval.run import load_config
from memeval.systems import _all_turns, strip_question_sessions

# Assumed output tokens per call (override with --calibrate) and max_tokens per call.
OUT = {"extract": 700, "link": 80, "analyze": 90, "read": 450, "verify": 150,
       "rewrite": 120, "judge": 2}
MAX = {"extract": EXTRACT_MAX_TOKENS, "link": 600, "analyze": 300, "read": READ_MAX_TOKENS,
       "verify": 400, "rewrite": 400, "judge": 10}
LINK_PER_SESSION = 0.6        # link calls per ingested session (only when candidates exist)
LINK_IN = 700
VERIFY_PER_ANSWER = 1.3       # verifier calls per Ledger answer
VERIFY_IN = 1800
REWRITE_RATE = 0.2            # share of Ledger answers that need a rewrite
REWRITE_IN = 900
TIER1 = {"gpt-4o-mini-2024-07-18": (200_000, 500), "gpt-4o-2024-08-06": (30_000, 500)}
PLAN = ["dev_smoke", "dev", "keep_dev", "main_test", "ablations", "budget_sweep", "m_slice"]


def schema_tokens(schema: dict) -> int:
    return count_tokens(json.dumps(strictify(schema)))


def latency(tin: int, tout: int) -> float:
    """Seconds per call for gpt-4o-mini-class models (rough): overhead + prefill + decode."""
    return 0.6 + tin / 50_000 + tout / 85


class Meter:
    def __init__(self) -> None:
        self.calls = defaultdict(int)
        self.tin = defaultdict(int)
        self.tout = defaultdict(int)
        self.reserved = defaultdict(int)
        self.lat = 0.0                      # summed latency of reader-side calls

    def add(self, model: str, tag: str, tin: float, n: float = 1.0) -> None:
        self.calls[model] += n
        self.tin[model] += tin * n
        self.tout[model] += OUT[tag] * n
        self.reserved[model] += (tin + MAX[tag]) * n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("experiments", nargs="*", default=PLAN,
                    help=f"experiment names in configs/experiments (default: {' '.join(PLAN)})")
    ap.add_argument("--limits", help="out/preflight_openai.json with your real rate limits")
    ap.add_argument("--calibrate", nargs="*", default=[],
                    help="usage.jsonl files from earlier runs, to measure output lengths")
    args = ap.parse_args()
    root = repo_root()

    if args.calibrate:
        acc = defaultdict(list)
        for f in args.calibrate:
            for line in Path(f).read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if not r.get("cached") and r.get("tag") in OUT:
                    acc[r["tag"]].append(r["tokens_out"])
        for tag, xs in sorted(acc.items()):
            xs.sort()
            OUT[tag] = int(sum(xs) / len(xs))
            p90 = xs[int(0.9 * (len(xs) - 1))]
            print(f"calibrated {tag:<8} n={len(xs):<5} mean={OUT[tag]:<5} p90={p90:<5} "
                  f"max={xs[-1]:<5} max_tokens={MAX[tag]}"
                  + ("  <- p90 above max_tokens: raise it" if p90 > MAX[tag] else ""))

    limits = dict(TIER1)
    if args.limits:
        lim = json.loads(Path(args.limits).read_text(encoding="utf-8"))["limits"]
        for m, v in lim.items():
            limits[m] = (v["tpm"], v["rpm"])

    read_overhead = (count_tokens(P.READER_SYSTEM + P.READER_INSTRUCTIONS) + 60
                     + schema_tokens(P.READER_SCHEMA))
    calc_overhead = (count_tokens(P.CALC_INSTRUCTIONS) + schema_tokens(P.READER_SCHEMA_CALC)
                     - schema_tokens(P.READER_SCHEMA))
    extract_schema = schema_tokens(P.EXTRACT_SCHEMA)
    analyze_in = count_tokens(P.ANALYZE_SYSTEM + P.ANALYZE_INSTRUCTIONS) + 80 + \
        schema_tokens(P.ANALYZE_SCHEMA)
    lcfg = LedgerConfig()

    datasets: dict[str, list] = {}
    rendered: dict[tuple, int] = {}
    seen_extract: set[str] = set()
    seen_read: set[tuple] = set()
    seen_analyze: set[str] = set()
    rows, grand = [], Meter()
    notes = []

    for name in args.experiments:
        path = root / "configs" / "experiments" / f"{name}.yaml"
        cfg = load_config(str(path))
        prof = load_profile(cfg.get("profile"))
        ds = root / cfg["dataset"]
        if not ds.exists():
            notes.append(f"{name}: {cfg['dataset']} not downloaded, skipped "
                         "(the M file is ~2.7 GB: `uv run python scripts/download_data.py --with-m`)")
            continue
        if str(ds) not in datasets:
            print(f"loading {ds.name} ...", flush=True)
            datasets[str(ds)] = load_longmemeval(ds)
        subset = json.loads((root / cfg["subset"]).read_text(encoding="utf-8"))
        qs = select(datasets[str(ds)], subset, cfg.get("split", "dev"), cfg.get("limit"))
        if cfg.get("haystack_fillers") is not None:
            qs = [cap_haystack(q, int(cfg["haystack_fillers"])) for q in qs]
        from memeval.systems import make_system
        systems = [make_system(s) for s in cfg["systems"]]
        need_facts = any(s.needs_facts for s in systems)
        m_x, m_r = prof.role("extractor").model, prof.role("reader").model
        m_j = prof.role(cfg.get("judge_role", "dev_judge")).model
        price = {prof.role(r).model: prof.role(r) for r in
                 ("reader", "extractor", cfg.get("judge_role", "dev_judge"))}
        M = Meter()
        ingest_lat = 0.0
        budgets = cfg.get("budgets", [8000])

        for q in qs:
            sessions = strip_question_sessions(q)
            # ---- ingest: extraction once per distinct session content; linking per store
            if need_facts:
                for sid, s in sessions:
                    h = hashlib.sha256(json.dumps([(t.role, t.content) for t in s.turns])
                                       .encode()).hexdigest()
                    if h not in seen_extract:
                        seen_extract.add(h)
                        msgs = extract_messages(s, lcfg)
                        tin = sum(count_tokens(m["content"]) for m in msgs) + extract_schema
                        M.add(m_x, "extract", tin)
                        ingest_lat += latency(tin, OUT["extract"])
                    M.add(m_x, "link", LINK_IN, LINK_PER_SESSION)
            # ---- reads
            key_full = (q.qid, "full")
            if key_full not in rendered:
                turns = _all_turns(sessions)
                p = Packed()
                for t in turns:
                    p.turns.setdefault(t.sid, []).append(t)
                    p.session_dates[t.sid] = t.date
                rendered[key_full] = count_tokens(render_excerpts(p, {}))
                gold = set(q.answer_session_ids)
                src = {sid: s.source_id for sid, s in sessions}
                po = Packed()
                for t in turns:
                    if src[t.sid] in gold:
                        po.turns.setdefault(t.sid, []).append(t)
                        po.session_dates[t.sid] = t.date
                rendered[(q.qid, "oracle")] = count_tokens(render_excerpts(po, {}))
            full, oracle = rendered[key_full], rendered[(q.qid, "oracle")]
            n_s = len(sessions)
            for s in systems:
                kind = type(s).__name__
                for b in ([None] if s.params.get("unbudgeted") else budgets):
                    key = (q.qid, kind, json.dumps(s.params, sort_keys=True), b,
                           cfg.get("dataset"), cfg.get("haystack_fillers"), m_r,
                           json.dumps(cfg.get("ledger", {}), sort_keys=True))
                    if key in seen_read:
                        continue
                    seen_read.add(key)
                    ov = s.params.get("overrides", {})
                    ctx = {"NoMemory": 10,
                           "FullContext": min(full, s.params.get("window") or full) if b is None
                           else min(full, b),
                           "Recency": min(full, b or full), "DenseRAG": min(full, b or full),
                           "HybridRAG": min(full, b or full),
                           "Summaries": min(b or 10**9, n_s * 70),
                           "Overwrite": min(b or 10**9, n_s * 9 * 35),
                           "Oracle": oracle, "LedgerSystem": min(full, b or full)}[kind]
                    lflags = {**cfg.get("ledger", {}), **ov}
                    programs = s.params.get("programs") or (
                        kind == "LedgerSystem" and lflags.get("use_programs", True))
                    tin = ctx + read_overhead + count_tokens(q.question) + \
                        (calc_overhead if programs else 0)
                    M.add(m_r, "read", tin)
                    M.lat += latency(tin, OUT["read"])
                    if kind == "LedgerSystem":
                        if lflags.get("use_query_analysis", True) and (q.qid, m_r) not in seen_analyze:
                            seen_analyze.add((q.qid, m_r))
                            M.add(m_r, "analyze", analyze_in)
                            M.lat += latency(analyze_in, OUT["analyze"])
                        if lflags.get("use_verifier", True):
                            M.add(m_r, "verify", VERIFY_IN, VERIFY_PER_ANSWER)
                            M.add(m_r, "rewrite", REWRITE_IN, REWRITE_RATE)
                            M.lat += latency(VERIFY_IN, OUT["verify"]) * VERIFY_PER_ANSWER
                    jin = count_tokens(judge_prompt(q.qtype, q.is_abstention, q.question,
                                                    q.answer, "x" * 600))
                    M.add(m_j, "judge", jin)

        # ---- cost and time
        usd = sum(price[m].cost(M.tin[m], M.tout[m]) for m in M.calls if m in price)
        tpm_min = max((M.reserved[m] / limits.get(m, (10**9, 10**9))[0] for m in M.calls
                       if m != m_j), default=0.0)
        judge_min = M.reserved[m_j] / limits.get(m_j, (10**9, 10**9))[0] if m_j in M.calls else 0
        qw, xw = cfg.get("question_workers", 2), cfg.get("extract_workers", 6)
        lat_min = (ingest_lat / (qw * xw) + M.lat / qw) / 60
        rows.append((name, len(qs), M, usd, tpm_min + judge_min, lat_min, m_j))
        for m in M.calls:
            grand.calls[m] += M.calls[m]
            grand.tin[m] += M.tin[m]
            grand.tout[m] += M.tout[m]
            grand.reserved[m] += M.reserved[m]

    print(f"\nAssumed output tokens per call: {OUT}")
    print(f"Rate limits used (tokens/min, requests/min): "
          f"{ {m: limits[m] for m in limits} }"
          + ("" if args.limits else "  <- OpenAI tier-1 defaults; pass --limits for yours"))
    print(f"\n{'experiment':<14}{'q':>4}{'calls':>9}{'M tok in':>10}{'M tok out':>10}"
          f"{'cost $':>9}{'min @limits':>13}{'min @workers':>14}  bound")
    tot_usd = tot_t = 0.0
    for name, nq, M, usd, tmin, lmin, mj in rows:
        calls = sum(M.calls.values())
        tin = sum(M.tin.values()) / 1e6
        tout = sum(M.tout.values()) / 1e6
        bound = "rate limit" if tmin > lmin else "latency (raise question_workers)"
        print(f"{name:<14}{nq:>4}{calls:>9.0f}{tin:>10.1f}{tout:>10.2f}{usd:>9.2f}"
              f"{tmin:>13.0f}{lmin:>14.0f}  {bound}")
        tot_usd += usd
        tot_t += max(tmin, lmin)
    print(f"{'total':<14}{'':>4}{sum(grand.calls.values()):>9.0f}"
          f"{sum(grand.tin.values()) / 1e6:>10.1f}{sum(grand.tout.values()) / 1e6:>10.2f}"
          f"{tot_usd:>9.2f}   about {tot_t / 60:.1f} h of wall-clock if run back to back")
    print("\nby model: " + "; ".join(f"{m}: {grand.tin[m] / 1e6:.1f}M in, "
                                     f"{grand.tout[m] / 1e6:.2f}M out"
                                     for m in grand.calls))
    for n in notes:
        print("note:", n)
    cap = load_profile("openai").spend_cap_usd
    print(f"spend cap in configs/models.yaml: ${cap:.0f}"
          + ("  (estimate is above it!)" if tot_usd > cap else ""))


if __name__ == "__main__":
    main()
