"""Model–brain comparison panels: ROI forests, variance partitions, layer maps, voxel densities, model
zoos and scaling curves.

Rules built in: every subject is drawn when n <= 10; intervals name their level; negative unique or
shared variance is shown, never clipped; say whether scores are raw or divided by the noise ceiling and
do not mix the two on one axis.
"""
from __future__ import annotations

import matplotlib as mpl
import numpy as np
from matplotlib.patches import Circle, Rectangle

from . import color as C
from . import stats as ST
from ._util import as_colors, bg, fmt, fs, ink, key, key_above, muted, subject_markers


# ------------------------------------------------------------------ ROI rows

def roi_positions(n, groups=None, gap=0.7):
    """Row positions 0, 1, 2 ... with an extra gap where the group changes. groups: one label per ROI."""
    y, cur = [], 0.0
    for i in range(n):
        if i and groups is not None and groups[i] != groups[i - 1]:
            cur += gap
        y.append(cur)
        cur += 1
    return np.array(y)


def roi_axis(ax, names, groups=None, gap=0.7, bands=True, show=True, group_labels=True):
    """ROI names down the y-axis (first at the top), grouped along the cortical hierarchy with pale
    bands. Returns the row positions; use them to align several panels."""
    y = roi_positions(len(names), groups, gap)
    ax.set_ylim(y[-1] + 0.6, y[0] - 0.6)
    ax.set_yticks(y, names if show else [""] * len(names))
    ax.tick_params(axis="y", length=0, pad=2)
    ax.spines["left"].set_visible(False)
    if groups is not None:
        lab = [g for i, g in enumerate(groups) if i == 0 or g != groups[i - 1]]
        start = [i for i, g in enumerate(groups) if i == 0 or g != groups[i - 1]] + [len(groups)]
        for k, g in enumerate(lab):
            a, b = y[start[k]] - 0.5, y[start[k + 1] - 1] + 0.5
            if bands and k % 2 == 0:
                ax.axhspan(a, b, color=muted(0.055), lw=0, zorder=0)
            if group_labels and show:
                w = max(len(n) for n in names) * fs() * 0.56 + 5
                ax.annotate(g, (0, (a + b) / 2), xycoords=("axes fraction", "data"), xytext=(-w, 0),
                            textcoords="offset points", rotation=90, ha="right", va="center", fontsize=fs(),
                            color=muted(0.65))
    return y


def roi_forest(ax, data, names, groups=None, colors=None, labels=None, ci=95, sig=None, ref=0, subjects=None,
               show_names=True, xlabel=None, legend=True, gap=0.7):
    """Forest plot over ROIs: one row per region, group mean with interval, every subject as an open
    mark (the same shape everywhere, so individuals can be followed).

    data: {series: (n_subjects, n_rois)}. sig: {series: boolean per ROI} -> filled mean marker if
    significant, open if not (explain in the caption). ref: vertical reference line.
    subjects: None (drawn when n <= 10) | True | False."""
    colors, labels = as_colors(colors, data), labels or {k: k for k in data}
    y = roi_axis(ax, names, groups, gap, show=show_names)
    if ref is not None:
        ax.axvline(ref, color=muted(0.5), lw=0.5, zorder=1)
    k = len(data)
    off = np.linspace(-0.2, 0.2, k) if k > 1 else [0.0]
    for (s, X), dy in zip(data.items(), off):
        X = np.asarray(X, float)
        if X.shape[1] != len(names):
            raise ValueError(f"{s!r}: {X.shape[1]} columns for {len(names)} ROIs")
        c = colors[s]
        m, lo, hi = ST.interval(X, ci)
        if subjects or (subjects is None and len(X) <= 10):
            for row, mk in zip(X, subject_markers(len(X))):
                ax.scatter(row, y + dy, s=5, marker=mk, fc="none", ec=C.lighten(c, 0.35, bg(ax)), lw=0.45, zorder=2)
        ax.hlines(y + dy, lo, hi, color=c, lw=1.0, zorder=3)
        on = np.ones(len(names), bool) if sig is None else np.asarray(sig[s], bool)
        ax.scatter(m[on], (y + dy)[on], s=15, color=c, ec=bg(ax), lw=0.4, zorder=5)
        ax.scatter(m[~on], (y + dy)[~on], s=11, fc=bg(ax), ec=c, lw=0.8, zorder=5)
    if xlabel:
        ax.set_xlabel(xlabel)
    if legend and k > 1:
        key_above(ax, colors, labels, marker="o")
    return y


