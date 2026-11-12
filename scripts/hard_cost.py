"""What the runs beyond LongMemEval-S will cost, before anything is spent.

    uv run python scripts/hard_cost.py

Counts are exact (tokens of every session to ingest, questions per system, rubric items to
judge). Rates come from the committed LongMemEval runs (EVAL.md section on cost):
  - ingest with extraction: $0.00127 per LongMemEval session of ~2,400 tokens, split here
    into $0.0007 per session plus $0.25 per million tokens of session text, so that short
    sessions (FactConsolidation chunks) and long ones (BEAM threads) are priced sensibly;
  - answering, per question at an 8k budget: B2 0.0013, B4 0.0014, B6 0.0006, L 0.0015;
    the oracle and full-context systems are priced from their context size;
  - judging: BEAM's rubric judge is one gpt-4.1-mini call per rubric item (~1,300 tokens
    in, ~100 out); the stress-test judge (gpt-4o) is needed only when the rule cannot
    decide, assumed for 35% of answers; FactConsolidation needs no judge.
Real sessions copied into the stress histories were already extracted for the main runs,
so their extraction is a cache hit on the machine that ran them; the "expected" column
charges them 30% (linking is not cached), the "upper" column charges them in full.
"""

from __future__ import annotations

import os
import sqlite3
import sys

from ledger.config import load_dotenv, load_profile, repo_root
from ledger.tokens import count_tokens
from memeval.data import load_dataset, select
from memeval.run import load_config

EXP = repo_root() / "configs" / "experiments"
# (config, systems to run now; None = every system in the config)
NOW = [("stress_build.yaml", None), ("beam_build.yaml", None), ("fc_build.yaml", None),
       ("stress_test.yaml", ["B4", "B6", "L", "O"]), ("beam_test.yaml", ["B4", "L"]),
       ("fc_test.yaml", ["B4", "L"])]
# The two later switches (EVAL.md section 13): development runs reuse existing stores and
# cached L answers, so only L+ costs; the fresh tests build new stores.
SWITCHES = [("stress_build_plus.yaml", ["L+"]), ("beam_build_plus.yaml", ["L+"]),
            ("lme_dev2_plus.yaml", ["L+"]), ("stress_fresh.yaml", None),
            ("beam_fresh.yaml", None)]
NEXT_DEV = [("beam_dev_next.yaml", ["L++", "L+prefs", "L+focus", "L+conflict"]),
            ("stress_dev_next.yaml", ["L++"]), ("lme_dev_next.yaml", ["L++"])]
NEXT_TEST = [("stress_fresh2.yaml", None), ("beam_fresh2.yaml", None)]
LATER = [("stress_test.yaml", ["B2", "L-supersession", "L-provenance", "L-time"]),
         ("beam_test.yaml", ["B2", "B6", "L-facts"]), ("beam_pool.yaml", None),
         ("fc_test.yaml", ["L-supersession", "B1"]), ("fc_long.yaml", None), ("stress_large.yaml", None)]

ANSWER = {"recency": 0.0013, "hybrid_rag": 0.0014, "dense_rag": 0.0014, "overwrite": 0.0006,
          "ledger": 0.0015, "summaries": 0.0006, "no_memory": 0.0001}
READER_IN, READER_OUT = 0.15e-6, 0.60e-6
SESSION_FIXED, SESSION_PER_TOKEN = 0.0007, 0.25e-6
COPY_SHARE = 0.3
NUGGET = 1300 * 0.40e-6 + 100 * 1.60e-6
EXACT_JUDGE = 0.35 * (500 * 2.50e-6 + 5 * 10.0e-6)


def _session_cost(s) -> float:
    return SESSION_FIXED + SESSION_PER_TOKEN * sum(count_tokens(t.content) for t in s.turns)


