"""Time-resolved panels: decoding, encoding and RSA time courses for EEG, MEG and spikes.

    fig, ax = sp.figure("nature", "double", height_mm=55, mosaic="AB", width_ratios=[1.6, 1])
    TC.timecourse(ax["A"], t, {"Word": W, "Sentence": S}, colors, sig={"Word": mW, "Sentence": mS},
                  chance=0, ceiling=(lo, hi), stim=[(0, 100, "image")])
    TC.latency_strip(ax["B"], {"Word": (182, 170, 196)}, colors)

Significance bars and latency estimates are separate marks on purpose: a cluster-corrected bar shows
that conditions differ, its edges do not estimate onsets (Sassenhagen & Draschkow 2019).
"""
from __future__ import annotations

import warnings

import matplotlib as mpl
import numpy as np
from matplotlib.patches import Rectangle

from . import stats as ST
from ._util import as_colors, bg, fmt, fs, ink, key, muted, pt_from, reserve, text_mode

DIFF = "diff"


def _half_bin(t):
    return np.median(np.diff(t)) / 2 if len(t) > 1 else 0.5


def timecourse(ax, t, data, colors=None, labels=None, ci="sem", chance=None, ceiling=None, sig=None,
               stim=None, onset=0, label="direct", smooth=None, xlabel="Time (ms)", ylabel=None, lw=None,
               text=None):
    """Mean time courses with error bands and everything readers need to judge them.

    data: {name: (n_subjects, n_time)}. ci: 'sem' | 'sd' | 95 (t) | ('boot', 95) | 'within'
        (Cousineau–Morey; all series must share their subjects).
    chance: value of a dashed reference line. ceiling: (lo, hi) noise ceiling, scalar or per time point.
    sig: {name: boolean mask over t}; an extra key 'diff' adds a dark row for the contrast.
    stim: [(start, stop, name), ...] drawn as strips above the panel. onset: event line(s) or None.
    label: 'direct' (at line ends or peaks) | 'key' | None. smooth: Gaussian SD in samples, applied to
        mean and band for display only (say so in the caption).
    Returns {'lines': {...}, 'bars': [...]}."""
    from .annotate import label_lines
    t = np.asarray(t, float)
    colors, labels = as_colors(colors, data), labels or {k: k for k in data}
    f = (lambda v: v)
    if smooth:
        from scipy.ndimage import gaussian_filter1d
        f = lambda v: gaussian_filter1d(v, smooth)
    if ceiling is not None:
        lo, hi = ceiling
        ax.fill_between(t, np.broadcast_to(lo, t.shape), np.broadcast_to(hi, t.shape), color=muted(0.12),
                        lw=0, zorder=0.4)
    if chance is not None:
        ax.axhline(chance, color=muted(0.45), lw=0.5, ls=(0, (3, 2)) if chance else "-", zorder=0.6)
    for x in np.atleast_1d(onset) if onset is not None else []:
        ax.axvline(x, color=muted(0.45), lw=0.5, ls=(0, (1.5, 1.5)), zorder=0.5)
    within = ST.within_sem(np.stack([np.asarray(v, float) for v in data.values()], 1)) if ci == "within" else None
    lines = {}
    for i, (k, Y) in enumerate(data.items()):
        Y = np.atleast_2d(np.asarray(Y, float))
        if len(Y) < 2:
            warnings.warn(f"timecourse: {k!r} has n < 2, no error band drawn", stacklevel=2)
            m = lo = hi = Y[0]
        elif within is not None:
            m = np.nanmean(Y, 0)
            lo, hi = m - within[i], m + within[i]
        else:
            m, lo, hi = ST.interval(Y, ci)
        ax.fill_between(t, f(lo), f(hi), color=colors[k], alpha=0.18, lw=0, zorder=2)
        (lines[k],) = ax.plot(t, f(m), color=colors[k], lw=lw or mpl.rcParams["lines.linewidth"],
                              label=labels[k], zorder=3)
    ax.set_xlim(t[0], t[-1])
    ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.figure.canvas.draw()
    bars = []
    if sig:
        bars = sig_strip(ax, t, sig, {**colors, DIFF: ink()})
    if stim:
        stim_strip(ax, stim)
    if label == "direct" and len(data) > 1:
        label_lines(ax, list(lines.values()), [labels[k] for k in lines], place="auto", text=text_mode(text))
    elif label == "key":
        key(ax, colors, labels)
    if ceiling is not None:
        ax.annotate("noise ceiling", (t[-1], np.broadcast_to(ceiling[1], t.shape)[-1]), xytext=(-1, 1),
                    textcoords="offset points", ha="right", va="bottom", fontsize=fs(), color=muted(0.7))
    return dict(lines=lines, bars=bars)