def roi_bars(ax, data, names, colors=None, labels=None, ci="sem", reference=None, sig=None, ceiling=None,
             width=0.8, ylabel=None, legend=True):
    """Grouped bars per ROI with subject dots. reference: the series the others are tested against;
    sig: {series: boolean per ROI} puts a small dot above that bar. One reference replaces a forest of
    brackets (as in Doerig et al. 2025). ceiling: (n_rois,) or (n_rois, 2)."""
    colors, labels = as_colors(colors, data), labels or {k: k for k in data}
    x, w = np.arange(len(names)), width / len(data)
    if ceiling is not None:
        c = np.asarray(ceiling, float)
        for i in x:
            lo, hi = (c[i] if c.ndim == 2 else (c[i], c[i]))
            ax.add_patch(Rectangle((i - width / 2, lo), width, max(hi - lo, 0), fc=muted(0.14), ec="none", zorder=0.5))
            ax.plot([i - width / 2, i + width / 2], [lo, lo], color=muted(0.45), lw=0.6, zorder=0.6)
    for j, (s, X) in enumerate(data.items()):
        X = np.asarray(X, float)
        xs = x - width / 2 + (j + 0.5) * w
        m, lo, hi = ST.interval(X, ci)
        ax.bar(xs, m, w * 0.88, color=C.lighten(colors[s], 0.25, bg(ax)), zorder=2)
        ax.vlines(xs, lo, hi, color=C.darken(colors[s], 0.35), lw=0.8, zorder=4)
        if len(X) <= 10:
            for r, d in zip(X, np.linspace(-0.25, 0.25, len(X)) * w):
                ax.scatter(xs + d, r, s=3, color=C.darken(colors[s], 0.35), lw=0, alpha=0.8, zorder=3)
        if sig is not None and s in sig and s != reference:
            top = np.maximum(hi, np.nanmax(X, 0) if len(X) <= 10 else hi)
            for xx, yy, on in zip(xs, top, np.asarray(sig[s], bool)):
                if on:
                    ax.annotate("•", (xx, yy), xytext=(0, 0.5), textcoords="offset points", ha="center", va="bottom",
                                fontsize=fs(), color=ink())
    ax.axhline(0, color=ink(), lw=mpl.rcParams["axes.linewidth"], zorder=5)
    ax.set_xticks(x, names)
    ax.tick_params(axis="x", length=0)
    if ylabel:
        ax.set_ylabel(ylabel)
    if legend:
        key_above(ax, colors, labels)
    return x


def verdict_grid(ax, values, sig, rows, cols, colors=None, nd=1, head=None):
    """Summary table as tiles: filled = significant, outline = not, number = effect. A reader sees the
    pattern across regions at once. values, sig: (n_rows, n_cols). colors: one per column."""
    V, Sg = np.asarray(values, float), np.asarray(sig, bool)
    cc = list(as_colors(colors, cols).values())
    ax.set_axis_off()
    ax.set(xlim=(-0.5, len(cols) - 0.5), ylim=(len(rows) - 0.5, -0.5))
    for i in range(len(rows)):
        for j in range(len(cols)):
            on = Sg[i, j]
            ax.add_patch(Rectangle((j - 0.46, i - 0.42), 0.92, 0.84, fc=cc[j] if on else "none",
                                   ec=cc[j] if on else muted(0.25), lw=0.5))
            ax.text(j, i, fmt(V[i, j], nd), ha="center", va="center", fontsize=fs(),
                    color=C.ink_on(cc[j]) if on else muted(0.62))
        ax.annotate(rows[i], (-0.5, i), xytext=(-2, 0), textcoords="offset points", ha="right", va="center",
                    fontsize=fs(), color=ink(), annotation_clip=False)
    for j, c in enumerate(cols):
        ax.annotate(c, (j, -0.5), xytext=(0, 1), textcoords="offset points", ha="center", va="bottom", fontsize=fs(),
                    color=ink(), annotation_clip=False)
    return ax


# ------------------------------------------------------------------ variance partitioning

def partition(r2_a, r2_b, r2_ab):
    """Two-space partition from the R² of A, B and A+B: {'A': unique, 'shared': ..., 'B': unique}.
    Differences of cross-validated R² can be negative; keep them."""
    a, b, ab = (np.asarray(v, float) for v in (r2_a, r2_b, r2_ab))
    return {"A": ab - b, "shared": a + b - ab, "B": ab - a}


