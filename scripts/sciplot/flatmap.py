"""Cortical flatmap colormaps + helpers (pycortex / nilearn / matplotlib).

The five maps (see references/flatmap-colormaps.md for design and measurements):

    flat.magma    positive magnitude   R², noise ceiling, accuracy, |t|      purple → magenta → orange → pale gold
    flat.roybig   signed, dark centre  t/z contrasts, Δ, correlation         cyan ← blue ← black → red → yellow
    flat.angle    cyclic               pRF polar angle, phase, orientation   red → gold → teal → blue → violet
    flat.aurora   ordinal              eccentricity, gradients, DNN layer    indigo → teal → green → gold
    flat.pref2d   2-D                  preference (hue) × strength (opacity) rgba2d() + legend2d()/legend_wheel()

Registered with matplotlib on import as 'flat.<name>', 'flat.<name>_r', plus transparent-threshold
variants 'flat.magma.a' / 'flat.roybig.a', and 'hcp.roy_big_bl' / 'hcp.psych_fixed'. So pycortex works
by name:  cortex.Vertex(r2, "fsaverage", cmap="flat.magma", vmin=0, vmax=.5).

    from sciplot import flatmap as F
    fig, ax = sp.figure("nature", "double", height_mm=50, mosaic="AB")
    im = F.quickflat(ax["A"], r2, "S1", cmap="flat.magma", vmin=0, vmax=.6, threshold=.1)
    F.colorbar(fig, im, ax["A"], "Prediction R²")
    rgba = F.rgba2d(angle_norm, r2, cmap="flat.angle", smin=.05, smax=.4)
    F.quickflat(ax["B"], rgba, "S1"); F.legend_wheel(ax["B"].inset_axes([.82, .62, .18, .36]))
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib.colors import ListedColormap, Normalize

from . import color as C
from .palettes import all_palettes, cmap as _cmap

MAPS = ("flat.magma", "flat.roybig", "flat.angle", "flat.aurora")
KIND = {"flat.magma": "seq", "flat.roybig": "div", "flat.angle": "cyc", "flat.aurora": "seq"}
#: curvature greys (sRGB) per theme, used by quickflat() and measure()
CURVATURE = {"dark": dict(brightness=0.30, contrast=0.16),
             "mid": dict(brightness=0.46, contrast=0.20),
             "light": dict(brightness=0.70, contrast=0.16)}
ROI_COLOR = {"dark": "#F2F2F2", "mid": "#FFFFFF", "light": "#1A1A1A"}


def _fs(key="xtick.labelsize"):
    from matplotlib.font_manager import FontProperties
    return FontProperties(size=mpl.rcParams[key]).get_size_in_points()


# ------------------------------------------------------------------ colormaps

def with_alpha(cmap="flat.magma", thr=0.25, kind=None, floor=0.0, gamma=2.0, name=None):
    """Transparent-threshold colormap (Taylor et al. 2023, 'highlight, don't hide').
    Opacity rises from `floor` to 1 as the value approaches `thr`, opaque beyond.
    `thr` is in colormap units [0, 1]: for 'seq' the fraction of the range, for 'div' the fraction
    of the half-range (|x| from the centre). Use `thr_from(...)` to convert from data units."""
    cm = _cmap(cmap) if isinstance(cmap, str) else cmap
    nm = name or (cm.name + ".a")
    kind = kind or KIND.get(getattr(cm, "name", ""), "seq")
    x = np.linspace(0, 1, 256)
    rgba = cm(x)
    u = np.abs(2 * x - 1) if kind == "div" else x
    a = np.clip(u / max(thr, 1e-9), 0, 1) ** gamma
    rgba[:, 3] = floor + (1 - floor) * a
    return ListedColormap(rgba, name=nm)


def thr_from(threshold, vmin, vmax, kind="seq"):
    """Data-unit threshold -> colormap-unit thr for with_alpha()."""
    if kind == "div":
        return float(abs(threshold) / max(abs(vmin), abs(vmax)))
    return float((threshold - vmin) / (vmax - vmin))


def register(force=False):
    """Register flat.* (+ _r, + .a) and hcp.* with matplotlib (idempotent; runs on import)."""
    names = [k for k, v in all_palettes().items() if v.get("family") == "flatmap"]
    for nm in names:
        for key, cm in ((nm, _cmap(nm)), (nm + "_r", _cmap(nm).reversed())):
            if force or key not in mpl.colormaps:
                mpl.colormaps.register(cm, name=key, force=True)
    for nm in ("flat.magma", "flat.roybig"):
        key = nm + ".a"
        if nm in names and (force or key not in mpl.colormaps):
            mpl.colormaps.register(with_alpha(nm, 0.25, KIND[nm], gamma=1.5), name=key, force=True)


def get(name):
    """Colormap object (registered names, bank names, or any matplotlib name)."""
    register()
    return mpl.colormaps[name] if name in mpl.colormaps else _cmap(name)


def angle_norm(theta, degrees=True, zero=90.0, hemifield=False, span=0.8):
    """Polar angle -> [0, 1) for flat.angle (theta counter-clockwise from the right horizontal meridian,
    as pRF fits report it; `zero`=90 puts the upper vertical meridian, UVM, at the map's start = red).

    hemifield=False: full 360° -> full cycle, clockwise: UVM red, right HM gold, LVM teal, left HM blue.
    hemifield=True : angular distance from the UVM, 0..180° (each hemisphere's contralateral field,
                     both hemispheres coloured alike) -> [0, span]. span < 1 keeps UVM and LVM different
                     colours (span=1 would make both red); 0.8 gives UVM red, HM teal, LVM violet."""
    th = np.asarray(theta, float)
    if not degrees:
        th = np.degrees(th)
    d = np.mod(zero - th, 360.0)                  # clockwise distance from the UVM
    if hemifield:
        return np.minimum(d, 360.0 - d) / 180.0 * span
    return d / 360.0


def cat_colors(n, cmap="flat.angle", offset=0.0):
    """n category colours sampled at equal spacing from a cyclic map (default flat.angle): they share
    lightness/chroma with the other flat.* maps and read clearly over curvature."""
    cm = get(cmap)
    return [C.to_hex(cm((offset + i / n) % 1.0)[:3]) for i in range(n)]


def rgba2d(pref, strength, cmap="flat.angle", colors=None, pmin=None, pmax=None, smin=None, smax=None,
           mode="alpha", gamma=1.0, floor=0.0, bg="#5C5C5C"):
    """flat.pref2d — colour by `pref`, opacity (or fade-to-grey) by `strength` (R², t, ...).
    pref: continuous values (mapped through `cmap` with pmin/pmax; cyclic data already in [0,1]) or
    integer categories (with `colors`, or cat_colors()). Returns an (..., 4) float RGBA array that
    quickflat() draws directly; NaN pref/strength -> fully transparent.
    mode='alpha' (opacity, the curvature shows through), 'fade' (opaque mix toward `bg`, e.g. for
    renderers without alpha)."""
    is_cat = colors is not None or np.issubdtype(np.asarray(pref).dtype, np.integer)
    pref = np.asarray(pref, float)
    s = np.asarray(strength, float)
    if is_cat:
        k = np.nan_to_num(pref, nan=0).astype(int)
        cols = colors or cat_colors(int(k.max()) + 1)
        lut = np.array([C.to_rgb(c) for c in cols])
        rgb = lut[np.clip(k, 0, len(lut) - 1)]
    else:
        lo = np.nanmin(pref) if pmin is None else pmin
        hi = np.nanmax(pref) if pmax is None else pmax
        rgb = get(cmap)(np.clip((pref - lo) / (hi - lo), 0, 1))[..., :3]
    lo = np.nanmin(s) if smin is None else smin
    hi = np.nanmax(s) if smax is None else smax
    a = floor + (1 - floor) * np.clip((s - lo) / (hi - lo), 0, 1) ** gamma
    bad = ~np.isfinite(pref) | ~np.isfinite(s)
    if mode == "fade":
        rgb = rgb * a[..., None] + np.asarray(C.to_rgb(bg)) * (1 - a[..., None])
        a = np.ones_like(a)
    out = np.concatenate([rgb, a[..., None]], -1)
    out[bad] = 0
    return out


# ------------------------------------------------------------------ legends / colorbars

def _checker(ax, extent, theme="mid", ny=8, nx=8):
    g = CURVATURE[theme]
    lo, hi = g["brightness"] - g["contrast"] / 2, g["brightness"] + g["contrast"] / 2
    yy, xx = np.mgrid[0:ny, 0:nx]
    im = ax.imshow(np.where((xx + yy) % 2, lo, hi), cmap="gray", vmin=0, vmax=1, extent=extent,
                   interpolation="nearest", aspect="auto", zorder=0)
    im._sciplot_decor = True


def legend2d(ax, cmap="flat.angle", colors=None, labels=None, pref_label="Preference",
             strength_label="Strength", strength_ticks=None, n=128, theme="mid", mode="alpha"):
    """2-D key for rgba2d() drawn over a curvature-grey checker (so it reads like the flatmap).
    Continuous preference: x = preference, y = strength. Categories (`colors`): one row per category
    (labelled on the left), x = strength."""
    S = np.linspace(0, 1, n)
    if colors is not None:
        k = len(colors)
        P = np.arange(k)[:, None].repeat(n, 1)
        rgba = rgba2d(P, S[None, :].repeat(k, 0), colors=colors, smin=0, smax=1, mode=mode)
        _checker(ax, (0, 1, 0, k), theme, ny=2 * k, nx=8)
        ax.imshow(rgba, extent=(0, 1, 0, k), aspect="auto", interpolation="nearest", zorder=1)
        ax.set_ylim(0, k)
        ax.set_yticks(k - 0.5 - np.arange(k), labels or [str(i) for i in range(k)])
        ax.set_xticks([0, 1], strength_ticks or ["low", "high"])
        ax.set_xlabel(strength_label, labelpad=1)
        if pref_label:
            ax.set_ylabel(pref_label, labelpad=1)
        for i in range(1, k):
            ax.axhline(i, color="white", lw=0.6, zorder=2)
    else:
        P = np.linspace(0, 1, n)
        rgba = rgba2d(P[None, :].repeat(n, 0), S[:, None].repeat(n, 1), cmap=cmap, pmin=0, pmax=1,
                      smin=0, smax=1, mode=mode)
        _checker(ax, (0, 1, 0, 1), theme)
        ax.imshow(rgba, origin="lower", extent=(0, 1, 0, 1), aspect="auto", interpolation="nearest", zorder=1)
        ax.set_ylim(0, 1)
        ax.set_xticks([0, 1], labels or ["min", "max"])
        ax.set_yticks([0, 1], strength_ticks) if strength_ticks else ax.set_yticks([])
        ax.set_xlabel(pref_label, labelpad=1)
        ax.set_ylabel(strength_label, labelpad=1)
    ax.set_xlim(0, 1)
    ax.tick_params(length=0, pad=1.5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    return ax


def legend_wheel(ax, cmap="flat.angle", hemifield=None, zero=90.0, span=0.8, strength=True, labels=True,
                 theme="mid", res=256, fontsize=None, color=None):
    """Visual-field colour wheel for polar-angle maps (pass any Axes; it is drawn in data coords).
    hemifield: None (full 360° cycle), 'both' (mirrored halves, as angle_norm(hemifield=True)),
    'left' / 'right' (that half disc only). strength=True fades centre->rim like an R² ramp."""
    yy, xx = np.mgrid[-1:1:res * 1j, -1:1:res * 1j]
    r = np.hypot(xx, yy)
    th = np.degrees(np.arctan2(yy, xx))
    v = angle_norm(th, zero=zero, hemifield=hemifield is not None, span=span)
    a = np.clip(r * 1.6, 0, 1) if strength else np.ones_like(r)
    rgba = get(cmap)(v)
    rgba[..., 3] = np.where(r <= 1, a, 0)
    if hemifield == "left":
        rgba[xx > 0, 3] = 0
    elif hemifield == "right":
        rgba[xx < 0, 3] = 0
    ax.imshow(rgba, extent=(-1, 1, -1, 1), origin="lower", interpolation="bilinear", zorder=2)
    t = np.linspace(0, 2 * np.pi, 361)
    ink = color or mpl.rcParams["text.color"]
    ax.plot(np.cos(t), np.sin(t), lw=0.4, color=ink, alpha=0.5, zorder=3)
    ax.plot([-1, 1], [0, 0], lw=0.3, color=ink, alpha=0.35, zorder=3)
    ax.plot([0, 0], [-1, 1], lw=0.3, color=ink, alpha=0.35, zorder=3)
    if labels:
        fs = fontsize or _fs()
        ax.text(0, 1.08, "UVM", ha="center", va="bottom", fontsize=fs, color=ink)
        ax.text(0, -1.08, "LVM", ha="center", va="top", fontsize=fs, color=ink)
        if hemifield != "right":
            ax.text(-1.08, 0, "HM", ha="right", va="center", fontsize=fs, color=ink)
        if hemifield != "left":
            ax.text(1.08, 0, "HM", ha="left", va="center", fontsize=fs, color=ink)
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.35, 1.35)
    ax.set_aspect("equal")
    ax.set_axis_off()
    return ax


def colorbar(fig, mappable, ax, label=None, loc="bottom", length=0.36, width=0.035, ticks=None,
             theme="mid", **kw):
    """Slim colorbar for a flatmap panel (bottom-centre by default, under the medial wall gap).
    Draws the curvature checker behind transparent-threshold maps so the fade is visible."""
    if loc == "bottom":
        cax = ax.inset_axes([(1 - length) / 2, -0.02 - width, length, width])
        orient = "horizontal"
    elif loc == "right":
        cax = ax.inset_axes([1.01, (1 - length) / 2, width * 0.6, length])
        orient = "vertical"
    else:  # 'inside' — lower centre, over the flatmap's empty middle
        cax = ax.inset_axes([(1 - length) / 2, 0.04, length, width])
        orient = "horizontal"
    cm = mappable.get_cmap()
    cb = fig.colorbar(mappable, cax=cax, orientation=orient, ticks=ticks, **kw)
    if cm(0.0)[3] < 1 or cm(0.5)[3] < 1:      # transparent part: show it over curvature greys
        xl, yl = cax.get_xlim(), cax.get_ylim()
        _checker(cax, (*xl, *yl), theme, *((2, 24) if orient == "horizontal" else (24, 2)))
        cax.set_xlim(xl)
        cax.set_ylim(yl)
        if cb.solids is not None:
            cb.solids.set_zorder(1)
    cb.outline.set_visible(False)
    cax.tick_params(length=1.5, width=0.4, pad=1.2)
    if label:
        cb.set_label(label, labelpad=1.5)
    if orient == "horizontal":
        cax.xaxis.set_ticks_position("bottom")
    return cb


# ------------------------------------------------------------------ ROIs without Inkscape

_NUM = r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?"


def _parse_d(d):
    """Minimal SVG path parser (M/L/H/V/C/S/Q/Z, abs+rel) -> list of matplotlib Paths (y down)."""
    from matplotlib.path import Path as MPath
    toks = re.findall(r"[MmLlHhVvCcSsQqZz]|" + _NUM, d)
    paths, verts, codes = [], [], []
    i, cmd, cur, start, last_ctrl = 0, None, np.zeros(2), np.zeros(2), None

    def num(k):
        nonlocal i
        vals = np.array(toks[i:i + k], float)
        i += k
        return vals

    def flush():
        nonlocal verts, codes
        if len(verts) > 1:
            paths.append(MPath(np.array(verts), codes))
        verts, codes = [], []

    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                if verts:
                    verts.append(tuple(start))
                    codes.append(MPath.LINETO)
                cur = start.copy()
                flush()
                continue
        rel = cmd.islower()
        c = cmd.upper()
        base = cur if rel else np.zeros(2)
        if c == "M":
            flush()
            cur = base + num(2)
            start = cur.copy()
            verts, codes = [tuple(cur)], [MPath.MOVETO]
            cmd = "l" if rel else "L"
        elif c == "L":
            cur = base + num(2)
            verts.append(tuple(cur))
            codes.append(MPath.LINETO)
        elif c in "HV":
            v = num(1)[0]
            cur = cur.copy()
            k = 0 if c == "H" else 1
            cur[k] = (cur[k] if rel else 0) + v
            verts.append(tuple(cur))
            codes.append(MPath.LINETO)
        elif c == "C":
            p = num(6).reshape(3, 2) + base
            verts += [tuple(q) for q in p]
            codes += [MPath.CURVE4] * 3
            last_ctrl, cur = p[1], p[2]
        elif c == "S":
            p = num(4).reshape(2, 2) + base
            c1 = 2 * cur - last_ctrl if last_ctrl is not None else cur
            verts += [tuple(c1), tuple(p[0]), tuple(p[1])]
            codes += [MPath.CURVE4] * 3
            last_ctrl, cur = p[0], p[1]
        elif c == "Q":
            p = num(4).reshape(2, 2) + base
            verts += [tuple(p[0]), tuple(p[1])]
            codes += [MPath.CURVE3] * 2
            cur = p[1]
        else:
            i += 1
    flush()
    return paths


@lru_cache(None)
def roi_paths(subject, layer="rois"):
    """{roi_name: [Path, ...]} in SVG pixel coords, plus '_size': (W, H), from the subject's overlays.svg."""
    import cortex
    from lxml import etree
    svg = Path(cortex.database.default_filestore) / subject / "overlays.svg"
    tree = etree.parse(str(svg))
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg", "ink": "http://www.inkscape.org/namespaces/inkscape"}
    W, H = float(root.get("width")), float(root.get("height"))
    out = {"_size": (W, H)}
    grp = tree.xpath(f'//svg:g[@ink:label="{layer}"]', namespaces=ns)
    if not grp:
        return out
    for g in grp[0].iter("{http://www.w3.org/2000/svg}g"):
        name = g.get("{http://www.inkscape.org/namespaces/inkscape}label")
        if not name or name in (layer, "shapes"):
            continue
        ps = []
        for p in g.iter("{http://www.w3.org/2000/svg}path"):
            ps += _parse_d(p.get("d"))
        if ps:
            out[name] = ps
    return out


def _svg_to_data(ax, subject, layer="rois"):
    rp = roi_paths(subject, layer)
    W, H = rp["_size"]
    l, r, b, t = _flat_extent(ax)
    return rp, (lambda v: np.c_[l + (r - l) * v[:, 0] / W, t + (b - t) * v[:, 1] / H])


def _flat_extent(ax):
    ext = getattr(ax, "_sciplot_flat_extent", None)
    if ext is None:
        ext = ax.images[0].get_extent()
    return ext


def draw_rois(ax, subject, rois=None, color=None, lw=0.6, labels=False, fontsize=None, halo=True,
              theme="mid", alpha=0.95, layer="rois"):
    """ROI outlines (and optional labels) from the subject's overlays.svg, drawn as vector paths over a
    quickflat() panel. Needs no Inkscape. rois: list of names (default all)."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath
    import matplotlib.patheffects as pe
    rp, tf = _svg_to_data(ax, subject, layer)
    ink = color or ROI_COLOR[theme]
    fx = [pe.withStroke(linewidth=lw * 2.4, foreground="#00000055")] if halo and theme != "light" else None
    arts = []
    for name, paths in rp.items():
        if name == "_size" or (rois is not None and name not in rois):
            continue
        for p in paths:
            q = MPath(tf(p.vertices), p.codes)
            art = ax.add_patch(PathPatch(q, fc="none", ec=ink, lw=lw, alpha=alpha, zorder=20,
                                         path_effects=fx, capstyle="round", joinstyle="round"))
            arts.append(art)
            if labels:
                v = tf(p.vertices)
                txt = ax.text(*v.mean(0), name, ha="center", va="center", color=ink, zorder=21,
                              fontsize=fontsize or max(5.0, _fs() * 0.85))
                if halo:
                    txt.set_path_effects([pe.withStroke(linewidth=1.2, foreground="#00000080"
                                                        if theme != "light" else "#FFFFFFB0")])
    return arts


def flat_coords(subject):
    """(n_verts, 2) flatmap x, y of every vertex (left then right hemisphere) in the same coordinates
    as quickflat's image extent (pycortex nudges the hemispheres apart)."""
    import cortex
    pts, _ = cortex.db.get_surf(subject, "flat", merge=True, nudge=True)
    return np.asarray(pts)[:, :2]


def flat_extent(subject, height=1024):
    """(left, right, bottom, top) of quickflat images for `subject`."""
    from cortex.quickflat.utils import get_flatmask
    return tuple(get_flatmask(subject, height=height)[1])


def roi_centroids(subject, layer="rois"):
    """{(roi, k): (x, y)} centroids in flat_coords() units, k = 0 (left-most copy, usually the left
    hemisphere) or 1. Handy for synthetic data, annotations or seeding analyses."""
    rp = roi_paths(subject, layer)
    W, H = rp["_size"]
    l, r, b, t = flat_extent(subject)
    out = {}
    for name, paths in rp.items():
        if name == "_size":
            continue
        for k, p in enumerate(sorted(paths, key=lambda q: q.vertices[:, 0].mean())):
            v = p.vertices.mean(0)
            out[(name, k)] = (l + (r - l) * v[0] / W, t + (b - t) * v[1] / H)
    return out


# ------------------------------------------------------------------ rendering

def flat_image(values, subject, height=1024, sampler="nearest"):
    """Per-vertex (or volume) values -> (H, W) flatmap image (NaN outside cortex) and extent."""
    import cortex
    from cortex.quickflat.utils import make_flatmap_image
    v = np.asarray(values, float)
    if v.ndim == 2:                         # RGBA per vertex -> 4 images
        ims = [flat_image(v[:, k], subject, height, sampler)[0] for k in range(v.shape[1])]
        im, ext = np.stack(ims, -1), flat_image(v[:, 0], subject, height, sampler)[1]
        im[~np.isfinite(im[..., 0])] = 0
        return im, ext
    dv = cortex.Vertex(v, subject)
    im, ext = make_flatmap_image(dv, height=height, sampler=sampler)
    return im, ext


def quickflat(ax, values, subject, cmap="flat.magma", vmin=None, vmax=None, threshold=None,
              transparent=True, gamma=2.0, theme="mid", rois=True, roi_labels=False, roi_lw=0.5,
              roi_list=None, curvature=True, height=1024, outline=None, outline_color=None, zoom=None,
              rasterized=True):
    """One call: curvature + data + ROI outlines on a sciplot Axes, ready for a journal figure.

    values: per-vertex array (n_verts,), or (n_verts, 4) RGBA from rgba2d().
    threshold (data units): with transparent=True, opacity ramps (power `gamma`) up to it and is full
    beyond (transparent thresholding); with transparent=False, values below it are hidden (opaque
    thresholding — only when the paper's convention demands it). For 'div' maps |value| is used.
    outline: data-unit level(s) whose contour is drawn (e.g. the significance threshold).
    theme: curvature greys 'dark' | 'mid' | 'light' (see CURVATURE). zoom: (x0, x1, y0, y1) in
    fractions of the flatmap extent. Returns the data AxesImage (pass to colorbar())."""
    import cortex
    from cortex.quickflat import composite
    values = np.asarray(values, float)
    ax.set_axis_off()
    dv = cortex.Vertex(values if values.ndim == 1 else values[:, 0], subject)
    img, ext = flat_image(values, subject, height)
    ax._sciplot_flat_extent = tuple(ext)
    if curvature:
        g = CURVATURE[theme]
        composite.add_curvature(ax, dv, extents=ext, height=height, brightness=g["brightness"],
                                contrast=g["contrast"], threshold=True, smooth=None)
        for im_ in ax.images:
            im_.set_rasterized(rasterized)
            im_._sciplot_decor = True
    if values.ndim == 2:
        im = ax.imshow(img, extent=ext, interpolation="nearest", zorder=5, rasterized=rasterized)
    else:
        kind = (KIND.get(cmap) or all_palettes().get(cmap, {}).get("kind", "seq")) if isinstance(cmap, str) \
            else "seq"
        kind = "div" if kind == "div" else "seq"
        if vmax is None:
            vmax = float(np.nanpercentile(np.abs(img) if kind == "div" else img, 99))
        if vmin is None:
            vmin = -vmax if kind == "div" else float(np.nanmin(img))
        cm = get(cmap) if isinstance(cmap, str) else cmap
        if threshold is not None:
            if transparent:
                cm = with_alpha(cm, thr_from(threshold, vmin, vmax, kind), kind, gamma=gamma)
            else:
                cm = cm.copy()
                mask = (np.abs(img) if kind == "div" else img) < threshold
                img = np.where(mask, np.nan, img)
        cm = cm.copy()
        cm = cm.with_extremes(bad=(0, 0, 0, 0))
        im = ax.imshow(img, extent=ext, cmap=cm, norm=Normalize(vmin, vmax), interpolation="nearest",
                       zorder=5, rasterized=rasterized)
        if outline is not None:
            lv = np.atleast_1d(outline)
            src = np.abs(img) if kind == "div" else img
            ax.contour(np.nan_to_num(src, nan=np.nanmin(src) - 1), levels=lv, extent=ext, origin="upper", colors=outline_color or ROI_COLOR[theme], linewidths=0.45,
                       zorder=15)
    if rois:
        draw_rois(ax, subject, rois=roi_list, lw=roi_lw, labels=roi_labels, theme=theme)
    l, r, b, t = ext
    if zoom:
        x0, x1, y0, y1 = zoom
        ax.set_xlim(l + (r - l) * x0, l + (r - l) * x1)
        ax.set_ylim(b + (t - b) * y0, b + (t - b) * y1)
    else:
        ax.set_xlim(l, r)
        ax.set_ylim(b, t)
    ax.set_aspect("equal")
    return im


def quickflat_kwargs(theme="mid", **over):
    """kwargs for cortex.quickflat.make_figure matching quickflat()'s look (needs Inkscape for ROIs;
    pass with_rois=False and call draw_rois(ax, subject) afterwards if Inkscape is missing)."""
    g = CURVATURE[theme]
    kw = dict(with_curvature=True, curvature_brightness=g["brightness"], curvature_contrast=g["contrast"],
              curvature_threshold=True, with_rois=True, with_labels=False, with_sulci=False,
              with_colorbar=False, linewidth=1, linecolor=C.to_rgb(ROI_COLOR[theme]),
              roifill=(0, 0, 0, 0), dpi=300)
    kw.update(over)
    return kw


# ------------------------------------------------------------------ comparisons on the flatmap

def balance2d(a, b, colors=("#D9473F", "#3255A4"), amax=None, gamma=0.6, mid="#F1ECE4"):
    """Two-model map: hue = which of a / b is larger, opacity = how much either explains.
    a, b: per-vertex scores >= 0 (e.g. unique R² of two models; negatives count as 0). Vertices where
    both are large take the pale middle colour, where neither is, stay transparent.
    Returns RGBA for quickflat() or show_array(); add legend_balance() and, in the supplement, the two
    1-D maps, because two-way colour is hard to read precisely and the two hues merge in greyscale."""
    a, b = (np.clip(np.nan_to_num(np.asarray(v, float)), 0, None) for v in (a, b))
    s = np.maximum(a, b)
    amax = amax or np.nanpercentile(s, 99)
    w = np.where(s > 0, (b - a) / (a + b + 1e-12), 0)                    # -1 only a ... +1 only b
    ca, cb, cm = (np.array(C.to_rgb(c)) for c in (*colors, mid))
    u = np.abs(w)[..., None] ** 0.7
    rgb = np.where(w[..., None] < 0, cm + (ca - cm) * u, cm + (cb - cm) * u)
    return np.concatenate([rgb, np.clip(s / amax, 0, 1)[..., None] ** gamma], -1)


def legend_balance(ax, labels, colors=("#D9473F", "#3255A4"), amax=None, n=96, theme="mid", gamma=0.6, mid="#F1ECE4"):
    """Square key for balance2d(): x = score of a, y = score of b."""
    g = np.linspace(0, 1, n)
    X, Y = np.meshgrid(g, g)
    _checker(ax, (0, 1, 0, 1), theme)
    ax.imshow(balance2d(X, Y, colors, amax=1, gamma=gamma, mid=mid), extent=(0, 1, 0, 1), origin="lower", zorder=1,
              interpolation="nearest", aspect="equal")
    t = f"{amax:.2g}" if amax else "max"
    ax.set_xticks([0, 1], ["0", t]), ax.set_yticks([0, 1], ["", t])
    ax.set_xlabel(labels[0], labelpad=1), ax.set_ylabel(labels[1], labelpad=1)
    ax.tick_params(length=0, pad=1.5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    return ax


def with_reliability(values, reliability, cmap="flat.magma", vmin=0, vmax=None, rmin=0.0, rmax=None):
    """Score map whose opacity is the data quality (noise ceiling, explainable variance): badly measured
    cortex fades instead of looking like model failure (cf. Antonello et al. 2023). Returns RGBA."""
    vmax = np.nanpercentile(values, 99) if vmax is None else vmax
    return rgba2d(np.asarray(values, float), reliability, cmap=cmap, pmin=vmin, pmax=vmax, smin=rmin, smax=rmax)


def overlap_map(masks, colors, both=None):
    """Categorical conjunction of two or three boolean maps -> (RGBA, {label: (colour, count)}).
    masks: {name: boolean array}. Exclusive parts take `colors`; for two maps the overlap is labelled
    'both' (colour `both`), for three it is any overlap. The counts give the numbers for the key."""
    names = list(masks)
    M = np.stack([np.asarray(masks[k], bool) for k in names])
    n = M.sum(0)
    out = np.zeros(M.shape[1:] + (4,))
    info = {}
    for i, k in enumerate(names):
        c = colors[k] if isinstance(colors, dict) else colors[i]
        w = M[i] & (n == 1)
        out[w] = (*C.to_rgb(c), 1)
        info[f"{k} only"] = (c, int(w.sum()))
    c = both or "#D9734E"
    out[n > 1] = (*C.to_rgb(c), 1)
    info["both" if len(names) == 2 else "two or more"] = (c, int((n > 1).sum()))
    return out, info


def show_array(ax, img, curv=None, theme="mid", cmap="flat.magma", vmin=None, vmax=None, threshold=None, rois=None,
               roi_labels=True, roi_lw=0.5, crop=True, fontsize=None):
    """Flatmap from ready-made rasters, for subjects outside a pycortex store (e.g. native NSD surfaces).

    img: (H, W) values or (H, W, 4) RGBA. curv: (H, W), > 0 in sulci, NaN outside cortex.
    rois: {name: boolean (H, W)} outlined in the theme's ROI colour, named at the largest piece of each
    hemisphere half. Row 0 is the top. Returns the data image for colorbar()."""
    from .annotate import halo
    img = np.asarray(img, float)
    H, W = img.shape[:2]
    ext = (0, W, 0, H)
    ax._sciplot_flat_extent = ext
    inside = np.isfinite(curv) if curv is not None else np.isfinite(img if img.ndim == 2 else img[..., 3])
    if curv is not None:
        g = CURVATURE[theme]
        lo, hi = g["brightness"] - g["contrast"] / 2, g["brightness"] + g["contrast"] / 2
        U = np.zeros((H, W, 4))
        U[..., :3] = np.where(np.nan_to_num(curv) > 0, lo, hi)[..., None]
        U[..., 3] = inside
        ax.imshow(U, extent=ext, interpolation="antialiased", zorder=1, rasterized=True)
    if img.ndim == 3:
        im = ax.imshow(img, extent=ext, interpolation="nearest", zorder=5, rasterized=True)
    else:
        kind = "div" if KIND.get(cmap) == "div" or (vmin is not None and vmin < 0) else "seq"
        vmax = float(np.nanpercentile(np.abs(img), 99)) if vmax is None else vmax
        vmin = (-vmax if kind == "div" else 0.0) if vmin is None else vmin
        cm = get(cmap)
        if threshold is not None:
            cm = with_alpha(cm, thr_from(threshold, vmin, vmax, kind), kind)
        cm = cm.copy()
        cm = cm.with_extremes(bad=(0, 0, 0, 0))
        im = ax.imshow(img, extent=ext, cmap=cm, norm=Normalize(vmin, vmax), interpolation="nearest", zorder=5,
                       rasterized=True)
    col = ROI_COLOR[theme]
    from scipy.ndimage import label as _label
    for k, m in (rois or {}).items():
        m = np.asarray(m, bool)
        if not m.any():
            continue
        ax.contour(m.astype(float), levels=[0.5], extent=ext, origin="upper", colors=[col], linewidths=roi_lw, zorder=15)
        if roi_labels:
            for half in (slice(0, W // 2), slice(W // 2, W)):
                q = np.zeros_like(m)
                q[:, half] = m[:, half]
                lab, n = _label(q)
                if not n:
                    continue
                big = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
                yy, xx = np.nonzero(big)
                t = ax.text(xx.mean(), H - yy.mean(), k, ha="center", va="center", fontsize=fontsize or max(_fs(), 5), color=col,
                            zorder=20)
                halo(t, 1.4, "#2A2A2A" if theme != "light" else "#FFFFFF")
    if crop and inside.any():
        yy, xx = np.nonzero(inside)
        ax.set(xlim=(xx.min() - 2, xx.max() + 3), ylim=(H - yy.max() - 3, H - yy.min() + 2))
    ax.set_aspect("equal")
    ax.set_axis_off()
    return im


# ------------------------------------------------------------------ measurement

def measure(name, n=64, theme="mid"):
    """Perceptual report for a 1-D map: OKLab L range/monotonicity (or symmetry/flatness), step-ΔE2000
    uniformity (CV), min step under deutan/protan/tritan, and min ΔE to the curvature greys for the
    part of the map that is typically opaque (|x| ≥ 25% of range)."""
    cm = get(name)
    x = np.linspace(0, 1, n)
    rgb = cm(x)[:, :3]
    L = C.rgb_to_oklab(rgb)[:, 0]
    step = np.array([C.delta_e(a, b) for a, b in zip(rgb[:-1], rgb[1:])])
    kind = KIND.get(name) or all_palettes().get(name, {}).get("kind", "seq")
    rep = dict(name=name, kind=kind, L_min=round(float(L.min()), 3), L_max=round(float(L.max()), 3),
               step_mean=round(float(step.mean()), 2), step_cv=round(float(step.std() / step.mean()), 3))
    if kind == "seq":
        rep["L_monotonic"] = bool(np.all(np.diff(L) > 0) or np.all(np.diff(L) < 0))
    elif kind == "div":
        rep["L_asym_max"] = round(float(np.max(np.abs(L - L[::-1]))), 3)
        h = n // 2
        rep["arms_monotonic"] = bool(np.all(np.diff(L[:h]) < 0) and np.all(np.diff(L[h:]) > 0))
    else:
        rep["L_span"] = round(float(L.max() - L.min()), 3)
        rep["wrap_de"] = round(float(C.delta_e(rgb[-1], rgb[0])), 2)
    for k in ("deutan", "protan", "tritan"):
        s = C.simulate_cvd(rgb, k)
        rep[f"{k}_min_step"] = round(float(min(C.delta_e(a, b) for a, b in zip(s[:-1], s[1:]))), 2)
    g = CURVATURE[theme]
    greys = [C.to_hex([v] * 3) for v in (g["brightness"] - g["contrast"] / 2, g["brightness"],
                                         g["brightness"] + g["contrast"] / 2)]
    u = np.abs(2 * x - 1) if kind == "div" else (x if kind == "seq" else np.ones_like(x))
    opaque = rgb[u >= 0.25]
    rep["min_de_vs_curvature"] = round(float(min(C.delta_e(c, gr) for c in opaque for gr in greys)), 1)
    return rep


# ------------------------------------------------------------------ pycortex web viewer / Vertex2D

def install_pycortex_pngs(names=None, dest=None, with_2d=True):
    """OPT-IN: write flat.* colormaps as PNGs into pycortex's colormap folder (needed only for the
    WebGL viewer and cortex.Vertex2D; quickflat and cortex.Vertex use matplotlib names already).
    Writes '<name>.png' (1x256) and, for flat.angle/flat.aurora, '<name>_2D.png' (256x256, rows =
    strength as alpha). Returns the written paths. dest defaults to options 'webgl.colormaps'."""
    import matplotlib.image as mpimg
    if dest is None:
        from cortex import options
        dest = options.config.get("webgl", "colormaps")
    dest = Path(dest)
    out = []
    for nm in names or MAPS + ("flat.magma.a", "flat.roybig.a"):
        rgba = get(nm)(np.linspace(0, 1, 256))[None]
        p = dest / f"{nm}.png"
        mpimg.imsave(p, rgba)
        out.append(p)
        if with_2d and nm in ("flat.angle", "flat.aurora"):
            g = rgba.repeat(256, 0)
            g[..., 3] = np.linspace(0, 1, 256)[:, None]
            p2 = dest / f"{nm}_2D.png"
            mpimg.imsave(p2, g)
            out.append(p2)
    return out


register()
