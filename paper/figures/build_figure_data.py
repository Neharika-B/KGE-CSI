#!/usr/bin/env python3
"""Build the three CSV files used by the figure notebooks.

This script documents where the figure data come from. It reads the result
tables and model inputs of the full study (136 basins, 78 FUSE structures,
two objective functions) and needs those files, which are not part of this
repository. The CSV files it writes are included in data/, so the figures
can be made without running it.

Output:
    data/basins.csv         one row per basin
    data/runs.csv           one row per calibrated model and period
    data/example_flows.csv  daily observed flow of gauges 04051 and 14014
"""

from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

STUDY = Path("/work/comphyd_lab/users/Neharika")      # folder of the full study
OUT = Path(__file__).resolve().parent / "data"

BASINS_TABLE = STUDY / "Budyko_combined_IND_AUS_SPAT" / "budyko_selected_basins_IND_AUS_SPAT.csv"
SCORES_TABLE = STUDY / "KGEcomp_vs_OFnew_all_datasets" / "KGEcomp_vs_OFnew_all_datasets_paper_selected.csv"
THRESHOLD_TABLE = STUDY / "Threshold_sensitivity_paper_selected" / "threshold_sensitivity_paper_selected_basins.csv"
RUNS_TABLE = STUDY / "KGEcomp_vs_OFnew_all_datasets" / "signatures" / "signatures_all_runs.csv"
COORDINATE_TABLES = {
    "CAMELS-IND": STUDY / "CAMELS_IND_FUSE" / "camels_ind_basin_summary_63basins.csv",
    "CAMELS-AUS": STUDY / "CAMELS_AUS_FUSE" / "camels_aus_basin_summary_60basins.csv",
    "CAMELS-SPAT": STUDY / "CAMELS_SPAT_complete_unique_budyko" / "camels_spat_complete_basin_summary_all.csv",
}
# model folders of CAMELS-AUS basins carry this prefix; the other tables use the folder name
FOLDER_PREFIX = {"CAMELS-IND": "", "CAMELS-AUS": "CAMELS_AUS_", "CAMELS-SPAT": ""}

ARTEFACT_GAUGES = ["04051", "14014"]                  # CAMELS-IND gauges shown in the artefact figure
THRESHOLDS = [0, 0.01, 0.1, 1, 2, 10]                 # tau in % of the mean observed flow on days with flow


def build_basins() -> pd.DataFrame:
    basins = pd.read_csv(BASINS_TABLE, dtype={"basin_id": str})
    coords = pd.concat([pd.read_csv(f, dtype={"basin_id": str})[["basin_id", "lat", "lon"]].assign(dataset=d)
                        for d, f in COORDINATE_TABLES.items()])
    basins = basins.merge(coords, on=["dataset", "basin_id"], how="left", validate="one_to_one")
    assert basins[["lat", "lon"]].notna().all().all(), "basins without coordinates"
    basins["basin"] = [FOLDER_PREFIX[d] + b for d, b in zip(basins["dataset"], basins["basin_id"])]

    scores = pd.read_csv(SCORES_TABLE).rename(columns={"class": "regime_check"})
    basins = basins.merge(scores.drop(columns="dataset"), on="basin", how="left", validate="one_to_one")
    assert (basins["regime"] == basins["regime_check"]).all(), "regimes differ between tables"

    table = pd.DataFrame({
        "dataset": basins["dataset"],
        "basin": basins["basin"],
        "gauge_id": basins["basin_id"],
        "regime": basins["regime"],
        "latitude": basins["lat"],
        "longitude": basins["lon"],
        "aridity_index": basins["AI"],
        "evaporative_index": basins["EI"],
        "budyko_omega": basins["omega"],
        "f0": basins["f0_cal"],
        "days_calibration": basins["n_cal"],
        "days_with_flow": basins["n_nonzero"],
        "best_structure_kgecomp": basins["decision_kgecomp"],
        "best_structure_kgecsi": basins["decision_ofnew"],
        "kgecomp_all_days": basins["KGECOMP_all"],
        "kgecomp_flowing_days": basins["KGECOMP_nonzero"],
        "kgecsi_all_days": basins["OFnew_all"],
        "kgecsi_flowing_days": basins["OFnew_nonzero"],
    })

    # threshold sensitivity: F0 and KGE-CSI of the best KGE-CSI structure for six thresholds
    thresholds = pd.read_csv(THRESHOLD_TABLE, dtype={"basin_id": str})
    for pct in THRESHOLDS:
        t = thresholds[np.isclose(thresholds["pct_mean_obs"], pct)].set_index("basin_id")
        table[f"f0_tau_{pct:g}pct"] = table["basin"].map(t["f0"])
        table[f"kgecsi_tau_{pct:g}pct"] = table["basin"].map(t["OF_new"])
    assert table.notna().all().all(), "missing values in basins.csv"
    return table


def build_runs() -> pd.DataFrame:
    runs = pd.read_csv(RUNS_TABLE, usecols=["basin", "period", "calibrated_with", "decision", "is_best",
                                            "score_KGEcomp", "score_KGE-CSI"])
    runs = runs[runs["calibrated_with"] != "observed"]
    return pd.DataFrame({
        "basin": runs["basin"],
        "objective": runs["calibrated_with"],
        "structure": runs["decision"].astype(int),
        "period": runs["period"].map({"cal": "calibration", "val": "validation"}),
        "best_structure": runs["is_best"].astype(bool),
        "kgecomp": runs["score_KGEcomp"],
        "kgecsi": runs["score_KGE-CSI"],
    }).sort_values(["basin", "objective", "structure", "period"])


def build_example_flows() -> pd.DataFrame:
    flows = {}
    for gauge in ARTEFACT_GAUGES:
        nc = (STUDY / "CAMELS_IND_FUSE" / f"domain_CAMELS_gauge_{gauge}" / "forcing" / "FUSE_input"
              / f"CAMELS_gauge_{gauge}_input.nc")
        with xr.open_dataset(nc) as ds:
            flows[f"q_obs_{gauge}"] = pd.Series(np.asarray(ds["q_obs"]).squeeze().astype(float),
                                                index=pd.to_datetime(ds["time"].values))
    table = pd.DataFrame(flows)
    table.index.name = "date"
    return table


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    build_basins().to_csv(OUT / "basins.csv", index=False)
    build_runs().to_csv(OUT / "runs.csv", index=False)
    build_example_flows().to_csv(OUT / "example_flows.csv")
    for name in ["basins.csv", "runs.csv", "example_flows.csv"]:
        print(name, pd.read_csv(OUT / name).shape)
