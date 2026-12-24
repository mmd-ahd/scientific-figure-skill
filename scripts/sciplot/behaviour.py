"""Behaviour and condition grids: accuracy against difficulty, paired comparisons, specification curves,
stimulus grids."""
from __future__ import annotations

import matplotlib as mpl
import numpy as np

from . import color as C
from . import stats as ST
from ._util import as_colors, bg, bare, fmt, fs, ink, key, muted


def difficulty_grid(axes, x, data, panels, colors=None, labels=None, chance=None, ceiling=None, ci=95, sig=None,
                    xlabel="Occlusion (%)", ylabel="Accuracy", styles=None, legend=True, ylim=None):
    """Performance against difficulty, one panel per context (e.g. occlusion level by mask timing), for
    humans and models on one shared scale (cf. Tang et al. 2018).

    data: {series: (n, n_panels, n_x)}; n = subjects, seeds or folds (name it). A series with n = 1 is
    drawn without an interval. chance: value or one per panel. ceiling: (n_panels, n_x, 2) human band.
    styles: {series: dict(ls=, marker=)}. sig: {series: (n_panels, n_x)} filled vs open markers."""
    from .layout import compare
    A = list(np.ravel(axes))[:len(panels)]
    colors, labels = as_colors(colors, data), labels or {k: k for k in data}
    x = np.asarray(x, float)
    mk = dict(zip(data, ["o", "s", "D", "^", "v", "P", "X"] * 3))
    for p, (ax, name) in enumerate(zip(A, panels)):
        if ceiling is not None:
            ax.fill_between(x, ceiling[p][:, 0], ceiling[p][:, 1], color=muted(0.13), lw=0, zorder=0.5)
        if chance is not None:
            ax.axhline(np.broadcast_to(chance, len(panels))[p], color=muted(0.45), lw=0.5, ls=(0, (3, 2)), zorder=0.6)
        for s, Y in data.items():
            Y = np.asarray(Y, float)[:, p]
            st = dict(ls="-", marker=mk[s], **{}) | (styles or {}).get(s, {})
            m = np.nanmean(Y, 0)
            if len(Y) > 1:
                _, lo, hi = ST.interval(Y, ci)
                ax.fill_between(x, lo, hi, color=colors[s], alpha=0.16, lw=0, zorder=2)
            ax.plot(x, m, color=colors[s], ls=st["ls"], zorder=3)
            on = np.ones(len(x), bool) if sig is None or s not in sig else np.asarray(sig[s][p], bool)
            ax.plot(x[on], m[on], ls="", marker=st["marker"], ms=3, color=colors[s], mec=bg(ax), mew=0.4, zorder=4)
            ax.plot(x[~on], m[~on], ls="", marker=st["marker"], ms=2.8, mfc=bg(ax), mec=colors[s], mew=0.6, zorder=4)
        ax.set_title(name)
        ax.set_xticks(x, [f"{v:g}" for v in x])
        pad = 0.04 * np.ptp(x)
        ax.set_xlim(x.min() - pad, x.max() + pad)
        if p == len(A) // 2:                 # centred under the row
            ax.set_xlabel(xlabel, x=0.5 if len(A) % 2 else -0.05)
        if p:
            ax.tick_params(labelleft=False)
    A[0].set_ylabel(ylabel)
    lo, hi = min(a.get_ylim()[0] for a in A), max(a.get_ylim()[1] for a in A)
    for a in A:
        a.set_ylim(*(ylim or (lo, hi)))
    if chance is not None and np.ndim(chance) == 0:
        A[-1].annotate("chance", (1, chance), xycoords=("axes fraction", "data"), xytext=(0, 1),
                       textcoords="offset points", ha="right", va="bottom", fontsize=fs(), color=muted(0.7))
    if legend:
        lg = key(A[0], colors, labels, loc="lower left")
        for s, ln in zip(data, lg.get_lines()):          # marker and dash repeat the hue (greyscale print)
            st = (styles or {}).get(s, {})
            ln.set(marker=st.get("marker", mk[s]), markersize=3, markeredgecolor=bg(A[0]), markeredgewidth=0.4,
                   linestyle=st.get("ls", "-"))
    compare(A)
    return A


