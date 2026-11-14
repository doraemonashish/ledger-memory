"""Error bounds for the graph's own answers.

The certificate (scripts/sleep_calibrate.py) is a one-time guarantee on the build sets. In
use, shadow reads watch it: for a share of the graph's answers the reader answers too, and
their disagreements bound the graph's error rate. The bound must hold however often it is
looked at, so it is a confidence sequence: a Clopper-Pearson bound at level delta /
(n (n + 1)) after n shadow reads, valid for every n at once by a union bound (the levels
sum to delta). A deployment steps the fast threshold back one place in the certified
sequence when the same kind of lower bound passes alpha: evidence that the rate is above
it, not a lack of evidence that it is below."""

from __future__ import annotations

import math


def binom_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p)."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def upper(k: int, n: int, delta: float) -> float:
    """One-sided Clopper-Pearson upper bound on a rate after k events in n trials."""
    if n == 0:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if binom_cdf(k, n, mid) > delta else (lo, mid)
    return hi


def anytime_upper(k: int, n: int, delta: float = 0.05) -> float:
    """An upper bound on the disagreement rate after k disagreements in n shadow reads that
    holds with probability 1 - delta simultaneously for every n."""
    return upper(k, n, delta / (n * (n + 1))) if n else 1.0


def lower(k: int, n: int, delta: float) -> float:
    """One-sided Clopper-Pearson lower bound on a rate after k events in n trials."""
    if k == 0:
        return 0.0
    lo, hi = 0.0, k / n
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if 1 - binom_cdf(k - 1, n, mid) > delta else (mid, hi)
    return lo


def anytime_lower(k: int, n: int, delta: float = 0.05) -> float:
    """A lower bound on the disagreement rate that holds for every n at once."""
    return lower(k, n, delta / (n * (n + 1))) if n else 0.0


def shadow_verdict(k: int, n: int, alpha: float = 0.10, delta: float = 0.05) -> dict:
    """What a deployment would do after n shadow reads with k disagreements: the rate is
    under `bound` with probability 1 - delta whenever it is looked at, and the threshold
    steps back only on evidence that the rate is above alpha (its lower bound passes it),
    never merely because few reads cannot certify it yet."""
    return {"reads": n, "disagree": k, "bound": round(anytime_upper(k, n, delta), 4),
            "above": round(anytime_lower(k, n, delta), 4),
            "step_back": anytime_lower(k, n, delta) > alpha}
