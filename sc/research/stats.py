"""Statistical helpers: correlations, pair tests, effect sizes, corrections.

Small-N honest statistics: every test reports an effect size alongside the
p-value, and verdicts are formed against the falsifiers pre-registered in
MDD records 88-94 (see run_tests.py for the verdict logic).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import stats


def spearman(x: list[float], y: list[float]) -> dict:
    """Spearman correlation with n; constant-safe."""
    x, y = list(map(float, x)), list(map(float, y))
    if len(x) != len(y) or len(x) < 3:
        return {"rho": None, "p": None, "n": len(x)}
    if np.std(x) == 0 or np.std(y) == 0:
        return {"rho": None, "p": None, "n": len(x)}
    rho, p = stats.spearmanr(x, y)
    return {"rho": round(float(rho), 4), "p": float(p), "n": len(x)}


def partial_spearman(x: list[float], y: list[float], z: list[list[float]]) -> dict:
    """Partial Spearman correlation of x,y given controls z (rank-partial)."""
    def ranks(v: list[float]) -> np.ndarray:
        return stats.rankdata(np.asarray(v, dtype=float))

    rx, ry = ranks(x), ranks(y)
    rz = [ranks(c) for c in z]
    m = np.column_stack([rx, ry] + rz)
    n = m.shape[0]
    if n < 4:
        return {"rho": None, "p": None, "n": n}
    try:
        inv = np.linalg.pinv(np.corrcoef(m, rowvar=False))
    except np.linalg.LinAlgError:
        return {"rho": None, "p": None, "n": n}
    r = -inv[0, 1] / math.sqrt(inv[0, 0] * inv[1, 1])
    r = max(-1.0, min(1.0, r))
    k = len(z)
    dof = n - 2 - k
    if dof <= 0:
        return {"rho": round(float(r), 4), "p": None, "n": n}
    t = r * math.sqrt(dof / max(1e-12, 1 - r * r))
    p = 2 * stats.t.sf(abs(t), dof)
    return {"rho": round(float(r), 4), "p": float(p), "n": n}


def cliffs_delta(a: list[float], b: list[float]) -> float:
    """Cliff's delta effect size (a vs b); 0 = no difference."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if len(a) == 0 or len(b) == 0:
        return 0.0
    gt = int((a[:, None] > b[None, :]).sum())
    lt = int((a[:, None] < b[None, :]).sum())
    return round((gt - lt) / (len(a) * len(b)), 4)


def mannwhitney(a: list[float], b: list[float]) -> dict:
    if len(a) < 2 or len(b) < 2:
        return {"U": None, "p": None, "cliffs_delta": cliffs_delta(a, b),
                "n1": len(a), "n2": len(b)}
    U, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    return {"U": float(U), "p": float(p), "cliffs_delta": cliffs_delta(a, b),
            "n1": len(a), "n2": len(b)}


def wilcoxon_pairs(diffs: list[float]) -> dict:
    """Wilcoxon signed-rank on paired differences; rank-biserial effect."""
    d = [float(x) for x in diffs if x is not None]
    n = len(d)
    nz = [x for x in d if x != 0]
    if len(nz) < 5:
        # not enough non-zero pairs for a meaningful signed-rank; fall back to
        # sign test statistics
        pos = sum(1 for x in nz if x > 0)
        p = stats.binomtest(pos, len(nz), 0.5).pvalue if nz else None
        return {"W": None, "p": float(p) if p is not None else None,
                "rank_biserial": round((pos - (len(nz) - pos)) / len(nz), 4) if nz else None,
                "n_nonzero": len(nz), "n": n}
    W, p = stats.wilcoxon(nz)
    # rank-biserial from positive vs negative rank sums
    ranks = stats.rankdata(np.abs(nz))
    rp = sum(r for r, x in zip(ranks, nz) if x > 0)
    rn = sum(r for r, x in zip(ranks, nz) if x < 0)
    rb = (rp - rn) / (rp + rn) if (rp + rn) else None
    return {"W": float(W), "p": float(p), "rank_biserial": round(float(rb), 4) if rb is not None else None,
            "n_nonzero": len(nz), "n": n}


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni adjusted p-values (family-wise)."""
    items = [(k, v) for k, v in pvals.items() if v is not None]
    items.sort(key=lambda kv: kv[1])
    m = len(items)
    adj: dict[str, float] = {}
    prev = 0.0
    for i, (k, v) in enumerate(items):
        a = min(1.0, (m - i) * v)
        a = max(a, prev)  # monotonicity
        adj[k] = round(a, 6)
        prev = a
    return adj


def fisher_exact_2x2(a: int, b: int, c: int, d: int) -> dict:
    table = [[a, b], [c, d]]
    odds, p = stats.fisher_exact(table)
    return {"odds_ratio": float(odds) if np.isfinite(odds) else None, "p": float(p)}


def verdict(p: float | None, direction_ok: bool, falsifier_met: bool,
            alpha: float = 0.05, n: int = 0, min_n: int = 8) -> str:
    """Verdict label: supported / rejected / inconclusive."""
    if falsifier_met and p is not None and p < alpha and not direction_ok:
        return "rejected"
    if falsifier_met and p is not None and p < alpha:
        return "rejected"
    if p is not None and p < alpha and direction_ok and n >= min_n:
        return "supported"
    if p is not None and p < alpha and not direction_ok:
        return "rejected"
    return "inconclusive"
