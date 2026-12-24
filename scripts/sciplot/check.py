"""Quality gates: lint a Figure against a venue spec; audit a palette for CVD safety.

    from sciplot import check
    check.lint(fig, target="nature")        # text overlap/clipping, fonts, strokes, bars, colormaps, size
    check.waive(fig, "no-colorbar", "scale shown in panel a")
    check.palette_report(["#..", ...])      # ΔE2000 normal / deutan / protan / tritan / gray
"""
from __future__ import annotations

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import to_hex
from matplotlib.text import Text

from . import color as C

MM = 1 / 25.4

# Thresholds for categorical palettes (CIEDE2000)
DE_OK = 10.0      # distinct categories under simulated CVD
DE_GOOD = 20.0    # comfortable at small marker sizes

ARIAL_LIKE = {"Arial", "Helvetica", "Liberation Sans", "Nimbus Sans", "Arimo"}


def font_in_use(family=None) -> str:
    """Name of the font matplotlib actually renders for `family` (default: current rc)."""
    import matplotlib as mpl
    from matplotlib import font_manager as fm
    path = fm.findfont(fm.FontProperties(family=family or mpl.rcParams["font.family"]))
    try:
        return fm.get_font(path).family_name
    except Exception:
        return path


def palette_report(colors, bg="#FFFFFF", verbose=True) -> dict:
    """Min pairwise ΔE2000 under normal vision, 3 CVD types and grayscale,
    plus each color's contrast against the background."""
    colors = [to_hex(c) for c in colors]
    rep = {"normal": C.min_pairwise_de(colors)[0]}
    for k in C.CVD_TYPES:
        rep[k] = C.min_pairwise_de(colors, cvd=k)[0]
    g = C.grayscale(colors)
    rep["gray"] = C.min_pairwise_de([C.to_hex(x) for x in g])[0]
    rep["min_bg_contrast"] = min(C.contrast_ratio(c, bg) for c in colors)
    rep["cvd_safe"] = min(rep[k] for k in C.CVD_TYPES) >= DE_OK
    if verbose:
        print("  ".join(f"{k}={v:.1f}" if isinstance(v, float) else f"{k}={v}"
                        for k, v in rep.items()))
    return rep


def _artist_colors(fig):
    """Hues used for data encoding: lines, small scatters, bars. Schematic patches,
    images and colormapped collections are ignored."""
    from matplotlib.container import BarContainer
    cols = set()
    for ax in fig.axes:
        if not ax.axison:
            continue
        for a in ax.get_lines():
            if a.get_visible() and len(a.get_xdata()) > 2:
                cols.add(to_hex(a.get_color()))
        for a in ax.collections:
            if a.get_visible() and a.get_array() is None and not getattr(a, "_sciplot_decor", False):
                fc = a.get_facecolor()
                if 0 < len(fc) <= 12:
                    cols.update(to_hex(c) for c in fc if c[3] > 0.3)
        for cont in ax.containers:
            if isinstance(cont, BarContainer):
                cols.update(to_hex(b.get_facecolor()) for b in cont)
    out = []
    for c in cols:
        L, Ch, _ = C.rgb_to_oklch(C.to_rgb(c))
        if Ch > 0.04:
            out.append(c)
    # merge tints/shades of one hue (line + its lighter dots/band = one category)
    uniq = []
    for c in sorted(out, key=lambda c: -C.rgb_to_oklch(C.to_rgb(c))[1]):
        h = C.rgb_to_oklch(C.to_rgb(c))[2]
        if all(min(abs(h - C.rgb_to_oklch(C.to_rgb(u))[2]), 360 - abs(h - C.rgb_to_oklch(C.to_rgb(u))[2])) > 10
               for u in uniq):
            uniq.append(c)
    return sorted(uniq)


def _local_bg(t, fig_bg):
    """Color behind a text item: topmost filled patch under its center; None if it sits
    on an image (can't judge)."""
    ax = t.axes
    if ax is None:
        return to_hex(fig_bg)
    r = t.figure.canvas.get_renderer()
    bb = t.get_window_extent(r)
    cx, cy = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2
    for im in ax.images:
        if im.get_window_extent(r).contains(cx, cy):
            return None
    under = [p for p in ax.patches if p.get_visible() and p.get_facecolor()[3] > 0.5
             and p.contains_point((cx, cy)) and p.get_zorder() <= t.get_zorder()]
    if under:
        return to_hex(max(under, key=lambda p: p.get_zorder()).get_facecolor())
    return to_hex(ax.get_facecolor()) if ax.patch.get_visible() else to_hex(fig_bg)