def estimate(name: str, only: list[str] | None, cache: dict, built: set,
             stores_exist: bool = False) -> dict:
    cfg = load_config(str(EXP / name))
    root = repo_root()
    path = root / cfg["dataset"]
    if not path.exists():
        return {"name": name, "missing": cfg["dataset"]}
    if path not in cache:
        cache[path] = load_dataset(path)
    subset = (__import__("json").loads((root / cfg["subset"]).read_text(encoding="utf-8"))
              if cfg.get("subset") else None)
    qs = select(cache[path], subset, cfg.get("split", "dev"))
    systems = [s for s in cfg["systems"] if only is None or s["name"] in only]
    extract = (not stores_exist
               and any(s["type"] in ("ledger", "summaries", "overwrite") for s in systems))
    ingest_exp = ingest_up = 0.0
    if extract:
        for q in qs:
            key = (cfg.get("store_dir"), q.store)
            if key in built:      # an earlier run in the plan already built this store
                continue
            built.add(key)
            if (root / cfg.get("store_dir", "stores/default") / f"{q.store}.db").exists():
                continue          # already on disk

            base = 0
            if q.seed_store:      # the base history comes from an existing store
                base = len(q.sessions) - len(q.meta.get("oracle_sessions") or []) - sum(
                    1 for s in q.sessions if s.source_id.startswith(q.store + "-f"))
            for s in q.sessions[base:]:
                c = _session_cost(s)
                copied = s.source_id.startswith(q.store + "-f")
                ingest_up += c
                ingest_exp += c * (COPY_SHARE if copied else 1.0)
    answer = 0.0
    for s in systems:
        for q in qs:
            if s["type"] in ANSWER:
                answer += ANSWER[s["type"]]
            else:                 # oracle / full context: priced by what they read
                if s["type"] == "oracle":
                    keep = set(q.meta.get("oracle_sessions") or q.answer_session_ids)
                    ctx = sum(count_tokens(t.content) for x in q.sessions
                              if x.source_id in keep for t in x.turns)
                else:
                    ctx = min(s.get("window", 10**9), sum(count_tokens(t.content)
                                                          for x in q.sessions for t in x.turns))
                answer += (ctx + 1500) * READER_IN + 200 * READER_OUT
    scorer = cfg.get("scorer", "longmemeval")
    per_q = {"substring": 0.0, "exact": EXACT_JUDGE, "longmemeval": 0.0013}.get(scorer)
    judge = 0.0
    for q in qs:
        if scorer == "nugget":
            items = len(q.meta.get("rubric") or [])
            judge += NUGGET * (items + (items * items * 0.1 if q.meta.get("ordered") else 0))
        else:
            judge += per_q
    judge *= len(systems)
    return {"name": name.removesuffix(".yaml"), "systems": [s["name"] for s in systems],
            "questions": len(qs), "ingest": ingest_exp, "ingest_up": ingest_up,
            "answer": answer, "judge": judge}


def spent(profile: str = "openai") -> tuple[float, float]:
    cap = load_profile(profile).spend_cap_usd
    db = repo_root() / "cache" / "llm_cache.db"
    if not db.exists():
        return 0.0, cap
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return float(con.execute("SELECT COALESCE(SUM(usd), 0) FROM spend").fetchone()[0]), cap
    except sqlite3.Error:
        return 0.0, cap
    finally:
        con.close()


def table(title: str, plan: list, cache: dict, built: set, stores_exist: bool = False) -> float:
    print(f"\n{title}")
    print(f"{'run':<15} {'systems':<26} {'qs':>4} {'ingest':>7} {'answer':>7} {'judge':>7} "
          f"{'expected':>9} {'upper':>7}")
    tot = up = 0.0
    for name, only in plan:
        r = estimate(name, only, cache, built, stores_exist)
        if "missing" in r:
            print(f"{name.removesuffix('.yaml'):<15} (needs {r['missing']}: run "
                  "scripts/download_hard.py and scripts/prepare_hard.py)")
            continue
        e = r["ingest"] + r["answer"] + r["judge"]
        u = r["ingest_up"] + r["answer"] + r["judge"]
        tot, up = tot + e, up + u
        print(f"{r['name']:<15} {','.join(r['systems'])[:26]:<26} {r['questions']:>4} "
              f"{r['ingest']:>7.2f} {r['answer']:>7.2f} {r['judge']:>7.2f} {e:>9.2f} {u:>7.2f}")
    print(f"{'total':<15} {'':<26} {'':>4} {'':>7} {'':>7} {'':>7} {tot:>9.2f} {up:>7.2f}")
    return up


def main() -> None:
    os.environ.setdefault("LEDGER_OFFLINE", "1")
    load_dotenv()                     # LEDGER_SPEND_CAP may be set in .env
    cache: dict = {}
    built: set = set()
    now = table("Now (build sets, then each test once)", NOW, cache, built)
    table("With more credits (stores built above are not paid for again)", LATER, cache, built)
    table("The later switches: development, then a fresh test", SWITCHES, cache, set())
    table("Read-time changes, development (only the new systems; their stores exist)",
          NEXT_DEV, cache, set(), stores_exist=True)
    table("Read-time changes, fresh test (after the tag next-frozen)", NEXT_TEST, cache, set())
    done, cap = spent()
    left = cap - done
    print(f"\nRecorded spend ${done:.2f}, cap ${cap:.2f} (LEDGER_SPEND_CAP overrides it): "
          f"${left:.2f} left.")
    if now > left:
        print("The 'now' plan's upper bound is above what is left: run the stress tests first, "
              "then BEAM, then FactConsolidation; the cap stops a run cleanly and a rerun "
              "resumes it.")
    sys.exit(0)


if __name__ == "__main__":
    main()
