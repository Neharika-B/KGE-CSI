#!/usr/bin/env python3
"""Rerun the two calibrated models of the paper for basin CAN_10ND002.

Model structure 126 was calibrated once with KGE-CSI and once with KGEcomp.
This script runs FUSE with both calibrated parameter sets, checks that the
simulated flow equals the flow in the paper (reference/), and prints
KGE-CSI and KGEcomp of both models for the calibration and validation
periods. It takes about a minute.

Example:
    python check_paper_runs.py --fuse-exe ../fuse/fuse_kgecomp/bin/fuse.exe
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "calibration"))
from calibrate_kgecsi import read_file_manager_dates, read_series, write_file_manager  # noqa: E402

from kgecsi import kge, kge_csi, no_flow_threshold  # noqa: E402

BASIN, DECISION = "CAN_10ND002", 126
BASIN_DIR = HERE / BASIN
SETTINGS = BASIN_DIR / "settings" / "FUSE"
INPUT_DIR = BASIN_DIR / "forcing" / "FUSE_input"
REFERENCE = HERE / "reference"


def kgecomp(obs: np.ndarray, sim: np.ndarray) -> float:
    """KGEcomp = ½·KGE(Q) + ½·KGE(1/(Q + ε)), ε = mean observed flow / 100."""
    eps = np.mean(obs) / 100
    return 0.5 * kge(obs, sim) + 0.5 * kge(1 / (obs + eps), 1 / (sim + eps))


def run_fuse(fuse_exe: Path, run_dir: Path, mode: str, constraints: Path,
             para_sce: Path | None = None) -> pd.Series:
    """Run FUSE for this model structure in a fresh folder and return the routed flow."""
    if run_dir.exists():
        shutil.rmtree(run_dir)
    settings_dir, output_dir = run_dir / "settings", run_dir / "output"
    shutil.copytree(SETTINGS, settings_dir)
    shutil.copy2(constraints, settings_dir / "fuse_zConstraints_snow.txt")
    output_dir.mkdir()
    if para_sce is not None:  # run_best reads the best parameter set from FUSE's SCE output
        shutil.copy2(para_sce, output_dir / f"{BASIN}_{DECISION}_para_sce.nc")
    fm_path = run_dir / "file_manager.txt"
    write_file_manager(SETTINGS / f"fm_run_{DECISION}.txt", fm_path, settings_dir, INPUT_DIR, output_dir)
    with (run_dir / "fuse_log.txt").open("w") as log:
        subprocess.run([str(fuse_exe), str(fm_path), BASIN, mode], stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    suffix = "runs_def" if mode == "run_def" else "runs_best"
    return read_series(output_dir / f"{BASIN}_{DECISION}_{suffix}.nc", ["q_routed"])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--fuse-exe", type=Path, required=True, help="FUSE built with ../fuse/build_fuse.sh")
    p.add_argument("--work-dir", type=Path, default=HERE / "work", help="folder for the FUSE runs")
    args = p.parse_args()

    simulations = {
        "KGE-CSI": run_fuse(args.fuse_exe.resolve(), args.work_dir.resolve() / "kgecsi", "run_def",
                            REFERENCE / "kgecsi_best_fuse_zConstraints_snow.txt"),
        "KGEcomp": run_fuse(args.fuse_exe.resolve(), args.work_dir.resolve() / "kgecomp", "run_best",
                            SETTINGS / "fuse_zConstraints_snow.txt", REFERENCE / "kgecomp_para_sce.nc"),
    }

    # 1. same flow as in the paper?
    reference = pd.read_csv(REFERENCE / f"paper_simulations_decision_{DECISION}.csv",
                            index_col="date", parse_dates=True)
    print(f"{BASIN}, model structure {DECISION}: flow compared with the paper runs")
    all_equal = True
    for name, column in [("KGE-CSI", "kgecsi_q_routed"), ("KGEcomp", "kgecomp_q_routed")]:
        new, ref = simulations[name].loc[reference.index].to_numpy(), reference[column].to_numpy()
        largest = np.max(np.abs(new - ref) / np.maximum(np.abs(ref), 1e-9))
        equal = largest < 1e-8  # the reference file keeps 10 significant digits
        all_equal &= equal
        print(f"  calibrated with {name}: largest relative difference {largest:.1e}  "
              f"{'-> same as paper' if equal else '-> DIFFERENT from paper'}")

    # 2. scores; tau from the calibration period, F0 from each period itself
    dates = read_file_manager_dates(SETTINGS / f"fm_run_{DECISION}.txt")
    obs = read_series(INPUT_DIR / f"{BASIN}_input.nc", ["q_obs"])
    periods = {"calibration": (dates["date_start_eval"], dates["date_end_eval"]),
               "validation": (str((pd.Timestamp(dates["date_end_eval"]) + pd.Timedelta(days=1)).date()),
                              dates["date_end_sim"])}
    tau = no_flow_threshold(obs.loc[slice(*periods["calibration"])].dropna().to_numpy())
    print(f"\nScores (tau = {tau:.3e})")
    print(f"  {'model calibrated with':<22}{'period':<13}{'KGE-CSI':>9}{'KGEcomp':>9}")
    for name, sim in simulations.items():
        for period, (start, end) in periods.items():
            both = pd.concat([obs, sim], axis=1, keys=["obs", "sim"]).loc[start:end].dropna()
            o, s = both["obs"].to_numpy(), both["sim"].to_numpy()
            print(f"  {name:<22}{period:<13}{kge_csi(o, s, tau=tau):9.3f}{kgecomp(o, s):9.3f}")

    if not all_equal:
        sys.exit("\nThe simulations differ from the paper. Check the FUSE build (section 2.1 of the main README.md).")
    print("\nBoth simulations are identical to the paper runs.")


if __name__ == "__main__":
    main()
