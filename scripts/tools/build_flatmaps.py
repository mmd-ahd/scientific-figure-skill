"""Build the flatmap colormaps (`flat.*`) from OKLCH anchor specs -> sciplot/data/flatmaps.json.

    ~/miniforge3/envs/neuroai/bin/python scripts/tools/build_flatmaps.py

Each map is a piecewise-linear path in OKLCH (t, L, C_max, hue-unwrapped). Chroma is clipped to the
sRGB gamut (x0.97) and smoothed so gamut corners don't create kinks; the dense path is then resampled
at equal OKLab arc length, so equal data steps give equal perceived steps (Kovesi 2015 'uniform').
flat.magma instead crops matplotlib magma to the same lightness window.
Diverging maps are two such arms joined at a shared dark centre, each arm resampled separately so
mirrored values have identical lightness. Faithful HCP Workbench palettes (PaletteFile.cxx) are added
with explicit positions for continuity with HCP figures. Rationale/sources: references/flatmap-colormaps.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sciplot import color as C  # noqa: E402

N = 33  # anchors per map (the colormap interpolates between them in OKLab)


def _gmax(L, h):
    lo, hi = 0.0, 0.4
    for _ in range(25):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if C.in_gamut([L, m, h]) else (lo, m)
    return lo


def ramp(anchors, n=N, cyclic=False, smooth=9):
    a = np.array(anchors, float)
    T = np.linspace(0, 1, 801)
    L, Cc, h = (np.interp(T, a[:, 0], a[:, k]) for k in (1, 2, 3))
    g = np.array([_gmax(l, hh % 360) for l, hh in zip(L, h)]) * 0.97
    Cc = np.minimum(Cc, g)
    k = np.hanning(2 * smooth + 1)
    k /= k.sum()
    pad = (np.concatenate([Cc[-smooth - 1:-1], Cc, Cc[1:smooth + 1]]) if cyclic
           else np.pad(Cc, smooth, mode="edge"))
    Cc = np.minimum(np.convolve(pad, k, mode="valid"), g)
    lab = np.stack([L, Cc * np.cos(np.radians(h)), Cc * np.sin(np.radians(h))], -1)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lab, axis=0), axis=1))])
    ts = np.interp(np.linspace(0, 1, n), s / s[-1], T)
    return [C.to_hex(C.oklch_to_rgb([np.interp(t, T, L), np.interp(t, T, Cc), np.interp(t, T, h) % 360]))
            for t in ts]


def from_cmap(name, L_range=(0.20, 0.93), n=N):
    """Crop an existing (monotone-lightness) matplotlib colormap to an OKLab L window and resample it
    at equal OKLab arc length: keeps the original's hue path, fits the flat.* lightness envelope."""
    import matplotlib as mpl
    x = np.linspace(0, 1, 4001)
    rgb = mpl.colormaps[name](x)[:, :3]
    lab = C.rgb_to_oklab(rgb)
    keep = (lab[:, 0] >= L_range[0]) & (lab[:, 0] <= L_range[1])
    lab, rgb = lab[keep], rgb[keep]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lab, axis=0), axis=1))])
    idx = np.searchsorted(s / s[-1], np.linspace(0, 1, n)).clip(0, len(rgb) - 1)
    return [C.to_hex(rgb[i]) for i in idx]


def diverging(neg, pos, n=N):
    m = n // 2 + 1
    return ramp(neg, m)[::-1] + ramp(pos, m)[1:]


