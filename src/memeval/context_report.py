"""Report for context-only runs: how well each system's context holds the evidence, with no
reader and no judge (EVAL.md section 15).

    uv run python -m memeval.context_report runs/<name>

Built from raw outputs only. For every answer:
  evidence turn recall   share of gold evidence turns in the packed context (the budget)
  all evidence           1 if every gold turn is in the context, else 0
  session recall         share of gold sessions with a turn in the context
  MRR / hit@10           rank of the first retrieved unit holding a gold turn, over the
                         system's top 50 units before packing (0 when none is in the top 50)
Abstention questions have no evidence and are left out. The reference system (config
`reference`, else the first) is compared with every other system on the same questions by
a paired bootstrap of the difference and a sign-flip test. Groups come from the config's
`groups` (question metadata), plus the question type.

Runs with sleep.jsonl also get a summary of the sleeps (any run, context-only or not).
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from ledger.config import repo_root
from ledger.subjects import RELATIONS

from .data import load_dataset
from .grouped_report import _key, _pct, check_predictions, paired_permutation_p
from .run import read_jsonl
from .stats import bootstrap_ci, paired_diff_ci

_OTHER = re.compile(rf"\b(?:my|our)\s+(?:\w+\s+)?(?:{RELATIONS})\b", re.I)
_NAME = re.compile(r"\b(?:did|does|is|was|has|had|with|and|told|gave|asked|recommended by)"
                   r"\s+([A-Z][a-z]{2,})\b|\b([A-Z][a-z]{2,})'s\b")
_NOT_NAMES = {"What", "When", "Where", "Which", "Who", "How", "Did", "Does", "Can", "Could",
              "Would", "Should", "Is", "Are", "Was", "Were", "The", "Monday", "Tuesday",
              "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
              "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December", "English", "Spanish", "French"}


def other_person(question: str) -> str:
    """'yes' when the question is about someone other than the user (a relative, a friend,
    a named person): where look-alike facts of other people compete for retrieval."""
    if _OTHER.search(question):
        return "yes"
    names = [n for m in _NAME.finditer(question) for n in m.groups()
             if n and n not in _NOT_NAMES]
    return "yes" if names else "no"


METRICS = [("ev_turn_recall", "Evidence turns in context"),
           ("all_evidence", "All evidence in context"),
           ("ev_session_recall", "Evidence sessions in context"),
           ("mrr", "MRR (top 50)"), ("hit10", "Hit@10")]


def context_row(q, ans: dict) -> dict | None:
    """Retrieval measurements for one context-only (or normal) answer; None for questions
    without gold evidence."""
    sid2src, gold = q.id_maps()
    gold_sessions = set(q.answer_session_ids) or {sid2src.get(t.split(":")[0]) for t in gold}
    if q.is_abstention or not (gold or gold_sessions):
        return None
    ctx = set(ans.get("context_ids") or [])
    ctx_sessions = {sid2src.get(t.split(":")[0]) for t in ctx}
    dbg = ans.get("debug") or {}
    out = {"context_tokens": ans.get("context_tokens", 0)}
    if gold:
        hit = gold & ctx
        out["ev_turn_recall"] = len(hit) / len(gold)
        out["all_evidence"] = float(hit == gold)
    if gold_sessions:
        out["ev_session_recall"] = len(gold_sessions & ctx_sessions) / len(gold_sessions)
    units = dbg.get("ranked_units")
    if units is not None and gold:
        rank = next((i for i, u in enumerate(units, 1) if gold & set(u)), None)
        out["mrr"] = 1.0 / rank if rank else 0.0
        out["hit10"] = float(bool(rank and rank <= 10))
        out["first_rank"] = rank
    out["fast_path"] = bool(dbg.get("fast_path"))
    out["adapter"] = bool(dbg.get("adapter"))
    out["sleep_no"] = dbg.get("sleep_no", 0)
    return out


def load_context_rows(run_dir: Path, questions: dict) -> dict[str, dict[str, dict]]:
    answers = read_jsonl(run_dir / "answers.jsonl")
    latest = {a["system"]: a["config_hash"] for a in answers}
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for a in answers:
        if a["config_hash"] != latest[a["system"]] or a["qid"] not in questions:
            continue
        q = questions[a["qid"]]
        m = context_row(q, a["answer"])
        if m is None:
            continue
        meta = dict(q.meta)
        meta.setdefault("qtype", q.qtype)
        meta.setdefault("other_person", other_person(q.question))
        out[a["system"]][q.qid] = {"qid": q.qid, "meta": meta, "history": q.namespace,
                                   "score": m.get("ev_turn_recall",
                                                  m.get("ev_session_recall", 0.0)), **m}
    return out


def f3(x) -> str:
    return "–" if x is None else f"{x:.3f}"


def _mean(rows, key):
    v = [r[key] for r in rows if r.get(key) is not None]
    return float(np.mean(v)) if v else None


def _paired(rows: dict[str, dict[str, dict]], a: str, b: str, key: str):
    common = sorted(set(rows[a]) & set(rows[b]))
    common = [q for q in common if rows[a][q].get(key) is not None
              and rows[b][q].get(key) is not None]
    if not common:
        return None
    xa = [rows[a][q][key] for q in common]
    xb = [rows[b][q][key] for q in common]
    d, lo, hi = paired_diff_ci(xa, xb)
    p = paired_permutation_p([x - y for x, y in zip(xa, xb)])
    wins = sum(x > y for x, y in zip(xa, xb))
    losses = sum(x < y for x, y in zip(xa, xb))
    return {"n": len(common), "diff": d, "ci": [lo, hi], "p": p, "wins": wins, "losses": losses}


def sleep_summary(run_dir: Path) -> tuple[list[str], dict]:
    """Markdown lines and numbers summarising sleep.jsonl (empty when there were no sleeps)."""
    reps = read_jsonl(Path(run_dir) / "sleep.jsonl")
    if not reps:
        return [], {}
    # A run resumed under newer sleep code has sleeps of both versions: report the newest.
    newest = max(r.get("version", 1) for r in reps)
    reps = [r for r in reps if r.get("version", 1) == newest]
    md = ["## Sleep", "",
          "| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | "
          "Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | "
          "Held-out MRR before | after | Kept % | Regressions | Seconds |", "|---|" + "---|" * 15]
    out = {}
    by_proj = defaultdict(list)
    for r in reps:
        by_proj[r["proj"]].append(r)
    for proj, rs in sorted(by_proj.items()):
        g = [r.get("graph", {}) for r in rs]

        def tot(k, g=g):
            return int(sum(x.get(k, 0) for x in g))

        before = [r["exam_before"].get("mrr_held_out") for r in rs
                  if r.get("exam_before", {}).get("mrr_held_out") is not None]
        after = [r["exam_after"]["mrr_held_out"] for r in rs
                 if r.get("exam_after", {}).get("mrr_held_out") is not None]
        trained = [r for r in rs if "train" in r]
        kept = [r["committed"] for r in trained]
        m = {"sleeps": len(rs), "slots": tot("slots"), "functional": tot("functional_slots"),
             "other_person": tot("other-person"), "updates": tot("update"),
             "corrections": tot("correction"), "outside_claims": tot("outside-claim"),
             "unresolved": tot("unresolved"), "vetoes": tot("vetoes"),
             "tests": int(sum(r.get("exam_before", {}).get("tests", 0) for r in rs)),
             "mrr_before": float(np.mean(before)) if before else None,
             "mrr_after": float(np.mean(after)) if after else None,
             "kept": float(np.mean(kept)) if kept else None,
             "regressions": int(sum(r.get("regressions", 0) for r in rs)),
             "seconds": float(sum(r.get("seconds", 0) for r in rs))}
        out[proj] = m
        md.append(f"| {proj} | {m['sleeps']} | {m['slots']} | {m['functional']} | "
                  f"{m['updates']} | {m['corrections']} | {m['outside_claims']} | "
                  f"{m['other_person']} | {m['unresolved']} | "
                  f"{m['vetoes']} | {m['tests']} | {f3(m['mrr_before'])} | "
                  f"{f3(m['mrr_after'])} | {_pct(m['kept'], 0)} | {m['regressions']} | "
                  f"{m['seconds']:.0f} |")
    md += ["", "Held-out MRR is the sleep's own exam (questions made from the graph, "
           "scored against the turns each fact came from), before and after the adapter it "
           "trained; an adapter is kept only when the gate passes.", ""]
    return md, out


def write_sleep_summary(run_dir: str | Path) -> Path | None:
    """Sleep summary for a run that also has a normal (judged) report."""
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    md, nums = sleep_summary(run_dir)
    if not md:
        return None
    out = Path(os.environ.get("LEDGER_RESULTS_DIR", repo_root() / "results")) / meta["name"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "SLEEP.md").write_text("\n".join([f"# Sleep: {meta['name']}", ""] + md),
                                  encoding="utf-8", newline="\n")
    (out / "sleep.json").write_text(json.dumps(nums, indent=2), encoding="utf-8", newline="\n")
    return out


def build_context_report(run_dir: str | Path) -> Path:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    cfg = meta["config"]
    root = repo_root()
    out = Path(os.environ.get("LEDGER_RESULTS_DIR", root / "results")) / meta["name"]
    out.mkdir(parents=True, exist_ok=True)
    data_path = root / cfg["dataset"]
    if not data_path.exists():
        print(f"report: {meta['name']} skipped, {cfg['dataset']} is not on this machine")
        return out
    questions = {q.qid: q for q in load_dataset(data_path)}
    rows = load_context_rows(run_dir, questions)
    if not rows:
        (out / "README.md").write_text("No answers yet.\n", encoding="utf-8", newline="\n")
        return out
    order = [s["name"] for s in cfg["systems"] if s["name"] in rows]
    ref = cfg.get("reference") if cfg.get("reference") in rows else order[0]
    groups = ["qtype", "other_person"] + [g for g in (cfg.get("groups") or [])
                                          if g not in ("qtype", "other_person")]

    md = [f"# Context results: {meta['name']}", "",
          f"{meta['n_questions']} questions · context only (no reader, no judge) · "
          f"profile `{meta['profile']}` · git `{meta['git_sha'][:8]}` · "
          f"frozen ({cfg.get('freeze_tag') or 'build set, no freeze'}): {meta['frozen']}", ""]
    if cfg.get("about"):
        md += [str(cfg["about"]).strip(), ""]

    metrics: dict = {"systems": {}, "paired": {}, "groups": {}}
    md += ["## Main results", "",
           "| System | n | Evidence turns in context % [95% CI] | All evidence % | "
           "Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |",
           "|---|---|---|---|---|---|---|---|---|"]
    for s in order:
        rs = list(rows[s].values())
        rec, lo, hi = bootstrap_ci([r["score"] for r in rs])
        m = {"n": len(rs), "ev_turn_recall": rec, "ci": [lo, hi]}
        for k, _ in METRICS[1:]:
            m[k] = _mean(rs, k)
        m["context_tokens"] = _mean(rs, "context_tokens")
        m["adapter"] = _mean(rs, "adapter")
        metrics["systems"][s] = m
        mrr = "–" if m["mrr"] is None else f"{m['mrr']:.3f}"
        md.append(f"| {s} | {m['n']} | {_pct(rec)} [{_pct(lo)}–{_pct(hi)}] | "
                  f"{_pct(m['all_evidence'])} | {_pct(m['ev_session_recall'])} | {mrr} | "
                  f"{_pct(m['hit10'])} | {m['context_tokens']:,.0f} | {_pct(m['adapter'], 0)} |")

    md += ["", f"## Against {ref} (same questions, paired)", "",
           "| System | Metric | n | Difference [95% CI] | p | Better / worse |",
           "|---|---|---|---|---|---|"]
    for s in order:
        if s == ref:
            continue
        for k, label in METRICS:
            r = _paired(rows, s, ref, k)
            if r is None:
                continue
            metrics["paired"].setdefault(s, {})[k] = r
            scale = 1 if k == "mrr" else 100
            nd = 3 if k == "mrr" else 1
            md.append(f"| {s} | {label} | {r['n']} | {scale * r['diff']:+.{nd}f} "
                      f"[{scale * r['ci'][0]:+.{nd}f}, {scale * r['ci'][1]:+.{nd}f}] | "
                      f"{r['p']:.3f} | {r['wins']} / {r['losses']} |")

    for g in groups:
        vals = sorted({str(r["meta"].get(g)) for s in order for r in rows[s].values()
                       if r["meta"].get(g) is not None}, key=_key)
        if len(vals) < 2:
            continue
        md += ["", f"## Evidence turns in context by {g.replace('_', ' ')} (%)", "",
               "| System | " + " | ".join(vals) + " |", "|---|" + "---|" * len(vals)]
        metrics["groups"][g] = {}
        for s in order:
            cells = []
            for v in vals:
                rs = [r for r in rows[s].values() if str(r["meta"].get(g)) == v]
                x = _mean(rs, "score")
                metrics["groups"][g].setdefault(s, {})[v] = {"n": len(rs), "recall": x}
                cells.append(f"{_pct(x)} ({len(rs)})" if rs else "–")
            md.append(f"| {s} | " + " | ".join(cells) + " |")

    preds = cfg.get("predictions") or []
    if preds:
        held = []
        for p in preds:
            key = p.get("metric", "ev_turn_recall")
            view = {s: {q: {**r, "score": r.get(key) if r.get(key) is not None else 0.0}
                        for q, r in rs.items()} for s, rs in rows.items()}
            held += check_predictions([p], view)
        metrics["predictions"] = held
        md += ["", "## Predictions written down before the run", "",
               "| Prediction | Observed | n | Held |", "|---|---|---|---|"]
        for p in held:
            obs = "–" if p["observed"] is None else (
                f"{p['observed']:+.1f} points" if p["is_difference"] else f"{p['observed']:.1f}")
            md.append(f"| {p['text']} | {obs} | {p['n']} | "
                      f"{'–' if p['held'] is None else ('yes' if p['held'] else 'no')} |")

    smd, snum = sleep_summary(run_dir)
    if smd:
        md += [""] + smd
        metrics["sleep"] = snum

    (out / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float),
                                      encoding="utf-8", newline="\n")
    keys = ["qid", "history", "score", "ev_turn_recall", "all_evidence", "ev_session_recall",
            "mrr", "hit10", "first_rank", "context_tokens", "adapter", "sleep_no"]
    with open(out / "per_question.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["system"] + keys + groups)
        for s in order:
            for r in rows[s].values():
                w.writerow([s] + [r.get(k) for k in keys] + [r["meta"].get(g) for g in groups])
    print(f"context report: {out / 'README.md'}")
    return out


if __name__ == "__main__":
    build_context_report(sys.argv[1])
