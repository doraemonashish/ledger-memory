"""Where two systems' contexts differ, question by question, in a context-only run.

    uv run python scripts/context_diff.py runs/<name> [SYSTEM ...]

For each system against the run's reference: the gold evidence turns it lost and gained,
split by where the reference held them (memories block or raw excerpts), how its memories
block changed (tokens, timeline lines), and the memory blocks of the questions it lost most
on. Written to results/<name>/diff.md. Needs runs made after memory_text was saved
(context-only answers carry it in their debug).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from ledger.config import repo_root
from ledger.tokens import count_tokens
from memeval.context_report import context_row
from memeval.data import load_dataset
from memeval.run import read_jsonl


def _latest(answers: list[dict]) -> dict[str, dict[str, dict]]:
    latest = {a["system"]: a["config_hash"] for a in answers}
    out: dict[str, dict[str, dict]] = {}
    for a in answers:
        if a["config_hash"] == latest[a["system"]]:
            out.setdefault(a["system"], {})[a["qid"]] = a["answer"]
    return out


def _clip(text: str, n: int = 30) -> str:
    lines = (text or "(no memories block)").splitlines()
    return "\n".join(lines[:n] + ([f"... ({len(lines) - n} more lines)"] if len(lines) > n else []))


def main(run_dir: str, systems: list[str]) -> Path:
    run = Path(run_dir)
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    cfg = meta["config"]
    questions = {q.qid: q for q in load_dataset(repo_root() / cfg["dataset"])}
    ans = _latest(read_jsonl(run / "answers.jsonl"))
    ref = cfg.get("reference") or next(iter(ans))
    systems = systems or [s for s in ans if s != ref]
    md = [f"# Context differences: {meta['name']} (reference {ref})", ""]
    for sysname in systems:
        lost_from, gained_to = Counter(), Counter()
        per_q, mem_tok, tl = [], [[], []], [0, 0]
        for qid, a_ref in ans[ref].items():
            a = ans.get(sysname, {}).get(qid)
            q = questions.get(qid)
            if a is None or q is None or context_row(q, a_ref) is None:
                continue
            _, gold = q.id_maps()
            d_ref, d = a_ref.get("debug") or {}, a.get("debug") or {}
            c_ref, c = set(a_ref.get("context_ids") or []), set(a.get("context_ids") or [])
            m_ref = set(d_ref.get("memory_src_ids") or [])
            m = set(d.get("memory_src_ids") or [])
            for t in gold & (c_ref - c):
                lost_from["memories" if t in m_ref else "excerpts"] += 1
            for t in gold & (c - c_ref):
                gained_to["memories" if t in m else "excerpts"] += 1
            for i, dd in enumerate((d_ref, d)):
                text = dd.get("memory_text") or ""
                mem_tok[i].append(count_tokens(text) if text else 0)
                tl[i] += text.count("[timeline]")
            r_ref, r = context_row(q, a_ref), context_row(q, a)
            delta = (r.get("ev_session_recall", 0) - r_ref.get("ev_session_recall", 0),
                     r.get("ev_turn_recall", 0) - r_ref.get("ev_turn_recall", 0))
            per_q.append((delta, qid, q, d_ref, d))
        n = len(per_q)
        if not n:
            continue
        md += [f"## {sysname}", "",
               f"{n} questions. Gold turns lost: {dict(lost_from)} (where {ref} held them); "
               f"gained: {dict(gained_to)} (where {sysname} holds them).",
               f"Memories block, mean tokens: {ref} {sum(mem_tok[0]) / n:.0f}, "
               f"{sysname} {sum(mem_tok[1]) / n:.0f}. Timeline lines: {ref} {tl[0]}, "
               f"{sysname} {tl[1]}.", ""]
        worst = sorted(per_q, key=lambda x: x[0])[:5]
        for delta, qid, q, d_ref, d in worst:
            if delta >= (0, 0):
                break
            md += [f"### {qid} ({q.qtype}): sessions {delta[0]:+.2f}, turns {delta[1]:+.2f}", "",
                   f"Q: {q.question}", "", f"{ref}:", "```", _clip(d_ref.get('memory_text')),
                   "```", f"{sysname}:", "```", _clip(d.get('memory_text')), "```", ""]
    out = repo_root() / "results" / meta["name"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "diff.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"written: {out / 'diff.md'}")
    return out / "diff.md"


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
