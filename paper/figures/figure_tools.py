"""Shared settings of the paper figures: data, colours, style and saving."""

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUTPUT = HERE / "output"
EXTERNAL = HERE / "external"          # downloaded map data (not part of the repository)

REGIMES = ["Intermittent", "Ephemeral"]
REGIME_COLORS = {"Intermittent": "#1f77b4", "Ephemeral": "#d62728"}
DATASET_MARKERS = {"CAMELS-IND": "o", "CAMELS-AUS": "^", "CAMELS-SPAT": "D"}
MM = 1 / 25.4                         # figures are sized in mm; 180 mm is the full page width


def load_basins() -> pd.DataFrame:
    return pd.read_csv(DATA / "basins.csv")


def load_runs() -> pd.DataFrame:
    return pd.read_csv(DATA / "runs.csv")


def load_example_flows() -> pd.DataFrame:
    return pd.read_csv(DATA / "example_flows.csv", index_col="date", parse_dates=True)


def paper_style(**rc) -> None:
    """Start each figure from the same style: SciencePlots (if installed) plus the given settings."""
    mpl.rcdefaults()
    try:
        import scienceplots  # noqa: F401
        plt.style.use(["science", "no-latex"])
    except ImportError:
        pass
    mpl.rcParams.update({"savefig.dpi": 600, "figure.dpi": 150, "xtick.top": False, "ytick.right": False, **rc})


def save(fig, folder: str, name: str) -> None:
    """Save a figure as PNG and PDF in output/<folder>/."""
    out = OUTPUT / folder
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", bbox_inches="tight")
    print(f"saved {(out / name).relative_to(HERE)}.png and .pdf")


def panel_letter(ax, letter, x=-0.13, y=1.03):
    ax.text(x, y, f"({letter})", transform=ax.transAxes, fontsize=10, fontweight="bold", va="bottom")
