"""Annotation helpers: direct labels, significance brackets, scale bars,
event markers, slim colorbars, text halos.

Design rule: label data directly (text next to the line/cluster, in the
series' own color) instead of a legend box whenever there are <= ~6 series.
"""
from __future__ import annotations

import warnings

import numpy as np
import matplotlib.patheffects as pe
from matplotlib.transforms import blended_transform_factory

from . import color as C


def _fg():
    import matplotlib as mpl
    return mpl.rcParams["text.color"]


def _muted(t=0.5):
    import matplotlib as mpl
    return C.mix(C.to_hex(C.to_rgb(mpl.rcParams["axes.facecolor"])),
                 C.to_hex(C.to_rgb(mpl.rcParams["text.color"])), t)


def halo(text_artist, width=2.0, color=None):
    """White (or bg-colored) outline so text stays legible on top of data."""
    if color is None:
        color = text_artist.axes.get_facecolor() if text_artist.axes else "white"
    text_artist.set_path_effects([pe.withStroke(linewidth=width, foreground=color)])
    return text_artist


def text_mode(text=None):
    """'ink' or 'color' for text that names a series. Nature-family targets ask authors to avoid
    coloured text (use keylines or keys), so recipes default to 'ink' there and 'color' elsewhere."""
    if text is not None:
        return text
    from .styles import current
    from .layout import NATURE_FAMILY
    return "ink" if current().get("target") in NATURE_FAMILY else "color"


def _spread_x(ax, lines, n=60):
    """x (data) at which the lines are farthest apart: the best place for labels when ends converge."""
    x0, x1 = sorted(ax.get_xlim())
    xs = np.linspace(x0 + 0.05 * (x1 - x0), x1 - 0.05 * (x1 - x0), n)
    Y = []
    for ln in lines:
        xd, yd = np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)
        o = np.argsort(xd)
        Y.append(np.interp(xs, xd[o], yd[o], left=np.nan, right=np.nan))
    Y = np.sort(np.array(Y), 0)
    gap = np.min(np.diff(Y, axis=0), 0) if len(lines) > 1 else np.zeros(n)
    return float(xs[int(np.nanargmax(gap))]) if np.isfinite(gap).any() else None