def sig_strip(ax, t, masks, colors=None, height=1.8, gap=1.2, pad=2.0, edge="bottom", make_room=True):
    """Rows of significance bars at the bottom (or top) of a time course, one row per condition.

    masks: {name: boolean mask over t}. Bars cover whole samples (half a bin either side), have a fixed
    printed height in points, and leave the data clear by extending the y-limits. Draw it after the
    curves. Caption: stats.cluster_caption()."""
    t = np.asarray(t, float)
    cols = as_colors(colors, masks) if not isinstance(colors, dict) else {k: colors[k] for k in masks}
    h, n = _half_bin(t), len(masks)
    if make_room:
        reserve(ax, pad * 2 + n * (height + gap), edge)
    tr, out = pt_from(ax, edge), []
    x0, x1 = sorted(ax.get_xlim())
    for row, (k, m) in enumerate(masks.items()):
        m = np.asarray(m, bool)
        if m.shape != t.shape:
            raise ValueError(f"mask {k!r} has shape {m.shape}, time axis {t.shape}")
        y = pad + (n - 1 - row) * (height + gap)
        if edge == "top":
            y = -y - height
        for a, b in ST.runs(m):
            lo, hi = max(t[a] - h, x0), min(t[b] + h, x1)
            p = Rectangle((lo, y), hi - lo, height, transform=tr, fc=cols[k], ec="none", zorder=4, clip_on=False)
            p.set_gid(f"sig:{k}")
            ax.add_artist(p)
            out.append(p)
    return out


def stim_strip(ax, events, height=2.6, pad=2.0, colors=None, label=True):
    """Stimulus / blank / mask durations as strips above the panel: [(start, stop, name), ...].
    Shows SOA and duration directly instead of a single onset line."""
    tr = pt_from(ax, "top")
    greys = [muted(0.75), muted(0.35), muted(0.55)]
    out = []
    for i, (a, b, name) in enumerate(events):
        c = colors[i] if colors else greys[i % 3]
        p = Rectangle((a, pad), b - a, height, transform=tr, fc=c, ec="none", clip_on=False, zorder=4)
        ax.add_artist(p)
        out.append(p)
        if label and name:
            ax.text((a + b) / 2, pad + height + 1, name, transform=tr, ha="center", va="bottom", fontsize=fs(),
                    color=ink())
    return out


def latency_strip(ax, est, colors=None, labels=None, subjects=None, xlabel="Latency (ms)", marker="o",
                  text=None):
    """Onset or peak latencies with their uncertainty, one row per condition; put it under the time
    course with a shared x-axis.

    est: {name: (estimate, ci_lo, ci_hi)}. The interval is required: bootstrap participants (and trials)
    in the analysis. subjects: {name: per-participant latencies} drawn as small open dots."""
    colors, labels = as_colors(colors, est), labels or {k: k for k in est}
    for i, (k, v) in enumerate(est.items()):
        if np.size(v) != 3 or not np.all(np.isfinite(v)):
            raise ValueError(f"latency_strip needs (estimate, lo, hi) for {k!r}: a latency without a confidence "
                             "interval is not shown")
        m, lo, hi = v
        if not lo <= m <= hi:
            raise ValueError(f"{k!r}: estimate {m} lies outside its interval [{lo}, {hi}]")
        if subjects and k in subjects:
            s = np.asarray(subjects[k], float)
            ax.scatter(s, i + 0.26 + np.linspace(-0.07, 0.07, len(s)), s=5, fc="none", ec=colors[k], lw=0.5, zorder=2)
        ax.plot([lo, hi], [i, i], color=colors[k], lw=1.0, solid_capstyle="butt", zorder=3)
        ax.plot(m, i, marker, color=colors[k], ms=4, mec=bg(ax), mew=0.5, zorder=4)
    ax.set_yticks(range(len(est)), [labels[k] for k in est])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_ylim(len(est) - 0.4, -0.6)
    ax.set_xlabel(xlabel)
    return ax