# (t, L, C_max, hue) anchors -------------------------------------------------------------
SPECS = {
    "flat.magma": dict(
        kind="seq", build=lambda: from_cmap("magma", (0.20, 0.93)),
        mood=["fire", "warm", "glow", "classic"],
        best_for="positive magnitude on flatmaps: encoding R², noise ceiling, prediction accuracy, absolute t",
        source="matplotlib magma (van der Walt & Smith 2015) cropped to OKLab L 0.20–0.93 and resampled "
               "at equal arc length: no near-black start (vanishes on dark curvature), no near-white tip "
               "(hides white ROI lines)"),
    "flat.roybig": dict(
        kind="div", build=lambda: diverging(
            [(0, .19, .005, 280), (.3, .38, .14, 272), (.65, .62, .16, 245), (1, .92, .12, 205)],
            [(0, .19, .005, 15), (.3, .38, .17, 22), (.65, .62, .22, 38), (1, .92, .17, 95)]),
        mood=["dark-center", "hcp", "classic"],
        best_for="signed flatmaps: t/z contrasts, Δ accuracy, correlations (dark centre melts into curvature)",
        source="sciplot original; cleaned-up HCP Workbench ROY-BIG-BL / PSYCH-FIXED + cmasher iceburn"),
    "flat.angle": dict(
        kind="cyc", build=lambda: ramp([(0, .66, .20, 25), (.22, .84, .17, 85), (.45, .76, .13, 175),
                                        (.65, .62, .17, 255), (.83, .62, .18, 320), (1, .66, .20, 385)],
                                       cyclic=True),
        mood=["phase", "retinotopy", "vivid"],
        best_for="cyclic flatmaps: pRF polar angle, phase-encoded delay, preferred orientation/direction",
        source="sciplot original; after pycortex Retinotopy_RYBCR, colorcet CET-C2/C6, cmasher infinity"),
    "flat.aurora": dict(
        kind="seq", build=lambda: ramp([(0, .27, .14, 288), (.3, .48, .15, 250), (.55, .64, .13, 190),
                                        (.8, .80, .17, 135), (1, .92, .18, 98)]),
        mood=["gradient", "cool-to-warm", "ordinal"],
        best_for="ordinal flatmaps: eccentricity, principal gradient, best-predicting DNN layer, latency",
        source="sciplot original; after batlow, viridis, cmasher rainforest (higher chroma at the dark end)"),
}

# Faithful HCP Connectome Workbench palettes (src/Files/PaletteFile.cxx), positions in [-1, 1]
HCP = {
    "hcp.roy_big_bl": [(-1, "#00FFFF"), (-.875, "#00FF00"), (-.75, "#00C800"), (-.625, "#4B7D00"),
                       (-.5, "#7D00A0"), (-.375, "#4B007D"), (-.25, "#0000AA"), (-.125, "#000050"),
                       (0, "#000000"), (.125, "#3C0000"), (.25, "#640000"), (.375, "#960000"),
                       (.5, "#C80000"), (.625, "#FF0000"), (.75, "#FF7800"), (.875, "#FFC800"),
                       (1, "#FFFF00")],
    "hcp.psych_fixed": [(-1, "#00FFFF"), (-.75, "#00CCFF"), (-.5, "#0099FF"), (-.25, "#0069FF"),
                        (-1e-5, "#0044FF"), (-9.9e-6, "#000000"), (9.9e-6, "#000000"),
                        (1e-5, "#FF0000"), (.25, "#FF4400"), (.5, "#FF6900"), (.75, "#FFCC00"),
                        (1, "#FFFF00")],
}


def build() -> dict:
    out = {}
    for name, s in SPECS.items():
        out[name] = dict(colors=s["build"](), kind=s["kind"], family="flatmap", bg="dark",
                         mood=s["mood"], best_for=s["best_for"], source=s["source"])
    for name, pts in HCP.items():
        out[name] = dict(colors=[c for _, c in pts], positions=[(p + 1) / 2 for p, _ in pts], kind="div",
                         family="flatmap", bg="dark", mood=["hcp", "legacy", "reference"],
                         best_for="exact match to HCP Workbench figures (not perceptually uniform)",
                         source="HCP Connectome Workbench PaletteFile.cxx")
    return out


if __name__ == "__main__":
    out = build()
    dst = HERE.parent / "sciplot" / "data" / "flatmaps.json"
    dst.write_text(json.dumps(out, indent=1))
    print(f"wrote {dst} ({len(out)} maps)")
