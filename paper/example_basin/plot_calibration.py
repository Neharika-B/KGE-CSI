#!/usr/bin/env python3
"""Plot observed and simulated flow of a calibration of CAN_10ND002.

Reads the best simulation written by ../calibration/calibrate_kgecsi.py or
../calibration/calibrate_kgecomp.py and saves a figure with the
calibration and validation periods, the no-flow threshold tau, and
KGE-CSI and KGEcomp of each period.

Example:
    python plot_calibration.py kgecsi_calibration/decision_126
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "calibration"))
from calibrate_kgecomp import kgecomp  # noqa: E402
from calibrate_kgecsi import read_series  # noqa: E402

from kgecsi import kge_csi_components  # noqa: E402

BASIN = "CAN_10ND002"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("calibration_dir", type=Path, help="output folder of calibrate_kgecsi.py")
    args = p.parse_args()

    summary = json.loads((args.calibration_dir / "summary.json").read_text())
    decision, tau = summary["decision"], summary["tau"]
    cal_start, cal_end = summary["calibration_period"]
    obs = read_series(HERE / BASIN / "forcing" / "FUSE_input" / f"{BASIN}_input.nc", ["q_obs"])
    sim = read_series(args.calibration_dir / summary["best_simulation"], ["q_routed"])
    flow = pd.concat([obs, sim], axis=1, keys=["obs", "sim"]).loc[cal_start:].dropna()
    val_start = pd.Timestamp(cal_end) + pd.Timedelta(days=1)

    fig, axes = plt.subplots(2, 1, figsize=(7.1, 4.6), sharey=True)
    for ax, (label, part) in zip(axes, [("Calibration", flow.loc[cal_start:cal_end]),
                                        ("Validation", flow.loc[val_start:])]):
        # tau from calibration, F0 from the period itself (as in the paper)
        obs_p, sim_p = part["obs"].to_numpy(), part["sim"].to_numpy()
        score = kge_csi_components(obs_p, sim_p, tau=tau)
        ax.plot(part.index, part["obs"], color="black", lw=0.7, label="Observed")
        ax.plot(part.index, part["sim"], color="tab:purple", lw=0.7, label="Simulated")
        ax.axhline(tau, color="grey", ls=":", lw=0.8, label="τ (no-flow threshold)")
        # linear below tau so that zero flow can be shown, logarithmic above
        ax.set_yscale("symlog", linthresh=tau)
        ax.set_yticks([0, 0.01, 0.1, 1, 10])
        ax.set_ylim(0, None)
        ax.set_ylabel("Flow (mm/day)")
        ax.set_title(f"{label}: KGE-CSI = {score.kge_csi:.2f} (F0 = {score.f0:.2f}, CSI = {score.csi:.2f}, "
                     f"KGE_nz = {score.kge_nz:.2f}),  KGEcomp = {kgecomp(obs_p, sim_p):.2f}",
                     loc="left", fontsize=8)
    fig.suptitle(f"{BASIN}, FUSE structure {decision}, calibrated with {summary['objective']} "
                 f"({summary['n_evals']} FUSE runs)", fontsize=10)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False, fontsize=8)
    out = args.calibration_dir / f"{BASIN}_{decision}_hydrograph.png"
    fig.savefig(out, dpi=200)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
