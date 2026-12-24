"""Small statistics helpers used by the recipes, plus honest wording for captions.

Nothing here replaces the analysis: tests belong in the analysis code. These functions compute
error bars for paired designs, percentile bootstraps, runs of a significance mask, and the caption
sentences that go with them (see references/statistics-in-figures.md).
"""
from __future__ import annotations

import numpy as np


def within_sem(data):
    """Within-subject SEM (Cousineau 2005 with the Morey 2008 correction).
    data: (n_subjects, n_conditions, ...) -> SEM of shape (n_conditions, ...). Subject means are
    removed over the condition axis and the variance is scaled by M / (M - 1)."""
    X = np.asarray(data, float)
    if X.ndim < 2 or X.shape[1] < 2:
        raise ValueError("within_sem needs (subjects, conditions >= 2, ...)")
    X = X[np.isfinite(X).all(1)] if X.ndim == 2 else X
    M = X.shape[1]
    N = X - np.nanmean(X, 1, keepdims=True) + np.nanmean(X, (0, 1), keepdims=True)
    n = np.sum(np.isfinite(N), 0)
    return np.nanstd(N, 0, ddof=1) / np.sqrt(n) * np.sqrt(M / (M - 1))


def boot_ci(X, level=95, n_boot=2000, stat=np.nanmean, seed=0):
    """Percentile bootstrap over axis 0 (the resampling unit: name it in the caption).
    Returns (estimate, lo, hi)."""
    X = np.asarray(X, float)
    rng = np.random.default_rng(seed)
    B = np.stack([stat(X[rng.integers(0, len(X), len(X))], axis=0) for _ in range(n_boot)])
    a = (100 - level) / 2
    lo, hi = np.nanpercentile(B, [a, 100 - a], axis=0)
    return stat(X, axis=0), lo, hi


def t_ci(X, level=95):
    """t-based CI of the mean over axis 0 -> (mean, lo, hi). For a paired contrast pass A - B."""
    from scipy import stats as st
    X = np.asarray(X, float)
    n = np.sum(np.isfinite(X), 0)
    m = np.nanmean(X, 0)
    h = np.nanstd(X, 0, ddof=1) / np.sqrt(n) * st.t.ppf(0.5 + level / 200, n - 1)
    return m, m - h, m + h


def interval(X, ci="sem", axis0="subjects"):
    """(mean, lo, hi) over axis 0. ci: 'sem' | 'sd' | a level such as 95 (t-based) |
    ('boot', 95)."""
    X = np.asarray(X, float)
    if isinstance(ci, tuple):
        return boot_ci(X, ci[1])
    if isinstance(ci, (int, float)):
        return t_ci(X, ci)
    m = np.nanmean(X, 0)
    e = np.nanstd(X, 0, ddof=1) if len(X) > 1 else np.zeros_like(m)
    if ci == "sem":
        e = e / np.sqrt(np.sum(np.isfinite(X), 0))
    elif ci != "sd":
        raise ValueError(f"unknown ci {ci!r}")
    return m, m - e, m + e


def runs(mask):
    """[(start, stop), ...] index pairs (stop inclusive) of the True runs of a 1-D mask."""
    m = np.asarray(mask, bool).astype(int)
    d = np.diff(np.r_[0, m, 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def neighbour_preservation(X, Z, k=15, max_n=3000, seed=0):
    """Share of each point's k nearest neighbours in X that are also among its k nearest in the 2-D
    embedding Z (1 = perfect; chance ~ k / n). Report it next to UMAP/t-SNE panels."""
    from scipy.spatial import cKDTree
    X, Z = np.asarray(X, float), np.asarray(Z, float)
    if len(X) > max_n:
        i = np.random.default_rng(seed).choice(len(X), max_n, replace=False)
        X, Z = X[i], Z[i]
    a = cKDTree(X).query(X, k + 1)[1][:, 1:]
    b = cKDTree(Z).query(Z, k + 1)[1][:, 1:]
    return float(np.mean([len(np.intersect1d(p, q)) / k for p, q in zip(a, b)]))


# ------------------------------------------------------------------ caption sentences

def cluster_caption(alpha=0.05, method="cluster-based permutation test", unit="subjects", n=None):
    """Caption sentence for significance bars. A cluster test supports 'the conditions differ', not
    'the effect starts here' (Sassenhagen & Draschkow 2019; Rousselet 2025)."""
    who = f", {n} {unit}" if n else ""
    return (f"Horizontal bars: time points in clusters with P < {alpha:g} ({method}{who}); bar edges are "
            "not estimates of effect onset or offset.")


def error_caption(ci="sem", n=None, unit="subjects"):
    """Caption sentence for the error band/bar used."""
    what = {"sem": "s.e.m.", "sd": "s.d.",
            "within": "within-subject s.e.m. (Cousineau–Morey)"}.get(ci if isinstance(ci, str) else None)
    if what is None:
        lvl = ci[1] if isinstance(ci, tuple) else ci
        what = f"{lvl:g}% {'bootstrap ' if isinstance(ci, tuple) else ''}confidence interval"
    return f"Lines and bands: mean and {what} over {unit}" + (f" (n = {n})." if n else ".")