def label_lines(ax, lines=None, labels=None, x=None, offset_pt=4, min_gap_pt=None,
                fontsize=None, weight="medium", side="right", place="end", leader=False,
                text="color", **kw):
    """Put each line's label at its end (or at `x`), nudging vertically so labels don't overlap.
    Replaces ax.legend().

    place: 'end' | 'peak' (at each line's own maximum; use when the ends converge, as evoked
        responses do) | 'auto' (the end if the lines are separated there, else each line's peak).
    leader: thin keyline in the series colour from the line to its label (always on with text='ink').
    text: 'color' (label in the series colour, darkened to 4.5:1) | 'ink' (black text + coloured
        keyline, what Nature asks for) | None (picked from the active target)."""
    text = text_mode(text)
    leader = leader or text == "ink"
    lines = lines or [l for l in ax.get_lines() if not l.get_label().startswith("_")]
    labels = labels or [l.get_label() for l in lines]
    fig = ax.figure
    fig.canvas.draw()  # settle layout so point offsets are right
    fontsize = fontsize or (ax.yaxis.get_label().get_fontsize() * 0.95)
    min_gap_pt = min_gap_pt or fontsize * 1.15
    if place == "auto":
        ends = []
        for ln in lines:
            xy = np.column_stack([np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)])
            xy = xy[np.isfinite(xy).all(1)]
            ends.append(ax.transData.transform(xy[-1 if side == "right" else 0])[1])
        close = len(ends) > 1 and np.min(np.diff(np.sort(ends))) < 0.8 * min_gap_pt * fig.dpi / 72
        place = "peak" if close else "end"
    if place == "peak" and x is None:
        return _label_peaks(ax, lines, labels, fontsize, weight, text, offset_pt, **kw)
    pts = []
    for ln in lines:
        xd, yd = np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)
        ok = np.isfinite(xd) & np.isfinite(yd)
        xd, yd = xd[ok], yd[ok]
        if x is None:
            i = -1 if side == "right" else 0
            px, py = xd[i], yd[i]
        else:
            px, py = x, np.interp(x, xd, yd)
        pts.append([px, py])
    pts = np.array(pts)
    # convert y to display points, de-overlap, convert back
    disp = ax.transData.transform(pts)
    order = np.argsort(disp[:, 1])
    ys = disp[order, 1].copy()
    gap = min_gap_pt * fig.dpi / 72
    for _ in range(50):
        moved = False
        for i in range(1, len(ys)):
            if ys[i] - ys[i - 1] < gap:
                d = (gap - (ys[i] - ys[i - 1])) / 2
                ys[i - 1] -= d
                ys[i] += d
                moved = True
        if not moved:
            break
    disp[order, 1] = ys
    data_y = ax.transData.inverted().transform(disp)[:, 1]
    out = []
    bg = C.to_hex(ax.get_facecolor()[:3])
    sgn = 1 if side == "right" else -1
    off = offset_pt + (7 if leader else 0)
    for (px, py), y, ln, lab in zip(pts, data_y, lines, labels):
        t = ax.annotate(lab, (px, y), xytext=(sgn * off, 0),
                        textcoords="offset points", va="center",
                        ha="left" if side == "right" else "right",
                        color=_fg() if text == "ink" else _text_color(ln.get_color(), bg),
                        fontsize=fontsize, weight=weight,
                        annotation_clip=False, **kw)
        if leader:                       # keyline: line end -> label, in the series colour
            ax.annotate("", (px, py), xytext=(sgn * (off - 1.5), ax.transData.transform((px, y))[1] * 72 / fig.dpi
                                              - ax.transData.transform((px, py))[1] * 72 / fig.dpi),
                        textcoords="offset points", annotation_clip=False,
                        arrowprops=dict(arrowstyle="-", lw=max(ln.get_linewidth() * 0.8, 0.5),
                                        color=ln.get_color(), shrinkA=0, shrinkB=1.5))
        out.append(t)
    return out


def _text_color(c, bg, ratio=4.5):
    return C.ensure_contrast(C.to_hex(C.to_rgb(c)), bg, ratio)


def _label_peaks(ax, lines, labels, fontsize, weight, text, offset_pt, **kw):
    """One label per line, just above its own maximum; colliding labels are lifted."""
    fig = ax.figure
    bg = C.to_hex(ax.get_facecolor()[:3])
    r = fig.canvas.get_renderer()
    placed, out = [], []
    order = np.argsort([-np.nanmax(np.asarray(ln.get_ydata(), float)) for ln in lines])
    for i in order[::-1]:
        ln = lines[i]
        xd, yd = np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)
        k = int(np.nanargmax(yd))
        lab = labels[i]
        dy = offset_pt * 0.6
        others = []                      # pixels of the other lines: a label must not sit on them
        for m in lines:
            if m is not ln:
                P = ax.transData.transform(np.column_stack([np.asarray(m.get_xdata(), float),
                                                            np.asarray(m.get_ydata(), float)]))
                f = np.linspace(0, len(P) - 1, 400)
                others.append(np.column_stack([np.interp(f, np.arange(len(P)), P[:, q]) for q in (0, 1)]))
        others = np.concatenate(others) if others else np.empty((0, 2))
        t = ax.annotate(lab, (xd[k], yd[k]), xytext=(0, dy), textcoords="offset points", ha="center",
                        va="bottom", fontsize=fontsize, weight=weight, annotation_clip=False,
                        color=_fg() if text == "ink" else _text_color(ln.get_color(), bg), **kw)
        halo(t, 1.5)
        best = None
        for sx in (0, 0.7, -0.7, 1.4, -1.4, 2.2, -2.2, 3):
            for sy in (0, 0.6, 1.2, 1.8, 2.6, 3.4):
                t.set_position((sx * fontsize, dy + sy * fontsize))
                bb = t.get_window_extent(r).padded(1.5)
                hit = ((others[:, 0] > bb.x0) & (others[:, 0] < bb.x1) & (others[:, 1] > bb.y0)
                       & (others[:, 1] < bb.y1)).sum()
                cost = abs(sx) + sy + 0.4 * hit + 100 * sum(bb.overlaps(b) for b in placed)
                if best is None or cost < best[0]:
                    best = (cost, t.get_position())
        t.set_position(best[1])
        placed.append(t.get_window_extent(r).padded(1))
        if text == "ink":                # colour key: short bar in the series colour under the label
            bb = t.get_window_extent(r)
            inv = ax.transData.inverted()
            (xa, ya), (xb, _) = inv.transform([(bb.x0, bb.y0 - 1), (bb.x1, bb.y0 - 1)])
            ax.plot([xa, xb], [ya, ya], color=ln.get_color(), lw=1.0, solid_capstyle="butt",
                    clip_on=False, scalex=False, scaley=False, label="_key", zorder=6)
        out.append(t)
    return out