def dumbbell(ax, a, b, names, color=None, labels=("Before", "After"), horizontal=True, order=None, delta=True, nd=2,
             xlabel=None):
    """Change per item: open dot = first state, filled = second, line = the change, value at the right.
    For a few items without replicates (models, layers, regions). With subjects use paired_slope, which
    shows the uncertainty of the difference."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    i = np.arange(len(a)) if order is None else np.argsort(b - a)[::-1] if order == "delta" else np.asarray(order)
    a, b, names = a[i], b[i], [names[j] for j in i]
    cols = [color or mpl.rcParams["axes.prop_cycle"].by_key()["color"][0]] * len(a) if color is None or isinstance(
        color, str) else [color[j] for j in i]
    y = np.arange(len(a))
    for k in y:
        P, Q = ([a[k], b[k]], [y[k], y[k]])
        ax.plot(*((P, Q) if horizontal else (Q, P)), color=cols[k], lw=1.0, zorder=2, solid_capstyle="butt")
        for v, f in ((a[k], bg(ax)), (b[k], cols[k])):
            xy = (v, y[k]) if horizontal else (y[k], v)
            ax.plot(*xy, "o", ms=4, mfc=f, mec=cols[k], mew=0.8, zorder=3)
        if delta and horizontal:
            ax.annotate(fmt(b[k] - a[k], nd, True), (1, y[k]), xycoords=("axes fraction", "data"), xytext=(3, 0),
                        textcoords="offset points", va="center", fontsize=fs(), color=ink(), annotation_clip=False)
    if horizontal:
        ax.set_yticks(y, names), ax.set_ylim(len(a) - 0.5, -0.5), ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        r = np.ptp(np.r_[a, b])
        ax.set_xlim(min(a.min(), b.min()) - 0.06 * r, max(a.max(), b.max()) + 0.06 * r)
        if xlabel:
            ax.set_xlabel(xlabel)
    else:
        ax.set_xticks(y, names), ax.set_xlim(-0.6, len(a) - 0.4)
        if xlabel:
            ax.set_ylabel(xlabel)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls="", marker="o", ms=3.4, mfc=f, mec=muted(0.7), mew=0.7, label=l)
         for f, l in zip((bg(ax), muted(0.7)), labels)]
    ax.legend(handles=h, loc="lower left", bbox_to_anchor=(0, 1), ncols=2, handletextpad=0.2, columnspacing=0.8,
              borderaxespad=0.1, fontsize=fs())
    return ax


def paired_slope(ax, a, b, labels=("A", "B"), colors=None, ci=95, diff=True, ylabel=None, text=None):
    """Paired design: one grey line per subject, group means in colour, and the mean paired difference
    with its interval on a separate zero-based axis at the right (estimation-plot layout, Ho et al. 2019).
    Returns (mean difference, lo, hi)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        raise ValueError("paired_slope needs the same subjects in both conditions")
    c0, c1 = as_colors(colors, labels).values()
    ax.plot([0, 1], np.vstack([a, b]), color=muted(0.25), lw=0.5, zorder=1)
    for x, v, c in ((0, a, c0), (1, b, c1)):
        ax.scatter(np.full(len(v), x), v, s=6, color=c, alpha=0.55, lw=0, zorder=2)
        ax.plot([x - 0.14, x + 0.14], [np.nanmean(v)] * 2, color=c, lw=1.0, zorder=4)
    ax.set_xticks([0, 1], labels)
    ax.set_xlim(-0.35, 1.3)
    if ylabel:
        ax.set_ylabel(ylabel)
    d = ST.interval(b - a, ci)
    d = tuple(float(v) for v in d)
    if diff:
        ins = ax.inset_axes([1.18, 0, 0.34, 1])
        r = np.diff(ax.get_ylim())[0]
        ins.axhline(0, color=muted(0.5), lw=0.5)
        ins.scatter(np.linspace(-0.12, 0.12, len(a)), b - a, s=4, color=muted(0.35), lw=0, zorder=2)
        ins.plot([0.35, 0.35], d[1:], color=ink(), lw=1.0, zorder=3)
        ins.plot(0.35, d[0], "o", ms=3.6, color=ink(), zorder=4)
        mid = (np.nanmax(b - a) + np.nanmin(b - a)) / 2
        ins.set_ylim(min(mid - r / 2, 0 - 0.05 * r), max(mid + r / 2, 0.05 * r))
        ins.set_xlim(-0.3, 0.6)
        ins.set_xticks([0.1], ["Difference"])
        ins.tick_params(axis="x", length=0)
        ins.spines["left"].set_visible(False), ins.spines["right"].set_visible(True)
        ins.yaxis.tick_right()
        ins.yaxis.set_major_locator(mpl.ticker.MaxNLocator(4))
    return d


