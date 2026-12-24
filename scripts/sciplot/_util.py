"""Shared drawing helpers for the recipe modules."""
from __future__ import annotations

import matplotlib as mpl
import numpy as np  # noqa: F401
from matplotlib.transforms import Affine2D, ScaledTranslation, blended_transform_factory

from . import color as C
from .annotate import _fg as ink, _muted as muted, text_mode, _text_color  # noqa: F401

LW = 0.6


def fs(k=1.0):
    """Small text: tick size x k, never below the venue minimum of 5 pt."""
    from matplotlib.font_manager import FontProperties
    return max(FontProperties(size=mpl.rcParams["xtick.labelsize"]).get_size_in_points() * k, 5.0)


def bg(ax):
    return C.to_hex(ax.get_facecolor()[:3]) if ax.patch.get_visible() else C.to_hex(ax.figure.get_facecolor()[:3])


def hexc(c):
    return C.to_hex(C.to_rgb(c)) if not isinstance(c, str) or not c.startswith("#") else c


def as_colors(colors, keys):
    """dict / list / None -> {key: hex}. None uses the active colour cycle."""
    keys = list(keys)
    if isinstance(colors, dict):
        return {k: hexc(colors[k]) for k in keys}
    if colors is None:
        colors = mpl.rcParams["axes.prop_cycle"].by_key()["color"]
    if isinstance(colors, str):
        colors = [colors] * len(keys)
    if len(colors) < len(keys):
        raise ValueError(f"{len(keys)} series but only {len(colors)} colours")
    return {k: hexc(c) for k, c in zip(keys, colors)}


def pt_from(ax, edge="bottom"):
    """Transform: x in data units, y in points measured from the axes' bottom or top edge.
    Marks drawn with it keep their printed size whatever the panel height."""
    y = (Affine2D().scale(1 / 72) + ax.figure.dpi_scale_trans
         + ScaledTranslation(0, 0 if edge == "bottom" else 1, ax.transAxes))
    return blended_transform_factory(ax.transData, y)


def height_pt(ax):
    return ax.get_window_extent().height / ax.figure.dpi * 72


def reserve(ax, pt, edge="bottom"):
    """Extend the y-limits so that `pt` points at the bottom/top of the panel are free of data."""
    f = min(pt / max(height_pt(ax), 1), 0.6)
    lo, hi = ax.get_ylim()
    d = (hi - lo) * f / (1 - f)
    ax.set_ylim((lo - d, hi) if edge == "bottom" else (lo, hi + d))


def bare(ax, spines=False):
    ax.set_xticks([]), ax.set_yticks([])
    if not spines:
        for s in ax.spines.values():
            s.set_visible(False)
    return ax


def key(ax, colors, labels=None, loc="upper left", marker="line", **kw):
    """Compact colour key: coloured swatches + black text (the form Nature recommends)."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    labels = labels or {k: k for k in colors}
    h = []
    for k, c in colors.items():
        if marker == "line":
            h.append(Line2D([], [], color=c, lw=1.0, label=labels[k]))
        elif marker == "patch":
            h.append(Patch(fc=c, ec="none", label=labels[k]))
        else:
            h.append(Line2D([], [], ls="", marker=marker, color=c, mec="none", ms=3.2, label=labels[k]))
    kw = {**dict(handlelength=1.1, handletextpad=0.4, borderaxespad=0.2, labelspacing=0.25,
                 fontsize=fs()), **kw}
    return ax.legend(handles=h, loc=loc, **kw)


def key_above(ax, colors, labels=None, marker="patch", **kw):
    """Colour key in one row above the axes, where it cannot cover data."""
    return key(ax, colors, labels, loc="lower left", marker=marker, bbox_to_anchor=(0, 1), ncols=len(colors),
               columnspacing=1.0, handlelength=0.8, handleheight=0.8, borderaxespad=0.1, **kw)


def subject_markers(n):
    m = ["o", "s", "^", "D", "v", "P", "X", "<", ">", "p"]
    return [m[i % len(m)] for i in range(n)]


def fmt(v, nd=2, sign=False):
    return format(v, f"{'+' if sign else ''}.{nd}f").replace("-", "−")