class Finding(str):
    """A lint message (a plain string) with `.rule` and `.severity` ('error' | 'warn' | 'note')."""
    def __new__(cls, msg, rule="", severity="warn"):
        o = super().__new__(cls, msg)
        o.rule, o.severity = rule, severity
        return o


RAINBOW = {"jet", "hsv", "rainbow", "gist_rainbow", "nipy_spectral", "gist_ncar", "turbo", "prism", "flag"}
RULES = ("size", "font-size", "contrast", "text-overlap", "text-clipped", "coloured-text", "thin-stroke",
         "thick-stroke", "truncated-bar", "rainbow", "no-colorbar", "unequal-limits", "canvas-drift",
         "legend-over-data", "inset-over-data", "cvd", "many-hues", "font")


def waive(fig, rule, reason):
    """Silence one lint rule for this figure, on the record: waive(fig, 'no-colorbar', 'shared key in a')."""
    if rule not in RULES:
        raise ValueError(f"unknown rule {rule!r}; one of {RULES}")
    if not str(reason).strip():
        raise ValueError("give the reason for waiving a rule")
    fig._sciplot_waived = {**getattr(fig, "_sciplot_waived", {}), rule: reason}


def all_axes(fig):
    """Every axes of the figure including insets (fig.axes leaves them out)."""
    out, todo = [], list(fig.axes)
    while todo:
        a = todo.pop(0)
        if a not in out:
            out.append(a)
            todo += list(getattr(a, "child_axes", []))
    return out


def drawn_texts(fig):
    """(text, is_tick_label) for all text that is really drawn."""
    out = [(t, False) for t in fig.texts]
    for name in ("_suptitle", "_supxlabel", "_supylabel"):
        t = getattr(fig, name, None)
        if t is not None and all(t is not o for o, _ in out):
            out.append((t, False))
    legends = list(fig.legends)
    for ax in all_axes(fig):
        if not ax.get_visible():
            continue
        out += [(t, False) for t in ax.texts] + [(t, False) for t in (ax.title, ax._left_title, ax._right_title)]
        lg = ax.get_legend()
        if lg is not None:
            legends.append(lg)
        if not ax.axison:
            continue
        for axis in (a for a in (getattr(ax, k, None) for k in ("xaxis", "yaxis", "zaxis")) if a is not None):
            if not axis.get_visible():
                continue
            out += [(axis.label, False), (axis.offsetText, False)]
            if getattr(ax, "name", "") == "3d":
                continue
            for tick in axis._update_ticks():
                out += [(t, True) for t in (tick.label1, tick.label2)]
    for lg in legends:
        if lg.get_visible():
            out += [(t, False) for t in lg.get_texts()] + [(lg.get_title(), False)]
    return [(t, k) for t, k in out if t.get_visible() and t.get_text().strip() and (t.get_alpha() or 1) > 0]


def _q(t):
    return repr(t.get_text().replace("\n", " ")[:22])


def _text_layout(fig, texts, r):
    """Overlapping pairs and texts that leave the figure."""
    fb = fig.bbox
    pt = fig.dpi / 72
    items, clipped = [], []
    for t, tick in texts:
        bb = t.get_window_extent(r)
        if bb.width <= 0 or bb.height <= 0:
            continue
        if bb.x0 < fb.x0 - pt or bb.y0 < fb.y0 - pt or bb.x1 > fb.x1 + pt or bb.y1 > fb.y1 + pt:
            clipped.append(_q(t))
        if t.get_rotation() % 90:                 # the box of slanted text is mostly empty
            continue
        # text boxes include line spacing; shrink to roughly the glyphs
        items.append((t, tick, bb.x0, bb.y0 + 0.12 * bb.height, bb.x1, bb.y1 - 0.12 * bb.height))
    over = []
    for i, (t, k, x0, y0, x1, y1) in enumerate(items):
        for u, m, a0, b0, a1, b1 in items[i + 1:]:
            w, h = min(x1, a1) - max(x0, a0), min(y1, b1) - max(y0, b0)
            if w > 0.6 * pt and h > 0.6 * pt and w * h > 0.06 * min((x1 - x0) * (y1 - y0), (a1 - a0) * (b1 - b0)):
                over.append(f"{_q(t)} × {_q(u)}")
    return over, clipped


