"""EEG/MEG sensor panels: head insets that say which sensors a curve comes from, and topomap strips.
Both take an mne.Info and plain arrays."""
from __future__ import annotations

import numpy as np

from ._util import fs, ink, muted


def _thin_outline(ax, lw=0.5):
    for ln in ax.lines:
        if ln.get_marker() in (None, "None", ""):
            ln.set_linewidth(lw)
        ln.set_clip_on(False)


def head_inset(ax, info, picks, loc=(0.76, 0.78, 0.24, 0.3), color=None, ms=1.8):
    """Small head with the used sensors filled. picks: channel names or indices.
    loc: axes-fraction bounds of the inset, or an Axes to draw into. State the selection rule in the
    caption."""
    import mne
    a = loc if hasattr(loc, "plot") else ax.inset_axes(loc)
    names = list(info["ch_names"])
    idx = [names.index(p) if isinstance(p, str) else int(p) for p in picks]
    mask = np.zeros(len(names), bool)
    mask[idx] = True
    color = color or ink()
    mne.viz.plot_topomap(np.zeros(len(names)), info, axes=a, cmap="Greys", vlim=(-1, 1), show=False, mask=mask,
                         contours=0, sensors=True, outlines="head", sphere="auto",
                         mask_params=dict(marker="o", markerfacecolor=color, markeredgecolor=color, markersize=ms,
                                          linewidth=0))
    for im in list(a.images):
        im.remove()                          # only the layout is wanted, not a map of zeros
    _thin_outline(a)
    for pc in a.collections:
        pc.set_sizes([0.6]), pc.set_facecolor(muted(0.35)), pc.set_edgecolor("none"), pc.set_clip_on(False)
    return a


def topomap_strip(axes, values, info, windows, sig=None, vlim=None, cmap="cmc.vik", row_labels=None,
                  row_colors=None, counts=True, label=None, unit="ms", note=True, sphere="auto"):
    """Rows of topographies over time with significant sensors marked, one colour scale for all.

    axes: (n_rows, n_windows) array of axes. values: (n_rows, n_sensors, n_windows). sig: same shape,
    boolean. windows: [(start, stop), ...]. counts writes the number of significant sensors under each
    head. note=False leaves out the shared label under the strip (put it in the caption). Marked sensors describe where a cluster was strongest; they do not localise a source."""
    import mne
    from .layout import compare
    from .neuro import _cm
    A = np.atleast_2d(axes)
    V = np.asarray(values, float)
    if V.ndim == 2:
        V, sig = V[None], None if sig is None else np.asarray(sig)[None]
    if V.shape != (A.shape[0], len(info["ch_names"]), A.shape[1]):
        raise ValueError(f"values {V.shape} do not match axes {A.shape} and {len(info['ch_names'])} sensors")
    lim = vlim or float(np.nanpercentile(np.abs(V), 99))
    im = None
    for i in range(A.shape[0]):
        for j in range(A.shape[1]):
            a = A[i, j]
            m = None if sig is None else np.asarray(sig[i], bool)[:, j]
            im, _ = mne.viz.plot_topomap(V[i, :, j], info, axes=a, vlim=(-lim, lim), cmap=_cm(cmap), show=False,
                                         # an empty mask makes MNE add an empty line that wrecks constrained layout
                                         mask=m if m is not None and m.any() else None, sensors=False, contours=0, outlines="head", extrapolate="head",
                                         sphere=sphere,
                                         mask_params=dict(marker="o", markerfacecolor=ink(), markeredgecolor="white",
                                                          markeredgewidth=0.25, markersize=1.6, linewidth=0))
            im.set_rasterized(True)
            _thin_outline(a)
            if i == 0:
                w = windows[j]
                a.set_title(f"{w[0]:g}–{w[1]:g}" if np.ndim(w) else f"{w:g}", fontsize=fs(), pad=2, loc="center")
            if counts and m is not None:
                a.text(0.5, -0.03, f"{int(m.sum())}", transform=a.transAxes, ha="center", va="top", fontsize=fs(),
                       color=ink() if m.any() else muted(0.6))
        if row_labels:
            c = row_colors[i] if row_colors else None
            a = A[i, 0]
            a.text(-0.16 if c is None else -0.24, 0.5, row_labels[i], transform=a.transAxes, ha="right", va="center",
                   fontsize=fs(1.05), color=ink(), weight="medium")
            if c is not None:                # keyline in the condition colour next to black text
                a.plot([-0.13, -0.13], [0.15, 0.85], transform=a.transAxes, color=c, lw=1.0, clip_on=False,
                       solid_capstyle="butt")
    fig = A[0, 0].figure
    cb = fig.colorbar(im, ax=list(A.flat), shrink=0.7, aspect=16, pad=0.01, ticks=[-lim, 0, lim],
                      format=lambda v, _: f"{v:.2g}".replace("-", "−"))
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=1.5, width=0.4)
    if label:
        cb.set_label(label, labelpad=2)
    txt = f"Time window ({unit})" + (f"; numbers = significant sensors of {len(info['ch_names'])}"
                                      if counts and sig is not None else "")
    if note:
        fig.supxlabel(txt, fontsize=fs(1.05))
    compare(list(A.flat))
    return im
