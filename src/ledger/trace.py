"""Provenance traces: every claim, the turns it cites, and the verifier's verdict.
Rendered as plain text for the terminal or as a self-contained HTML page."""

from __future__ import annotations

import html

from .store import Store
from .temporal import fmt_day


def collect(store: Store, ns: str, rec: dict) -> dict:
    ans = rec["record"]["answer"]
    tids = [c for cl in ans["claims"] for c in cl["cites"]]
    rows = store.turns_by_id(ns, tids)
    smap = store.session_map(ns)
    turns = {t: {"date": smap[r["sid"]]["started_at"], "role": r["role"], "content": r["content"]}
             for t, r in rows.items()}
    return {"aid": rec["aid"], "question": rec["question"], "question_date": rec["question_date"],
            "answer": ans, "turns": turns, "context": rec["record"].get("context", "")}


def to_text(t: dict) -> str:
    a = t["answer"]
    out = [f"Question ({fmt_day(t['question_date'])}): {t['question']}",
           f"Answer: {a['text']}" + ("  [abstained]" if a["abstain"] else ""), ""]
    if not a["claims"]:
        out.append("No claims about past conversations.")
    for i, c in enumerate(a["claims"], 1):
        out.append(f"Claim {i} [{c['verdict']}]: {c['text']}")
        for tid in c["cites"]:
            tr = t["turns"].get(tid)
            if tr:
                text = " ".join(tr["content"].split())
                out.append(f"   [{tid}] {fmt_day(tr['date'])} {tr['role']}: "
                           f"{text[:300]}{'…' if len(text) > 300 else ''}")
        out.append("")
    unc = a.get("debug", {}).get("uncited") or []
    if unc:
        out.append("Not backed by a cited claim: " + ", ".join(unc) + "\n")
    v = a.get("debug", {}).get("verify", {})
    out.append(f"Context: {a['context_tokens']} tokens, {len(a['context_ids'])} turn ids visible; "
               f"verifier dropped {v.get('dropped', 0)}, repaired {v.get('repaired', 0)}.")
    return "\n".join(out)


def to_html(t: dict) -> str:
    a = t["answer"]
    e = html.escape
    claims = []
    for i, c in enumerate(a["claims"], 1):
        cites = []
        for tid in c["cites"]:
            tr = t["turns"].get(tid)
            if not tr:
                continue
            cites.append(
                f'<div class="turn"><span class="tid">{e(tid)}</span>'
                f'<span class="meta">{e(fmt_day(tr["date"]))} · {e(tr["role"])}</span>'
                f'<p>{e(tr["content"])}</p></div>')
        claims.append(
            f'<li><div class="claim"><span class="badge {e(c["verdict"])}">{e(c["verdict"])}</span>'
            f'{e(c["text"])}</div>{"".join(cites) or "<p class=none>no citations</p>"}</li>')
    v = a.get("debug", {}).get("verify", {})
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Ledger trace {e(t['aid'])}</title>
<style>
body{{font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;max-width:820px;margin:40px auto;
padding:0 20px;color:#0b0b0b;background:#fcfcfb}}
h1{{font-size:20px;margin:0 0 4px}} .sub{{color:#52514e;margin:0 0 24px}}
.answer{{border-left:3px solid #2a78d6;padding:8px 14px;background:#fff;margin:0 0 24px}}
ol{{padding-left:20px}} li{{margin:0 0 18px}}
.claim{{font-weight:600;margin:0 0 6px}}
.badge{{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:10px;
margin-right:8px;background:#e1e0d9;color:#0b0b0b}}
.badge.supported{{background:#d9ecd9}} .badge.repaired{{background:#fbeccc}}
.badge.dropped{{background:#f6d6d6}}
.turn{{border:1px solid #e1e0d9;border-radius:8px;padding:8px 12px;margin:6px 0;background:#fff}}
.tid{{font:600 13px ui-monospace,monospace;color:#2a78d6;margin-right:10px}}
.meta{{color:#52514e;font-size:13px}} .turn p{{margin:4px 0 0;white-space:pre-wrap}}
.unc{{color:#8a5a00;background:#fbeccc;padding:6px 12px;border-radius:8px}}
.none{{color:#898781}} details{{margin-top:28px}} pre{{white-space:pre-wrap;font-size:12.5px;
background:#fff;border:1px solid #e1e0d9;padding:12px;border-radius:8px}}
</style></head><body>
<h1>{e(t['question'])}</h1>
<p class="sub">Asked {e(fmt_day(t['question_date']))} · answer id {e(t['aid'])} ·
{a['context_tokens']} context tokens · verifier dropped {v.get('dropped', 0)}, repaired {v.get('repaired', 0)}</p>
<div class="answer">{e(a['text'])}{' <em>(abstained)</em>' if a['abstain'] else ''}</div>
{('<p class="unc">Not backed by a cited claim: ' + e(', '.join(a.get('debug', {}).get('uncited') or [])) + '</p>') if a.get('debug', {}).get('uncited') else ''}
<h2 style="font-size:16px">Claims and the turns they cite</h2>
<ol>{''.join(claims) or '<p class=none>No claims about past conversations.</p>'}</ol>
<details><summary>Full context shown to the model</summary><pre>{e(t['context'])}</pre></details>
</body></html>"""