def _mappables(fig):
    for ax in all_axes(fig):
        if hasattr(ax, "_colorbar"):
            continue
        for a in list(ax.images) + list(ax.collections):
            arr = a.get_array()
            if arr is None or not a.get_visible() or getattr(a, "_sciplot_decor", False) \
                    or np.ndim(a.get_alpha() or 1) == 0 and a.get_alpha() == 0:
                continue
            if getattr(a, "colors", None) is not None and hasattr(a, "levels"):   # fixed-colour contour
                continue
            if hasattr(a, "get_extent") and np.ndim(arr) == 3:      # RGB(A) picture
                continue
            yield ax, a


def _colorbar_keys(fig):
    keys = set()
    for ax in all_axes(fig):
        cb = getattr(ax, "_colorbar", None)
        if cb is not None:
            keys.add(_ckey(cb.mappable))
    return keys


def _ckey(m):
    lo, hi = m.get_clim()
    f = lambda v: None if v is None else float(f"{float(v):.4g}")
    return (m.get_cmap().name, f(lo), f(hi))


def lint(fig, target=None, verbose=True) -> list[str]:
    """Check `fig` against the venue and against common figure errors; print and return the findings.
    Each finding is a string with `.rule` and `.severity`:
      error  readers will be misled or cannot read it (overlap, clipping, truncated bars, small text)
      warn   breaks a venue rule or good practice
      note   worth a look, often intentional
    Silence a rule on the record with check.waive(fig, rule, reason). A clean lint does not replace
    looking at the figure."""
    from .layout import NATURE_FAMILY, VENUES
    target = target or getattr(fig, "_sciplot_target", None)
    spec = VENUES.get(target or "", {})
    fmin = spec.get("font_min", 5)
    fmax = spec.get("font_max", 12)
    lw_min = spec.get("line_min", 0.25)
    lw_max = spec.get("line_max")
    warns = []

    def add(rule, severity, msg):
        warns.append(Finding(msg, rule, severity))

    # --- figure size
    w_mm, h_mm = (np.array(fig.get_size_inches()) / MM)
    widths = spec.get("widths_mm", {})
    if widths and not any(abs(w_mm - v) < 1.5 for v in widths.values()):
        if w_mm > max(widths.values()) + 1.5:
            add("size", "error", f"width {w_mm:.0f} mm exceeds max {max(widths.values())} mm")
        else:
            add("size", "warn", f"width {w_mm:.0f} mm is not a standard width {widths}")
    if spec.get("height_max_mm") and h_mm > spec["height_max_mm"] + 1:
        add("size", "error", f"height {h_mm:.0f} mm > max {spec['height_max_mm']} mm")

    # --- text: sizes, contrast, colour, overlap, clipping
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bg = fig.get_facecolor()
    texts = drawn_texts(fig)
    small, big, lowc, coloured = set(), set(), set(), set()
    for t, _ in texts:
        s = t.get_fontsize()
        if s < fmin - 0.05:
            small.add((round(s, 1), t.get_text()[:20]))
        if s > fmax + 0.05 and not getattr(t, "_sciplot_label", False):
            big.add((round(s, 1), t.get_text()[:20]))
        try:
            local = _local_bg(t, bg)
            if local is not None and C.contrast_ratio(to_hex(t.get_color()), local) < 3:
                lowc.add(t.get_text()[:20])
        except Exception:
            pass
        if C.rgb_to_oklch(C.to_rgb(to_hex(t.get_color())))[1] > 0.045:
            coloured.add(t.get_text().replace("\n", " ")[:20])
    if small:
        add("font-size", "error", f"{len(small)} text item(s) below {fmin} pt: {sorted(small)[:4]}")
    if big:
        add("font-size", "warn", f"{len(big)} text item(s) above {fmax} pt: {sorted(big)[:4]}")
    if lowc:
        add("contrast", "error", f"low-contrast text (<3:1 vs background): {sorted(lowc)[:4]}")
    if coloured and target in NATURE_FAMILY:
        add("coloured-text", "note", f"{len(coloured)} coloured text item(s) {sorted(coloured)[:4]}: Nature's figure "
            "guide asks for black text with keylines or colour keys (text='ink')")
    over, clipped = _text_layout(fig, texts, r)
    if over:
        add("text-overlap", "error", f"{len(over)} overlapping text pair(s): {over[:4]}")
    if clipped:
        add("text-clipped", "error", f"text runs outside the figure: {clipped[:4]}")

    # --- legends covering data
    hidden = []
    for ax in all_axes(fig):
        lg = ax.get_legend()
        if lg is None or not lg.get_visible():
            continue
        bb = lg.get_window_extent(r)
        pts = [ax.transData.transform(np.column_stack([np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)]))
               for ln in ax.get_lines() if ln.get_transform().contains_branch(ax.transData)
               and ln.get_transform() == ax.transData and len(ln.get_xdata()) > 2]
        pts += [ax.transData.transform(np.asarray(c.get_offsets(), float)) for c in ax.collections
                if type(c).__name__ == "PathCollection" and len(c.get_offsets())]
        n = sum(int(((q[:, 0] > bb.x0) & (q[:, 0] < bb.x1) & (q[:, 1] > bb.y0) & (q[:, 1] < bb.y1)).sum()) for q in pts)
        n += sum(b.get_window_extent(r).overlaps(bb) for c in ax.containers for b in c if hasattr(b, "get_height"))
        if n:
            hidden.append(n)
    covered = 0
    for ax in all_axes(fig):
        for ch in getattr(ax, "child_axes", []):
            if hasattr(ch, "_colorbar") or not ch.get_visible():
                continue
            bb = ch.get_window_extent(r)
            for ln in ax.get_lines():
                if ln.get_transform() != ax.transData or len(ln.get_xdata()) <= 2:
                    continue
                q = ax.transData.transform(np.column_stack([np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)]))
                if ((q[:, 0] > bb.x0) & (q[:, 0] < bb.x1) & (q[:, 1] > bb.y0) & (q[:, 1] < bb.y1)).any():
                    covered += 1
                    break
    if covered:
        add("inset-over-data", "warn", f"{covered} inset(s) overlap plotted lines; extend the y-limits (headroom=) or move them")
    if hidden:
        add("legend-over-data", "error", f"legend covers {sum(hidden)} data mark(s); move it out (labels on the lines, or a key above)")

    # --- strokes
    thin, thick = 0, set()
    for ax in all_axes(fig):
        for ln in ax.get_lines():
            lw = ln.get_linewidth()
            if getattr(ln, "_sciplot_decor", False):
                continue
            if ln.get_visible() and ln.get_linestyle() not in ("None", "", " ") and len(ln.get_xdata()):
                thin += 0 < lw < lw_min - 1e-6
                if lw_max and lw > lw_max + 1e-6:
                    thick.add(round(float(lw), 2))
        for co in ax.collections:
            if isinstance(co, LineCollection) and co.get_visible() and len(co.get_paths()):
                lws = np.atleast_1d(co.get_linewidth())
                thin += bool(len(lws) and 0 < np.min(lws) < lw_min - 1e-6)
        if ax.axison:
            for sp in ax.spines.values():
                thin += sp.get_visible() and 0 < sp.get_linewidth() < lw_min - 1e-6
    if thin:
        add("thin-stroke", "warn", f"{thin} line(s)/spine(s) thinner than {lw_min} pt (may vanish in print)")
    if thick:
        add("thick-stroke", "warn" if max(thick) > 2 * lw_max else "note",
            f"lines of {sorted(thick)} pt exceed the venue's {lw_max} pt maximum stroke")

    # --- bars whose baseline is cut off
    from matplotlib.container import BarContainer
    for ax in all_axes(fig):
        for cont in ax.containers:
            if not isinstance(cont, BarContainer) or not len(cont):
                continue
            horiz = getattr(cont, "orientation", "vertical") == "horizontal"
            base = np.array([b.get_x() if horiz else b.get_y() for b in cont], float)
            size = np.array([b.get_width() if horiz else b.get_height() for b in cont], float)
            if not np.allclose(base, 0):          # stacked or floating segments
                continue
            lo, hi = sorted(ax.get_xlim() if horiz else ax.get_ylim())
            if (ax.get_xscale() if horiz else ax.get_yscale()) == "log":
                add("truncated-bar", "warn", "bars on a log axis have no meaningful baseline; use dots")
            elif np.any(size != 0) and (lo > 1e-12 or hi < -1e-12):
                add("truncated-bar", "error", f"bars start at 0 but the axis starts at {lo if lo > 0 else hi:g}: "
                    "bar lengths mislead; start at 0 or use dots")

    # --- colormaps
    keys, missing, bad = _colorbar_keys(fig), [], set()
    for ax, m in _mappables(fig):
        name = m.get_cmap().name
        if name.removesuffix("_r").removeprefix("sp.") in RAINBOW:
            bad.add(name)
        if getattr(m, "colorbar", None) is None and _ckey(m) not in keys:
            missing.append((name, hasattr(m, "get_extent")))
    if bad:
        add("rainbow", "error", f"rainbow or non-uniform colormap(s) {sorted(bad)}: use a perceptual sequential, diverging or cyclic map")
    if missing:
        add("no-colorbar", "warn" if any(im for _, im in missing) else "note",
            f"{len(missing)} colour-mapped artist(s) without a colorbar: {sorted({n for n, _ in missing})[:4]}")

    # --- panels declared comparable with layout.compare()
    for group in getattr(fig, "_sciplot_compare", []):
        ylims = {tuple(np.round(np.array(a.get_ylim(), float), 9)) for a in group}
        clims = {_ckey(m)[1:] for a in group for ax2, m in _mappables(fig) if ax2 is a}
        if len(clims) > 1:
            add("unequal-limits", "error", f"compared panels use different colour limits: {sorted(clims)[:3]}")
        elif not clims and len(ylims) > 1:
            add("unequal-limits", "error", f"compared panels use different y-limits: {sorted(ylims)[:3]}")

    # --- schematic scale measured before the layout settled
    for ax in all_axes(fig):
        mm = getattr(ax, "_sciplot_canvas_mm", None)
        if mm:
            bb = ax.get_window_extent(r)
            scale = bb.width / fig.dpi * 25.4 / mm[0]
            if abs(scale - 1) > 0.03:
                add("canvas-drift", "note", f"schematic canvas was measured at {mm[0]:.0f} mm but is drawn at "
                    f"{mm[0] * scale:.0f} mm; call sp.freeze_layout(fig) before S.canvas(ax)")

    # --- fonts actually rendered (fallbacks are silent in matplotlib)
    fonts = set()
    for t in fig.findobj(Text):
        if t.get_visible() and t.get_text().strip():
            try:
                fonts.add(font_in_use(t.get_fontfamily()))
            except Exception:
                pass
    if spec.get("arial_only") and fonts - ARIAL_LIKE:
        add("font", "warn", f"{target} requires Arial; rendered with {sorted(fonts)} "
            "(install Arial or Liberation Sans)")
    if "DejaVu Sans" in fonts and len(fonts) > 1:
        add("font", "warn", f"mixed fonts {sorted(fonts)}: a glyph or family fell back to DejaVu Sans")

    # --- categorical colors
    cols = _artist_colors(fig)
    if 2 <= len(cols) <= 12:
        worst = min(C.min_pairwise_de(cols, cvd=k)[0] for k in C.CVD_TYPES)
        if worst < DE_OK:
            add("cvd", "warn", f"categorical colors {cols} only ΔE={worst:.1f} apart under CVD "
                f"simulation (<{DE_OK}); add redundant coding (marker/dash/label) or switch palette")
    if len(cols) > 8:
        add("many-hues", "warn", f"{len(cols)} distinct hues — consider grey-out + highlight, or small multiples")

    waived = getattr(fig, "_sciplot_waived", {})
    skipped = [w for w in warns if w.rule in waived]
    warns = sorted((w for w in warns if w.rule not in waived),
                   key=lambda w: ("error", "warn", "note").index(w.severity))
    if verbose:
        tag = f"[{target}] " if target else ""
        if warns:
            n = {k: sum(w.severity == k for w in warns) for k in ("error", "warn", "note")}
            print(f"lint {tag}— " + ", ".join(f"{v} {k}{'s' if v > 1 else ''}" for k, v in n.items() if v) + ":")
            for w in warns:
                print(f"  • {w.severity:<5} {w.rule}: {w}")
        else:
            print(f"lint {tag}— OK")
        if fonts:
            print(f"  font: {', '.join(sorted(fonts))}")
        for w in skipped:
            print(f"  – waived {w.rule}: {waived[w.rule]}")
    return warns
