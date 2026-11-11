"""Report for experiments whose questions fall into designed groups (hop count x history
length, ability, stress family x level) and whose scores may be fractional.

    uv run python -m memeval.report runs/<name>

Built from raw outputs only, like memeval.report. Writes results/<name>/README.md,
metrics.json and per_question.csv. The config names what to group by and may carry the
predictions written down before the run; the report says which of them held.
"""

from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from ledger.config import load_profile, repo_root

from .data import load_dataset
from .metrics import per_question
from .run import read_jsonl
from .stats import bootstrap_ci, mcnemar_exact


def _pct(x, nd: int = 1) -> str:
    return "–" if x is None else f"{100 * x:.{nd}f}"


def _key(v):
    """Sort group values naturally: numbers by value, then text."""
    s = str(v)
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)([a-zA-Z]*)", s)
    return (0, float(m.group(1)), m.group(2)) if m else (1, 0.0, s)


def paired_permutation_p(d: list[float], n_perm: int = 20_000, seed: int = 0) -> float:
    """Two-sided sign-flip test on paired differences (exact McNemar when they are -1/0/1)."""
    a = np.asarray([x for x in d if x != 0], dtype=float)
    if a.size == 0:
        return 1.0
    if set(np.unique(np.abs(a))) == {1.0}:
        pos = [True] * int((a > 0).sum()) + [False] * int((a < 0).sum())
        return mcnemar_exact(pos, [not x for x in pos])[2]
    rng = np.random.default_rng(seed)
    obs = abs(a.mean())
    signs = rng.choice([-1.0, 1.0], size=(n_perm, a.size))
    return float(((np.abs((signs * a).mean(axis=1)) >= obs - 1e-12).sum() + 1) / (n_perm + 1))


def load_rows(run_dir: Path, questions: dict, price=None,
              judge_model: str | None = None) -> dict[str, dict[str, dict]]:
    """{system: {qid: row}} for answers that have a score, latest configuration only. When
    a run was scored by more than one judge model, `judge_model` picks whose scores count."""
    answers = read_jsonl(run_dir / "answers.jsonl")
    latest = {a["system"]: a["config_hash"] for a in answers}
    scores = read_jsonl(run_dir / "judge.jsonl")
    if judge_model and any(j.get("judge_model") == judge_model for j in scores):
        scores = [j for j in scores if j.get("judge_model") == judge_model]
    judged = {(j["qid"], j["system"], j["budget"], j["config_hash"]): j for j in scores}
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for a in answers:
        j = judged.get((a["qid"], a["system"], a["budget"], a["config_hash"]))
        if j is None or a["config_hash"] != latest[a["system"]] or a["qid"] not in questions:
            continue
        q = questions[a["qid"]]
        m = per_question(q, a["answer"], price)
        ev = m.get("ev_turn_recall", m.get("ev_session_recall"))
        out[a["system"]][q.qid] = {
            "qid": q.qid, "meta": q.meta, "history": q.namespace, "score": float(j.get("score", j["correct"])),
            "correct": bool(j["correct"]), "label": str(j.get("label", "")),
            "how": j.get("how", "judge"), "evidence_in_context": ev, **m,
            "text": a["answer"]["text"]}
    return out


def _mean(rows, key="score"):
    v = [r[key] for r in rows if r.get(key) is not None]
    return float(np.mean(v)) if v else None


def _where(rows: dict[str, dict], cond: dict | None) -> list[dict]:
    return [r for r in rows.values()
            if all(str(r["meta"].get(k)) == str(v) for k, v in (cond or {}).items())]