def partition_bars(ax, parts, names, groups=None, colors=None, labels=None, xlabel="Explained variance ($R^2$)",
                   show_names=True, height=0.62, legend=True, gap=0.7):
    """Stacked horizontal bars of variance components per ROI, with each subject's total as a dot.

    parts: {component: (n_subjects, n_rois) or (n_rois,)} in stacking order. Negative group means go to
    the left of zero as open boxes, so the bar never hides them."""
    colors, labels = as_colors(colors, parts), labels or {k: k for k in parts}
    y = roi_axis(ax, names, groups, gap, show=show_names)
    M = {k: np.atleast_2d(np.asarray(v, float)) for k, v in parts.items()}
    pos, neg = np.zeros(len(names)), np.zeros(len(names))
    any_neg = False
    for k, X in M.items():
        m = np.nanmean(X, 0)
        p, q = np.clip(m, 0, None), np.clip(m, None, 0)
        ax.barh(y, p, height, left=pos, color=colors[k], lw=0, zorder=2)
        if (q < 0).any():
            any_neg = True
            i = q < 0
            ax.barh(y[i], q[i], height, left=neg[i], fc=bg(ax), ec=colors[k], lw=0.7, zorder=2)
        pos, neg = pos + p, neg + q
    n = {len(X) for X in M.values()}
    if len(n) == 1 and 1 < max(n) <= 12:
        T = sum(M.values())
        off = np.linspace(-0.2, 0.2, len(T))
        for r, d in zip(T, off):
            ax.scatter(r, y + d, s=5.5, color=muted(0.8), ec=bg(ax), lw=0.4, zorder=4)
    ax.axvline(0, color=ink(), lw=0.6, zorder=5)
    ax.set_xlabel(xlabel)
    if legend:
        key_above(ax, colors, labels)
    ax._sciplot_negative = any_neg
    return y


def _circle_overlap(d, r1, r2):
    if d >= r1 + r2:
        return 0.0
    if d <= abs(r1 - r2):
        return np.pi * min(r1, r2) ** 2
    a = r1 ** 2 * np.arccos((d ** 2 + r1 ** 2 - r2 ** 2) / (2 * d * r1))
    b = r2 ** 2 * np.arccos((d ** 2 + r2 ** 2 - r1 ** 2) / (2 * d * r2))
    return a + b - 0.5 * np.sqrt((-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2))


