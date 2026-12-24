"""Regression tests: one per bug found in sciplot 1.0, plus the statistics helpers."""
import warnings

import matplotlib as mpl
import numpy as np
import pytest

import sciplot as sp
from sciplot import annotate as A, color as C, encoding as E, hero, neuro, rsa, schematic, stats, timecourse as TC

R = np.random.default_rng(0)


def test_fmt_p_edge_cases():
    assert A.fmt_p(0, n_perm=999) == "P < 0.001"
    assert A.fmt_p(0, n_perm=9999) == "P < 0.0001"
    assert A.fmt_p(np.nan) == "P = n/a"
    with pytest.warns(UserWarning):
        A.fmt_p(0)
    assert "0.012" in A.fmt_p(0.012)


def test_stars_nan_is_not_ns():
    assert A.stars(np.nan) == "n/a" and A.stars(0.2) == "n.s." and A.stars(0.001) != "n.s."


def test_sig_bracket_prints_exact_p_by_default():
    _, ax = sp.figure()
    sp.sig_bracket(ax, 0, 1, 1, 0.012)
    assert any("0.012" in t.get_text() for t in ax.texts)
    sp.sig_bracket(ax, 0, 1, 2, 0.012, style="stars")
    assert any(t.get_text() == "*" for t in ax.texts)


def test_context_switches_and_restores_theme():
    before = sp.theme_colors()
    with sp.context("dark", "slide"):
        assert C.to_hex(C.to_rgb(sp.theme_colors()["bg"])).lower() == mpl.rcParams["figure.facecolor"].lower()
    assert sp.theme_colors() == before
    with pytest.raises(RuntimeError):
        with sp.context("dark", "slide"):
            raise RuntimeError
    assert sp.theme_colors() == before


def test_raincloud_constant_data():
    _, ax = sp.figure()
    neuro.raincloud(ax, [np.ones(10), R.normal(size=10)], ["C0", "C1"])


def test_paired_unequal_groups_message():
    _, ax = sp.figure()
    with pytest.raises(ValueError, match="same subjects"):
        neuro.dots_and_summary(ax, [np.ones(4), np.ones(5)], ["C0", "C1"], paired=True)


def test_mean_ci_n1_warns_and_tint_is_opaque():
    _, ax = sp.figure()
    with pytest.warns(UserWarning, match="n < 2"):
        neuro.mean_ci(ax, np.arange(5), np.ones((1, 5)), "#123456")
    assert not ax.collections
    neuro.mean_ci(ax, np.arange(5), R.normal(size=(6, 5)), "#123456", tint=True)
    assert ax.collections[-1].get_facecolor()[0, 3] == 1


def test_canvas_keeps_scale_after_freeze():
    fig, ax = sp.figure("nature", "double", height_mm=60, mosaic="AB")
    ax["B"].plot([0, 1], [0, 1000]), ax["B"].set_ylabel("a long label")
    sp.freeze_layout(fig)
    w, _ = schematic.canvas(ax["A"])
    fig.canvas.draw()
    assert ax["A"].get_window_extent().width / fig.dpi * 25.4 == pytest.approx(w, rel=1e-3)


def test_letters_align_in_column():
    fig, ax = sp.figure("nature", "double", height_mm=80, mosaic="AB;CD")
    ax["A"].set_ylabel("y"), ax["C"].set_yticks([]), ax["A"].plot([0, 1], [0, 1e5])
    out = sp.label_panels(fig, ax, align="column")
    xs = {t.get_text(): t.get_window_extent().x0 for t in fig.texts if t.get_text() in "abcd"}
    assert out is not None or xs
    assert abs(xs["a"] - xs["c"]) < 1


def test_label_lines_modes():
    _, ax = sp.figure()
    x = np.linspace(0, 1, 50)
    ls = [ax.plot(x, a * np.exp(-((x - m) / .1) ** 2))[0] for a, m in ((1, .3), (.8, .6))]
    ink = sp.label_lines(ax, ls, ["a", "b"], place="auto", text="ink")
    assert {t.get_color() for t in ink} == {mpl.rcParams["text.color"]} or len({t.get_color() for t in ink}) == 1
    col = sp.label_lines(ax, ls, ["a", "b"], text="color")
    assert all(C.contrast_ratio(C.to_hex(C.to_rgb(t.get_color())), "#FFFFFF") >= 4.49 for t in col)