def check_predictions(preds: list[dict], rows: dict[str, dict[str, dict]]) -> list[dict]:
    """Each prediction compares a number from the results with a threshold:
      {text, a, [b], [where], [minus_where], op, value}
    `a` alone = system a's mean score in points. `a` and `b` = a minus b on the questions
    both answered. `minus_where` = a's mean on `where` minus a's mean on `minus_where` (two
    groups of questions, one system). op is one of >=, <=, >, <, within (|x| <= value)."""
    out = []
    for p in preds:
        ra = {r["qid"]: r for r in _where(rows.get(p["a"], {}), p.get("where"))}
        if p.get("minus_where"):
            other = _where(rows.get(p["a"], {}), p["minus_where"])
            x = (100 * (_mean(list(ra.values())) - _mean(other)) if ra and other else None)
            n = len(ra) + len(other)
        elif p.get("b"):
            rb = {r["qid"]: r for r in _where(rows.get(p["b"], {}), p.get("where"))}
            common = sorted(set(ra) & set(rb))
            x = (100 * float(np.mean([ra[q]["score"] - rb[q]["score"] for q in common]))
                 if common else None)
            n = len(common)
        else:
            x = 100 * _mean(list(ra.values())) if ra else None
            n = len(ra)
        held = None
        if x is not None:
            x = round(x, 6)                    # 0.0 - 1e-15 must not fail ">= 0"
            v, op = float(p["value"]), p["op"]
            held = {">=": x >= v, "<=": x <= v, ">": x > v, "<": x < v,
                    "within": abs(x) <= v}[op]
        out.append({**p, "observed": x, "n": n, "held": held,
                    "is_difference": bool(p.get("b") or p.get("minus_where"))})
    return out


