#!/usr/bin/env python3
"""Calibrate one FUSE model structure for one basin with KGEcomp.

KGEcomp = ½·KGE(Q) + ½·KGE(1/(Q + ε)), ε = mean observed flow / 100.
The calibration is done by FUSE itself: `calib_sce` runs FUSE's built-in
SCE-UA with METRIC = 'KGECOMP' (set in the basin's file manager), and
`run_best` then simulates the best parameter set.

FUSE does not set the random seed of its SCE-UA, so repeated calibrations
follow different searches and can end at different results. On some
computers the search can also get stuck on an invalid parameter set or
model state, and FUSE then never finishes. The script therefore stops FUSE
after a time limit (--timeout) and says so.

Settings used in the paper: --max-evals 5000 (the default).

The basin folder has the same layout as for calibrate_kgecsi.py.

Example (from paper/example_basin/):
    python ../calibration/calibrate_kgecomp.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
        --decision 126 --fuse-exe ../fuse/fuse_kgecomp/bin/fuse.exe --output-dir results/kgecomp
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from calibrate_kgecsi import read_file_manager_dates, read_series, write_file_manager
from kgecsi import kge, kge_csi, no_flow_threshold


def kgecomp(obs: np.ndarray, sim: np.ndarray) -> float:
    """KGEcomp = ½·KGE(Q) + ½·KGE(1/(Q + ε)), ε = mean observed flow / 100."""
    eps = np.mean(obs) / 100
    return 0.5 * kge(obs, sim) + 0.5 * kge(1 / (obs + eps), 1 / (sim + eps))


def set_max_evals(fm_path: Path, max_evals: int) -> None:
    """Set MAXN, the maximum number of FUSE runs of FUSE's SCE-UA."""
    lines = fm_path.read_text().splitlines()
    lines = [f"'{max_evals}'  ! MAXN" if "! MAXN" in line else line for line in lines]
    fm_path.write_text("\n".join(lines) + "\n")


def scores(obs: pd.Series, sim: pd.Series, dates: dict[str, str]) -> dict[str, dict[str, float]]:
    """KGEcomp and KGE-CSI for calibration and validation (tau from calibration)."""
    val_start = str((pd.Timestamp(dates["date_end_eval"]) + pd.Timedelta(days=1)).date())
    periods = {"calibration": (dates["date_start_eval"], dates["date_end_eval"]),
               "validation": (val_start, dates["date_end_sim"])}
    tau = no_flow_threshold(obs.loc[slice(*periods["calibration"])].dropna().to_numpy())
    out = {}
    for period, (start, end) in periods.items():
        both = pd.concat([obs, sim], axis=1, keys=["obs", "sim"]).loc[start:end].dropna()
        o, s = both["obs"].to_numpy(), both["sim"].to_numpy()
        out[period] = {"kgecomp": kgecomp(o, s), "kge_csi": kge_csi(o, s, tau=tau)}
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--basin-dir", type=Path, required=True, help="basin folder")
    p.add_argument("--basin", required=True, help="basin id used in the file names")
    p.add_argument("--decision", type=int, required=True, help="FUSE model structure id")
    p.add_argument("--fuse-exe", type=Path, required=True, help="path to fuse.exe")
    p.add_argument("--output-dir", type=Path, default=None,
                   help="default: <basin-dir>/simulations/kgecomp_calibration/decision_<id>")
    p.add_argument("--max-evals", type=int, default=5000, help="FUSE runs at most (paper: 5000)")
    p.add_argument("--timeout", type=int, default=None,
                   help="seconds before FUSE is stopped (default: 3 s per FUSE run, at least 10 minutes)")
    args = p.parse_args()
    # about 1 s per FUSE run is normal, so this limit is only reached when FUSE is stuck
    timeout = args.timeout or max(600, 3 * args.max_evals)

    output_dir = (args.output_dir or args.basin_dir / "simulations" / "kgecomp_calibration"
                  / f"decision_{args.decision}").resolve()
    settings = (args.basin_dir / "settings" / "FUSE").resolve()
    input_dir = (args.basin_dir / "forcing" / "FUSE_input").resolve()
    fm_template = settings / f"fm_run_{args.decision}.txt"

    run_dir = output_dir / "fuse_run"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_settings, run_output = run_dir / "settings", run_dir / "output"
    shutil.copytree(settings, run_settings)
    run_output.mkdir()
    fm_path = run_dir / "file_manager.txt"
    write_file_manager(fm_template, fm_path, run_settings, input_dir, run_output)
    set_max_evals(fm_path, args.max_evals)

    print(f"{args.basin}, structure {args.decision}: KGEcomp calibration with FUSE's SCE-UA "
          f"(at most {args.max_evals} FUSE runs)", flush=True)
    for mode in ("calib_sce", "run_best"):
        with (run_dir / f"fuse_{mode}_log.txt").open("w") as log:
            try:
                subprocess.run([str(args.fuse_exe.resolve()), str(fm_path), args.basin, mode],
                               stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                sys.exit(f"FUSE did not finish within {timeout} s and was stopped. Its SCE-UA most likely got "
                         f"stuck on an invalid parameter set or model state (see paper/README.md). "
                         f"FUSE's log is in {run_dir}.")

    prefix = f"{args.basin}_{args.decision}"
    for suffix in ["para_sce.nc", "para_best.nc", "runs_best.nc"]:
        shutil.copy2(run_output / f"{prefix}_{suffix}", output_dir / f"{prefix}_{suffix}")
    # FUSE stores one KGEcomp value per FUSE run; unused slots are NaN
    with xr.open_dataset(output_dir / f"{prefix}_para_sce.nc", decode_timedelta=False) as ds:
        n_evals = int(np.isfinite(ds["kgecomp"].values).sum())
    shutil.rmtree(run_dir)

    dates = read_file_manager_dates(fm_template)
    obs = read_series(input_dir / f"{args.basin}_input.nc", ["q_obs"])
    sim = read_series(output_dir / f"{prefix}_runs_best.nc", ["q_routed"])
    result = scores(obs, sim, dates)
    summary = {"basin": args.basin, "decision": args.decision, "objective": "KGEcomp",
               "best_simulation": f"{prefix}_runs_best.nc", "n_evals": n_evals,
               "max_evals": args.max_evals,
               "calibration_period": [dates["date_start_eval"], dates["date_end_eval"]],
               "tau": no_flow_threshold(obs.loc[dates["date_start_eval"]:dates["date_end_eval"]]
                                        .dropna().to_numpy()),
               **{f"{score}_{period}": value for period, v in result.items() for score, value in v.items()}}
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(f"Best KGEcomp {result['calibration']['kgecomp']:.4f} (calibration), "
          f"{result['validation']['kgecomp']:.4f} (validation) after {n_evals} FUSE runs.\n"
          f"Results in {output_dir}")


if __name__ == "__main__":
    main()
