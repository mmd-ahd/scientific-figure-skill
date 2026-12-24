import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))  # works without `pip install`

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_figures():
    import sciplot
    with sciplot.context("clean", "nature"):
        yield
    plt.close("all")
    matplotlib.rcdefaults()


@pytest.fixture
def sp():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import sciplot
    return sciplot


OPTIONAL = {"scipy", "sklearn", "joblib", "mne", "cmcrameri", "cmasher", "colorspacious", "seaborn", "nilearn", "cortex"}


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """On a minimal install, skip a test that needs an optional package instead of failing it."""
    try:
        return (yield)
    except ModuleNotFoundError as e:
        if (e.name or "").split(".")[0] in OPTIONAL:
            pytest.skip(f"needs {e.name}")
        raise
