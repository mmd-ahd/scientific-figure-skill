"""Overview ("hero") elements built from real stimuli, activations and recordings rather than icons."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from matplotlib.transforms import Affine2D

from . import color as C
from . import stats as ST
from ._util import as_colors, bg, bare, fs, ink, key, muted


def feature_stack(ax, maps, xy, size=10.0, n=5, depth=2.2, shear=0.35, squeeze=0.45, cmap="cmc.lapaz", ec=None,
                  label=None, sublabel=None):
    """Isometric stack of *real* activation maps (or images) on a schematic.canvas (mm units).

    maps: (k, H, W) activations, or a list with RGB images; the first n are drawn, scaled together so
    the maps stay comparable. xy: lower-left corner. Returns {'left', 'right', 'top', 'bottom'} anchor
    points for schematic.arrow()."""
    from .neuro import _cm
    maps = [np.asarray(m, float) if np.ndim(m) == 2 else np.asarray(m) for m in list(maps)[:n]]
    two = [m for m in maps if m.ndim == 2]
    lo, hi = (min(m.min() for m in two), max(m.max() for m in two)) if two else (0, 1)
    x, y = xy
    w, h = size * squeeze, size
    ec = ec or bg(ax)
    lims = ax.get_xlim(), ax.get_ylim()
    for i, m in enumerate(maps):
        ox = x + i * depth
        tr = Affine2D().scale(w, h).skew_deg(0, np.degrees(np.arctan(shear * h / w * squeeze))).translate(ox, y) + ax.transData
        im = ax.imshow(m, extent=(0, 1, 0, 1), transform=tr, cmap=_cm(cmap) if m.ndim == 2 else None, vmin=lo, vmax=hi,
                       zorder=3 + i * 0.02, interpolation="nearest", aspect="auto", clip_on=False)
        im._sciplot_decor = True
        ax.add_patch(Rectangle((0, 0), 1, 1, transform=tr, fc="none", ec=ec, lw=0.6, zorder=3.01 + i * 0.02))
    ax.set_xlim(lims[0]), ax.set_ylim(lims[1])
    ax.set_aspect("equal", adjustable="box")
    rise = shear * h * squeeze
    X1 = x + (len(maps) - 1) * depth + w
    if label:
        ax.text((x + X1) / 2, y - 1.4, label, ha="center", va="top", fontsize=fs(1.05), color=ink(), weight="medium")
    if sublabel:
        ax.text((x + X1) / 2, y - 1.4 - fs(1.05) * 0.45, sublabel, ha="center", va="top", fontsize=fs(), color=muted(0.65))
    return dict(left=(x - 0.8, y + h / 2), right=(X1 + 0.8, y + h / 2 + rise), top=((x + X1) / 2, y + h + rise + 0.8),
                bottom=((x + X1) / 2, y - 0.8))


def filmstrip(ax, images, times=None, spans=None, ec=None, height=1.0, unit=None, gap=0.0):
    """Stimulus frames placed on a time axis, to sit above a raster or a time course that shares x.
    times: onset of each frame; spans: duration. Frames are squeezed to the slot, keeping their aspect."""
    times = np.arange(len(images), dtype=float) if times is None else np.asarray(times, float)
    d = np.min(np.diff(times)) if spans is None and len(times) > 1 else (spans or 1.0)
    shared = len(ax.get_shared_x_axes().get_siblings(ax)) > 1
    ax.set_yticks([])                        # keep x ticks alone: they belong to the shared axis below
    ax.tick_params(axis="x", bottom=False, labelbottom=False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.figure.canvas.draw()                  # frame aspect needs the final panel size: call this last
    bb = ax.get_window_extent()
    xl = ax.get_xlim() if shared else (times[0], times[-1] + d)
    asp = np.asarray(images[0]).shape[0] / np.asarray(images[0]).shape[1]
    w = d * (1 - gap)
    hfrac = min(w / (xl[1] - xl[0]) * bb.width * asp / bb.height, 1.0) * height
    w = min(w, hfrac * bb.height / asp / bb.width * (xl[1] - xl[0]))
    for im, t in zip(images, times):
        im = np.asarray(im)
        x = t + (d - w) / 2
        lim = dict(cmap="gray", vmin=0, vmax=255 if im.dtype == np.uint8 else 1) if im.ndim == 2 else {}
        h = ax.imshow(im, extent=(x, x + w, 0, hfrac), aspect="auto", interpolation="antialiased", **lim)
        h._sciplot_decor = True
        if ec:
            ax.add_patch(Rectangle((x, 0), w, hfrac, fc="none", ec=ec, lw=0.6))
    ax.set(xlim=xl, ylim=(0, 1))
    return ax


def raster_with_stimuli(ax_film, ax_raster, A, t, images, onsets, dur, trace=None, ax_trace=None, sort="peak",
                        cmap="gray_r", ylabel="Neurons", bin_neurons=None, colorbar="Activity (z)"):
    """Sorted population raster under the stimuli that drove it, with pale trial bands (cf. Rastermap,
    MICrONS). A: (neurons, time). sort: 'peak', None, or an order such as Rastermap's isort.
    bin_neurons: average k neighbouring rows when rows outnumber pixels (say so in the caption)."""
    from .annotate import slim_colorbar
    from .neuro import _cm
    A, t = np.asarray(A, float), np.asarray(t, float)
    A = A[np.argsort(np.argmax(A, 1))] if isinstance(sort, str) else A if sort is None else A[np.asarray(sort)]
    n_all = len(A)
    if bin_neurons:
        k = n_all // bin_neurons * bin_neurons
        A = A[:k].reshape(-1, bin_neurons, A.shape[1]).mean(1)
    h = np.median(np.diff(t)) / 2
    im = ax_raster.imshow(A, aspect="auto", cmap=_cm(cmap), vmin=np.percentile(A, 2), vmax=np.percentile(A, 99.5),
                          extent=(t[0] - h, t[-1] + h, n_all, 0), interpolation="nearest", rasterized=True)
    if colorbar:
        slim_colorbar(ax_raster.figure, im, ax_raster, label=colorbar, width=0.015, pad=0.015, length=0.5)
    ax_raster.set(xlim=(t[0], t[-1]), ylabel=ylabel, xlabel="Time (s)")
    ax_raster.set_yticks([0, n_all], ["1", f"{n_all:,}"])
    ax_film.sharex(ax_raster)
    for x in onsets:
        ax_raster.axvline(x, color=muted(0.45), lw=0.4, ls=(0, (2, 2)))
    if trace is not None and ax_trace is not None:
        ax_trace.sharex(ax_raster)
        ax_trace.plot(t, trace, color=ink(), lw=0.7)
        ax_trace.set_axis_off()
    filmstrip(ax_film, images, onsets, spans=dur)
    return im


def density_embedding(ax, Z, c=None, colors=None, cmap="cmc.batlow", images=None, n_thumbs=24, thumb=0.085, X=None,
                      k=15, bins=220, labels=("UMAP 1", "UMAP 2"), colorbar=None):
    """Large 2-D embedding without overplotting: points are aggregated on a pixel grid, opacity = local
    count (log), colour = mean of c or the majority category.

    images: one per point; thumbnails are placed at medoids of evenly spread cells (a fixed rule, not a
    hand-picked choice). X: the high-dimensional data; if given, the share of preserved neighbours is
    printed. UMAP/t-SNE distances and cluster sizes are not interpretable."""
    from .annotate import slim_colorbar
    from .neuro import _cm, axis_arrows
    Z = np.asarray(Z, float)
    lo, hi = Z.min(0), Z.max(0)
    r = (hi - lo).max() * 0.54
    mid = (lo + hi) / 2
    ext = (mid[0] - r, mid[0] + r, mid[1] - r, mid[1] + r)
    ix = np.clip(((Z[:, 0] - ext[0]) / (2 * r) * bins).astype(int), 0, bins - 1)
    iy = np.clip(((Z[:, 1] - ext[2]) / (2 * r) * bins).astype(int), 0, bins - 1)
    flat = iy * bins + ix
    N = np.bincount(flat, minlength=bins * bins).astype(float)
    cat = c is not None and np.asarray(c).dtype.kind in "OUSib"
    legend = None
    if c is None:
        rgb = np.tile(C.to_rgb(ink()), (bins * bins, 1))
    elif cat:
        names = list(dict.fromkeys(np.asarray(c).tolist()))
        legend = as_colors(colors, names)
        cnt = np.stack([np.bincount(flat, weights=(np.asarray(c) == q).astype(float), minlength=bins * bins) for q in names])
        rgb = np.array([C.to_rgb(legend[q]) for q in names])[cnt.argmax(0)]
    else:
        c = np.asarray(c, float)
        mean = np.bincount(flat, weights=c, minlength=bins * bins) / np.maximum(N, 1)
        vmin, vmax = np.percentile(c, [1, 99])
        sm = mpl.cm.ScalarMappable(mpl.colors.Normalize(vmin, vmax), _cm(cmap))
        rgb = sm.to_rgba(mean)[:, :3]
        if colorbar:
            slim_colorbar(ax.figure, sm, ax, label=colorbar)
    a = np.where(N > 0, 0.35 + 0.65 * np.log1p(N) / np.log1p(np.percentile(N[N > 0], 99)), 0).clip(0, 1)
    ax.imshow(np.c_[rgb, a].reshape(bins, bins, 4), extent=ext, origin="lower", interpolation="nearest", rasterized=True)
    if images is not None:
        g = int(np.ceil(np.sqrt(n_thumbs * 1.7)))
        cell = (np.clip(((Z[:, 1] - ext[2]) / (2 * r) * g).astype(int), 0, g - 1) * g
                + np.clip(((Z[:, 0] - ext[0]) / (2 * r) * g).astype(int), 0, g - 1))
        cnt = np.bincount(cell, minlength=g * g)
        h = thumb * r
        for q in np.argsort(-cnt)[:n_thumbs]:
            m = np.where(cell == q)[0]
            if not len(m):
                continue
            i = m[np.argmin(((Z[m] - np.median(Z[m], 0)) ** 2).sum(1))]
            im = np.asarray(images[i])
            H = ax.imshow(im, extent=(Z[i, 0] - h, Z[i, 0] + h, Z[i, 1] - h, Z[i, 1] + h), zorder=4,
                          cmap="gray" if im.ndim == 2 else None, interpolation="antialiased")
            H._sciplot_decor = True
            ax.add_patch(Rectangle((Z[i, 0] - h, Z[i, 1] - h), 2 * h, 2 * h, fc="none", ec=bg(ax), lw=0.8, zorder=5))
    ax.set(xlim=ext[:2], ylim=ext[2:])
    ax.set_aspect("equal")
    bare(ax)
    axis_arrows(ax, *labels)
    if legend:
        key(ax, legend, marker="o", loc="upper left", bbox_to_anchor=(0, 1))
    if X is not None:
        s = ST.neighbour_preservation(X, Z, k)
        ax.text(1, 0, f"{100 * s:.0f}% of {k} nearest\nneighbours kept", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=fs(), color=muted(0.65), linespacing=1.1)
    return ax


def topographic_sheet(ax, values, extent_mm=None, cmap="cmc.vik", vlim=None, contour=None, label=None, scale_mm=None,
                      categories=None, colors=None, title=None):
    """Unit preferences on a (simulated) cortical sheet; draw model and brain with identical settings
    (cf. TDANN, All-TNN). values: (H, W) selectivity, or integer categories with `categories` names.
    extent_mm: (width, height) of the sheet, enabling a scale bar of scale_mm. contour: level outlined."""
    from .annotate import slim_colorbar
    from .neuro import _cm
    V = np.asarray(values)
    ext = (0, extent_mm[0], 0, extent_mm[1]) if extent_mm else (0, V.shape[1], 0, V.shape[0])
    if categories is not None:
        cols = as_colors(colors, categories)
        lut = np.array([C.to_rgb(cols[k]) for k in categories])
        ax.imshow(lut[V.astype(int)], extent=ext, origin="lower", interpolation="nearest", rasterized=True)
        key(ax, cols, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncols=min(len(cols), 3), marker="s")
    else:
        lim = vlim or np.nanpercentile(np.abs(V), 99)
        im = ax.imshow(V, extent=ext, origin="lower", cmap=_cm(cmap), vmin=-lim, vmax=lim, interpolation="nearest",
                       rasterized=True)
        slim_colorbar(ax.figure, im, ax, label=label, ticks=[-lim, 0, lim], format=lambda v, _: f"{v:.2g}".replace("-", "−"))
        if contour is not None:
            from scipy.ndimage import gaussian_filter
            ax.contour(gaussian_filter(V.astype(float), 1.0), levels=[contour], extent=ext, colors=[ink()], linewidths=0.6)
    bare(ax)
    ax.set_aspect("equal")
    if scale_mm:
        y = -0.05 * ext[3]
        ax.plot([0, scale_mm], [y, y], color=ink(), lw=1.0, solid_capstyle="butt", clip_on=False)
        ax.text(scale_mm / 2, y * 1.6, f"{scale_mm:g} mm", ha="center", va="top", fontsize=fs(), color=ink())
        ax.set(xlim=ext[:2], ylim=ext[2:])
    if title:
        ax.set_title(title)
    return ax


def circuit_graph(ax, nodes, edges, colors=None, width=13.0, height=5.0, radius=1.0):
    """Feature or pathway circuit on a schematic.canvas (mm): labelled nodes, arrows for excitation,
    T-bars for inhibition, line width = strength (cf. attribution graphs).

    nodes: {id: dict(xy=(x, y), text=..., group=..., value=None)} (xy = centre; value 0–1 fills a bar).
    edges: [(from, to, weight)], sign = excitatory/inhibitory."""
    groups = list(dict.fromkeys(n.get("group", "") for n in nodes.values()))
    cols = as_colors(colors, groups)
    box = {}
    for k, d in nodes.items():
        c = cols[d.get("group", "")]
        x, y = d["xy"]
        w, h = d.get("w", width), d.get("h", height)
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                    fc=C.lighten(c, 0.84, bg(ax)), ec=c, lw=0.7, zorder=3))
        ax.text(x, y + (0.5 if d.get("value") is not None else 0), d.get("text", k), ha="center", va="center",
                fontsize=fs(), color=ink(), zorder=5)
        if d.get("value") is not None:
            bw = w - 2 * radius
            ax.add_patch(Rectangle((x - bw / 2, y - h / 2 + 0.55), bw, 0.5, fc=muted(0.12), ec="none", zorder=4))
            ax.add_patch(Rectangle((x - bw / 2, y - h / 2 + 0.55), bw * d["value"], 0.5, fc=c, ec="none", zorder=4.1))
        box[k] = (x, y, w, h)
    mx = max(abs(e[2]) for e in edges) or 1
    for a, b, w in edges:
        (x0, y0, w0, h0), (x1, y1, w1, h1) = box[a], box[b]
        if abs(y1 - y0) > (h0 + h1) / 2:
            s = np.sign(y1 - y0)
            p, q = (x0, y0 + s * (h0 / 2 + 0.3)), (x1, y1 - s * (h1 / 2 + 0.7))
        else:
            s = np.sign(x1 - x0) or 1
            p, q = (x0 + s * (w0 / 2 + 0.3), y0), (x1 - s * (w1 / 2 + 0.7), y1)
        lw = 0.5 + 0.5 * abs(w) / mx
        style = "-|>,head_length=1.9,head_width=1.0" if w > 0 else "|-|,widthA=0,widthB=1.3"
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=1, lw=lw, shrinkA=0, shrinkB=0, zorder=2,
                                     color=muted(0.7) if w > 0 else "#B5402F"))
    return box


class paper_colors(dict):
    """One colour dictionary for a whole paper, stored next to the figures:

        PC = hero.paper_colors("figures/colors.json", vision="#7B1E3A", word="#1F3B6E")
        ax.plot(t, y, color=PC["vision"])

    The first call writes the file; later scripts load it. Redefining a stored colour raises an error
    unless update=True, so a condition cannot silently change colour between figures."""

    def __init__(self, path, update=False, **colors):
        p = Path(path)
        old = json.loads(p.read_text()) if p.exists() else {}
        new = {k: C.to_hex(C.to_rgb(v)) for k, v in colors.items()}
        clash = {k: (old[k], v) for k, v in new.items() if k in old and old[k].lower() != v.lower()}
        if clash and not update:
            raise ValueError(f"colours already fixed for this paper: {clash}; pass update=True to change them everywhere")
        super().__init__({**old, **new})
        self.path = p
        if dict(self) != old:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(self, indent=1) + "\n")

    def __missing__(self, k):
        raise KeyError(f"{k!r} has no colour in {self.path}; defined: {sorted(self)}")

    def report(self):
        """Colour-vision report for the whole set."""
        from .check import palette_report
        return palette_report(list(self.values()))