def venn_partition(ax, values, names, colors=None, highlight=None, nd=2, unit=""):
    """Venn/Euler diagram of a variance partition with its numbers printed.

    Two sets: values = {'A':, 'B':, 'AB':} (unique A, unique B, shared); circle areas are proportional
    when all parts are >= 0. Three sets: keys 'A','B','C','AB','AC','BC','ABC'; equal circles, because
    three circles cannot show arbitrary areas ('areas not to scale' is written underneath).
    highlight: key(s) to emphasise. Negative parts are printed and switch scaling off. Pair it with
    partition_bars: the diagram explains, the bars carry the uncertainty."""
    from scipy.optimize import brentq
    letters = "ABC"[:len(names)]
    cols = as_colors(colors, letters)
    v = {k: float(x) for k, x in values.items()}
    neg = any(x < 0 for x in v.values())
    hi = [highlight] if isinstance(highlight, str) else (highlight or [])
    ax.set_axis_off()
    ax.set_aspect("equal")
    scaled = len(letters) == 2 and not neg and v["A"] + v["AB"] > 0 and v["B"] + v["AB"] > 0
    if len(letters) == 2:
        A, B, S = (v["A"] + v["AB"], v["B"] + v["AB"], v["AB"]) if scaled else (1, 1, 0.3)
        k = 1 / np.sqrt(max(A, B) / np.pi)
        r1, r2 = np.sqrt(A / np.pi) * k, np.sqrt(B / np.pi) * k
        lo, hi_ = abs(r1 - r2), r1 + r2
        S2 = S * k * k
        d = hi_ if S2 <= 0 else lo if S2 >= np.pi * min(r1, r2) ** 2 - 1e-9 else \
            brentq(lambda q: _circle_overlap(q, r1, r2) - S2, lo + 1e-9, hi_ - 1e-9)
        P = {"A": (0, 0, r1), "B": (d, 0, r2)}
        left, right = -r1, d + r2
        xy = {"A": ((left + d - r2) / 2, 0), "B": ((r1 + right) / 2, 0), "AB": ((d - r2 + r1) / 2, 0)}
        gaps = {"A": (d - r2) - left, "B": right - r1, "AB": r1 - (d - r2)}
        nm = {"A": (min(0, xy["A"][0]), r1 + 0.12, "center"), "B": (max(d, xy["B"][0]), r2 + 0.12, "center")}
        ax.set(xlim=(left - 0.25, right + 0.25), ylim=(-max(r1, r2) - 0.35, max(r1, r2) + 0.4))
    else:
        R, e = 1.0, 0.62
        P = {c: (e * np.cos(a), e * np.sin(a), R) for c, a in zip("ABC", np.radians([150, 30, 270]))}
        cen = {c: np.array(P[c][:2]) for c in P}
        xy = {c: tuple(cen[c] * 1.62) for c in P}
        xy.update({a + b: tuple((cen[a] + cen[b]) * 1.22) for a, b in ("AB", "AC", "BC")}, ABC=(0, 0))
        gaps = {q: 9 for q in xy}
        nm = {"A": (P["A"][0] - 0.35, P["A"][1] + 1.08, "center"), "B": (P["B"][0] + 0.35, P["B"][1] + 1.08, "center"),
              "C": (0, -e - R - 0.12, "center")}
        ax.set(xlim=(-1.8, 1.8), ylim=(-1.95, 1.6))
    for c in letters:
        x, yy, r = P[c]
        on = not hi or c in hi
        ax.add_patch(Circle((x, yy), r, fc=cols[c], ec="none", alpha=0.28 if on else 0.1, zorder=2))
        ax.add_patch(Circle((x, yy), r, fc="none", ec=cols[c], lw=0.9 if on else 0.6, zorder=3))
    ax.figure.canvas.draw()
    pt = ax.transData.transform([(0, 0), (1, 0)])
    per = (pt[1, 0] - pt[0, 0]) / ax.figure.dpi * 72                     # points per data unit
    for q, x in v.items():
        s = fmt(x, nd) + unit
        px, py = xy[q]
        if gaps[q] * per < len(s) * fs() * 0.55:         # region too narrow for its number: use a leader
            ax.annotate(s, (px, py), xytext=(0, -max(P[c][2] for c in letters) * per - 7), textcoords="offset points",
                        ha="center", va="top", fontsize=fs(), color=ink(), zorder=5,
                        arrowprops=dict(arrowstyle="-", lw=0.5, color=muted(0.6), shrinkA=0, shrinkB=0))
        else:
            ax.text(px, py, s, ha="center", va="center", fontsize=fs(), color=ink(), zorder=5,
                    weight="bold" if q in hi else "normal")
    for c, n in zip(letters, names):
        x, yy, ha = nm[c]
        ax.text(x, yy, n, ha=ha, va="top" if c == "C" else "bottom", fontsize=fs(1.05), color=ink(), weight="medium")
    if not scaled:
        ax.annotate("areas not to scale", (0.5, 0), xycoords="axes fraction", xytext=(0, -1), textcoords="offset points",
                    ha="center", va="top", fontsize=fs(), color=muted(0.6), annotation_clip=False)
    return scaled


# ------------------------------------------------------------------ layers, voxels, models

