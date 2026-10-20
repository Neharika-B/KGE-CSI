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

Requirements: `git`, `gfortran`, NetCDF-C, NetCDF-Fortran and HDF5.

```bash
./build_fuse.sh fuse_kgecomp
```

This clones the repository, checks out the commit above, applies the patch
and compiles. The program is then `fuse_kgecomp/bin/fuse.exe`.

The library folders are found with `nc-config` and `nf-config`. HDF5, and
any library these tools do not find, is given as an environment variable
pointing to the folder that contains `lib/` and `include/`:

```bash
export HDF5_DIR=/path/to/hdf5
export NETCDF_C_DIR=/path/to/netcdf-c              # only if nc-config is not available
export NETCDF_FORTRAN_DIR=/path/to/netcdf-fortran  # only if nf-config is not available
./build_fuse.sh fuse_kgecomp
```

The paper runs used gfortran 14.2.0, NetCDF-C 4.9.2, NetCDF-Fortran 4.6.1
and HDF5 1.14.3.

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
  digit, as the runs in the paper (checked for 6 calibrated model
  structures, both objectives).
- The KGEcomp calibrations themselves cannot be repeated exactly, because
  FUSE's built-in SCE-UA does not use a fixed random seed. The KGE-CSI
  calibrations use a fixed seed (42) and can be repeated exactly.
- FUSE computes the correlation in KGE as Σ(x − x̄)(y − ȳ) / (n·s_x·s_y)
  with standard deviations s that divide by n − 1, which makes r smaller
  than the usual Pearson r by a factor (n − 1)/n (0.025 % for 4000 days).

## Reference

Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A.,
Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for
Understanding Structural Errors (FUSE): A modular framework to diagnose
differences between hydrological models. *Water Resources Research*, 44,
W00B02. https://doi.org/10.1029/2007WR006735
