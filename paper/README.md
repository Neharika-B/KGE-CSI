# Reproducing the KGE-CSI paper

The paper compares two objective functions, KGE-CSI and KGEcomp, for
calibrating the FUSE hydrological model (Clark et al., 2008) in 136
intermittent and ephemeral basins. This folder lets you reproduce its
results for an example basin.

| Folder | Contents |
|---|---|
| [`fuse/`](fuse/) | script to install FUSE |
| [`calibration/`](calibration/) | calibration scripts for KGE-CSI and KGEcomp |
| [`example_basin/`](example_basin/) | data for basin CAN_10ND002, the paper's results for it, and scripts to check them |

**Contents:** [1. Install](#1-install) ·
[2. Reproduce the results for the example basin](#2-reproduce-the-results-for-the-example-basin) ·
[3. FUSE version](#3-fuse-version-used-in-the-paper) ·
[4. Questions](#4-questions) · [References](#references)

## 1. Install

**Python packages.** From the repository root:

```bash
pip install -e package -r paper/requirements.txt
```

**FUSE.** FUSE is a Fortran program and needs gfortran and the NetCDF and
HDF5 libraries. Install these with one of the options below, then build
FUSE in the `fuse/` folder:

| Your computer | Install the libraries | Build FUSE (in `fuse/`) |
|---|---|---|
| Any Linux or macOS, with conda (recommended) | `conda env create -f environment.yml`<br>`conda activate fuse-build` | `HDF5_DIR=$CONDA_PREFIX ./build_fuse.sh` |
| HPC cluster with modules (paper: University of Calgary ARC) | `module load gcc/14.2.0 netcdf-c/4.9.2 netcdf-fortran/4.6.1 hdf5/1.14.3` | `HDF5_DIR=$(dirname $(dirname $(which h5cc))) ./build_fuse.sh` |
| Ubuntu or Debian | `sudo apt install gfortran make git libnetcdf-dev libnetcdff-dev libhdf5-dev` | `HDF5_DIR=/usr/lib/x86_64-linux-gnu/hdf5/serial ./build_fuse.sh` |
| macOS with Homebrew | `brew install gcc netcdf netcdf-fortran hdf5` | `HDF5_DIR=$(brew --prefix hdf5) ./build_fuse.sh` |

The program is then `fuse/fuse_kgecomp/bin/fuse.exe`. The conda and
cluster options were tested; the Ubuntu and macOS commands were not.

## 2. Reproduce the results for the example basin

| | |
|---|---|
| Basin | CAN_10ND002 (CAMELS-SPAT; Knoben et al., 2025), dry on 56 % of days |
| Model | FUSE structure 126, the best structure for this basin with KGE-CSI |
| Periods | calibration 1990–1999, validation 2000–2009 |

Run the commands in `example_basin/`, with
`FUSE=../fuse/fuse_kgecomp/bin/fuse.exe`.

### 2.1 Check the paper results (both objective functions, seconds)

```bash
python check_paper_runs.py --fuse-exe $FUSE
```

This runs the two models calibrated in the paper (one with KGE-CSI, one
with KGEcomp) and checks that they give exactly the paper's flow. Expected
output:

```
  calibrated with KGE-CSI: largest relative difference 4.8e-10  -> same as paper
  calibrated with KGEcomp: largest relative difference 4.7e-10  -> same as paper

  model calibrated with period         KGE-CSI  KGEcomp
  KGE-CSI               calibration      0.840    0.810
  KGE-CSI               validation       0.812    0.788
  KGEcomp               calibration      0.825    0.806
  KGEcomp               validation       0.821    0.803

Both simulations are identical to the paper runs.
```

### 2.2 Calibrate with KGE-CSI

```bash
python ../calibration/calibrate_kgecsi.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecsi --max-evals 100
python plot_calibration.py results/kgecsi
```

### 2.3 Calibrate with KGEcomp

```bash
python ../calibration/calibrate_kgecomp.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecomp --max-evals 100
python plot_calibration.py results/kgecomp
```

`--max-evals 100` is a quick test. Leave it out to calibrate as in the
paper (at most 5000 FUSE runs):

| | Quick test (`--max-evals 100`) | As in the paper |
|---|---|---|
| **KGE-CSI** | 357 FUSE runs, 9 min, KGE-CSI 0.67 | 4309 FUSE runs, about 2 h, KGE-CSI 0.840 — **identical to the paper** |
| **KGEcomp** | 100 FUSE runs, 1–2 min, KGEcomp 0.59 | 5000 FUSE runs, about 1 h, KGEcomp about 0.81 — **similar to the paper** |

Each run writes to its output folder: the best simulation, the best
parameters, `summary.json` with the scores, and (after `plot_calibration.py`)
a hydrograph of observed and simulated flow.

## 3. FUSE version used in the paper

The paper uses the FUSE version of Cyril Thébault that includes KGEcomp
(Garcia et al., 2017) as a calibration metric (Thébault et al., 2026;
[archived on Zenodo](https://doi.org/10.5281/zenodo.20500504)), with
[one small change](https://github.com/Neharika-B/fuse/commit/fcd61b04ade321132624dfbf47f7c0a00f14ba56)
that gives a very bad score instead of NaN when a score cannot be
computed. [`fuse/build_fuse.sh`](fuse/build_fuse.sh) installs exactly
this version.

- **KGEcomp** is calibrated with FUSE's built-in SCE-UA (at most 5000 FUSE
  runs). It has no fixed random seed, so a rerun gives a similar but not
  identical result.
- **KGE-CSI** is calibrated with
  [`calibration/calibrate_kgecsi.py`](calibration/calibrate_kgecsi.py),
  using the [`kgecsi`](../package/) package and the Python package
  [`sceua`](https://github.com/cheginit/sceua) (at most 5000 FUSE runs,
  seed 42). A rerun gives exactly the paper result.

Both use the same parameter ranges
([`calibration/fuse_parameters.csv`](calibration/fuse_parameters.csv)).

## 4. Questions

**Why does the KGE-CSI calibration repeat the paper exactly, but the
KGEcomp calibration does not?** KGE-CSI is calibrated in Python with a
fixed random seed (42), so every run tries the same parameter sets in the
same order. KGEcomp is calibrated by FUSE's own SCE-UA, which has no fixed
seed. To check the paper's KGEcomp model exactly, use
`check_paper_runs.py` (section 2.1).

**Why did `--max-evals 100` run 357 FUSE runs for KGE-CSI?** SCE-UA first
evaluates a complete starting population (171 parameter sets for the 20
parameters of structure 126) and only stops after a full iteration.

**Where are the paper's results for the example basin?** In
[`example_basin/reference/`](example_basin/reference/): the best KGE-CSI
parameters, FUSE's KGEcomp calibration output, and the simulated flow of
both models.

**How do I run another basin or model structure?** Prepare a basin folder
like [`example_basin/CAN_10ND002/`](example_basin/CAN_10ND002/) (FUSE
forcing in `forcing/FUSE_input/`, FUSE settings in `settings/FUSE/`) and
pass it with `--basin-dir`, `--basin` and `--decision`. The parameters
calibrated for each of the 78 structures, and their ranges, are in
[`calibration/fuse_parameters.csv`](calibration/fuse_parameters.csv); both
objective functions use the same ranges.

**I built FUSE with modules. Do I need them later?** Yes, load the same
modules before running FUSE. A conda build works without activating the
environment.

## References

- Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A., Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for Understanding Structural Errors (FUSE): A modular framework to diagnose differences between hydrological models. *Water Resources Research*, 44, W00B02. https://doi.org/10.1029/2007WR006735
- Garcia, F., Folton, N., and Oudin, L. (2017). Which objective function to calibrate rainfall–runoff models for low-flow index simulations? *Hydrological Sciences Journal*, 62(7), 1149–1166. https://doi.org/10.1080/02626667.2017.1308511
- Knoben, W. J. M., Keshavarz, K., Torres-Rojas, L., Thébault, C., Chaney, N. W., Pietroniro, A., and Clark, M. P. (2025). Catchment Attributes and MEteorology for Large-Sample SPATially distributed analysis (CAMELS-SPAT): Streamflow observations, forcing data and geospatial data for hydrologic studies across North America. *Hydrology and Earth System Sciences*, 29, 5791. https://doi.org/10.5194/hess-29-5791-2025
- Thébault, C., Knoben, W. J. M., Addor, N., Newman, A. J., Spieler, D., Vásquez, N. A., Song, Y., Gründemann, G. J., Carney, S., Kumar, M., van Werkhoven, K., Shen, C., Wood, A. W., and Clark, M. P. (2026). Comparing multi-model mosaic and multi-model combination methods to simulate streamflow across the contiguous USA. *Hydrology and Earth System Sciences*, 30, 3945–3977. https://doi.org/10.5194/hess-30-3945-2026
- Thébault, C., Addor, N., Gutmann, E., Uhe, P., and Clark, M. (2026). CyrilThebault/fuse: FUSE version for multi-model comparison paper (v1.0_MMpaper). Zenodo [code]. https://doi.org/10.5281/zenodo.20500504
