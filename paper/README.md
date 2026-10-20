# Reproducing the KGE-CSI paper

Code and data to reproduce the results of the paper (in preparation).
KGE-CSI itself is computed with the Python package in
[`../package/`](../package/).

## Contents

- [Installation](#installation): Python packages and FUSE
- [FUSE version used in the paper](#fuse-version-used-in-the-paper)
- [Example basin: CAN_10ND002](#example-basin-can_10nd002)
- [References](#references)

The paper compares KGE-CSI with KGEcomp (the mean of KGE on flows and KGE
on inverse flows, with ε = mean observed flow / 100) for 136 intermittent
and ephemeral basins from CAMELS-IND, CAMELS-AUS and CAMELS-SPAT, each
calibrated with the 78 model structures of the FUSE modelling framework
(Clark et al., 2008).

| Folder | Contents |
|---|---|
| [`fuse/`](fuse/) | script and conda environment to build FUSE |
| [`calibration/`](calibration/) | KGE-CSI calibration script and FUSE parameter table |
| [`example_basin/`](example_basin/) | data and scripts for the example basin CAN_10ND002 |

## Installation

**Python packages** (from the repository root; this also installs the
[KGE-CSI package](../package/)):

```bash
pip install -e package -r paper/requirements.txt
```

**FUSE** is written in Fortran and needs gfortran and the NetCDF-C,
NetCDF-Fortran and HDF5 libraries. Install them with one of the options
below, then build FUSE with
[`fuse/build_fuse.sh`](fuse/build_fuse.sh); the program is
then `fuse/fuse_kgecomp/bin/fuse.exe`.

| Option | Install the libraries | Build |
|---|---|---|
| conda (any Linux or macOS machine, recommended) | `conda env create -f fuse/environment.yml`<br>`conda activate fuse-build` | `HDF5_DIR=$CONDA_PREFIX ./build_fuse.sh` |
| HPC cluster with modules (as used for the paper, University of Calgary ARC) | `module load gcc/14.2.0 netcdf-c/4.9.2 netcdf-fortran/4.6.1 hdf5/1.14.3` | `HDF5_DIR=$(dirname $(dirname $(which h5cc))) ./build_fuse.sh` |
| Ubuntu or Debian | `sudo apt install gfortran make git libnetcdf-dev libnetcdff-dev libhdf5-dev` | `HDF5_DIR=/usr/lib/x86_64-linux-gnu/hdf5/serial ./build_fuse.sh` |
| macOS with Homebrew | `brew install gcc netcdf netcdf-fortran hdf5` | `HDF5_DIR=$(brew --prefix hdf5) ./build_fuse.sh` |

Run the build commands in `fuse/`. NetCDF is found with `nc-config`
and `nf-config`; if these are missing, set `NETCDF_C_DIR` and
`NETCDF_FORTRAN_DIR` to the folders that contain `lib/` and `include/`.
Module names differ between clusters, and the modules must also be loaded
when FUSE runs. The conda and module builds were tested and reproduce the
paper simulations exactly; the Ubuntu and macOS commands use the standard
package names but were not tested.

## FUSE version used in the paper

The paper used the FUSE version of Cyril Thébault that adds KGEcomp
(Garcia et al., 2017) as a calibration metric for FUSE's built-in SCE-UA
optimiser: branch `FUSE_KGECOMP` of
[CyrilThebault/fuse](https://github.com/CyrilThebault/fuse/tree/FUSE_KGECOMP),
commit `e6e23a4`. This is the version tagged `v1.0_MMpaper`, used in
Thébault et al. (2026) and archived on Zenodo
(https://doi.org/10.5281/zenodo.20500504).

The exact version used here is kept as tag
[`kgecsi-paper-v1`](https://github.com/Neharika-B/fuse/tree/kgecsi-paper-v1)
in Neharika-B/fuse: Cyril Thébault's version above, unchanged, plus
[one commit](https://github.com/Neharika-B/fuse/commit/fcd61b04ade321132624dfbf47f7c0a00f14ba56)
to `metrics.f90` that returns a very bad score (−10⁶) instead of NaN when a
metric cannot be computed, e.g. for a constant simulation, so that SCE-UA
does not compare NaN with real scores. The KGE and KGEcomp formulas are
unchanged, and normal simulations score the same with and without it.

The two objective functions use FUSE differently:

- **KGEcomp**: FUSE's built-in SCE-UA (`calib_sce` mode, 5000 FUSE runs at
  most). This optimiser has no fixed random seed, so these calibrations
  cannot be repeated exactly.
- **KGE-CSI**: [`calibration/calibrate_kgecsi.py`](calibration/calibrate_kgecsi.py)
  runs FUSE (`run_def` mode) for each parameter set, scores it with the
  `kgecsi` package ([`../package/`](../package/)) and optimises with the
  Python package [`sceua`](https://github.com/cheginit/sceua) (version
  0.1.0, by Taher Chegini; 5000 FUSE runs at most, seed 42). These
  calibrations are deterministic.

Both use the same parameter bounds
([`calibration/fuse_parameters.csv`](calibration/fuse_parameters.csv)),
and running a saved parameter set gives the same flow, to the last digit,
as in the paper.

## Example basin: CAN_10ND002

A small, complete example for one basin and one model structure.

| | |
|---|---|
| Basin | CAN_10ND002, CAMELS-SPAT (Water Survey of Canada gauge 10ND002) |
| Flow regime | ephemeral: no flow on 56 % of the calibration days (F0 = 0.56), so both CSI (weight 0.56) and KGE_nz (weight 0.44) matter |
| Model | FUSE structure 126 (20 calibrated parameters), the best structure for this basin with KGE-CSI in the paper |
| Periods | warm-up 1987–1989, calibration 1990–1999, validation 2000–2009 |
| Data | [`example_basin/CAN_10ND002/`](example_basin/CAN_10ND002/): forcing and observed flow from CAMELS-SPAT (Knoben et al., 2025), FUSE settings |
| Paper results | [`example_basin/reference/`](example_basin/reference/): the two calibrated models of the paper for this basin and structure |

Run the commands below in `example_basin/`, with
`FUSE=../fuse/fuse_kgecomp/bin/fuse.exe`.

**A. Rerun the paper's calibrated models (seconds).**

```bash
python check_paper_runs.py --fuse-exe $FUSE
```

Runs FUSE with the parameters of the KGE-CSI and the KGEcomp calibration
in the paper, checks that the flow is identical to the paper runs and
prints both scores:

```
CAN_10ND002, model structure 126: flow compared with the paper runs
  calibrated with KGE-CSI: largest relative difference 4.8e-10  -> same as paper
  calibrated with KGEcomp: largest relative difference 4.7e-10  -> same as paper

Scores (tau = 7.155e-04)
  model calibrated with period         KGE-CSI  KGEcomp
  KGE-CSI               calibration      0.840    0.810
  KGE-CSI               validation       0.812    0.788
  KGEcomp               calibration      0.825    0.806
  KGEcomp               validation       0.821    0.803

Both simulations are identical to the paper runs.
```

The small differences come from the 10 significant digits kept in the
reference file.

**B. Short KGE-CSI calibration (about 9 minutes).**

```bash
python ../calibration/calibrate_kgecsi.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir kgecsi_calibration/decision_126 --max-evals 100
python plot_calibration.py kgecsi_calibration/decision_126
```

A test of the workflow with a small budget. SCE-UA always evaluates its
complete starting population before it can stop, so `--max-evals 100`
gives 357 FUSE runs here (about 1.4 s each). With so few runs the model
is still rough: KGE-CSI is 0.67 in calibration and 0.68 in validation,
against 0.840 after the full calibration. These 357 runs are the same
parameter sets, in the same order and with the same scores, as the first
357 runs of the paper calibration. The output folder holds
every evaluated parameter set (`evaluations.csv`), the best parameters and
simulation, `summary.json` and a hydrograph
(`CAN_10ND002_126_hydrograph.png`).

**C. Full KGE-CSI calibration as in the paper (about 2 hours).**

```bash
python ../calibration/calibrate_kgecsi.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir kgecsi_calibration/decision_126_full
```

The paper settings (at most 5000 FUSE runs, seed 42). The calibration
evaluates the same parameter sets in the same order as the paper
calibration, which stopped after 4309 FUSE runs with KGE-CSI = 0.840. On a
cluster, run it as a batch job.

## References

- Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A., Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for Understanding Structural Errors (FUSE): A modular framework to diagnose differences between hydrological models. *Water Resources Research*, 44, W00B02. https://doi.org/10.1029/2007WR006735
- Garcia, F., Folton, N., and Oudin, L. (2017). Which objective function to calibrate rainfall–runoff models for low-flow index simulations? *Hydrological Sciences Journal*, 62(7), 1149–1166. https://doi.org/10.1080/02626667.2017.1308511
- Knoben, W. J. M., Keshavarz, K., Torres-Rojas, L., Thébault, C., Chaney, N. W., Pietroniro, A., and Clark, M. P. (2025). Catchment Attributes and MEteorology for Large-Sample SPATially distributed analysis (CAMELS-SPAT): Streamflow observations, forcing data and geospatial data for hydrologic studies across North America. *Hydrology and Earth System Sciences*, 29, 5791. https://doi.org/10.5194/hess-29-5791-2025
- Thébault, C., Knoben, W. J. M., Addor, N., Newman, A. J., Spieler, D., Vásquez, N. A., Song, Y., Gründemann, G. J., Carney, S., Kumar, M., van Werkhoven, K., Shen, C., Wood, A. W., and Clark, M. P. (2026). Comparing multi-model mosaic and multi-model combination methods to simulate streamflow across the contiguous USA. *Hydrology and Earth System Sciences*, 30, 3945–3977. https://doi.org/10.5194/hess-30-3945-2026
- Thébault, C., Addor, N., Gutmann, E., Uhe, P., and Clark, M. (2026). CyrilThebault/fuse: FUSE version for multi-model comparison paper (v1.0_MMpaper). Zenodo [code]. https://doi.org/10.5281/zenodo.20500504