def test_within_sem_matches_paired_t():
    """With two conditions, sqrt(2) x within-SEM equals the SEM of the paired difference."""
    X = R.normal(size=(12, 2)) + R.normal(0, 5, (12, 1))
    d = X[:, 0] - X[:, 1]
    assert np.sqrt(2) * stats.within_sem(X)[0] == pytest.approx(d.std(ddof=1) / np.sqrt(12))


def test_t_ci_matches_scipy():
    from scipy import stats as st
    x = R.normal(size=20)
    m, lo, hi = stats.t_ci(x)
    assert (lo, hi) == pytest.approx(st.t.interval(.95, 19, x.mean(), st.sem(x)))


def test_runs():
    assert stats.runs([0, 1, 1, 0, 1]) == [(1, 2), (4, 4)] and stats.runs([0, 0]) == []


def test_caption_never_claims_onset():
    assert "not estimates of effect onset" in stats.cluster_caption()


def test_sig_strip_covers_samples_and_clears_data():
    fig, ax = sp.figure()
    t = np.arange(0, 100, 10.0)
    ax.plot(t, np.zeros(10)), ax.set_xlim(0, 90)
    m = np.zeros(10, bool)
    m[3:5] = True
    (p,) = TC.sig_strip(ax, t, {"a": m}, {"a": "#000000"})
    assert (p.get_x(), p.get_width()) == (25, 20)
    fig.canvas.draw()
    assert p.get_window_extent().y1 < ax.transData.transform((0, 0))[1]
    with pytest.raises(ValueError):
        TC.sig_strip(ax, t, {"a": m[:-1]}, {"a": "#000000"})


def test_latency_needs_interval():
    _, ax = sp.figure()
    with pytest.raises(ValueError, match="confidence"):
        TC.latency_strip(ax, {"a": 120})
    with pytest.raises(ValueError, match="outside"):
        TC.latency_strip(ax, {"a": (120, 130, 140)})


def test_equivalence_uses_90_ci():
    t = np.arange(20.0)
    d = R.normal(0, .01, (15, 20))
    _, l90, h90 = stats.t_ci(d, 90)
    _, ax = sp.figure()
    TC.difference_curve(ax, t, d, bound=.004)
    n = sum(p.get_width() for p in ax.patches if p.get_facecolor()[3] == 0)
    want = sum(min(b + .5, 19) - max(a - .5, 0) for a, b in stats.runs((l90 > -.004) & (h90 < .004)))
    assert n == pytest.approx(want)


def test_partition_identity_and_negative_parts_shown():
    a, b, ab = R.uniform(.1, .2, (3, 4, 5))
    p = E.partition(a, b, ab)
    assert np.allclose(p["A"] + p["shared"] + p["B"], ab)
    _, ax = sp.figure()
    E.partition_bars(ax, {"A": np.array([.1, -.02]), "B": np.array([.1, .1])}, ["x", "y"])
    assert ax._sciplot_negative and ax.get_xlim()[0] < 0


def test_venn_areas():
    _, ax = sp.figure()
    assert E.venn_partition(ax, {"A": .03, "B": .06, "AB": .11}, ["a", "b"])
    r = sorted({round(c.radius, 9) for c in ax.patches})
    assert (r[0] / r[1]) ** 2 == pytest.approx(.14 / .17)
    d = max(c.center[0] for c in ax.patches)
    assert E._circle_overlap(d, *r) / (np.pi * r[1] ** 2) == pytest.approx(.11 / .17, rel=1e-3)
    assert not E.venn_partition(ax, {"A": .03, "B": -.01, "AB": .11}, ["a", "b"])


def test_forest_draws_every_subject():
    _, ax = sp.figure()
    E.roi_forest(ax, {"m": R.normal(size=(8, 3))}, ["a", "b", "c"], legend=False)
    assert sum(len(c.get_offsets()) for c in ax.collections if type(c).__name__ == "PathCollection") == 8 * 3 + 3


def test_scaling_fit_recovers_slope_without_excluded():
    x = np.logspace(6, 9, 12)
    y = .1 + .03 * np.log10(x)
    y[:3] = 0
    ex = np.arange(12) < 3
    _, ax = sp.figure()
    assert E.scaling_fit(ax, x, y, exclude=ex, n_boot=50)["all"]["slope"] == pytest.approx(.03)


