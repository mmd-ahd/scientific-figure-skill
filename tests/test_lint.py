"""Every lint rule: a bad figure must be reported, its corrected twin must pass."""
import numpy as np
import pytest

import sciplot as sp
from sciplot import check, schematic

R = np.random.default_rng(0)


def rules(fig, target="nature"):
    return {f.rule for f in check.lint(fig, target, verbose=False)}


def base(**kw):
    return sp.figure("nature", "single", height_mm=50, **kw)


def overlap(bad):
    fig, ax = base()
    ax.text(.5, .5, "first label"), ax.text(.52 if bad else .1, .51 if bad else .1, "second label")
    return fig


def clipped(bad):
    fig, ax = base()
    t = ax.text(.9 if bad else .1, .5, "a very long label that runs out")
    t.set_in_layout(False)
    return fig


def truncated(bad):
    fig, ax = base()
    ax.bar([0, 1], [.8, .9]), ax.set_ylim(.7 if bad else 0, 1)
    return fig


def rainbow(bad):
    fig, ax = base()
    im = ax.imshow(R.normal(size=(5, 5)), cmap="jet" if bad else "viridis")
    sp.slim_colorbar(fig, im, ax)
    return fig


def nocbar(bad):
    fig, ax = base()
    im = ax.imshow(R.normal(size=(5, 5)), cmap="viridis")
    if not bad:
        sp.slim_colorbar(fig, im, ax)
    return fig


def thick(bad):
    fig, ax = base()
    ax.plot([0, 1, 2], lw=5 if bad else 1)
    return fig


def thin(bad):
    fig, ax = base()
    ax.vlines([1, 2], 0, 1, lw=.1 if bad else .5)
    return fig


def limits(bad):
    fig, ax = base(ncols=2)
    ax[0].set_ylim(0, 1), ax[1].set_ylim(0, 2 if bad else 1)
    sp.compare(ax)
    return fig


def coloured(bad):
    fig, ax = base()
    ax.text(.5, .5, "word", color="#B03020" if bad else "black")
    return fig


def legend(bad):
    fig, ax = base()
    ax.plot(np.linspace(0, 1, 60), np.linspace(0, 1, 60), label="a")
    ax.legend(loc="center" if bad else "upper left")
    return fig


def inset(bad):
    fig, ax = base()
    ax.plot(np.linspace(0, 1, 60), np.linspace(0, 1, 60))
    ax.inset_axes([.7, .7, .3, .3] if bad else [.05, .7, .2, .3])
    return fig


def drift(bad):
    fig, ax = base(ncols=2)
    if not bad:
        ax[1].plot([0, 1], [0, 1e5]), ax[1].set_ylabel("late label\nof two lines")
        sp.freeze_layout(fig)
    schematic.canvas(ax[0])
    if bad:
        ax[1].plot([0, 1], [0, 1e5]), ax[1].set_ylabel("late label\nof two lines")
    return fig


def small(bad):
    fig, ax = base()
    ax.text(.5, .5, "x", fontsize=3 if bad else 6)
    return fig


def contrast(bad):
    fig, ax = base()
    ax.text(.5, .5, "x", color="#DDDDDD" if bad else "#222222")
    return fig


CASES = {"text-overlap": overlap, "text-clipped": clipped, "truncated-bar": truncated, "rainbow": rainbow, "no-colorbar": nocbar,
         "thick-stroke": thick, "thin-stroke": thin, "unequal-limits": limits, "coloured-text": coloured,
         "legend-over-data": legend, "inset-over-data": inset, "canvas-drift": drift, "font-size": small, "contrast": contrast}


@pytest.mark.parametrize("rule", CASES)
def test_rule(rule):
    assert rule in rules(CASES[rule](True))
    assert rule not in rules(CASES[rule](False))


def test_size_rule():
    fig, _ = sp.figure("nature", 100, height_mm=50)
    assert "size" in rules(fig)


def test_coloured_text_only_for_nature_family():
    assert "coloured-text" not in rules(coloured(True), "cell")


def test_waive_needs_reason():
    fig = nocbar(True)
    with pytest.raises(ValueError):
        sp.waive(fig, "no-colorbar", " ")
    with pytest.raises(ValueError):
        sp.waive(fig, "nonsense", "x")
    sp.waive(fig, "no-colorbar", "shared key in panel a")
    assert "no-colorbar" not in rules(fig)


def test_shared_colorbar_counts():
    fig, ax = base(ncols=2)
    X = R.normal(size=(2, 5, 5))
    ims = [a.imshow(x, vmin=-2, vmax=2, cmap="viridis") for a, x in zip(ax, X)]
    sp.slim_colorbar(fig, ims[1], ax[1])
    assert "no-colorbar" not in rules(fig)


def test_findings_are_strings():
    f = check.lint(overlap(True), "nature", verbose=False)
    assert all(isinstance(x, str) and x.severity in ("error", "warn", "note") for x in f)
