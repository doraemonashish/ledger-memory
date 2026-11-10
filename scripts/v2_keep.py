"""Apply the pre-registered v2 keep rule (NOTES.md, "v2: post-freeze changes") and write the
test2 config.

    uv run python scripts/v2_keep.py                 # reads runs/v2_dev and runs/v2_devold
    uv run python scripts/v2_keep.py --dry-run       # report only

For each change X (a Ledger variant with one v2 flag on), on the development pool (dev2 and
the original dev, 150 questions, paired with v1 = L on the same questions):
    b   = questions X gets right and L gets wrong
    c   = questions L gets right and X gets wrong
    net = b - c
Keep X if net >= 2, its target question type does not get worse, and no other question
type loses more than 2. The kept changes together are v2. The script writes
configs/experiments/v2_test2.yaml (v1, v2, hybrid retrieval and v2 minus each kept change,
gpt-4o judge, split test2) and configs/experiments/v2_oldtest.yaml (v1 and v2 on the
original test, for comparison with the published v1 numbers).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CHANGES = {   # variant name -> (flag overrides, target question type or None)
    "Lflag": ({"verify_drop": False}, None),
    "Lasst": ({"assistant_memory_share": 0.1}, "single-session-assistant"),
    "Ltime": ({"time_offsets": True}, "temporal-reasoning"),
}


def stratum(qid: str, qtype: str) -> str:
    return "abstention" if qid.endswith("_abs") else qtype


def load(run: Path) -> dict[str, dict[str, bool]]:
    out: dict[str, dict[str, bool]] = defaultdict(dict)
    for line in (run / "judge.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["system"]][r["qid"]] = bool(r["correct"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", default=["runs/v2_dev", "runs/v2_devold"])
    ap.add_argument("--data", default="data/raw/longmemeval_s_cleaned.json")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    qtype = {q["question_id"]: stratum(q["question_id"], q["question_type"])
             for q in json.loads((ROOT / args.data).read_text(encoding="utf-8"))}
    J: dict[str, dict[str, bool]] = defaultdict(dict)
    for r in args.runs:
        for sysname, res in load(ROOT / r).items():
            J[sysname].update(res)

    lines = ["# v2 keep decisions (development pool: " + ", ".join(args.runs) + ")", "",
             "| Change | n | b (X right, L wrong) | c (L right, X wrong) | net | target type net | worst other type | keep |",
             "|---|---|---|---|---|---|---|---|"]
    kept = {}
    for name, (flags, target) in CHANGES.items():
        if name not in J:
            lines.append(f"| {name} | – | – | – | – | – | – | not run |")
            continue
        qs = sorted(set(J[name]) & set(J["L"]))
        b = sum(J[name][q] and not J["L"][q] for q in qs)
        c = sum(J["L"][q] and not J[name][q] for q in qs)
        per = defaultdict(int)
        for q in qs:
            per[qtype[q]] += int(J[name][q]) - int(J["L"][q])
        tnet = per.get(target, 0) if target else (b - c)
        others = [v for t, v in per.items() if t != target]
        worst = min(others) if others else 0
        keep = (b - c) >= 2 and tnet >= 0 and worst >= -2
        if keep:
            kept[name] = flags
        lines.append(f"| {name} | {len(qs)} | {b} | {c} | {b - c:+d} | "
                     f"{(target or 'all')}: {tnet:+d} | {worst:+d} | {'**keep**' if keep else 'drop'} |")
    if "V2all" in J:
        qs = sorted(set(J["V2all"]) & set(J["L"]))
        b = sum(J["V2all"][q] and not J["L"][q] for q in qs)
        c = sum(J["L"][q] and not J["V2all"][q] for q in qs)
        lines += ["", f"All three together (V2all) vs L on {len(qs)} questions: b={b}, c={c}, "
                      f"net {b - c:+d} (reported, not used by the rule)."]
    for s in ("L", "B4"):
        if s in J:
            lines.append(f"{s}: {sum(J[s].values())}/{len(J[s])} on the development pool.")
    v2flags = {k: v for f in kept.values() for k, v in f.items()}
    lines += ["", f"v2 = v1 + {', '.join(kept) or 'nothing'} -> overrides {v2flags or '{}'}",
              f"Decided {time.strftime('%Y-%m-%d %H:%M')}."]
    report = "\n".join(lines)
    print(report)
    if args.dry_run:
        return

    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "v2_keep.md").write_text(report + "\n", encoding="utf-8", newline="\n")
    systems = ["  - {name: B4, type: hybrid_rag, k: 50}",
               "  - {name: L,  type: ledger}"]
    if kept:
        systems.append(f"  - {{name: V2, type: ledger, overrides: {json.dumps(v2flags)}}}")
        if len(kept) > 1:
            for name, flags in kept.items():
                rest = {k: v for k, v in v2flags.items() if k not in flags}
                systems.append(f"  - {{name: V2-{name[1:]}, type: ledger, overrides: {json.dumps(rest)}}}")
    head = ("# Written by scripts/v2_keep.py from the development pool. The one run on test2:\n"
            "# needs the local git tag v2-frozen. gpt-4o judge, as for the v1 test.\n")
    (ROOT / "configs/experiments/v2_test2.yaml").write_text(
        head + "extends: v2_base.yaml\nname: v2_test2\nsplit: test2\njudge_role: judge\nsystems:\n"
        + "\n".join(systems) + "\n", encoding="utf-8", newline="\n")
    old = ["  - {name: L,  type: ledger}"]
    if kept:
        old.append(f"  - {{name: V2, type: ledger, overrides: {json.dumps(v2flags)}}}")
    (ROOT / "configs/experiments/v2_oldtest.yaml").write_text(
        "# v1 and v2 on the original 150 test questions, for comparison with the published v1\n"
        "# numbers. The v2 ideas came from v1's test failures, so this is not the clean check;\n"
        "# test2 is. L comes from the cache.\n"
        "extends: main_test.yaml\nname: v2_oldtest\nsystems:\n" + "\n".join(old) + "\n",
        encoding="utf-8", newline="\n")
    print("wrote results/v2_keep.md, configs/experiments/v2_test2.yaml, v2_oldtest.yaml")


if __name__ == "__main__":
    main()
