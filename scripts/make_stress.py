"""Write the stress-test files in data/stress/ (see src/memeval/stress.py).

    uv run python scripts/make_stress.py            # write the three files
    uv run python scripts/make_stress.py --check    # confirm the committed files are reproduced

  build.json   2 histories per family, from the first dev split. For checking that the
               items read naturally and that the levels are neither trivial nor hopeless.
  test.json    8 histories per family, from the two test splits. Run once, after the tag
               hard-frozen.
  large.json   24 more histories per family from the same test splits (none shared with
               test.json), for when more credits are available.
  fresh.json   the first 4 of those 24 per family: a fresh test for later changes
  fresh2.json  pairs 4-7 per family: the fresh test after that (EVAL section 14)
               (EVAL.md section 13).

The histories of test questions are used only as background: the questions asked here are
new, and no answer or label of the original question is read.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from ledger.config import repo_root
from memeval.data import load_longmemeval
from memeval.stress import build

SEED = 2028
SETS = [("build", ["dev"], 2), ("test", ["test", "test2"], 8), ("large", ["test", "test2"], 24)]


def make() -> dict[str, dict]:
    root = repo_root()
    first = json.loads((root / "data/subset_ids.json").read_text(encoding="utf-8"))
    fresh = json.loads((root / "data/subset_fresh_ids.json").read_text(encoding="utf-8"))
    splits = {"dev": first["dev"], "test": first["test"], "test2": fresh["test2"]}
    qs = {q.qid: q for q in load_longmemeval(root / "data/raw/longmemeval_s_cleaned.json",
                                             first["source_sha256"])}
    out, taken = {}, set()
    for name, from_splits, pairs in SETS:
        pool = sorted(i for s in from_splits for i in splits[s])
        d = build([qs[i] for i in pool if i not in taken], [qs[i] for i in pool], pairs, SEED,
                  name)
        d["histories_from"] = from_splits
        taken |= {it["base_qid"] for it in d["items"]}
        out[name] = d
    # The first four pairs per family of `large`, kept for a fresh test of later changes.
    fresh = {k: v for k, v in out["large"].items() if k != "items"}
    fresh["items"] = [it for it in out["large"]["items"] if int(it["meta"]["pair"][-2:]) < 4]
    fresh["subset_of"] = "large.json: pairs 00-03 of each family"
    out["fresh"] = fresh
    # Pairs 04-07, kept for the fresh test of the read-time changes (EVAL section 14).
    fresh2 = {k: v for k, v in out["large"].items() if k != "items"}
    fresh2["items"] = [it for it in out["large"]["items"]
                       if 4 <= int(it["meta"]["pair"][-2:]) < 8]
    fresh2["subset_of"] = "large.json: pairs 04-07 of each family"
    out["fresh2"] = fresh2
    return out


def dumps(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=1) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    target = repo_root() / "data" / "stress"
    files = make()
    if args.check:
        bad = [n for n, d in files.items()
               if not (target / f"{n}.json").exists()
               or (target / f"{n}.json").read_text(encoding="utf-8") != dumps(d)]
        if bad:
            sys.exit(f"data/stress differs from what the generator writes: {', '.join(bad)}")
        print("data/stress is reproduced exactly")
        return
    target.mkdir(parents=True, exist_ok=True)
    for name, d in files.items():
        (target / f"{name}.json").write_text(dumps(d), encoding="utf-8", newline="\n")
        cells = Counter((it["family"], it["meta"]["cell"]) for it in d["items"])
        stores = len({it["store"] for it in d["items"]})
        print(f"{name}: {len(d['items'])} questions on {len({it['base_qid'] for it in d['items']})} "
              f"histories, {stores} stores, {len(cells)} cells of {min(cells.values())}"
              f"-{max(cells.values())} questions")


if __name__ == "__main__":
    main()
