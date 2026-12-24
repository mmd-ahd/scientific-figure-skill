"""Smoke test: every gallery builder renders on four targets; no misleading-figure errors on Nature."""
import warnings

import pytest

import gallery as G
import sciplot as sp

#: slide widths differ from print widths, heights are scaled to match
SIZE = {"nature": ({"single": "single", "double": "double"}, 1), "cell": ({"single": "single", "double": "double"}, 1),
        "neurips": ({"single": "single", "double": "single"}, 1.1), "slide": ({"single": "two-thirds", "double": "full"}, 2.4)}


@pytest.mark.parametrize("target", SIZE)
@pytest.mark.parametrize("name", G.GALLERY)
def test_recipe(name, target):
    f, _, h, w = G.GALLERY[name]
    widths, k = SIZE[target]
    with sp.context("clean", target), warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*collapsed to zero.*")
        fig = f(target, h * k, widths[w])
        errs = [x for x in sp.check.lint(fig, target, verbose=False) if x.severity == "error" and x.rule != "size"]
        fig.canvas.draw()
    if target == "nature":
        assert not errs