def spec_curve(ax_top, ax_bottom, est, lo, hi, choices, highlight=None, color=None, ylabel="Effect", ref=0,
               sig=None):
    """Specification curve: every analysis variant ranked by its effect (top) with the choices that
    define it (bottom), so readers see how much the result depends on them.

    choices: {decision: [option per specification]}. highlight: index of the pre-registered or main
    specification. The curve shows robustness; it is not itself a better estimate or a test."""
    est, lo, hi = (np.asarray(v, float) for v in (est, lo, hi))
    o = np.argsort(est)
    x = np.arange(len(est))
    color = color or mpl.rcParams["axes.prop_cycle"].by_key()["color"][0]
    s = (lo > ref) | (hi < ref) if sig is None else np.asarray(sig, bool)
    c = np.where(s[o], color, muted(0.35))
    lw = float(np.clip(120 / len(est), 0.3, 1.0))
    ax_top.vlines(x, lo[o], hi[o], colors=[C.lighten(q, 0.45, bg(ax_top)) for q in c], lw=lw, zorder=1,
                  rasterized=len(x) > 2000)
    ax_top.scatter(x, est[o], s=np.clip(600 / len(est), 1.5, 9), c=list(c), lw=0, zorder=2, rasterized=len(x) > 2000)
    ax_top.axhline(ref, color=muted(0.5), lw=0.5)
    ax_top.set_ylabel(ylabel)
    ax_top.tick_params(labelbottom=False, bottom=False)
    ax_top.spines["bottom"].set_visible(False)
    y, yt, yl = 0.0, [], []
    for d, opts in choices.items():
        opts = np.asarray(opts, object)[o]
        ax_bottom.annotate(d, (0, y - 0.95), xycoords=("axes fraction", "data"), xytext=(-2, 0), va="center", ha="right",
                           textcoords="offset points", fontsize=fs(), weight="bold", color=ink())
        for v in dict.fromkeys(np.asarray(choices[d], object).tolist()):
            m = np.array([q == v for q in opts])
            ax_bottom.vlines(x[m], y - 0.34, y + 0.34, colors=list(c[m]), lw=lw, rasterized=len(x) > 2000)
            yt.append(y), yl.append(str(v))
            y += 1
        y += 1.1
    ax_bottom.set_yticks(yt, yl)
    ax_bottom.tick_params(axis="y", length=0)
    ax_bottom.set_ylim(y - 1.4, -1.6)
    for sp in ax_bottom.spines.values():
        sp.set_visible(False)
    ax_bottom.set_xticks([])
    ax_bottom.set_xlabel(f"{len(est):,} specifications, ranked by effect")
    for a in (ax_top, ax_bottom):
        a.set_xlim(-0.01 * len(x) - 0.5, 1.01 * len(x) - 0.5)
    if highlight is not None:
        k = int(np.where(o == highlight)[0][0])
        for a in (ax_top, ax_bottom):
            a.axvline(k, color=ink(), lw=0.5, ls=(0, (2, 2)), zorder=0.5)
        ax_top.scatter([k], [est[highlight]], s=18, fc=bg(ax_top), ec=ink(), lw=0.8, zorder=5)
        ax_top.annotate("main analysis", (k, 1), xycoords=("data", "axes fraction"), xytext=(0, 1),
                        textcoords="offset points", ha="center", va="bottom", fontsize=fs(), color=ink())
    return o


def stimulus_grid(ax, images, row_labels=None, col_labels=None, gap=0.06, border=None, border_lw=0.8, first_gap=0.0):
    """Stimuli or model outputs in a tight grid with row/column labels. images: rows of arrays, all
    the same height:width. border: colour per row, or 2-D list (None = none). first_gap: extra space
    after column 0, to set the originals apart. Images keep their own contrast; do not autoscale."""
    n, m = len(images), max(len(r) for r in images)
    H, W = np.asarray(images[0][0]).shape[:2]
    asp = H / W
    for i, r in enumerate(images):
        for j, im in enumerate(r):
            if im is None:
                continue
            im = np.asarray(im)
            x = j * (1 + gap) + (first_gap if j else 0)
            y = i * (asp + gap)
            lim = dict(cmap="gray", vmin=0, vmax=255 if im.dtype == np.uint8 else 1) if im.ndim == 2 else {}
            h = ax.imshow(im, extent=(x, x + 1, y + asp, y), interpolation="antialiased", **lim)
            h._sciplot_decor = True
            c = border[i] if border is not None and isinstance(border[i], (str, type(None))) else \
                border[i][j] if border is not None else None
            if c:
                ax.add_patch(mpl.patches.Rectangle((x, y), 1, asp, fc="none", ec=c, lw=border_lw, zorder=3))
    ax.set(xlim=(0, m * (1 + gap) - gap + first_gap), ylim=(n * (asp + gap) - gap, 0))
    ax.set_aspect("equal")
    bare(ax)
    if row_labels:
        ax.set_yticks([i * (asp + gap) + asp / 2 for i in range(n)], row_labels)
    if col_labels:
        ax.set_xticks([j * (1 + gap) + (first_gap if j else 0) + 0.5 for j in range(len(col_labels))], col_labels)
        ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=2)
    return ax