def test_mds_recovers_plane():
    X = R.normal(size=(10, 2))
    D = np.linalg.norm(X[:, None] - X[None], axis=-1)
    Z, q = rsa.classical_mds(D)
    assert q == pytest.approx(1) and np.allclose(np.linalg.norm(Z[:, None] - Z[None], axis=-1), D)


def test_neighbour_preservation_bounds():
    X = R.normal(size=(400, 2))
    assert stats.neighbour_preservation(X, X * 3) == 1
    assert stats.neighbour_preservation(X, R.normal(size=(400, 2))) < .15


def test_paper_colors(tmp_path):
    f = tmp_path / "c.json"
    hero.paper_colors(f, a="#112233")
    assert hero.paper_colors(f)["a"] == "#112233"
    with pytest.raises(ValueError):
        hero.paper_colors(f, a="#FF0000")
    with pytest.raises(KeyError):
        hero.paper_colors(f)["b"]


def test_no_deprecated_calls_on_import_paths():
    from matplotlib import MatplotlibDeprecationWarning
    with warnings.catch_warnings():
        warnings.simplefilter("error", MatplotlibDeprecationWarning)
        warnings.simplefilter("error", PendingDeprecationWarning)
        for n in ("flat.magma", "flat.roybig", "cmc.batlow"):
            sp.cmap(n)


def test_filmstrip_keeps_image_aspect_and_shared_ticks():
    fig, ax = sp.figure("nature", "double", height_mm=70, nrows=2)
    ax[1].plot([0, 12], [0, 1]), ax[0].sharex(ax[1])
    hero.filmstrip(ax[0], [np.zeros((40, 40, 3))] * 4, np.arange(0, 12, 3.0), spans=2)
    fig.canvas.draw()
    b = ax[0].images[0].get_window_extent()
    assert b.height / b.width == pytest.approx(1, abs=.05)
    assert len(ax[1].get_xticks())


def test_topomap_without_significant_sensors_keeps_layout():
    import gallery
    from sciplot import sensors
    info = gallery.info64()
    fig, ax = sp.figure("nature", "double", height_mm=40, ncols=3)
    V = np.zeros((1, 64, 3)) + R.normal(size=(1, 64, 3))
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*collapsed.*")
        sensors.topomap_strip(ax, V, info, [1, 2, 3], sig=np.zeros_like(V, bool))
        fig.canvas.draw()


def test_reliability_fades_bad_vertices():
    from sciplot import flatmap as F
    rgba = F.with_reliability(np.array([.2, .2, np.nan]), np.array([0., 1., 1.]), vmax=.4, rmax=1)
    assert rgba[:, 3].tolist() == [0, 1, 0] and np.allclose(rgba[0, :3], rgba[1, :3])


def test_rdm_movie_shares_one_scale():
    fig, ax = sp.figure("nature", "double", height_mm=45, ncols=3)
    D = [np.abs(np.subtract.outer(np.arange(6.), np.arange(6.))) * k for k in (1, 2, 3)]
    rsa.rdm_movie(ax, D, [50, 100, 150])
    assert len({a.images[0].get_clim() for a in ax}) == 1 and ax[1].get_title(loc="left") + ax[1].get_title() == "100 ms"


def test_brainviz_demo_covers_the_whole_head(tmp_path, monkeypatch):
    """The demo once used the first 64 names of a dense montage, which left the back of the head empty."""
    mne = pytest.importorskip("mne")
    pytest.importorskip("nilearn")
    import demo_figures as demo
    seen, draw = [], mne.viz.plot_topomap

    def spy(vals, info, **kw):
        seen.append((np.array([c["loc"][:2] for c in info["chs"]]), vals))
        return draw(vals, info, **kw)
    monkeypatch.setattr(mne.viz, "plot_topomap", spy)
    monkeypatch.setattr(demo, "OUT", tmp_path)
    demo.figure_brain()
    assert len(seen) == 2
    for pos, vals in seen:
        quadrants = [np.sum((pos[:, 0] * sx > 0.01) & (pos[:, 1] * sy > 0.01)) for sx in (-1, 1) for sy in (-1, 1)]
        assert min(quadrants) >= 8 and vals.max() > abs(vals.min())