def difference_curve(ax, t, a, b=None, color=None, ci=95, bound=None, sig=None, label=None, smooth=None,
                     xlabel="Time (ms)", ylabel="Difference"):
    """Paired difference a - b (or a precomputed difference) with its own interval. Two separate
    condition bands do not show the paired effect; this does.

    bound: prespecified equivalence margin; shades ±bound and marks, with open boxes at the top, the
    times where the 90% CI lies entirely inside it (two one-sided tests at alpha = .05, uncorrected).
    Without that mark, a missing significance bar must not be read as 'no difference'."""
    t = np.asarray(t, float)
    D = np.asarray(a, float) - (np.asarray(b, float) if b is not None else 0)
    color = color or ink()
    m, lo, hi = ST.interval(D, ci)
    f = (lambda v: v)
    if smooth:
        from scipy.ndimage import gaussian_filter1d
        f = lambda v: gaussian_filter1d(v, smooth)
    if bound:
        ax.axhspan(-bound, bound, color=muted(0.1), lw=0, zorder=0.3)
    ax.axhline(0, color=muted(0.5), lw=0.5, zorder=0.6)
    ax.fill_between(t, f(lo), f(hi), color=color, alpha=0.18, lw=0, zorder=2)
    (ln,) = ax.plot(t, f(m), color=color, label=label, zorder=3)
    ax.set_xlim(t[0], t[-1])
    ax.set(xlabel=xlabel, ylabel=ylabel)
    ax.figure.canvas.draw()
    if sig is not None:
        sig_strip(ax, t, {"d": sig}, {"d": color})
    if bound:
        _, l90, h90 = ST.t_ci(D, 90)
        eq = (l90 > -bound) & (h90 < bound)
        reserve(ax, 5, "top")
        tr, h = pt_from(ax, "top"), _half_bin(t)
        for i, j in ST.runs(eq):
            ax.add_artist(Rectangle((max(t[i] - h, t[0]), -3.2), min(t[j] + h, t[-1]) - max(t[i] - h, t[0]), 1.8,
                                    transform=tr, fc="none", ec=muted(0.7), lw=0.5, zorder=4))
        ax.annotate("equivalent", (1, 1), xycoords="axes fraction", xytext=(0, 1), textcoords="offset points",
                    ha="right", va="bottom", fontsize=fs(), color=muted(0.7))
    return ln