def build_grouped_report(run_dir: str | Path) -> Path:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    cfg = meta["config"]
    root = repo_root()
    out = Path(os.environ.get("LEDGER_RESULTS_DIR", root / "results")) / meta["name"]
    out.mkdir(parents=True, exist_ok=True)
    data_path = root / cfg["dataset"]
    if not data_path.exists():
        # Tables are rebuilt from raw outputs; without the dataset file (it is prepared
        # locally from a download) the committed tables are left as they are.
        print(f"report: {meta['name']} skipped, {cfg['dataset']} is not on this machine")
        return out
    questions = {q.qid: q for q in load_dataset(data_path)}
    try:
        price = load_profile(meta["profile"]).role("reader").cost
    except Exception:
        price = None
    try:
        judge_model = load_profile(meta["profile"]).role(cfg.get("judge_role", "dev_judge")).model
    except Exception:
        judge_model = None
    rows = load_rows(run_dir, questions, price, judge_model)
    if not rows:
        (out / "README.md").write_text("No scored answers yet.\n", encoding="utf-8", newline="\n")
        return out
    order = [s["name"] for s in cfg["systems"] if s["name"] in rows]
    ref = cfg.get("reference", "L")
    groups = list(cfg.get("groups") or [])
    unit = cfg.get("score_name", "Score")

    md = [f"# Results: {meta['name']}", "",
          f"{meta['n_questions']} questions · scorer `{cfg.get('scorer', 'longmemeval')}` · "
          f"profile `{meta['profile']}` · git `{meta['git_sha'][:8]}` · "
          f"frozen ({cfg.get('freeze_tag') or 'build set, no freeze'}): {meta['frozen']}", ""]
    if cfg.get("about"):
        md += [str(cfg["about"]).strip(), ""]

    # ------------------------------------------------------------------- main
    metrics = {}
    md += ["## Main results", "",
           f"| System | n | {unit} % [95% CI] | Full credit % | Abstained % | "
           "Evidence in context % | Citation coverage % | Citations on gold turns % | "
           "Context tokens | $/query | Scored by rule % |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in order:
        rs = list(rows[s].values())
        acc, lo, hi = bootstrap_ci([r["score"] for r in rs])
        answered = [r for r in rs if not r["abstain"]]
        claims = sum(r["n_claims"] for r in answered)
        m = {"n": len(rs), "score": acc, "ci": [lo, hi], "full_credit": _mean(rs, "correct"),
             "abstained": _mean(rs, "abstain"),
             "evidence_in_context": _mean(rs, "evidence_in_context"),
             "citation_coverage": (sum(r["n_cited_claims"] for r in answered) / claims
                                   if claims else None),
             "cite_prec_turn": _mean(rs, "cite_prec_turn"),
             "cite_prec_session": _mean(rs, "cite_prec_session"),
             "context_tokens": _mean(rs, "context_tokens"), "usd": _mean(rs, "usd"),
             "by_rule": float(np.mean([r["how"] == "rule" for r in rs]))}
        metrics[s] = m
        prec = m["cite_prec_turn"] if m["cite_prec_turn"] is not None else m["cite_prec_session"]
        md.append(f"| {s} | {m['n']} | {_pct(acc)} [{_pct(lo)}–{_pct(hi)}] | "
                  f"{_pct(m['full_credit'])} | {_pct(m['abstained'])} | "
                  f"{_pct(m['evidence_in_context'])} | {_pct(m['citation_coverage'])} | "
                  f"{_pct(prec)} | {m['context_tokens']:,.0f} | {m['usd']:.4f} | "
                  f"{_pct(m['by_rule'], 0)} |")

    # --------------------------------------------------------------- by group
    by_group: dict = {}
    for g in groups:
        vals = sorted({str(r["meta"].get(g)) for s in order for r in rows[s].values()
                       if r["meta"].get(g) is not None}, key=_key)
        if not vals:
            continue
        md += ["", f"## {unit} by {g.replace('_', ' ')} (%)", "",
               "| System | " + " | ".join(vals) + " |", "|---|" + "---|" * len(vals)]
        by_group[g] = {}
        for s in order:
            cells = []
            for v in vals:
                rs = _where(rows[s], {g: v})
                by_group[g].setdefault(s, {})[v] = {"n": len(rs), "score": _mean(rs)}
                cells.append(f"{_pct(_mean(rs))} ({len(rs)})" if rs else "–")
            md.append(f"| {s} | " + " | ".join(cells) + " |")
    if len(groups) >= 2 and ref in rows:
        g1, g2 = groups[0], groups[1]
        rows_vals = sorted({str(r["meta"].get(g1)) for r in rows[ref].values()}, key=_key)
        md += ["", f"## {unit} by {g1.replace('_', ' ')} and {g2.replace('_', ' ')} (%)", "",
               f"| {g1} | {g2} | n | " + " | ".join(order) + " |",
               "|---|---|---|" + "---|" * len(order)]
        cross = by_group.setdefault(f"{g1} x {g2}", {})
        for a in rows_vals:
            col_vals = sorted({str(r["meta"].get(g2)) for r in _where(rows[ref], {g1: a})}, key=_key)
            for b in col_vals:
                n = len(_where(rows[ref], {g1: a, g2: b}))
                shown = "–" if b == "None" else b
                cells = []
                for s in order:
                    sc = _mean(_where(rows[s], {g1: a, g2: b}))
                    cross.setdefault(s, {})[f"{a} | {b}"] = sc
                    cells.append(_pct(sc))
                md.append(f"| {a} | {shown} | {n} | " + " | ".join(cells) + " |")

    # ------------------------------------------------------------------ paired
    if ref in rows:
        md += ["", f"## {ref} against each system (same questions)", "",
               f"| Compared with | n | {ref} higher | {ref} lower | Difference, points "
               "[95% CI] | p |", "|---|---|---|---|---|---|"]
        paired = {}
        for s in order:
            if s == ref:
                continue
            common = sorted(set(rows[ref]) & set(rows[s]))
            if not common:
                continue
            d = [rows[ref][q]["score"] - rows[s][q]["score"] for q in common]
            mean, lo, hi = bootstrap_ci(d)
            p = paired_permutation_p(d)
            paired[s] = {"n": len(common), "diff": mean, "ci": [lo, hi], "p": p,
                         "higher": sum(x > 0 for x in d), "lower": sum(x < 0 for x in d)}
            md.append(f"| {s} | {len(common)} | {paired[s]['higher']} | {paired[s]['lower']} | "
                      f"{100 * mean:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] | {p:.3g} |")
        metrics["paired_vs_" + ref] = paired
        hist = sorted({r["history"] for r in rows[ref].values()})
        if 5 <= len(hist) < len(rows[ref]):
            # Questions on one history are not independent, so the same comparison is also
            # made with the history as the unit.
            md += ["", f"### The same comparison by history ({len(hist)} histories)", "",
                   f"| Compared with | Histories where {ref} is higher | lower | equal | "
                   "Difference, points [95% CI over histories] |", "|---|---|---|---|---|"]
            for s in order:
                if s == ref or s not in paired:
                    continue
                per = []
                for h in hist:
                    d = [rows[ref][q]["score"] - rows[s][q]["score"]
                         for q in rows[ref] if q in rows[s] and rows[ref][q]["history"] == h]
                    if d:
                        per.append(float(np.mean(d)))
                mean, lo, hi = bootstrap_ci(per)
                paired[s]["by_history"] = {"n": len(per), "diff": mean, "ci": [lo, hi],
                                           "higher": sum(x > 0 for x in per),
                                           "lower": sum(x < 0 for x in per)}
                md.append(f"| {s} | {sum(x > 0 for x in per)} | {sum(x < 0 for x in per)} | "
                          f"{sum(x == 0 for x in per)} | {100 * mean:+.1f} "
                          f"[{100 * lo:+.1f}, {100 * hi:+.1f}] |")
        elif len(hist) < 5:
            md += ["", f"These questions come from {len(hist)} "
                       f"{'history' if len(hist) == 1 else 'histories'}; the intervals resample "
                       "questions and say nothing about other histories."]

    # ---------------------------------------------------------- kinds of error
    labels = {s: Counter(r["label"] for r in rows[s].values()
                         if not r["correct"] and r["how"] == "rule") for s in order}
    kinds = sorted({k for c in labels.values() for k in c})
    if kinds:
        md += ["", "## Wrong answers decided by rule, by kind", "",
               "| System | " + " | ".join(kinds) + " |", "|---|" + "---|" * len(kinds)]
        for s in order:
            md.append(f"| {s} | " + " | ".join(str(labels[s].get(k, 0)) for k in kinds) + " |")
        metrics["error_kinds"] = {s: dict(labels[s]) for s in order}
    if ref in rows:
        wrong = [r for r in rows[ref].values() if not r["correct"]]
        with_ev = [r for r in wrong if r["evidence_in_context"] is not None]
        if with_ev:
            missing = sum(r["evidence_in_context"] == 0 for r in with_ev)
            partial = sum(0 < r["evidence_in_context"] < 1 for r in with_ev)
            md += ["", f"## Where {ref} loses credit", "",
                   "| Stage | Count |", "|---|---|",
                   f"| Retrieval: no gold evidence reached the context | {missing} |",
                   f"| Retrieval: only part of the gold evidence reached the context | {partial} |",
                   f"| Reading: all gold evidence was in the context | "
                   f"{len(with_ev) - missing - partial} |",
                   f"| No evidence labels for the question | {len(wrong) - len(with_ev)} |"]

    # ------------------------------------------------------------- predictions
    if cfg.get("predictions"):
        checked = check_predictions(cfg["predictions"], rows)
        md += ["", "## Predictions written before the run", "",
               "| Prediction | Observed (score or difference, points) | n | Held |", "|---|---|---|---|"]
        for c in checked:
            x = c["observed"]
            nd = 2 if x is not None and 0 < abs(x) < 0.05 else 1
            obs = ("–" if x is None else
                   f"{x:+.{nd}f}" if c["is_difference"] else f"{x:.{nd}f}")
            held = "–" if c["held"] is None else ("yes" if c["held"] else "no")
            md.append(f"| {c['text']} | {obs} | {c['n']} | {held} |")
        metrics["predictions"] = [{k: c[k] for k in ("text", "observed", "n", "held")}
                                  for c in checked]

    metrics["by_group"] = by_group
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8",
                                      newline="\n")
    (out / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    with (out / "per_question.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["system", "qid"] + groups + ["score", "correct", "label", "how", "abstain",
                                                "evidence_in_context", "context_tokens", "usd"])
        for s in order:
            for q in sorted(rows[s]):
                r = rows[s][q]
                w.writerow([s, q] + [r["meta"].get(g) for g in groups]
                           + [r["score"], r["correct"], r["label"], r["how"], r["abstain"],
                              r["evidence_in_context"], r["context_tokens"], r["usd"]])
    print(f"report: {out}/README.md")
    return out
