"""Selective answering: does Ledger know when it is likely to be wrong?

Confidence for a Ledger answer comes from its own verification, with no extra calls: the
share of its claims that survived checking against the cited turns (supported/repaired),
lowered when verification had to rewrite the draft. Answers are sorted by confidence and
we report accuracy among the answers kept at each coverage level (risk-coverage) and the
area under the risk-coverage curve (AURC, lower is better), with the oracle and random
orderings for scale. Abstentions count as not answered.

Under LongMemEval scoring, declining never turns a wrong answer right, so this measures
calibration: whether an agent using Ledger could trust its confident answers.
"""

from __future__ import annotations

import random

KEPT = ("supported", "repaired")


def confidence(answer: dict) -> float | None:
    """None when the answer carries no verification (baselines, or abstentions)."""
    if answer.get("abstain"):
        return None
    claims = answer.get("claims") or []
    verdicts = [c.get("verdict") for c in claims]
    if not claims or all(v in (None, "unchecked") for v in verdicts):
        return None
    share = sum(v in KEPT for v in verdicts) / len(verdicts)
    v = (answer.get("debug") or {}).get("verify") or {}
    if v.get("changed_answer"):
        share *= 0.5
    return share


def risk_coverage(items: list[tuple[float, bool]]) -> dict:
    """items: (confidence, correct) for answered questions."""
    if not items:
        return {}
    order = sorted(items, key=lambda x: -x[0])
    n = len(order)
    acc_at, risks, correct = {}, [], 0
    for k, (_, ok) in enumerate(order, 1):
        correct += ok
        risks.append(1 - correct / k)
    for cov in (1.0, 0.9, 0.8, 0.7, 0.5, 0.3):
        k = max(1, round(cov * n))
        acc_at[cov] = 100 * (1 - risks[k - 1])
    aurc = sum(risks) / n
    oracle = sorted(items, key=lambda x: -x[1])
    c, orisks = 0, []
    for k, (_, ok) in enumerate(oracle, 1):
        c += ok
        orisks.append(1 - c / k)
    rnd = []
    rng = random.Random(0)
    for _ in range(200):
        sh = items[:]
        rng.shuffle(sh)
        c, rr = 0, []
        for k, (_, ok) in enumerate(sh, 1):
            c += ok
            rr.append(1 - c / k)
        rnd.append(sum(rr) / n)
    return {"n": n, "acc_at": acc_at, "aurc": aurc, "aurc_oracle": sum(orisks) / n,
            "aurc_random": sum(rnd) / len(rnd), "risks": risks}


def section(judged: dict, systems: list[str], budget) -> tuple[list[str], dict]:
    """Markdown lines for the report and the curves for plotting."""
    curves, lines = {}, []
    for s in systems:
        rows = judged.get((s, budget), {})
        items = [(c, j.correct) for j in rows.values()
                 if (c := confidence(j.answer)) is not None]
        if len(items) >= 5:
            curves[s] = risk_coverage(items)
    if not curves:
        return [], {}
    lines += ["", "## Selective answering (does verification confidence predict correctness?)",
              "", "Accuracy among the most confident answers at each coverage; AURC lower is "
              "better (oracle and random orderings for scale).", "",
              "| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for s, r in curves.items():
        a = r["acc_at"]
        lines.append(f"| {s} | {r['n']} | {a[1.0]:.1f} | {a[0.9]:.1f} | {a[0.8]:.1f} | "
                     f"{a[0.7]:.1f} | {a[0.5]:.1f} | {r['aurc']:.3f} | {r['aurc_oracle']:.3f} | "
                     f"{r['aurc_random']:.3f} |")
    return lines, curves