def label_point(ax, x, y, text, dx=6, dy=6, color=None, arrow=False, **kw):
    """Callout label with optional thin leader line."""
    props = dict(arrowstyle="-", lw=0.5, color=color or _muted(0.6), shrinkA=0, shrinkB=2) if arrow else None
    return ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points",
                       color=color, arrowprops=props, **kw)


def stars(p) -> str:
    """P value -> '*' / '**' / '***' / '****' / 'n.s.'."""
    if p is None or not np.isfinite(p):
        return "n/a"                     # a missing test is not "not significant"
    return "****" if p < 1e-4 else "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "n.s."


def fmt_p(p, n_perm=None) -> str:
    """Exact p formatting (preferred over stars by Nature/Cell): P = 0.012.
    n_perm: number of permutations; a p of 0 is then reported as the smallest attainable value,
    P < 1/(n_perm + 1). A permutation test can never return P = 0."""
    if p is None or not np.isfinite(p):
        return "P = n/a"
    if p <= 0:
        if n_perm:
            return f"P < {1 / (n_perm + 1):.2g}"
        warnings.warn("p = 0 is not a valid p-value; pass n_perm= to report the attainable minimum",
                      stacklevel=2)
        return "P < 0.001"
    if p < 1e-3:
        e = int(np.floor(np.log10(p)))
        m = p / 10 ** e
        return f"$P = {m:.1f}\\times10^{{{e}}}$"
    return f"P = {p:.2g}" if p >= 0.01 else f"P = {p:.3f}"


def sig_bracket(ax, x1, x2, y, text, h=None, lw=None, color=None, fontsize=None,
                tip=True, pad_pt=1.5, style="p", n_perm=None):
    """Significance bracket between x1 and x2 at height y (data coords).
    `text`: a string, or a p-value formatted as exact P (style='p', what journals prefer) or as
    stars (style='stars'; define them in the legend)."""
    color = color or _fg()
    if not isinstance(text, str):
        text = stars(text) if style == "stars" else fmt_p(text, n_perm)
    lw = lw or ax.spines["left"].get_linewidth() or 0.6
    h = h if h is not None else 0.02 * np.diff(ax.get_ylim())[0]
    xs = [x1, x1, x2, x2] if tip else [x1, x2]
    ys = [y, y + h, y + h, y] if tip else [y + h, y + h]
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="butt", clip_on=False)
    ns = "*" not in text
    return ax.annotate(text, ((x1 + x2) / 2, y + h), xytext=(0, pad_pt if ns else 0),
                       textcoords="offset points", ha="center", va="bottom",
                       color=color, fontsize=fontsize or ax.xaxis.label.get_fontsize() * (0.9 if ns else 1.0))


