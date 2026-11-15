"""Show what each system answered to one question of a recorded run, and how it was judged.

Reads only what the run stored (runs/<run>/run.json, answers.jsonl, judge.jsonl) and the
run's dataset, so it makes no model call and works offline. For a Ledger Sleeps system it
also shows the path the answer took: the graph alone, a graph draft the reader accepted or
rejected, or a full read.

    uv run python scripts/show_answer.py sleep_fc_sample__e5 factconsolidation_sh_32k_no84
    uv run python scripts/show_answer.py sleep_fresh_stress__e5 large-ch04-chain-k2-asof \\
        --systems LS,LS-recall
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from memeval.data import load_dataset  # noqa: E402


def _rows(path: Path, qid: str) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            if f'"{qid}"' in line:
                r = json.loads(line)
                if r.get("qid") == qid:
                    out.append(r)
    return out


def _path(ans: dict) -> str:
    d = ans.get("debug") or {}
    spec = d.get("speculation") or {}
    if spec:
        kind = spec.get("kind", "lookup")
        if spec.get("verdict") == "accept":
            return f"graph draft ({kind}), accepted by the reader"
        return f"graph draft ({kind}) rejected by the reader, then a full read"
    if d.get("fast_path"):
        return "graph alone (certified)"
    if d.get("context_only"):
        return "context only (no reader)"
    return "full read" + (", declined" if ans.get("abstain") else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", help="run name under runs/, e.g. sleep_fresh_stress__e5")
    ap.add_argument("qid", help="question id")
    ap.add_argument("--systems", help="comma-separated systems (default: all in the run)")
    args = ap.parse_args()

    run_dir = ROOT / "runs" / args.run
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    cfg = meta["config"]
    hashes = meta.get("system_hashes") or {}
    order = [s["name"] for s in cfg.get("systems", [])]
    want = args.systems.split(",") if args.systems else order

    try:
        q = next((x for x in load_dataset(ROOT / cfg["dataset"]) if x.qid == args.qid), None)
    except FileNotFoundError:
        q = None
        print(f"({cfg['dataset']} is not downloaded: `make hard-setup` fetches it)\n")
    if q is not None:
        print(f"Q ({q.question_date[:10]}): {q.question}\nexpected: {q.answer}\n")

    def current(rows: list[dict], system: str) -> dict | None:
        keep = [r for r in rows if r["system"] == system
                and (not hashes.get(system) or r.get("config_hash") == hashes[system])]
        return keep[-1] if keep else None

    answers = _rows(run_dir / "answers.jsonl", args.qid)
    judged = _rows(run_dir / "judge.jsonl", args.qid)
    if not answers:
        sys.exit(f"no answers for {args.qid} in {run_dir}")
    for system in want:
        a = current(answers, system)
        if a is None:
            continue
        j = current(judged, system) or {}
        verdict = ("right" if j.get("correct") else "wrong") if j else "not judged"
        how = f"{j.get('how')}: {j.get('label')}" if j.get("label") else ""
        ans = a["answer"]
        print(f"== {system}: {verdict}" + (f" ({how})" if how else ""))
        print(f"   path: {_path(ans)}")
        print(textwrap.indent(textwrap.fill(ans.get("text") or "(no text)", 92), "   "))
        cites = sorted({c for cl in ans.get("claims") or [] for c in cl.get("cites") or []})
        if cites:
            print(f"   cites: {', '.join(cites[:8])}")
        spec = (ans.get("debug") or {}).get("speculation") or {}
        if spec.get("doubts"):
            print(f"   the draft's doubts: {'; '.join(spec['doubts'])}")
        print()


if __name__ == "__main__":
    main()
