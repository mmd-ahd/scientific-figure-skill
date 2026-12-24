"""Render the flatmap colormap gallery and the demo figure on pycortex's bundled S1 subject.

    ~/miniforge3/envs/neuroai/bin/python scripts/flatmap_gallery.py [outdir]

Writes (default into the skill folder):
  assets/flatmap_gallery.png        each flat.* map vs the classic map it replaces, same synthetic data
  examples/demo_flatmap.{pdf,png}   Nature double-column 6-panel figure using all five flat.* maps
All data are synthetic (smooth fields anchored on S1's ROI centroids), for appearance only.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sciplot as sp  # noqa: E402
from sciplot import color as C, flatmap as F  # noqa: E402

SUBJ = "S1"
ROOT = HERE.parent


# ------------------------------------------------------------------ synthetic data

def _bump(xy, c, s):
    return np.exp(-((xy - np.asarray(c)) ** 2).sum(1) / (2 * s * s))


def make_data(seed=0):
    xy = F.flat_coords(SUBJ)
    cen = F.roi_centroids(SUBJ)
    rng = np.random.default_rng(seed)

    def smooth_noise(n=260, s=16):
        f = np.zeros(len(xy))
        for _ in range(n):
            f += rng.normal() * _bump(xy, xy[rng.integers(len(xy))], s)
        return f / np.abs(f).max()

    def at(roi, s, w=1.0):
        return sum(w * _bump(xy, cen[(roi, k)], s) for k in (0, 1) if (roi, k) in cen)

    # 1) encoding accuracy (R²): visual > auditory/language > motor, smooth background
    r2 = (0.32 * at("V1", 24) + 0.3 * at("V2", 24) + 0.3 * at("V3", 24) + 0.5 * at("LO", 22)
          + 0.45 * at("FFA", 16) + 0.4 * at("PPA", 16) + 0.42 * at("EBA", 18) + 0.35 * at("OPA", 16)
          + 0.3 * at("V7", 18) + 0.3 * at("IPS", 22) + 0.35 * at("AC", 24) + 0.2 * at("Broca", 18)
          + 0.15 * at("FEF", 14) + 0.06 * smooth_noise())
    r2 = np.clip(r2, 0, None)
    r2 = 0.58 * r2 / r2.max()

    # 2) signed contrast: faces & bodies (+) vs scenes (−)
    t = (6 * at("FFA", 13) + 5 * at("OFA", 12) + 4 * at("EBA", 15)
         - 6 * at("PPA", 14) - 5 * at("OPA", 13) - 4.5 * at("RSC", 13) + 1.6 * smooth_noise(s=14))

    # 3) pRF polar angle = angular distance from the UVM (0..180°, contralateral field), per hemisphere.
    #    Geometry from S1's ROI strips: V1 next to the cut (|x| < 20), V2 (20–38), V3 (38–57), y −128..−7.
    #    V1 maps the hemifield along its length (ventral = upper field); V2/V3 are mirror-reversed
    #    quarter-fields (dorsal: LVM→HM→LVM, ventral: UVM→HM→UVM), continuing more weakly beyond V3.
    a_ = np.abs(xy[:, 0])
    ymid, h = -68.0, 60.0
    dy = xy[:, 1] - ymid
    u = np.clip(a_ - 20, 0, None) / 18.5
    tri = 1 - np.abs((u % 2) - 1)                                  # 0 at V1/V2, 1 at V2/V3, 0 at V3 edge
    ang = np.where(a_ < 20, 90 + 90 * np.clip(dy / h, -1, 1),
                   np.where(dy > 0, 180 - 90 * tri, 90 * tri))
    pr2 = (np.exp(-np.clip(a_ - 57, 0, None) ** 2 / (2 * 16 ** 2))
           * np.exp(-np.clip(np.abs(dy) - h, 0, None) ** 2 / (2 * 7 ** 2)))
    pr2 = np.clip(pr2 * (0.8 + 0.2 * smooth_noise(s=8)), 0, 1)

    # 4) principal-gradient-like map: distance from primary areas (unimodal → transmodal)
    prim = [cen[(r, k)] for r in ("V1", "M1H", "M1F", "M1M", "S1H", "S1F", "S1M", "AC") for k in (0, 1)
            if (r, k) in cen]
    d = np.min(np.stack([np.hypot(*(xy - np.asarray(c)).T) for c in prim]), 0)
    grad = d / np.percentile(d, 99) + 0.05 * smooth_noise(s=24)
    grad = np.clip(grad, 0, 1)

    # 5) category preference × strength (faces, bodies, scenes, speech)
    cats = np.stack([at("FFA", 14) + at("OFA", 13), at("EBA", 16), at("PPA", 15) + at("OPA", 14)
                     + at("RSC", 14), at("AC", 22) + 0.6 * at("Broca", 16)]) + 0.05 * np.abs(smooth_noise())
    pref = np.argmax(cats, 0).astype(int)
    strength = cats.max(0)
    return dict(r2=r2, t=t, angle=ang, prf_r2=pr2, grad=grad, pref=pref, strength=strength)


# ------------------------------------------------------------------ figures

CATS = ["Faces", "Bodies", "Scenes", "Speech"]
ZOOM = (0.25, 0.75, 0.1, 0.6)         # occipital zoom, same aspect as the full flatmap
VIS = ["V1", "V2", "V3", "V3A", "V3B", "V4", "V7", "LO", "IPS", "OFA", "FFA", "EBA", "PPA", "OPA"]


def strip(ax, name, label=True):
    x = np.linspace(0, 1, 256)
    cm = F.get(name)
    ax.imshow(cm(x)[None], aspect="auto", extent=(0, 1, 0, 1), interpolation="bilinear")
    L = C.rgb_to_oklab(cm(x)[:, :3])[:, 0]
    ax.plot(x, L, color="black", lw=1.4, alpha=0.35, solid_capstyle="round")
    ax.plot(x, L, color="white", lw=0.6, solid_capstyle="round")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if label:
        ax.set_ylabel(name, rotation=0, ha="right", va="center", labelpad=3)


def demo(D, out):
    sp.use("clean", target="nature")
    fig, ax = sp.figure("nature", "double", height_mm=150, mosaic="AB;CD;EF", hspace=0.06, wspace=0.03)

    im = F.quickflat(ax["A"], D["r2"], SUBJ, cmap="flat.magma", vmin=0, vmax=0.6, threshold=0.12,
                     theme="dark")
    F.colorbar(fig, im, ax["A"], "Prediction accuracy (R²)", ticks=[0, 0.3, 0.6], theme="dark")
    ax["A"].set_title("flat.magma · positive magnitude", loc="left")

    im = F.quickflat(ax["B"], D["t"], SUBJ, cmap="flat.roybig", vmin=-8, vmax=8, threshold=3.1,
                     outline=3.1)
    F.colorbar(fig, im, ax["B"], "Faces & bodies − scenes (t)", ticks=[-8, -4, 0, 4, 8])
    ax["B"].set_title("flat.roybig · signed, dark centre", loc="left")

    rgba = F.rgba2d(F.angle_norm(D["angle"] + 90, hemifield=True), D["prf_r2"], cmap="flat.angle",
                    pmin=0, pmax=1, smin=0.1, smax=0.6)
    F.quickflat(ax["C"], rgba, SUBJ, zoom=ZOOM, roi_list=VIS, roi_labels=True)
    F.legend_wheel(ax["C"].inset_axes([0.0, 0.0, 0.24, 0.42]), hemifield="both")
    ax["C"].set_title("flat.angle · polar angle × pRF R² (occipital zoom)", loc="left")

    im = F.quickflat(ax["D"], D["grad"], SUBJ, cmap="flat.aurora", vmin=0, vmax=1)
    cb = F.colorbar(fig, im, ax["D"], "Principal gradient", ticks=[0, 1])
    cb.ax.set_xticklabels(["unimodal", "transmodal"])
    ax["D"].set_title("flat.aurora · ordinal gradient", loc="left")

    cols = F.cat_colors(4)
    rgba = F.rgba2d(D["pref"], D["strength"], colors=cols, smin=0.15, smax=0.8)
    F.quickflat(ax["E"], rgba, SUBJ)
    F.legend2d(ax["E"].inset_axes([0.07, 0.03, 0.15, 0.27]), colors=cols, labels=CATS,
               pref_label="", strength_label="Strength (R²)", strength_ticks=["0.15", "0.8"])
    ax["E"].set_title("flat.pref2d · preferred category × strength", loc="left")

    ax["F"].set_axis_off()
    sub = ax["F"].inset_axes([0.3, 0.1, 0.66, 0.8])
    sub.set_axis_off()
    names = ["flat.magma", "flat.roybig", "flat.angle", "flat.aurora"]
    for i, n in enumerate(names):
        a = sub.inset_axes([0, 1 - (i + 1) / len(names) + 0.06, 1, 1 / len(names) - 0.12])
        strip(a, n)
    sub.text(0, -0.04, "white line: OKLab lightness L (0–1)", transform=sub.transAxes, va="top",
             fontsize=plt.rcParams["xtick.labelsize"])
    ax["F"].set_title("Lightness profiles", loc="left")

    sp.label_panels(fig, ax)
    sp.save(fig, out, formats=("pdf", "png"), target="nature")


def gallery(D, out):
    sp.use("clean", target="nature")
    rows = [
        ("flat.magma", "hot (opaque threshold)"), ("flat.roybig", "hcp.roy_big_bl"),
        ("flat.angle", "hsv"), ("flat.aurora", "jet"), ("flat.pref2d", "tab10 winner-take-all"),
    ]
    mosaic = [[f"r{i}a", f"r{i}b"] for i in range(len(rows))]
    fig, ax = sp.figure("nature", "double", height_mm=228, mosaic=mosaic, hspace=0.05, wspace=0.02)
    for i, (new, old) in enumerate(rows):
        a, b = ax[f"r{i}a"], ax[f"r{i}b"]
        if new == "flat.magma":
            im = F.quickflat(a, D["r2"], SUBJ, cmap=new, vmin=0, vmax=0.6, threshold=0.12, theme="dark")
            F.colorbar(fig, im, a, "R²", theme="dark")
            im = F.quickflat(b, D["r2"], SUBJ, cmap="hot", vmin=0, vmax=0.6, threshold=0.12,
                             transparent=False, theme="dark")
            F.colorbar(fig, im, b, "R²", theme="dark")
        elif new == "flat.roybig":
            for axx, cm in ((a, new), (b, old)):
                im = F.quickflat(axx, D["t"], SUBJ, cmap=cm, vmin=-8, vmax=8, threshold=3.1,
                                 transparent=cm == new, outline=3.1 if cm == new else None)
                F.colorbar(fig, im, axx, "t")
        elif new == "flat.angle":
            for axx, cm in ((a, new), (b, old)):
                F.quickflat(axx, F.rgba2d(F.angle_norm(D["angle"] + 90, hemifield=True), D["prf_r2"],
                                          cmap=cm, pmin=0, pmax=1, smin=0.1, smax=0.6), SUBJ, zoom=ZOOM,
                            roi_list=VIS)
                F.legend_wheel(axx.inset_axes([0.0, 0.0, 0.24, 0.42]), cmap=cm, hemifield="both")
        elif new == "flat.aurora":
            for axx, cm in ((a, new), (b, old)):
                im = F.quickflat(axx, D["grad"], SUBJ, cmap=cm, vmin=0, vmax=1)
                F.colorbar(fig, im, axx, "gradient")
        else:
            cols = F.cat_colors(4)
            F.quickflat(a, F.rgba2d(D["pref"], D["strength"], colors=cols, smin=0.15, smax=0.8), SUBJ)
            F.legend2d(a.inset_axes([0.07, 0.03, 0.15, 0.27]), colors=cols, labels=CATS, pref_label="",
                       strength_label="R²")
            old_cols = [C.to_hex(c) for c in plt.get_cmap("tab10").colors[:4]]
            s = np.where(D["strength"] > 0.35, 1.0, 0.0)
            F.quickflat(b, F.rgba2d(D["pref"], s, colors=old_cols, smin=0, smax=1), SUBJ)
        a.set_title(new, loc="left", fontweight="bold")
        b.set_title(f"classic: {old}", loc="left", color="0.35")
    sp.save(fig, out, formats=("png",), target="nature", dpi=300)


if __name__ == "__main__":
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    D = make_data()
    demo(D, (outdir or ROOT / "examples") / "demo_flatmap")
    gallery(D, (outdir or ROOT / "assets") / "flatmap_gallery")