def scale_bar(ax, x, y, dx=None, dy=None, xlabel=None, ylabel=None, lw=1.0,
              color=None, fontsize=None, pad_pt=2, hide_axes=True):
    """L-shaped scale bar (time x amplitude) at data coords (x, y) — for traces,
    rasters and images where axes are removed. Common in Neuron/Nature Neuro."""
    fs = fontsize or ax.xaxis.label.get_fontsize() * 0.9
    color = color or _fg()
    if dx:
        ax.plot([x, x + dx], [y, y], color=color, lw=lw, solid_capstyle="butt", clip_on=False)
        if xlabel:
            ax.annotate(xlabel, (x + dx / 2, y), xytext=(0, -pad_pt), textcoords="offset points",
                        ha="center", va="top", fontsize=fs, color=color)
    if dy:
        if ax.yaxis_inverted():
            dy = -abs(dy)          # "up" on screen
        ax.plot([x, x], [y, y + dy], color=color, lw=lw, solid_capstyle="butt", clip_on=False)
        if ylabel:
            ax.annotate(ylabel, (x, y + dy / 2), xytext=(-pad_pt, 0), textcoords="offset points",
                        ha="right", va="center", rotation=90, fontsize=fs, color=color)
    if hide_axes:
        ax.set_axis_off()


def event_lines(ax, xs, labels=None, color=None, ls=(0, (2, 2)), lw=0.6, top=True,
                fontsize=None):
    """Vertical dashed event markers (stimulus on, go cue, reward) labelled above the axes."""
    tr = blended_transform_factory(ax.transData, ax.transAxes)
    fs = fontsize or ax.xaxis.label.get_fontsize() * 0.9
    color = color or _muted(0.55)
    for i, x in enumerate(np.atleast_1d(xs)):
        ax.axvline(x, color=color, ls=ls, lw=lw, zorder=0.5)
        if labels is not None:
            ax.text(x, 1.01 if top else -0.02, labels[i], transform=tr, ha="center",
                    va="bottom" if top else "top", fontsize=fs, color=color)


def shade(ax, x0, x1, color=None, label=None, alpha=1.0, fontsize=None, text_color=None):
    """Background epoch shading (e.g., stimulus period) with optional top label."""
    color = color or _muted(0.08)
    text_color = text_color or _muted(0.6)
    ax.axvspan(x0, x1, color=color, alpha=alpha, lw=0, zorder=0)
    if label:
        tr = blended_transform_factory(ax.transData, ax.transAxes)
        ax.text((x0 + x1) / 2, 1.01, label, transform=tr, ha="center", va="bottom",
                fontsize=fontsize or ax.xaxis.label.get_fontsize() * 0.9, color=text_color)


def slim_colorbar(fig, mappable, ax, label=None, width=0.045, pad=0.04, length=0.7,
                  loc="right", ticks=None, **kw):
    """Thin, short colorbar attached to `ax` as an inset (moves with the axes under
    constrained layout). width/pad/length are fractions of the axes size."""
    if loc == "right":
        bounds = [1 + pad, (1 - length) / 2, width, length]
        orient = "vertical"
    else:  # top
        bounds = [(1 - length) / 2, 1 + pad, length, width]
        orient = "horizontal"
    cax = ax.inset_axes(bounds)
    cb = fig.colorbar(mappable, cax=cax, orientation=orient, ticks=ticks, **kw)
    cb.outline.set_visible(False)
    cax.tick_params(length=1.5, width=0.4, pad=1.5)
    if label:
        cb.set_label(label, labelpad=2)
    if orient == "horizontal":
        cax.xaxis.set_ticks_position("top")
        cax.xaxis.set_label_position("top")
    return cb


def value_labels(ax, bars, fmt="{:.2g}", inside=False, color=None, fontsize=None, pad_pt=2):
    """Write values on bars; inside=True picks white/dark ink by contrast."""
    fs = fontsize or ax.xaxis.label.get_fontsize() * 0.9
    for b in bars:
        h = b.get_height()
        x = b.get_x() + b.get_width() / 2
        if inside:
            ax.annotate(fmt.format(h), (x, h), xytext=(0, -pad_pt), textcoords="offset points",
                        ha="center", va="top", fontsize=fs,
                        color=color or C.ink_on(C.to_hex(b.get_facecolor()[:3])))
        else:
            ax.annotate(fmt.format(h), (x, h), xytext=(0, pad_pt), textcoords="offset points",
                        ha="center", va="bottom", fontsize=fs, color=color or _fg())
