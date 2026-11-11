"""Are the eight BEAM test conversations typical of the split they were drawn from?

    uv run python scripts/subset_check.py            # after beam_test and beam_pool have run

Uses hybrid retrieval (B4), the one system scored on both the test conversations and the
pool, so the comparison is about the conversations, not the systems. Prints and writes
results/beam_subset_check/README.md:
  - mean score on the test conversations against the pool conversations, with an interval
    that resamples conversations;
  - where the test mean falls among every possible draw of the same number of
    conversations from all of them (exact when the count is small, sampled otherwise);
  - the same by ability.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from ledger.config import repo_root
from memeval.data import load_dataset
from memeval.grouped_report import load_rows
from memeval.stats import bootstrap_ci

ROOT = repo_root()


def per_conversation(run_dir: Path, system: str, questions: dict) -> dict[str, dict]:
    if not (run_dir / "answers.jsonl").exists():
        sys.exit(f"{run_dir} has no answers yet: run its config first")
    rows = load_rows(run_dir, questions).get(system, {})
    out: dict[str, dict] = defaultdict(lambda: {"all": [], "by": defaultdict(list)})
    for r in rows.values():
        c = out[r["history"]]
        c["all"].append(r["score"])
        c["by"][r["meta"]["ability"]].append(r["score"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default="beam_test")
    ap.add_argument("--pool", default="beam_pool")
    ap.add_argument("--system", default="B4")
    args = ap.parse_args()
    runs = Path(os.environ.get("LEDGER_RUNS_DIR", ROOT / "runs"))
    meta = json.loads((runs / args.test / "run.json").read_text(encoding="utf-8"))
    questions = {q.qid: q for q in load_dataset(ROOT / meta["config"]["dataset"])}
    test = per_conversation(runs / args.test, args.system, questions)
    pool = per_conversation(runs / args.pool, args.system, questions)
    if not test or not pool:
        sys.exit(f"no {args.system} scores in {args.test} or {args.pool}")
    conv = {**{h: ("test", np.mean(v["all"])) for h, v in test.items()},
            **{h: ("pool", np.mean(v["all"])) for h, v in pool.items()}}
    t = [m for g, m in conv.values() if g == "test"]
    p = [m for g, m in conv.values() if g == "pool"]
    rng = np.random.default_rng(0)
    diffs = [np.mean(rng.choice(t, len(t))) - np.mean(rng.choice(p, len(p)))
             for _ in range(10_000)]
    lo, hi = np.quantile(diffs, [0.025, 0.975])
    allm = np.array([m for _, m in conv.values()])
    k = len(t)
    combos = itertools.combinations(range(len(allm)), k)
    n_comb = sum(1 for _ in itertools.combinations(range(len(allm)), k))
    if n_comb <= 200_000:
        means = np.array([allm[list(c)].mean() for c in combos])
    else:
        means = np.array([allm[rng.choice(len(allm), k, replace=False)].mean()
                          for _ in range(100_000)])
    pct = float((means < np.mean(t)).mean() + 0.5 * (means == np.mean(t)).mean())

    md = [f"# Are the {k} BEAM test conversations typical?", "",
          f"System `{args.system}`, scored on the {k} test conversations ({args.test}) and the "
          f"{len(p)} pool conversations ({args.pool}). One number per conversation (its mean "
          "rubric score), so conversations, not questions, are the unit.", "",
          "| | Conversations | Mean score % |", "|---|---|---|",
          f"| Test | {len(t)} | {100 * np.mean(t):.1f} |",
          f"| Pool | {len(p)} | {100 * np.mean(p):.1f} |", "",
          f"Test minus pool: {100 * (np.mean(t) - np.mean(p)):+.1f} points "
          f"[{100 * lo:+.1f}, {100 * hi:+.1f}] (95% interval resampling conversations).", "",
          f"Among all {'' if n_comb <= 200_000 else 'sampled '}draws of {k} conversations from "
          f"the {len(allm)}, the test draw's mean sits at the {100 * pct:.0f}th percentile "
          "(50 = perfectly typical; below 5 or above 95 = unusually hard or easy).", "",
          "## By ability (%)", "", "| Ability | Test | Pool | Test minus pool |",
          "|---|---|---|---|"]
    abilities = sorted({a for v in list(test.values()) + list(pool.values()) for a in v["by"]})
    by = {}
    for a in abilities:
        ta = [s for v in test.values() for s in v["by"].get(a, [])]
        pa = [s for v in pool.values() for s in v["by"].get(a, [])]
        if ta and pa:
            by[a] = (float(np.mean(ta)), float(np.mean(pa)))
            md.append(f"| {a} | {100 * by[a][0]:.1f} ({len(ta)}) | {100 * by[a][1]:.1f} "
                      f"({len(pa)}) | {100 * (by[a][0] - by[a][1]):+.1f} |")
    md += ["", "Question counts in brackets. With two questions per ability per conversation, "
               "single-ability differences under about 15 points are not distinguishable "
               "from chance."]
    out = Path(os.environ.get("LEDGER_RESULTS_DIR", ROOT / "results")) / "beam_subset_check"
    out.mkdir(parents=True, exist_ok=True)
    (out / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (out / "metrics.json").write_text(json.dumps({
        "test_mean": float(np.mean(t)), "pool_mean": float(np.mean(p)),
        "diff_ci": [float(lo), float(hi)], "percentile": pct,
        "by_ability": by, "conversations": {h: [g, float(m)] for h, (g, m) in conv.items()},
        "question_ci_test": bootstrap_ci([s for v in test.values() for s in v["all"]])},
        indent=2) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(md[:12]))
    print(f"wrote {out / 'README.md'}")


if __name__ == "__main__":
    main()
