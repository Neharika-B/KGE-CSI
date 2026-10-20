#!/usr/bin/env python3
"""Calibrate one FUSE model structure for one basin with KGE-CSI and SCE-UA.

FUSE only runs the model: for every parameter set proposed by SCE-UA this
script writes the parameters into FUSE's constraints file, runs FUSE in
`run_def` mode, reads the simulated flow and scores it with KGE-CSI
(package `kgecsi`). After the search, FUSE is run once more with the best
parameters and that simulation is kept.

Settings used in the paper: --max-evals 5000 (the default), seed 42,
--max-tolerant-iter 50. With the fixed seed the search tries the same
parameter sets in the same order every time; on another computer, small
rounding differences can change its later steps slightly.

Expected basin folder (the layout used for all paper basins):

    <basin-dir>/forcing/FUSE_input/<basin>_input.nc        forcing and q_obs
    <basin-dir>/forcing/FUSE_input/<basin>_elev_bands.nc
    <basin-dir>/settings/FUSE/fm_run_<decision>.txt         file manager (dates)
    <basin-dir>/settings/FUSE/fuse_zDecisions_<decision>.txt
    <basin-dir>/settings/FUSE/fuse_zConstraints_snow.txt     parameter file template
    <basin-dir>/settings/FUSE/fuse_zNumerix.txt
    <basin-dir>/settings/FUSE/input_info.txt

Example:
    python calibrate_kgecsi.py --basin-dir domain_CAN_10ND002 --basin CAN_10ND002 \
        --decision 126 --fuse-exe fuse_kgecomp/bin/fuse.exe
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sceua
import xarray as xr

from kgecsi import kge_csi_components, no_flow_fraction, no_flow_threshold

PARAMETER_TABLE = Path(__file__).with_name("fuse_parameters.csv")

# Score given to a parameter set when FUSE fails, times out or returns
# fewer than 10 usable days. SCE-UA minimises, so this is a very bad value.
FAILED_RUN_CRITERION = 1e9

SIM_VARIABLES = ["q_routed", "q_sim", "QSIM_routed", "routed_runoff", "total_runoff"]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--basin-dir", type=Path, required=True, help="basin folder (layout above)")
    p.add_argument("--basin", required=True, help="basin id used in the file names")
    p.add_argument("--decision", type=int, required=True, help="FUSE model structure id")
    p.add_argument("--fuse-exe", type=Path, required=True, help="path to fuse.exe")
    p.add_argument("--output-dir", type=Path, default=None,
                   help="default: <basin-dir>/simulations/kgecsi_calibration/decision_<id>")
    p.add_argument("--max-evals", type=int, default=5000, help="FUSE runs at most (paper: 5000)")
    p.add_argument("--max-tolerant-iter", type=int, default=50,
                   help="stop after this many SCE-UA iterations without improvement (paper: 50)")
    p.add_argument("--seed", type=int, default=42, help="random seed of SCE-UA (paper: 42)")
    p.add_argument("--timeout", type=int, default=60, help="seconds before a FUSE run is stopped")
    return p.parse_args()


# -----------------------------------------------------------------------------
# FUSE input and output files
# -----------------------------------------------------------------------------

def read_file_manager_dates(fm_path: Path) -> dict[str, str]:
    """Simulation and calibration ('eval') dates from a FUSE file manager."""
    dates = {}
    for line in fm_path.read_text().splitlines():
        for key in ("date_start_sim", "date_end_sim", "date_start_eval", "date_end_eval"):
            if f"! {key}" in line:
                dates[key] = line.split("'")[1]
    return dates


def write_file_manager(template: Path, out_path: Path, settings_dir: Path,
                       input_dir: Path, output_dir: Path) -> None:
    """Copy the basin's file manager, pointing it to this run's folders."""
    paths = {"SETNGS_PATH": settings_dir, "INPUT_PATH": input_dir, "OUTPUT_PATH": output_dir}
    lines = []
    for line in template.read_text().splitlines():
        for key, path in paths.items():
            if f"! {key}" in line:
                line = f"'{path.as_posix()}/'  ! {key}"
        lines.append(line)
    out_path.write_text("\n".join(lines) + "\n")


def write_parameters(template_lines: list[str], rows: np.ndarray, values: np.ndarray,
                     out_path: Path) -> None:
    """Write parameter values into FUSE's constraints file.

    FUSE reads the default value of each parameter from a fixed-width
    column (characters 5-13, format F9.3), so values are rounded to three
    decimals. In `run_def` mode FUSE runs the model with these defaults.
    """
    lines = list(template_lines)
    for row, value in zip(rows, values):
        line = lines[row - 1]
        lines[row - 1] = line[:4] + f"{value:9.3f}" + line[13:]
    out_path.write_text("\n".join(lines) + "\n")


def read_series(nc_path: Path, variables: list[str]) -> pd.Series:
    with xr.open_dataset(nc_path, decode_timedelta=False) as ds:
        name = next(v for v in variables if v in ds)
        return pd.Series(np.asarray(ds[name]).squeeze().astype(float),
                         index=pd.to_datetime(ds["time"].values))


# -----------------------------------------------------------------------------
# Objective function
# -----------------------------------------------------------------------------

class FuseKGECSIObjective:
    """Runs FUSE for a parameter set and returns −KGE-CSI (SCE-UA minimises)."""

    def __init__(self, args: argparse.Namespace, output_dir: Path):
        self.args = args
        settings = args.basin_dir / "settings" / "FUSE"
        self.settings = settings
        self.input_dir = args.basin_dir / "forcing" / "FUSE_input"
        self.fm_template = settings / f"fm_run_{args.decision}.txt"
        self.dates = read_file_manager_dates(self.fm_template)
        self.constraints_template = (settings / "fuse_zConstraints_snow.txt").read_text().splitlines()

        # parameters calibrated for this model structure, with their bounds
        table = pd.read_csv(PARAMETER_TABLE)
        active = table[table[str(args.decision)] == 1]
        self.parameter_names = active["parameter"].tolist()
        self.rows = active["row"].to_numpy(int)
        self.lower = active["min"].to_numpy(float)
        self.upper = active["max"].to_numpy(float)

        # observations of the calibration period; tau and F0 stay fixed
        obs = read_series(self.input_dir / f"{args.basin}_input.nc", ["q_obs"])
        self.obs_cal = obs.loc[self.dates["date_start_eval"]:self.dates["date_end_eval"]].dropna()
        self.tau = no_flow_threshold(self.obs_cal.to_numpy())
        self.f0 = no_flow_fraction(self.obs_cal.to_numpy(), self.tau)

        self.run_dir = output_dir / "fuse_run"
        self.log_path = output_dir / "evaluations.csv"
        self.n_evals = 0
        self.best = {"criterion": np.inf, "parameters": None}
        with self.log_path.open("w", newline="") as f:
            csv.writer(f).writerow(["eval", "criterion", "kge_csi", "csi", "kge_nz", "status",
                                    "runtime_s"] + self.parameter_names)

    @property
    def bounds(self) -> list[tuple[float, float]]:
        return list(zip(self.lower, self.upper))

    def run_fuse(self, parameters: np.ndarray, mode: str = "run_def") -> Path | None:
        """Run FUSE with these parameters; return the output file or None."""
        shutil.rmtree(self.run_dir, ignore_errors=True)
        settings_dir, output_dir = self.run_dir / "settings", self.run_dir / "output"
        settings_dir.mkdir(parents=True)
        output_dir.mkdir()
        for name in ["input_info.txt", "fuse_zNumerix.txt", f"fuse_zDecisions_{self.args.decision}.txt"]:
            shutil.copy2(self.settings / name, settings_dir / name)
        write_parameters(self.constraints_template, self.rows, parameters,
                         settings_dir / "fuse_zConstraints_snow.txt")
        fm_path = self.run_dir / "file_manager.txt"
        write_file_manager(self.fm_template, fm_path, settings_dir, self.input_dir, output_dir)

        with (self.run_dir / "fuse_log.txt").open("w") as log:
            subprocess.run([str(self.args.fuse_exe), str(fm_path), self.args.basin, mode],
                           stdout=log, stderr=subprocess.STDOUT, timeout=self.args.timeout)
        outputs = sorted(output_dir.glob("*runs_def.nc"))
        return outputs[0] if outputs else None

    def score(self, sim_file: Path):
        """KGE-CSI of a simulation over the calibration period, or None."""
        sim = read_series(sim_file, SIM_VARIABLES)
        sim_cal = sim.loc[self.dates["date_start_eval"]:self.dates["date_end_eval"]].dropna()
        days = self.obs_cal.index.intersection(sim_cal.index)
        obs, sim = self.obs_cal.loc[days].to_numpy(), sim_cal.loc[days].to_numpy()
        usable = np.isfinite(obs) & np.isfinite(sim)
        if usable.sum() < 10:
            return None
        return kge_csi_components(obs[usable], sim[usable], tau=self.tau, f0=self.f0)

    def __call__(self, parameters: np.ndarray) -> float:
        self.n_evals += 1
        start = time.perf_counter()
        parameters = np.clip(parameters, self.lower, self.upper)
        criterion, result, status = FAILED_RUN_CRITERION, None, "ok"
        try:
            sim_file = self.run_fuse(parameters)
            if sim_file is None:
                status = "no_output"
            else:
                result = self.score(sim_file)
                if result is None:
                    status = "too_short"
                else:
                    criterion = -result.kge_csi
        except subprocess.TimeoutExpired:
            status = "timeout"
        except Exception as error:  # a crashed run must not stop the calibration
            status = f"error: {error}"

        if criterion < self.best["criterion"]:
            self.best = {"criterion": criterion, "parameters": parameters.copy()}
        parts = (result.kge_csi, result.csi, result.kge_nz) if result else (np.nan,) * 3
        with self.log_path.open("a", newline="") as f:
            csv.writer(f).writerow([self.n_evals, f"{criterion:.6f}"] + [f"{v:.6f}" for v in parts]
                                   + [status, f"{time.perf_counter() - start:.2f}"]
                                   + [f"{v:.6f}" for v in parameters])
        print(f"eval {self.n_evals:5d}  KGE-CSI {-criterion:9.4f}  best {-self.best['criterion']:.4f}  {status}",
              flush=True)
        return criterion


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

def main() -> None:
    args = parse_args()
    output_dir = args.output_dir or (args.basin_dir / "simulations" / "kgecsi_calibration"
                                     / f"decision_{args.decision}")
    output_dir.mkdir(parents=True, exist_ok=True)
    objective = FuseKGECSIObjective(args, output_dir)
    print(f"{args.basin}, structure {args.decision}: {len(objective.bounds)} parameters, "
          f"calibration {objective.dates['date_start_eval']} to {objective.dates['date_end_eval']}, "
          f"tau = {objective.tau:.3e}, F0 = {objective.f0:.4f}")

    result = sceua.minimize(objective, objective.bounds, seed=args.seed, max_evals=args.max_evals,
                            max_iter=10_000, max_tolerant_iter=args.max_tolerant_iter, max_workers=1)

    # rerun FUSE with the best parameters and keep that simulation
    best_parameters = objective.best["parameters"]
    sim_file = objective.run_fuse(best_parameters)
    best_sim = output_dir / f"{args.basin}_{args.decision}_best_runs_def.nc"
    shutil.copy2(sim_file, best_sim)
    shutil.copy2(objective.run_dir / "settings" / "fuse_zConstraints_snow.txt",
                 output_dir / "best_fuse_zConstraints_snow.txt")
    best = objective.score(best_sim)
    shutil.rmtree(objective.run_dir, ignore_errors=True)

    summary = {
        "basin": args.basin, "decision": args.decision, "objective": "KGE-CSI",
        "best_simulation": best_sim.name, "kge_csi": best.kge_csi, "csi": best.csi,
        "kge_nz": best.kge_nz, "f0": objective.f0, "tau": objective.tau,
        "calibration_period": [objective.dates["date_start_eval"], objective.dates["date_end_eval"]],
        "parameters": dict(zip(objective.parameter_names, best_parameters.round(6).tolist())),
        "n_evals": objective.n_evals, "stop_reason": result.message, "seed": args.seed,
        "max_evals": args.max_evals, "max_tolerant_iter": args.max_tolerant_iter,
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(f"\nBest KGE-CSI {best.kge_csi:.6f} (CSI {best.csi:.4f}, KGE_nz {best.kge_nz:.4f}) "
          f"after {objective.n_evals} FUSE runs.\nResults in {output_dir}")


if __name__ == "__main__":
    main()
