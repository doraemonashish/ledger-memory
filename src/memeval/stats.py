"""Bootstrap intervals, exact McNemar test and Holm correction (no scipy needed)."""

from __future__ import annotations

from math import comb

import numpy as np


def bootstrap_ci(x: list[float], n_boot: int = 10_000, seed: int = 0,
                 alpha: float = 0.05) -> tuple[float, float, float]:
    a = np.asarray(x, dtype=float)
    if a.size == 0:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = a[rng.integers(0, a.size, size=(n_boot, a.size))].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(a.mean()), float(lo), float(hi)


def paired_diff_ci(a: list[float], b: list[float], n_boot: int = 10_000, seed: int = 0,
                   alpha: float = 0.05) -> tuple[float, float, float]:
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    return bootstrap_ci(d.tolist(), n_boot, seed, alpha)


def mcnemar_exact(a: list[bool], b: list[bool]) -> tuple[int, int, float]:
    """Two-sided exact McNemar test on paired binary outcomes.
    Returns (a right & b wrong, a wrong & b right, p-value)."""
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n01 = sum(1 for x, y in zip(a, b) if y and not x)
    n = n10 + n01
    if n == 0:
        return n10, n01, 1.0
    k = min(n10, n01)
    p = 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return n10, n01, min(1.0, p)


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni adjusted p-values."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out