def tg_matrix(ax, M, t, t_test=None, chance=0.0, vmax=None, cmap="cmc.vik", sig=None, offset=None,
              colorbar="Accuracy", xlabel="Testing time (ms)", ylabel="Training time (ms)"):
    """Temporal-generalisation matrix (training time on y), diverging map centred on chance, cluster
    outline, diagonal. Pass the same vmax to compared matrices and give a difference its own scale."""
    from .annotate import slim_colorbar
    from .neuro import _cm
    M, t = np.asarray(M, float), np.asarray(t, float)
    u = t if t_test is None else np.asarray(t_test, float)
    lim = vmax - chance if vmax is not None else np.nanpercentile(np.abs(M - chance), 99.5)
    h, g = _half_bin(t), _half_bin(u)
    ext = (u[0] - g, u[-1] + g, t[0] - h, t[-1] + h)
    im = ax.imshow(M, origin="lower", extent=ext, cmap=_cm(cmap), vmin=chance - lim, vmax=chance + lim,
                   interpolation="nearest", aspect="equal", rasterized=True)
    if sig is not None:
        ax.contour(u, t, np.asarray(sig, float), levels=[0.5], colors=[ink()], linewidths=0.6)
    ax.plot([ext[0], ext[1]], [ext[0], ext[1]], color=ink(), lw=0.5, ls=(0, (2, 2)), scalex=False, scaley=False)
    for x in [0] + ([offset] if offset is not None else []):
        ax.axvline(x, color=ink(), lw=0.4, alpha=0.6), ax.axhline(x, color=ink(), lw=0.4, alpha=0.6)
    ax.set(xlim=ext[:2], ylim=ext[2:], xlabel=xlabel, ylabel=ylabel)
    if colorbar:
        slim_colorbar(ax.figure, im, ax, label=colorbar, ticks=[chance - lim, chance, chance + lim],
                      format=lambda v, _: fmt(v, 2))
    return im


def bf_strip(ax, t, bf10, color="#3255A4", null_color="#C8553D", threshold=3, clip=1e4, ylabel="BF₁₀"):
    """Bayes factors over time as log-scale stems: up = evidence for an effect, down = evidence for
    none (Teichmann et al. 2022). Unlike significance bars it separates 'no effect' from 'no evidence'."""
    b = np.clip(np.asarray(bf10, float), 1 / clip, clip)
    y = np.log10(b)
    thr = np.log10(threshold)
    grey = muted(0.35)
    cols = [color if v > thr else null_color if v < -thr else grey for v in y]
    ax.axhspan(-thr, thr, color=muted(0.08), lw=0, zorder=0)
    ax.vlines(t, 0, y, colors=cols, lw=0.6, zorder=2)
    ax.scatter(t, y, s=3.5, c=cols, lw=0, zorder=3)
    ax.axhline(0, color=muted(0.6), lw=0.5)
    e = int(np.ceil(max(np.abs(y).max(), 1)))
    tk = [-e, 0, e]
    ax.set_yticks(tk, ["1" if k == 0 else f"$10^{{{k}}}$".replace("-", "−") for k in tk])
    ax.set(ylim=(-e * 1.08, e * 1.08), xlim=(t[0], t[-1]), ylabel=ylabel)
    return ax


def small_multiples(axes, keys, draw, titles=None, sharey=True, xlabel=None, ylabel=None, headroom=0.0):
    """Same plot for many regions or subjects: draw(ax, key) per panel, then one shared y-range,
    labels on the outer panels only. Unused axes are hidden. Limits are registered with
    layout.compare(), so the linter flags panels that later drift apart. headroom: share of the panel
    height kept free above the data, e.g. 0.25 for head insets."""
    from .layout import compare
    A = np.atleast_2d(axes)
    flat, keys = list(A.flat), list(keys)
    if len(keys) > len(flat):
        raise ValueError(f"{len(keys)} panels do not fit in {A.shape} axes")
    for ax, k in zip(flat, keys):
        draw(ax, k)
        ax.set_title((titles or {}).get(k, k) if not isinstance(titles, list) else titles[keys.index(k)])
    used = flat[:len(keys)]
    for ax in flat[len(keys):]:
        ax.set_visible(False)
    if sharey:
        lo, hi = min(a.get_ylim()[0] for a in used), max(a.get_ylim()[1] for a in used)
        hi += (hi - lo) * headroom / (1 - headroom)
        for a in used:
            a.set_ylim(lo, hi)
        compare(used)
    nr, nc = A.shape
    for i, a in enumerate(used):
        r, c = divmod(i, nc)
        last = i + nc >= len(keys)
        a.set_xlabel((xlabel or a.get_xlabel()) if last else "")
        a.tick_params(labelbottom=last)
        a.set_ylabel((ylabel or a.get_ylabel()) if c == 0 else "")
        if sharey:
            a.tick_params(labelleft=c == 0)
    return used