def layer_roi_heatmap(ax, M, layers, rois, cmap="cmc.lapaz_r", vmin=0, vmax=None, normalize=False, peak=True,
                      peak_ci=None, label="Encoding $r$", colorbar=True):
    """Layer (x) by ROI (y, early areas first) scores with each row's best layer marked.

    normalize=True divides every row by its maximum and prints that raw maximum at the right, so weak
    regions cannot pass for strong ones. peak_ci: (n_rois, 2) layer indices of the bootstrap interval of
    the peak; a wide bar tells readers the argmax means little."""
    from .annotate import slim_colorbar
    from .neuro import _cm
    M = np.asarray(M, float)
    if M.shape != (len(rois), len(layers)):
        raise ValueError(f"M {M.shape} must be (n_rois, n_layers) = {(len(rois), len(layers))}")
    top = np.nanmax(M, 1)
    Z = M / top[:, None] if normalize else M
    im = ax.imshow(Z, cmap=_cm(cmap), vmin=vmin, vmax=1 if normalize else vmax, aspect="auto",
                   interpolation="nearest")
    ax.set_yticks(range(len(rois)), rois)
    step = max(1, int(np.ceil(len(layers) / 8)))
    ax.set_xticks(range(0, len(layers), step), [layers[i] for i in range(0, len(layers), step)])
    ax.tick_params(length=0, pad=2)
    for s in ax.spines.values():
        s.set_visible(False)
    for i in range(1, len(rois)):
        ax.axhline(i - 0.5, color=bg(ax), lw=0.6)
    if peak:
        best = np.nanargmax(M, 1)
        for i, j in enumerate(best):
            c = C.ink_on(C.to_hex(im.cmap(im.norm(Z[i, j]))[:3]))
            if peak_ci is not None:
                ax.plot(np.clip(peak_ci[i], 0, len(layers) - 1), [i, i], color=c, lw=0.7, solid_capstyle="butt")
            ax.plot(j, i, "o", ms=2.6, mfc=c, mec="none")
    if normalize:
        for i, v in enumerate(top):
            ax.annotate(fmt(v, 2), (1, i), xycoords=("axes fraction", "data"), xytext=(2, 0),
                        textcoords="offset points", va="center", fontsize=fs(), color=muted(0.7))
        ax.annotate("max", (1, 1), xycoords="axes fraction", xytext=(2, 1), textcoords="offset points", va="bottom",
                    fontsize=fs(), color=muted(0.7))
    if colorbar:
        slim_colorbar(ax.figure, im, ax, label="Score / row max" if normalize else label,
                      pad=0.22 if normalize else 0.04, width=0.035)
    ax.set_xlabel("Model layer")
    return im


def voxel_density(ax, x, y, xlabel, ylabel, cmap="cmc.lapaz_r", gridsize=45, lim=None, colorbar=True, unit="voxels",
                  note=True):
    """Model A against model B, one count per voxel: log-density hexbins on equal axes with the identity
    line and the share of voxels above it. Use it instead of a scatter beyond ~2,000 points.
    Neighbouring voxels are not independent: test over subjects, not voxels."""
    from matplotlib.colors import LogNorm
    from .annotate import slim_colorbar
    from .neuro import _cm
    x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if lim is None:
        lo, hi = np.percentile(np.r_[x, y], [0.05, 99.95])
        lim = (lo - 0.03 * (hi - lo), hi + 0.03 * (hi - lo))
    hb = ax.hexbin(x, y, gridsize=gridsize, extent=(*lim, *lim), mincnt=1, norm=LogNorm(), cmap=_cm(cmap), lw=0,
                   rasterized=True)
    ax.plot(lim, lim, color=ink(), lw=0.6, ls=(0, (3, 2)))
    ax.set(xlim=lim, ylim=lim, xlabel=xlabel, ylabel=ylabel)
    ax.set_aspect("equal")
    if note:
        ax.text(0.03, 0.97, f"{100 * np.mean(y > x):.0f}% above", transform=ax.transAxes, ha="left", va="top",
                fontsize=fs(), color=ink())
    if colorbar:
        slim_colorbar(ax.figure, hb, ax, label=f"Count ({unit})")
    return hb


