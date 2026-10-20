# FUSE model used in the paper

All simulations in the paper were run with the FUSE modelling framework
(Clark et al., 2008), using the version on branch `FUSE_KGECOMP` of
[CyrilThebault/fuse](https://github.com/CyrilThebault/fuse/tree/FUSE_KGECOMP).
This branch adds the composite KGE (KGEcomp) as a calibration metric for
FUSE's built-in SCE-UA optimiser.

| | |
|---|---|
| Repository | https://github.com/CyrilThebault/fuse |
| Branch | `FUSE_KGECOMP` |
| Commit | `e6e23a4` (25 Nov 2024, "Add a KGE composite feature") |
| Local change | [`metrics_score_guards.patch`](metrics_score_guards.patch) |

## Build

FUSE is written in Fortran and needs a Fortran compiler (gfortran) and the
NetCDF-C, NetCDF-Fortran and HDF5 libraries. Install these with one of the
options below, then run

```bash
./build_fuse.sh fuse_kgecomp
```

This clones the FUSE repository, checks out the commit above, applies the
patch and compiles. The program is then `fuse_kgecomp/bin/fuse.exe`.

`build_fuse.sh` finds NetCDF with `nc-config` and `nf-config`. HDF5 is given
as an environment variable, `HDF5_DIR`, pointing to the folder that
contains HDF5's `lib/` and `include/`. If `nc-config` or `nf-config` is
missing, set `NETCDF_C_DIR` or `NETCDF_FORTRAN_DIR` in the same way.

### Option 1: conda (any Linux or macOS machine, recommended)

Installs the compiler and libraries in a separate environment, without
administrator rights.

```bash
conda env create -f environment.yml
conda activate fuse-build
HDF5_DIR=$CONDA_PREFIX ./build_fuse.sh fuse_kgecomp
```

The program finds the libraries by itself afterwards, so the environment
only needs to be active while building.

### Option 2: HPC cluster with environment modules

Load a compiler, NetCDF and HDF5 with `module load`, then build. Module
names differ between clusters (`module avail` lists them). The paper runs
used the University of Calgary ARC cluster:

```bash
module load gcc/14.2.0 netcdf-c/4.9.2 netcdf-fortran/4.6.1 hdf5/1.14.3
HDF5_DIR=$(dirname $(dirname $(which h5cc))) ./build_fuse.sh fuse_kgecomp
```

The same modules must be loaded when FUSE is run.

### Option 3: Ubuntu or Debian

```bash
sudo apt install gfortran make git libnetcdf-dev libnetcdff-dev libhdf5-dev
HDF5_DIR=/usr/lib/x86_64-linux-gnu/hdf5/serial ./build_fuse.sh fuse_kgecomp
```

### Option 4: macOS with Homebrew

```bash
brew install gcc netcdf netcdf-fortran hdf5
HDF5_DIR=$(brew --prefix hdf5) ./build_fuse.sh fuse_kgecomp
```

Options 1 and 2 were tested and give simulations identical to the paper
runs (see below); options 3 and 4 use the standard package names but were
not tested.

## The patch

[`metrics_score_guards.patch`](metrics_score_guards.patch) changes only
`build/FUSE_SRC/FUSE_ENGINE/metrics.f90`, the file that computes the
calibration metrics. The KGE and KGEcomp formulas are unchanged; the patch
handles cases where a score cannot be computed:

- If a score is NaN (e.g. KGE of a constant simulation), it is replaced by
  a very bad value (−10⁶ for KGE, KGEcomp and NSE, which are maximised;
  +10⁶ for MAE and RMSE, which are minimised). Without this, SCE-UA
  compares NaN with real scores and can be misled.
- The same value is returned if there is no day with both observed and
  simulated flow.
- Standard deviation and correlation return 0 for fewer than 2 values
  instead of dividing by zero.
- The transformation argument may be omitted (it then means no
  transformation).

These cases only occur for degenerate parameter sets during calibration;
for any normal simulation the scores are identical with and without the
patch.

## What this FUSE version is used for

- **KGEcomp calibrations**: FUSE's built-in SCE-UA (`calib_sce` mode), with
  `METRIC = 'KGECOMP'` in the file manager. KGEcomp = ½·KGE(Q) +
  ½·KGE(1/(Q + ε)), with ε = mean observed flow / 100.
- **KGE-CSI calibrations**: FUSE only runs the model (`run_def` mode) for
  each parameter set; KGE-CSI is computed in Python with the
  [`kgecsi`](../../src/kgecsi/) package and optimised with the Python
  `sceua` package (see [`../calibration/`](../calibration/)).

## Notes for exact reproduction

- Simulations are reproducible exactly: running a saved parameter set with
  a program built by `build_fuse.sh` gives the same flow, to the last
  digit, as the runs in the paper. This was checked for 6 calibrated model
  structures (both objectives) with two builds: the ARC modules above
  (gfortran 14.2.0, NetCDF-C 4.9.2, NetCDF-Fortran 4.6.1, HDF5 1.14.3), as
  used for the paper, and the conda environment (gfortran 16.2.0).
- The KGEcomp calibrations themselves cannot be repeated exactly, because
  FUSE's built-in SCE-UA does not use a fixed random seed. The KGE-CSI
  calibrations use a fixed seed (42) and can be repeated exactly.

## Reference

Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A.,
Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for
Understanding Structural Errors (FUSE): A modular framework to diagnose
differences between hydrological models. *Water Resources Research*, 44,
W00B02. https://doi.org/10.1029/2007WR006735
