"""Recipe gallery: every sciplot 2.0 recipe with synthetic data, plus four complete figures.

    python gallery.py [OUTDIR] [name ...] [--target nature] [--jobs 6]

Each builder below is the shortest working example of its recipe: copy its body and swap in real
arrays. All data, stimuli and brains here are synthetic. tests/test_recipes.py runs the same builders.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import sciplot as sp  # noqa: E402
from sciplot import behaviour as B, dynamics as D, encoding as E, flatmap as F, hero as H  # noqa: E402
from sciplot import rsa as R, schematic as S, sensors as SE, stats as ST, timecourse as TC  # noqa: E402

V, W, T = "#7B1E3A", "#1F3B6E", "#169C94"          # vision, word, sentence
BLUE, RED, GREY = "#3255A4", "#C8553D", "#8A8F98"
COLORS3 = {"Vision": V, "Word": W, "Sentence": T}


# ------------------------------------------------------------------ synthetic data

def rng(k=0):
    return np.random.default_rng(k)


def curves(n=8, seed=0, lat=(105, 170, 215), amp=(0.11, 0.075, 0.09), t=None):
    r, t = rng(seed), np.arange(-100, 601, 10.0) if t is None else t
    out = {}
    for (k, l, a) in zip(COLORS3, lat, amp):
        g = np.where(t < l, np.exp(-((t - l) / 32) ** 2), np.exp(-((t - l) / 150) ** 2))
        out[k] = a * g * r.normal(1, 0.22, (n, 1)) + smooth(r.normal(0, 0.016, (n, len(t))), 1.5)
    return t, out


def smooth(x, s):
    from scipy.ndimage import gaussian_filter1d
    return gaussian_filter1d(x, s, axis=-1)


def fake_mask(X, thr=4.0):
    tv = np.abs(X.mean(0)) / (X.std(0, ddof=1) / np.sqrt(len(X)))
    m = tv > thr
    for a, b in ST.runs(m):
        if b - a < 4:
            m[a:b + 1] = False
    return m


def face(seed, n=48, occ=0.0):
    """Cartoon face (never a real person): identity = proportions and colours."""
    r = rng(seed)
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    im = np.ones((n, n, 3)) * 0.86
    w, h = r.uniform(0.55, 0.75), r.uniform(0.72, 0.88)
    skin = np.array([[0.93, 0.78, 0.65], [0.72, 0.53, 0.4], [0.5, 0.35, 0.26], [0.86, 0.68, 0.52]][seed % 4])
    hair = np.array([[0.2, 0.15, 0.12], [0.45, 0.28, 0.14], [0.1, 0.1, 0.13]][seed % 3])
    im[(x / (w + 0.1)) ** 2 + ((y + 0.12) / (h + 0.02)) ** 2 < 1] = hair
    im[(x / w) ** 2 + ((y - 0.1) / (h - 0.12)) ** 2 < 1] = skin
    e, s = r.uniform(0.2, 0.32), r.uniform(0.06, 0.1)
    for q in (-e, e):
        im[((x - q) / (s * 1.5)) ** 2 + ((y + 0.05) / s) ** 2 < 1] = 1
        im[(x - q) ** 2 + (y + 0.05) ** 2 < (s * 0.6) ** 2] = 0.12
    im[(np.abs(x) < 0.035) & (y > 0.05) & (y < 0.28)] = skin * 0.8
    im[(np.abs(x) < r.uniform(0.14, 0.26)) & (np.abs(y - 0.45 - 0.15 * x ** 2) < 0.035)] = [0.6, 0.2, 0.2]
    if occ:
        k = 8
        b = rng(100 + seed).permutation(k * k).reshape(k, k) < occ * k * k
        im[np.kron(b, np.ones((n // k, n // k), bool))] = 0.45
    return im


def scene(seed, n=48):
    """Abstract coloured scene."""
    r = rng(seed)
    y, x = np.mgrid[0:1:n * 1j, 0:1:n * 1j]
    a, b, c = r.uniform(0.15, 0.95, (3, 3))
    im = a * y[..., None] + b * (1 - y[..., None])
    for _ in range(3):
        cx, cy, q = r.uniform(0.2, 0.8, 3)
        im[(x - cx) ** 2 + (y - cy) ** 2 < (0.1 + 0.15 * q) ** 2] = r.uniform(0.1, 0.95, 3)
    im[y > 0.8 - 0.1 * np.sin(6 * x + seed)] = c * 0.7
    return im


def info64():
    import mne
    m = mne.channels.make_standard_montage("biosemi64")
    i = mne.create_info(m.ch_names, 250.0, "eeg")
    i.set_montage(m)
    return i


ROIS = ["V1", "V2", "V3", "hV4", "OFA", "FFA", "PPA", "EBA"]
AREAS = ["Early"] * 3 + ["Mid"] + ["Category-selective"] * 4


def roi_data(base, n=8, seed=0, sd=0.012):
    r = rng(seed)
    return np.asarray(base) + r.normal(0, sd, (n, len(base))) + r.normal(0, sd, (n, 1))


# ------------------------------------------------------------------ recipes

GALLERY = {}


def recipe(title, height=52, width="single"):
    def deco(f):
        GALLERY[f.__name__] = (f, title, height, width)
        return f
    return deco


def fig1(target, height, width="single", **kw):
    fig, ax = sp.figure(target, width, height_mm=height, **kw)
    return fig, ax


@recipe("Time courses, ceiling, stimulus strip, cluster bars")
def timecourse(target, h, w):
    t, X = curves()
    fig, ax = fig1(target, h, w)
    TC.timecourse(ax, t, X, COLORS3, ci="within", chance=0, ceiling=(0.135, 0.155), stim=[(0, 100, "image")],
                  sig={k: fake_mask(v) for k, v in X.items()}, ylabel="Partial correlation $r$")
    sp.max_ticks(ax, 5)
    return fig


@recipe("Latency with confidence intervals", 34)
def latency_strip(target, h, w):
    fig, ax = fig1(target, h, w)
    r = rng(1)
    est = {"Vision": (92, 84, 101), "Word": (148, 131, 160), "Sentence": (186, 170, 209)}
    TC.latency_strip(ax, est, COLORS3, subjects={k: r.normal(v[0], 14, 8) for k, v in est.items()},
                     xlabel="Onset latency (ms), 95% bootstrap CI")
    return fig


@recipe("Paired difference with equivalence margin")
def difference_curve(target, h, w):
    t, X = curves(n=12, seed=4)
    d = X["Sentence"] - X["Word"]
    d = d - 0.6 * d.mean(0) * (t > 330)
    fig, ax = fig1(target, h, w)
    TC.difference_curve(ax, t, d, color=T, bound=0.015, sig=fake_mask(d),
                        ylabel="Sentence − word (Δ$r$)")
    sp.max_ticks(ax, 5)
    return fig


@recipe("Temporal generalisation", 70)
def tg_matrix(target, h, w):
    t = np.arange(-100, 601, 10.0)
    a, b = np.meshgrid(t, t)
    on = (a > 60) & (b > 60)
    M = 0.5 + on * (0.16 * np.exp(-((a - b) / 45) ** 2) * np.exp(-((a + b - 300) / 350) ** 2)
                    + 0.07 * (a > 220) * (b > 220) * np.exp(-((a + b) / 2 - 330) ** 2 / 2e4))
    M += smooth(smooth(rng().normal(0, 0.012, M.shape), 1).T, 1).T
    fig, ax = fig1(target, h, w)
    TC.tg_matrix(ax, M, t, chance=0.5, vmax=0.66, sig=smooth(smooth(M, 2).T, 2).T > 0.525, offset=100)
    ax.set_xticks([0, 200, 400, 600]), ax.set_yticks([0, 200, 400, 600])
    return fig


@recipe("Bayes factors over time", 42)
def bf_strip(target, h, w):
    t, X = curves(seed=3)
    m = X["Word"].mean(0) / (X["Word"].std(0, ddof=1) / np.sqrt(8))
    fig, ax = fig1(target, h, w)
    TC.bf_strip(ax, t, 10 ** (0.42 * m ** 1.0 - 0.75))
    ax.set_xlabel("Time (ms)")
    return fig


@recipe("Small multiples, shared scale", 70, "double")
def small_multiples(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, nrows=2, ncols=4)
    data = {r: curves(seed=i, amp=np.array([0.11, 0.075, 0.09]) * (1 - 0.09 * i)) for i, r in enumerate(ROIS[:7])}

    def draw(a, k):
        t, X = data[k]
        TC.timecourse(a, t, X, COLORS3, label=None, chance=0, sig={q: fake_mask(v) for q, v in X.items()})
        sp.max_ticks(a, 4)
    TC.small_multiples(ax, ROIS[:7], draw, ylabel="Partial $r$")
    last = ax.flat[7]
    last.set_visible(True), last.set_axis_off()
    sp.timecourse.key(last, COLORS3, loc="center left")
    return fig


@recipe("Which sensors: head inset")
def head_inset(target, h, w):
    t, X = curves()
    fig, ax = fig1(target, h, w)
    TC.timecourse(ax, t, {"Vision": X["Vision"]}, COLORS3, chance=0, ylabel="Partial correlation $r$")
    i = info64()
    SE.head_inset(ax, i, [c for c in i["ch_names"] if c.startswith(("O", "PO", "Iz"))], color=V)
    sp.max_ticks(ax, 5)
    return fig


@recipe("Topomap strip with cluster sensors", 62, "double")
def topomap_strip(target, h, w):
    i = info64()
    P = np.array([c["loc"][:3] for c in i["chs"]])
    r = rng(2)
    win = [(60, 100), (100, 150), (150, 200), (200, 300), (300, 400), (400, 500)]
    amp = np.array([[0.5, 1, 0.7, 0.4, 0.2, 0.05], [0.05, 0.3, 0.8, 0.9, 0.5, 0.2], [0, 0.15, 0.6, 1, 0.8, 0.4]])
    cen = np.array([[0, -0.1, 0.0], [-0.06, -0.06, 0.02], [0.02, -0.03, 0.07]])
    val = np.stack([np.exp(-((P - c) ** 2).sum(1) / 0.0035)[:, None] * a for c, a in zip(cen, amp)]) * 0.1
    val += r.normal(0, 0.006, val.shape)
    fig, ax = sp.figure(target, w, height_mm=h, nrows=3, ncols=6)
    SE.topomap_strip(ax, val, i, win, sig=val > 0.035, row_labels=list(COLORS3), row_colors=list(COLORS3.values()),
                     label="Partial $r$")
    return fig


@recipe("ROI forest: subjects, mean, CI", 72)
def roi_forest(target, h, w):
    fig, ax = fig1(target, h, w)
    X = {"DINOv3": roi_data([.10, .09, .085, .07, .05, .045, .05, .055], seed=1),
         "SigLIP 2": roi_data([.03, .035, .045, .06, .085, .09, .08, .09], seed=2)}
    E.roi_forest(ax, X, ROIS, AREAS, {"DINOv3": BLUE, "SigLIP 2": RED}, sig={k: v.mean(0) > 0.04 for k, v in X.items()},
                 xlabel="Unique $R^2$ (mean, 95% CI, n = 8)")
    return fig


@recipe("ROI bars against one reference", 52)
def roi_bars(target, h, w):
    fig, ax = fig1(target, h, w)
    names = ROIS[:3] + ROIS[4:6]
    X = {"Pixels": roi_data([.14, .12, .1, .04, .03], seed=1), "ResNet-50": roi_data([.2, .21, .2, .16, .17], seed=2),
         "DINOv3": roi_data([.24, .25, .25, .22, .24], seed=3)}
    E.roi_bars(ax, X, names, {"Pixels": GREY, "ResNet-50": "#7FA3D1", "DINOv3": BLUE}, reference="DINOv3",
               sig={"Pixels": [1] * 5, "ResNet-50": [0, 1, 1, 1, 1]}, ylabel="RDM correlation",
               ceiling=[[.31, .35], [.32, .36], [.3, .35], [.27, .33], [.29, .34]])
    return fig


@recipe("Verdict grid", 50)
def verdict_grid(target, h, w):
    fig, ax = fig1(target, h, w)
    v = np.array([[8.1, 2.2, 3.4], [6.0, 3.1, 4.8], [4.2, 4.4, 5.9], [1.1, 3.9, 6.6], [0.4, 0.8, 2.9]])
    E.verdict_grid(ax, v, v > 2.5, ["Occipital", "Occ.-temporal", "Parietal", "Central", "Frontal"], list(COLORS3), COLORS3)
    return fig


@recipe("Variance partition per ROI", 66)
def partition_bars(target, h, w):
    fig, ax = fig1(target, h, w)
    a, b = roi_data([.19, .18, .17, .15, .14, .13, .15, .15], seed=1), roi_data([.13, .14, .15, .16, .19, .2, .18, .19], seed=2)
    ab = np.maximum(a, b) + rng(3).uniform(0.0, .02, a.shape)
    ab[:, 5] = b[:, 5] - 0.006
    p = ST_partition(a, b, ab)
    E.partition_bars(ax, p, ROIS, AREAS, {"A": BLUE, "shared": "#C9CCD1", "B": RED},
                     {"A": "DINOv3 only", "shared": "Shared", "B": "SigLIP 2 only"})
    return fig


def ST_partition(a, b, ab):
    return E.partition(a, b, ab)


@recipe("Euler diagrams with numbers", 46)
def venn_partition(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, ncols=2)
    E.venn_partition(ax[0], {"A": .031, "B": .058, "AB": .112}, ["DINOv3", "SigLIP 2"], [BLUE, RED], highlight="AB", nd=3)
    E.venn_partition(ax[1], {"A": .04, "B": .02, "C": .05, "AB": .01, "AC": .03, "BC": -.004, "ABC": .08},
                     ["Vision", "Word", "Sentence"], [V, W, T], nd=3)
    return fig


@recipe("Layer by ROI with peak and CI", 52)
def layer_roi_heatmap(target, h, w):
    L, pk = np.arange(24), np.array([5, 6, 8, 12, 17, 18, 16, 17])
    M = np.stack([a * np.exp(-((L - p) / 9.0) ** 2) for a, p in zip([.4, .38, .36, .3, .27, .29, .31, .3], pk)])
    M += rng().normal(0, 0.004, M.shape)
    fig, ax = fig1(target, h, w)
    b = M.argmax(1)
    E.layer_roi_heatmap(ax, M, [str(i + 1) for i in L], ROIS, normalize=True, peak_ci=np.c_[b - 2, b + 3])
    return fig


@recipe("Voxel density, model vs model", 62)
def voxel_density(target, h, w):
    r = rng()
    z = r.gamma(1.6, 0.07, 30000)
    fig, ax = fig1(target, h, w)
    E.voxel_density(ax, z + r.normal(0, .025, z.size), z * 1.12 + r.normal(0, .025, z.size), "DINOv3 $R^2$", "SigLIP 2 $R^2$")
    return fig


@recipe("Model zoo by class", 58, "double")
def model_strip(target, h, w):
    r = rng(5)
    cl = ["Supervised"] * 9 + ["Self-supervised"] * 8 + ["Language-aligned"] * 6 + ["Untrained"] * 5
    mu = np.r_[r.normal(.36, .035, 9), r.normal(.38, .03, 8), r.normal(.41, .03, 6), r.normal(.14, .02, 5)]
    X = mu + r.normal(0, .02, (8, len(mu))) + r.normal(0, .02, (8, 1))
    fig, ax = fig1(target, h, w)
    E.model_strip(ax, X, [f"model {i + 1}" for i in range(len(mu))], cl, [GREY, BLUE, RED, "#B9BDC4"], ceiling=(.5, .56),
                  open_=[c == "Untrained" for c in cl], ylabel="Encoding score ($r$)")
    return fig


@recipe("Scaling with bootstrap band")
def scaling_fit(target, h, w):
    r = rng(2)
    x = 10 ** np.r_[np.linspace(6.7, 9, 9), np.linspace(7.2, 9.6, 8), [7, 7.8, 8.6]]
    g = ["DINO"] * 9 + ["CLIP"] * 8 + ["CLIP"] * 3
    ex = np.r_[np.zeros(17, bool), np.ones(3, bool)]
    y = np.where(np.array(g) == "DINO", .10 + .025 * np.log10(x), .02 + .038 * np.log10(x)) + r.normal(0, .008, x.size)
    y[ex] = .19 + r.normal(0, .006, 3)
    fig, ax = fig1(target, h, w)
    E.scaling_fit(ax, x, y, g, {"DINO": BLUE, "CLIP": RED}, exclude=ex, extrapolate=1e10, ylabel="Encoding score ($r$)")
    ax.set_ylim(0.17, 0.45)
    ax.annotate("untrained", (x[-2], y[-2]), xytext=(0, 5), textcoords="offset points", ha="center",
                fontsize=ax.xaxis.get_ticklabels()[0].get_fontsize())
    return fig


@recipe("RSA model comparison")
def rsa_compare(target, h, w):
    r = rng(1)
    names = ["Pixels", "FF", "FF + LR", "CORnet-S", "Feedback"]
    X = np.array([.10, .19, .27, .26, .28]) + r.normal(0, .03, (20, 5)) + r.normal(0, .02, (20, 1))
    from scipy.stats import ttest_rel
    P = np.array([[1 if i == j else min(1, ttest_rel(X[:, i], X[:, j]).pvalue * 10) for j in range(5)] for i in range(5)])
    fig, ax = fig1(target, h, w)
    R.rsa_compare(ax, X, names, [GREY, "#E0A03B", "#2E8B57", "#6E5AA8", RED], ceiling=(.36, .41), ci=95, p_pair=P,
                  p_zero=[1e-4] * 5, p_ceiling=[1e-4] * 5)
    return fig


def rdm_data(n_cat=4, per=6, s=1.0, seed=0, between=1.0):
    r = rng(seed)
    c = r.normal(0, between, (n_cat, 30))
    X = np.repeat(c, per, 0) + r.normal(0, s, (n_cat * per, 30))
    return 1 - np.corrcoef(X)


CATS = ["Faces", "Bodies", "Scenes", "Objects"]
CATC = dict(zip(CATS, ["#C8553D", "#E0A03B", "#3255A4", "#2E8B57"]))


@recipe("RDM row, one scale", 46, "double")
def rdm_row(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, ncols=4)
    g = [(i * 6, i * 6 + 6, c) for i, c in enumerate(CATS)]
    D_ = {"V1": rdm_data(s=2.5), "IT": rdm_data(s=.8), "ResNet-50": rdm_data(s=1.3, seed=2), "DINOv3": rdm_data(s=.7, seed=3)}
    R.rdm_row(ax, D_, groups=g, group_colors=list(CATC.values()), rank=True)
    return fig


@recipe("MDS with stimuli", 70)
def mds_thumbs(target, h, w):
    fig, ax = fig1(target, h, w)
    cats = np.repeat(CATS[:3], 6)
    im = [face(i) if c == "Faces" else scene(i + 40) for i, c in enumerate(cats)]
    R.mds_thumbs(ax, rdm_data(3, 6, .8), im, cats, CATC, size=0.09)
    return fig


@recipe("Accuracy by occlusion and masking", 52, "double")
def difficulty_grid(target, h, w):
    r = rng()
    x = np.array([0, 15, 30, 45, 60, 75])
    P = ["35 ms", "50 ms", "150 ms", "Unmasked"]
    f = lambda top, slope: top - slope * (x / 75) ** 2
    human = np.stack([f(.86 + .03 * i, .3 - .045 * i) for i in range(4)])
    mk = lambda m, n, s: np.clip(m + r.normal(0, s, (n, 4, 6)) + r.normal(0, s, (n, 1, 1)), .4, 1)
    data = {"Humans": mk(human, 20, .025), "Feedforward": mk(np.stack([f(.93, .4)] * 4), 5, .01),
            "Recurrent": mk(np.stack([f(.95, .24)] * 4), 5, .01)}
    fig, ax = sp.figure(target, w, height_mm=h, ncols=4)
    B.difficulty_grid(ax, x, data, P, {"Humans": "#2B2B2B", "Feedforward": "#E0A03B", "Recurrent": BLUE}, chance=.5,
                      styles={"Feedforward": dict(ls=(0, (3, 1.5)))}, ylim=(.45, 1.0))
    return fig


@recipe("Dumbbell: change per item", 46)
def dumbbell(target, h, w):
    fig, ax = fig1(target, h, w)
    B.dumbbell(ax, [.52, .47, .44, .40, .36], [.55, .56, .49, .39, .45], ["Layer 1", "Layer 2", "Layer 3", "Layer 4", "Embedding"],
               color=BLUE, labels=("Feedforward", "+ feedback"), xlabel="Fit to IT (Spearman ρ)")
    sp.max_ticks(ax, 4, "x")
    return fig


@recipe("Paired data with difference axis")
def paired_slope(target, h, w):
    r = rng(1)
    a = r.normal(.62, .06, 14)
    fig, ax = sp.figure(target, w, height_mm=h, ncols=2, width_ratios=[1.6, 1])
    B.paired_slope(ax[0], a, a + r.normal(.05, .03, 14), ("Masked", "Unmasked"), [GREY, RED], ylabel="Accuracy")
    ax[1].set_visible(False)
    return fig


@recipe("Specification curve", 82, "double")
def spec_curve(target, h, w):
    r = rng(3)
    import itertools
    C_ = {"Distance": ["Pearson", "cv-Euclidean", "Crossnobis"], "Window": ["50–120 ms", "120–250 ms", "50–250 ms"],
          "Units": ["all", "reliable"], "Scaling": ["raw", "z", "noise SD"]}
    cmb = np.array(list(itertools.product(*C_.values())), object)
    e = .03 + .03 * (cmb[:, 1] == "120–250 ms") + .02 * (cmb[:, 2] == "reliable") - .015 * (cmb[:, 0] == "Pearson") + r.normal(0, .012, len(cmb))
    se = r.uniform(.012, .022, len(cmb))
    fig, ax = sp.figure(target, w, height_mm=h, nrows=2, height_ratios=[1, 1.35])
    B.spec_curve(ax[0], ax[1], e, e - 2 * se, e + 2 * se, {k: cmb[:, i] for i, k in enumerate(C_)}, highlight=31, color=BLUE,
                 ylabel="Recurrence gain (Δρ)")
    return fig


@recipe("Stimulus grid", 50)
def stimulus_grid(target, h, w):
    fig, ax = fig1(target, h, w)
    lv = [0, .15, .3, .45, .6, .75]
    B.stimulus_grid(ax, [[face(i, occ=o) for o in lv] for i in range(3)], ["ID 1", "ID 2", "ID 3"],
                    [f"{100 * o:.0f}%" for o in lv], first_gap=0.15)
    return fig


def fake_flat(H_=220, W_=460):
    y, x = np.mgrid[0:H_, 0:W_]
    c = [(110, 110), (110, 345)]
    q = [np.hypot((y - a) / 1.0, (x - b) / 1.02) + 6 * np.sin(5 * np.arctan2(y - a, x - b)) for a, b in c]
    ins = np.minimum(*q) < 98
    r = rng(1)
    from scipy.ndimage import gaussian_filter
    curv = gaussian_filter(r.normal(size=(H_, W_)), 5)
    curv[~ins] = np.nan
    bump = lambda cy, cx, s: np.exp(-(((y - cy) ** 2 + (x - cx) ** 2) / (2 * s * s)))
    tex = gaussian_filter(r.normal(size=(H_, W_)), 3) * 1.1
    early = bump(110, 175, 38) + bump(110, 280, 38)
    late = bump(150, 95, 34) + bump(150, 360, 34)
    a, b = np.clip(early + .35 * late + tex * .5, 0, None) * .16, np.clip(late + .3 * early + tex * .5, 0, None) * .16
    a[~ins], b[~ins] = np.nan, np.nan
    rois = {"V1": (bump(110, 185, 14) + bump(110, 270, 14)) > .6, "FFA": (bump(160, 100, 9) + bump(160, 355, 9)) > .6}
    return a, b, curv, rois


@recipe("Flatmap: which model, how much", 48, "double")
def flat_balance(target, h, w):
    a, b, curv, rois = fake_flat()
    fig, ax = sp.figure(target, w, height_mm=h, ncols=3, width_ratios=[1, 1, .28])
    im = F.show_array(ax[0], a, curv, cmap="flat.magma", vmin=0, vmax=.16, threshold=.03, rois=rois)
    F.colorbar(fig, im, ax[0], "Unique $R^2$, model A")
    F.show_array(ax[1], F.balance2d(a, b, amax=.16), curv, rois=rois)
    k = ax[2]
    F.legend_balance(k, ("Model A", "Model B"), amax=.16)
    return fig


@recipe("Flatmap: conjunction with counts", 50)
def flat_overlap(target, h, w):
    a, b, curv, rois = fake_flat()
    fig, ax = fig1(target, h, w)
    rgba, inf = F.overlap_map({"Model A": np.nan_to_num(a) > .06, "Model B": np.nan_to_num(b) > .06}, [BLUE, "#E0A03B"])
    F.show_array(ax, rgba, curv, theme="light", rois=rois)
    sp.timecourse.key(ax, {k: c for k, (c, _) in inf.items()}, {k: f"{k} ({n:,})" for k, (_, n) in inf.items()},
                      loc="upper center", bbox_to_anchor=(.5, 0), marker="s", ncols=3, columnspacing=1)
    return fig


def two_well(P):
    x, y = P[:, 0], P[:, 1]
    return np.c_[x - x ** 3 - .25 * y, -1.2 * y + .35 * x * (1 - x ** 2)]


def rollout(f, x0, n=260, dt=.04, noise=0.0, seed=0):
    r, X = rng(seed), [np.array(x0, float)]
    for _ in range(n):
        X.append(X[-1] + dt * f(X[-1][None])[0] + noise * r.normal(size=2))
    return np.array(X)


@recipe("Flow field, masked to data", 66)
def flow_field(target, h, w):
    tr = [rollout(two_well, p, noise=.012, seed=i) for i, p in enumerate([(-.1, 1.2), (.15, -1.1), (1.7, .9), (-1.6, -.8)])]
    fig, ax = fig1(target, h, w)
    D.flow_field(ax, two_well, (-1.9, 1.9), (-1.4, 1.4), tr, [RED, BLUE, BLUE, RED], support=np.concatenate(tr), radius=.5,
                 fixed_points=[(-1, 0, "stable"), (1, 0, "stable"), (0, 0, "saddle")])
    return fig


@recipe("Speed landscape", 66)
def speed_landscape(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, subplot_kw=dict(projection="3d"))
    D.speed_landscape(ax, two_well, (-1.6, 1.6), (-1.1, 1.1), rollout(two_well, (.05, 1.0)), color=RED)
    return fig


def traj3(k):
    s = np.linspace(0, 1, 120)
    a = 2 * np.pi * s * .9
    return np.c_[np.cos(a) * (1 + .25 * k), np.sin(a) * (1 + .1 * k), k * .55 * s + .25 * np.sin(2 * a)]


@recipe("3-D trajectories with depth cues", 66)
def trajectories_3d(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, subplot_kw=dict(projection="3d"))
    D.trajectories_3d(ax, {"Low": traj3(-1), "Mid": traj3(0), "High": traj3(1)}, ["#B9C6DE", "#6F8FC4", "#1F3B6E"], events={"go": 60})
    return fig


def act_maps(k=5, n=14, seed=0):
    from scipy.ndimage import gaussian_filter
    return np.stack([gaussian_filter(rng(seed + i).normal(size=(n, n)), 1.4) for i in range(k)])


@recipe("Model schematic from real activations", 54, "double")
def feature_stack(target, h, w):
    fig, ax = fig1(target, h, w)
    sp.freeze_layout(fig)
    W_, H_ = S.canvas(ax)
    a = H.feature_stack(ax, [face(1)], (4, H_ * .3), size=20, squeeze=.8, shear=0, label="Input")
    x, pts = 34, [a]
    for i, (sz, lab, sub) in enumerate([(20, "V1-like", "56×56×64"), (16, "V4-like", "28×28×128"), (12, "IT-like", "14×14×256")]):
        q = H.feature_stack(ax, act_maps(5, 18 - 4 * i, 10 * i), (x, H_ * .3 + (20 - sz) / 2), size=sz, label=lab, sublabel=sub)
        pts.append(q)
        x += 34
    out = (x + 4, H_ * .3 + 10)
    S.box(ax, (x + 2, H_ * .3 + 6), 20, 8, "Identity", fc="#E7ECF5", ec=BLUE)
    for p, q in zip(pts, pts[1:]):
        S.arrow(ax, (p["right"][0], out[1]), (q["left"][0], out[1]))
    S.arrow(ax, (pts[-1]["right"][0], out[1]), (x + 1.4, out[1]))
    S.arrow(ax, (pts[-1]["top"][0], H_ * .3 + 23), (pts[1]["top"][0], H_ * .3 + 23), color=RED, rad=.12)
    ax.text((pts[-1]["top"][0] + pts[1]["top"][0]) / 2, H_ * .3 + 28, "top-down feedback", ha="center", va="bottom")
    return fig


@recipe("Sorted raster under its stimuli", 70, "double")
def raster_with_stimuli(target, h, w):
    r = rng(2)
    n, t = 300, np.arange(0, 12, .05)
    pref, on = r.uniform(0, 1, n), np.arange(0, 12, 1.5)
    stim = np.linspace(.06, .94, len(on))[r.permutation(len(on))]
    A = r.normal(0, .5, (n, len(t)))
    for o, s_ in zip(on, stim):
        k = (t > o + .08) * np.exp(-(t - o - .08) / .6)
        A += 3 * np.exp(-((pref - s_) / .09) ** 2)[:, None] * k
    fig, ax = sp.figure(target, w, height_mm=h, nrows=3, height_ratios=[.3, 1, .22])
    H.raster_with_stimuli(ax[0], ax[1], A, t, [scene(i) for i in range(len(on))], on, 1.2, sort=np.argsort(pref),
                          trace=A.mean(0), ax_trace=ax[2])
    return fig


@recipe("Embedding: density, thumbnails, quality", 76)
def density_embedding(target, h, w):
    r = rng(0)
    n = 24000
    k = r.integers(0, 4, n)
    c = r.normal(0, 4, (4, 12))
    X = c[k] + r.normal(0, 1.3, (n, 12)) * (1 + .4 * k[:, None])
    from sklearn.decomposition import PCA
    Z = PCA(2, random_state=0).fit_transform(X)
    lib = {q: [face(j) if q == 0 else scene(j + 30 * q) for j in range(10)] for q in range(4)}
    im = [lib[a][i % 10] for i, a in enumerate(k)]
    fig, ax = fig1(target, h, w)
    H.density_embedding(ax, Z, np.array(CATS)[k], CATC, images=im, n_thumbs=16, X=X, labels=("PC 1", "PC 2"))
    return fig


@recipe("Model and brain sheets, same settings", 52)
def topographic_sheet(target, h, w):
    from scipy.ndimage import gaussian_filter
    fig, ax = sp.figure(target, w, height_mm=h, ncols=2)
    for a, s, nm in zip(ax, (0, 1), ("Model IT", "Human VTC")):
        v = gaussian_filter(rng(s).normal(size=(60, 60)), 5)
        H.topographic_sheet(a, v / v.std() * 2, (30, 30), vlim=5, contour=3, scale_mm=10, title=nm,
                            label="Face selectivity ($t$)" if s else None)
    sp.compare(ax)
    return fig


@recipe("Feature circuit", 50)
def circuit_graph(target, h, w):
    fig, ax = fig1(target, h, w)
    sp.freeze_layout(fig)
    W_, H_ = S.canvas(ax)
    x, y = W_ / 100, H_ / 50
    N = {"a": dict(xy=(18 * x, 7 * y), text="edges", group="Early", value=.9), "b": dict(xy=(50 * x, 7 * y), text="curves", group="Early", value=.7),
         "c": dict(xy=(82 * x, 7 * y), text="occluder", group="Early", value=.8), "d": dict(xy=(34 * x, 25 * y), text="eye", group="Mid", value=.6),
         "e": dict(xy=(68 * x, 25 * y), text="mouth", group="Mid", value=.2), "f": dict(xy=(50 * x, 43 * y), text="identity 7", group="Late", value=.75)}
    H.circuit_graph(ax, N, [("a", "d", 1), ("b", "d", .6), ("b", "e", .5), ("c", "e", -.9), ("d", "f", 1), ("e", "f", .3)],
                    {"Early": GREY, "Mid": BLUE, "Late": RED}, width=17 * x)
    return fig


# ------------------------------------------------------------------ complete figures

@recipe("FIGURE EEG: when, where, how sure", 118, "double")
def fig_eeg(target, h, w):
    t, X = curves(n=8)
    i = info64()
    fig, ax = sp.figure(target, w, height_mm=h, mosaic=[["A"] * 5 + ["C"] * 2, ["B"] * 5 + ["C"] * 2,
                        [f"T{j}" for j in range(7)]], height_ratios=[1.25, .42, .62])
    TC.timecourse(ax["A"], t, X, COLORS3, ci="within", chance=0, stim=[(0, 100, "image")], xlabel="",
                  sig={k: fake_mask(v) for k, v in X.items()}, ylabel="Partial correlation $r$")
    SE.head_inset(ax["A"], i, [c for c in i["ch_names"] if c.startswith(("O", "PO", "P"))], loc=(.86, .66, .13, .34))
    est = {"Vision": (72, 64, 81), "Word": (138, 121, 150), "Sentence": (180, 164, 203)}
    r = rng(1)
    TC.latency_strip(ax["B"], est, COLORS3, subjects={k: r.normal(v[0], 12, 8) for k, v in est.items()},
                     xlabel="Time (ms)")
    ax["B"].set_xlim(ax["A"].get_xlim()), ax["A"].tick_params(labelbottom=False)
    v = np.array([[8.1, 2.2, 3.4], [6.0, 3.1, 4.8], [4.2, 4.4, 5.9], [1.1, 3.9, 6.6], [0.4, 0.8, 2.9]])
    E.verdict_grid(ax["C"], v, v > 2.5, ["Occipital", "Occ.-temp.", "Parietal", "Central", "Frontal"], list(COLORS3), COLORS3)
    ax["C"].text(.5, -.01, "Peak $r$ × 100", transform=ax["C"].transAxes, ha="center", va="top")
    axs = np.array([[ax[f"T{j}"] for j in range(7)]])
    P = np.array([c["loc"][:3] for c in i["chs"]])
    amp = [.1, .5, 1, .9, .6, .3, .1]
    val = np.stack([np.exp(-((P - [0, -.08, .03 + .008 * j]) ** 2).sum(1) / .0035) * a for j, a in enumerate(amp)], 1)[None] * .1
    SE.topomap_strip(axs, val + r.normal(0, .005, val.shape), i, [(a, a + 50) for a in range(50, 400, 50)], sig=val > .04, label="Sentence $r$")
    sp.label_panels(fig, [ax["A"], ax["B"], ax["C"], axs[0, 0]], align="column")
    return fig


@recipe("FIGURE fMRI: who explains what, where", 128, "double")
def fig_fmri(target, h, w):
    a_, b_, curv, rois = fake_flat()
    fig, ax = sp.figure(target, w, height_mm=h, mosaic="AAB;CDD", width_ratios=[1, 1, .55], height_ratios=[.8, 1])
    F.show_array(ax["A"], F.balance2d(a_, b_, amax=.16), curv, rois=rois)
    k = ax["B"]
    F.legend_balance(k, ("DINOv3 unique $R^2$", "SigLIP 2 unique $R^2$"), amax=.16)
    E.venn_partition(ax["C"], {"A": .031, "B": .058, "AB": .112}, ["DINOv3", "SigLIP 2"], ["#D9473F", "#3255A4"], nd=3)
    a, b = roi_data([.19, .18, .17, .15, .14, .13, .15, .15], seed=1), roi_data([.13, .14, .15, .16, .19, .2, .18, .19], seed=2)
    E.partition_bars(ax["D"], E.partition(a, b, np.maximum(a, b) + rng(3).uniform(0, .02, a.shape)), ROIS, AREAS,
                     {"A": "#D9473F", "shared": "#C9CCD1", "B": "#3255A4"}, {"A": "DINOv3 only", "shared": "Shared", "B": "SigLIP 2 only"})
    sp.label_panels(fig, ax, align="column")
    return fig


@recipe("FIGURE occlusion: behaviour to representation", 140, "double")
def fig_occlusion(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, mosaic="AAAA;BCDE;FFGG", height_ratios=[.55, 1, 1.15])
    lv = [0, .15, .3, .45, .6, .75]
    B.stimulus_grid(ax["A"], [[face(i, occ=o) for i in (1, 2) for o in lv]], col_labels=[f"{100 * o:.0f}%" for o in lv] * 2)
    r, x = rng(), np.array([0, 15, 30, 45, 60, 75])
    f = lambda top, s: top - s * (x / 75) ** 2
    hum = np.stack([f(.86 + .03 * i, .3 - .045 * i) for i in range(4)])
    mk = lambda m, n, s: np.clip(m + r.normal(0, s, (n, 4, 6)) + r.normal(0, s, (n, 1, 1)), .4, 1)
    B.difficulty_grid([ax[k] for k in "BCDE"], x, {"Humans": mk(hum, 20, .025), "Feedforward": mk(np.stack([f(.93, .4)] * 4), 5, .01),
                      "Recurrent": mk(np.stack([f(.95, .24)] * 4), 5, .01)}, ["35 ms", "50 ms", "150 ms", "Unmasked"],
                      {"Humans": "#2B2B2B", "Feedforward": "#E0A03B", "Recurrent": BLUE}, chance=.5, ylim=(.45, 1))
    X = np.array([.10, .19, .27, .26, .28]) + r.normal(0, .03, (20, 5)) + r.normal(0, .02, (20, 1))
    from scipy.stats import ttest_rel
    P = np.array([[1 if i == j else min(1, ttest_rel(X[:, i], X[:, j]).pvalue * 10) for j in range(5)] for i in range(5)])
    R.rsa_compare(ax["F"], X, ["Pixels", "FF", "FF + LR", "CORnet-S", "Feedback"], [GREY, "#E0A03B", BLUE, "#6E5AA8", RED],
                  ceiling=(.36, .41), ci=95, p_pair=P, p_zero=[1e-4] * 5, p_ceiling=[1e-4] * 5, ylabel="Fit to IT ($r$)")
    ids = np.repeat(["ID 1", "ID 2", "ID 3"], 6)
    R.mds_thumbs(ax["G"], rdm_data(3, 6, .8), [face(int(q[-1]), occ=lv[i % 6]) for i, q in enumerate(ids)], ids,
                 {"ID 1": RED, "ID 2": "#E0A03B", "ID 3": BLUE}, size=.1)
    sp.label_panels(fig, [ax[k] for k in "ABFG"], align="column")
    return fig


@recipe("FIGURE model overview", 104, "double")
def fig_model(target, h, w):
    fig, ax = sp.figure(target, w, height_mm=h, mosaic="AAA;BCD", height_ratios=[1.05, 1.15])
    tr = [rollout(two_well, p, noise=.012, seed=i) for i, p in enumerate([(-.1, 1.2), (.15, -1.1), (1.7, .9), (-1.6, -.8)])]
    D.flow_field(ax["B"], two_well, (-1.9, 1.9), (-1.4, 1.4), tr, [RED, BLUE, BLUE, RED], support=np.concatenate(tr), radius=.5,
                 fixed_points=[(-1, 0, "stable"), (1, 0, "stable"), (0, 0, "saddle")], n=13)
    t, X = curves(n=12, seed=4)
    TC.difference_curve(ax["C"], t, X["Sentence"] - X["Word"], color=BLUE, sig=fake_mask(X["Sentence"] - X["Word"]), ylabel="Feedback gain (Δ$r$)")
    B.dumbbell(ax["D"], [.52, .47, .44, .36], [.55, .56, .49, .45], ["V1-like", "V4-like", "IT-like", "Identity"], color=RED,
               labels=("Feedforward", "+ feedback"), xlabel="Fit to IT (ρ)")
    sp.max_ticks(ax["C"], 4), sp.max_ticks(ax["D"], 4, "x")
    sp.label_panels(fig, ax, align="column")
    sp.freeze_layout(fig)
    W_, H_ = S.canvas(ax["A"])
    a, y0 = ax["A"], H_ * .2
    p = [H.feature_stack(a, [face(1, occ=.45)], (6, y0), size=16, squeeze=.9, shear=0, label="Occluded face")]
    xx = 40
    for i, (sz, lab) in enumerate([(16, "V1-like"), (13, "V4-like"), (10, "IT-like")]):
        p.append(H.feature_stack(a, act_maps(5, 18 - 4 * i, 10 * i), (xx, y0 + (16 - sz) / 2), size=sz, label=lab))
        xx += 34
    S.box(a, (xx + 2, y0 + 4), 20, 8, "Identity", fc="#E7ECF5", ec=BLUE)
    for q, s_ in zip(p, p[1:]):
        S.arrow(a, (q["right"][0], y0 + 8), (s_["left"][0], y0 + 8))
    S.arrow(a, (p[-1]["right"][0], y0 + 8), (xx + 1.4, y0 + 8))
    S.arrow(a, (p[3]["top"][0], y0 + 18), (p[1]["top"][0], y0 + 19), color=RED, rad=.12)
    a.text((p[3]["top"][0] + p[1]["top"][0]) / 2, y0 + 23.5, "top-down feedback", ha="center", va="bottom")
    return fig


# ------------------------------------------------------------------ driver

def render(name, out, target="nature", dpi=220):
    warnings.filterwarnings("ignore", message=".*Glyph.*")
    f, title, h, w = GALLERY[name]
    with sp.context("clean", target):
        fig = f(target, h, w)
        found = sp.check.lint(fig, target, verbose=False)
        fig.savefig(Path(out) / f"{name}.png", dpi=dpi)
        if name.startswith("fig_"):
            fig.savefig(Path(out) / f"{name}.pdf", dpi=300)
        sp.export.close(fig)
    return name, [f"{x.severity} {x.rule}: {x}" for x in found]


def contact_sheet(out, names):
    from PIL import Image
    import matplotlib.pyplot as plt
    names = [n for n in names if not n.startswith("fig_")]
    nc = 5
    nr = -(-len(names) // nc)
    fig, ax = plt.subplots(nr, nc, figsize=(15, 2.75 * nr))
    for a in ax.flat:
        a.set_axis_off()
    for a, n in zip(ax.flat, names):
        a.imshow(Image.open(Path(out) / f"{n}.png").convert("RGB"), interpolation="antialiased")
        a.set_title(n, fontsize=9, loc="left", weight="bold")
    fig.subplots_adjust(.01, .005, .99, .975, .05, .14)
    fig.savefig(Path(out) / "_contact_sheet.png", dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?", default=str(Path(__file__).resolve().parent.parent / "examples" / "recipes"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--target", default="nature")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    names = a.names or list(GALLERY)
    from joblib import Parallel, delayed

    def safe(n):
        try:
            return render(n, a.out, a.target)
        except Exception:
            import traceback
            return n, ["FAILED " + traceback.format_exc()[-700:]]
    bad = 0
    for n, msgs in Parallel(a.jobs)(delayed(safe)(n) for n in names):
        bad += any(m.startswith("FAILED") for m in msgs)
        print(f"{n:22s}", "ok" if not msgs else "\n     " + "\n     ".join(msgs))
    if not a.names and not bad:
        contact_sheet(a.out, names)
    return bad


if __name__ == "__main__":
    sys.exit(main())
