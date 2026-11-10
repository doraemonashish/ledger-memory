"""Apply the keep rule for the later changes (written down in NOTES.md before any of them was
scored) and write the test2 config.

    uv run python scripts/changes_keep.py              # reads runs/changes_dev2 and runs/changes_dev
    uv run python scripts/changes_keep.py --dry-run    # report only

Each change X is the evaluated Ledger configuration (L, keep.yaml) with one switch on. On the
development questions (dev2 and the original dev, 150 in all), paired with L:
    b   = questions X gets right and L gets wrong
    c   = questions L gets right and X gets wrong
    net = b - c
Keep X if net >= 2, its target question type does not get worse, and no other question
type loses more than 2. The script writes configs/experiments/test2.yaml (hybrid
retrieval, L, L with the kept changes, and that minus each kept change when there are
several; gpt-4o judge) and configs/experiments/changes_test.yaml (L and L with the kept
changes on the main test, for comparison with the main results).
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
    "L+flag": ({"verify_drop": False}, None),
    "L+assist": ({"assistant_memory_share": 0.1}, "single-session-assistant"),
    "L+dates": ({"time_offsets": True}, "temporal-reasoning"),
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
    ap.add_argument("--runs", nargs="+", default=["runs/changes_dev2", "runs/changes_dev"])
    ap.add_argument("--data", default="data/raw/longmemeval_s_cleaned.json")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    qtype = {q["question_id"]: stratum(q["question_id"], q["question_type"])
             for q in json.loads((ROOT / args.data).read_text(encoding="utf-8"))}
    J: dict[str, dict[str, bool]] = defaultdict(dict)
    for r in args.runs:
        for sysname, res in load(ROOT / r).items():
            J[sysname].update(res)

    lines = ["# Keep decisions for the later changes (development questions: " + ", ".join(args.runs) + ")", "",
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
    if "L+all3" in J:
        qs = sorted(set(J["L+all3"]) & set(J["L"]))
        b = sum(J["L+all3"][q] and not J["L"][q] for q in qs)
        c = sum(J["L"][q] and not J["L+all3"][q] for q in qs)
        lines += ["", f"All three together (L+all3) vs L on {len(qs)} questions: b={b}, c={c}, "
                      f"net {b - c:+d} (reported, not used by the rule)."]
    for s in ("L", "B4"):
        if s in J:
            lines.append(f"{s}: {sum(J[s].values())}/{len(J[s])} on the development pool.")
    flags = {k: v for f in kept.values() for k, v in f.items()}
    lines += ["", f"Kept: {', '.join(kept) or 'nothing'} -> overrides {flags or '{}'}",
              f"Decided {time.strftime('%Y-%m-%d %H:%M')}."]
    report = "\n".join(lines)
    print(report)
    if args.dry_run:
        return

    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "changes_keep.md").write_text(report + "\n", encoding="utf-8", newline="\n")
    systems = ["  - {name: B4, type: hybrid_rag, k: 50}",
               "  - {name: L,  type: ledger}"]
    label = "L+" + "+".join(n[2:] for n in kept)
    if kept:
        systems.append(f"  - {{name: {label}, type: ledger, overrides: {json.dumps(flags)}}}")
        if len(kept) > 1:
            for name, own in kept.items():
                rest = {k: v for k, v in flags.items() if k not in own}
                systems.append(f"  - {{name: {label}-{name[2:]}, type: ledger, "
                               f"overrides: {json.dumps(rest)}}}")
    head = ("# Written by scripts/changes_keep.py from the development results. The one run on test2:\n"
            "# needs the local git tag test2-frozen. gpt-4o judge, as for the main test.\n")
    (ROOT / "configs/experiments/test2.yaml").write_text(
        head + "extends: fresh_base.yaml\nname: test2\nsplit: test2\njudge_role: judge\nsystems:\n"
        + "\n".join(systems) + "\n", encoding="utf-8", newline="\n")
    old = ["  - {name: L,  type: ledger}"]
    if kept:
        old.append(f"  - {{name: {label}, type: ledger, overrides: {json.dumps(flags)}}}")
    (ROOT / "configs/experiments/changes_test.yaml").write_text(
        "# L and the kept change on the original 150 test questions, next to the main results. The\n"
        "# idea came from reading this test's failures, so this is not the clean check; test2 is.\n"
        "# L comes from the cache.\n"
        "extends: main_test.yaml\nname: changes_test\nsystems:\n" + "\n".join(old) + "\n",
        encoding="utf-8", newline="\n")
    print("wrote results/changes_keep.md, configs/experiments/test2.yaml, changes_test.yaml")


if __name__ == "__main__":
    main()