def model_strip(ax, scores, names, classes=None, colors=None, ceiling=None, ci=95, sort=True, ylabel="Score",
                show_names=True, open_=None, width=0.7):
    """Model zoo: each model is a small crossbar (mean line, interval box), sorted within its class; the
    class mean runs behind as a ribbon (after Conwell et al. 2024).

    scores: (n_subjects, n_models). classes: one label per model, in display order of first appearance.
    ceiling: (lo, hi) noise ceiling. open_: boolean per model drawn unfilled, e.g. untrained models."""
    X = np.asarray(scores, float)
    classes = list(classes) if classes is not None else ["models"] * X.shape[1]
    cols = as_colors(colors, dict.fromkeys(classes))
    m, lo, hi = ST.interval(X, ci)
    op = np.zeros(len(names), bool) if open_ is None else np.asarray(open_, bool)
    if ceiling is not None:
        ax.axhspan(*ceiling, color=muted(0.12), lw=0, zorder=0)
        ax.annotate("noise ceiling", (0, ceiling[1]), xycoords=("axes fraction", "data"), xytext=(2, 1),
                    textcoords="offset points", va="bottom", fontsize=fs(), color=muted(0.7))
    x, ticks, order_all = 0.0, [], []
    for g in dict.fromkeys(classes):
        idx = np.array([i for i, c in enumerate(classes) if c == g])
        if sort:
            idx = idx[np.argsort(-m[idx])]
        xs = x + np.arange(len(idx))
        c = cols[g]
        gm, gl, gh = ST.interval(X[:, idx].mean(1), ci)
        ax.fill_between([xs[0] - 0.5, xs[-1] + 0.5], gl, gh, color=c, alpha=0.16, lw=0, zorder=1)
        for xx, i in zip(xs, idx):
            ax.add_patch(Rectangle((xx - width / 2, lo[i]), width, hi[i] - lo[i], lw=0.6, ec=c, zorder=3,
                                   fc=bg(ax) if op[i] else C.lighten(c, 0.55, bg(ax))))
            ax.plot([xx - width / 2, xx + width / 2], [m[i], m[i]], color=C.darken(c, 0.15), lw=1.0, zorder=4,
                    solid_capstyle="butt")
        ax.annotate(g, (xs.mean(), 1), xycoords=("data", "axes fraction"), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=fs(1.05), color=ink(), weight="medium")
        ax.plot([xs[0] - 0.4, xs[-1] + 0.4], [1, 1], transform=ax.get_xaxis_transform(), color=c, lw=1.0,
                clip_on=False, solid_capstyle="butt")
        ticks += list(zip(xs, idx))
        order_all += list(idx)
        x = xs[-1] + 2
    ax.set_xlim(-0.8, x - 1.2)
    if show_names:
        ax.set_xticks([a for a, _ in ticks], [names[i] for _, i in ticks], rotation=45, ha="right", rotation_mode="anchor")
    else:
        ax.set_xticks([])
    ax.tick_params(axis="x", length=0, pad=1)
    ax.set_ylabel(ylabel)
    top = max(np.nanmax(hi), ceiling[1] if ceiling is not None else -np.inf)
    ax.set_ylim(min(0, np.nanmin(lo)), top * 1.08)
    return order_all


def scaling_fit(ax, x, y, groups=None, colors=None, labels=None, xlabel="Parameters", ylabel="Score", n_boot=1000,
                extrapolate=None, annotate=True, exclude=None, seed=0):
    """Score against log10(size), one line per model family, with a bootstrap band over models.

    extrapolate: x up to which the line continues, dashed, beyond the data. exclude: boolean per point
    drawn open and left out of the fit (untrained controls): pooling them creates a trend that the
    trained models do not have (Conwell et al. 2024). Slope = change in score per tenfold size."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    groups = np.asarray(groups if groups is not None else ["all"] * len(x))
    ex = np.zeros(len(x), bool) if exclude is None else np.asarray(exclude, bool)
    keys = list(dict.fromkeys(groups))
    colors, labels = as_colors(colors, keys), labels or {k: k for k in keys}
    rng, out = np.random.default_rng(seed), {}
    for g in keys:
        c = colors[g]
        i = (groups == g) & ~ex
        ax.scatter(x[i], y[i], s=12, color=c, ec=bg(ax), lw=0.4, zorder=4)
        j = (groups == g) & ex
        ax.scatter(x[j], y[j], s=10, fc=bg(ax), ec=c, lw=0.7, zorder=4)
        if i.sum() < 3:
            continue
        lx = np.log10(x[i])
        b, a = np.polyfit(lx, y[i], 1)
        gx = np.linspace(lx.min(), lx.max(), 50)
        B = []
        for _ in range(n_boot):
            k = rng.integers(0, len(lx), len(lx))
            if np.ptp(lx[k]) > 1e-9:
                B.append(np.polyfit(lx[k], y[i][k], 1))
        B = np.array(B)
        band = np.percentile(B[:, :1] * gx + B[:, 1:], [2.5, 97.5], 0)
        ax.fill_between(10 ** gx, *band, color=c, alpha=0.15, lw=0, zorder=1)
        ax.plot(10 ** gx, a + b * gx, color=c, lw=1.0, zorder=3, label=labels[g])
        if extrapolate and np.log10(extrapolate) > gx[-1]:
            ex_x = np.array([gx[-1], np.log10(extrapolate)])
            ax.plot(10 ** ex_x, a + b * ex_x, color=c, lw=0.8, ls=(0, (2, 2)), zorder=3)
        out[g] = dict(slope=b, intercept=a, ci=tuple(np.percentile(B[:, 0], [2.5, 97.5])))
    ax.set_xscale("log")
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax.set(xlabel=xlabel, ylabel=ylabel)
    if annotate and out:
        lab = {g: f"{labels[g]}: {fmt(v['slope'], 3, True)} per 10×" for g, v in out.items()}
        key(ax, {g: colors[g] for g in out}, lab, loc="upper left")
    return out
