# Reproducing the KGE-CSI paper

The paper compares two objective functions, KGE-CSI and KGEcomp, for
calibrating the FUSE hydrological model (Clark et al., 2008) in 136
intermittent and ephemeral basins from CAMELS-IND, CAMELS-AUS and
CAMELS-SPAT. This folder contains the data and code to reproduce all
figures of the paper (Section 3) and to reproduce the model results for an
example basin (Section 2). For the example basin, the results can be
reproduced in two ways:

- by running FUSE with the parameters found in the paper, which takes a
  few seconds and gives exactly the paper's simulations (Section 2.1);
- by repeating the calibration with KGE-CSI and with KGEcomp
  (Sections 2.2 and 2.3).

The folder is organised as follows:

- [`fuse/`](fuse/) contains the script that installs FUSE.
- [`calibration/`](calibration/) contains the calibration scripts for
  KGE-CSI and KGEcomp, and the parameter ranges of the 78 FUSE model
  structures.
- [`example_basin/`](example_basin/) contains the data of basin
  CAN_10ND002, the models calibrated for it in the paper, and scripts to
  check and plot the results.
- [`figures/`](figures/) contains the results of all 136 basins as three
  CSV files and two notebooks that draw the figures of the paper.

## 1. Installation

The steps below use conda, which installs Python and the Fortran compiler
and libraries that FUSE needs into separate environments. If conda is not
installed, [Miniforge](https://github.com/conda-forge/miniforge) is a free
installer for it. The steps work on Linux and macOS. On Windows, run them
inside [WSL](https://learn.microsoft.com/windows/wsl/install), which
provides Linux within Windows.

First download the repository:

```bash
git clone https://github.com/Neharika-B/KGE-CSI.git
cd KGE-CSI
```

Then create an environment for the Python packages and install them:

```bash
conda create -n kgecsi python=3.12
conda activate kgecsi
pip install -e package -r paper/requirements.txt
```

Then install FUSE. FUSE is written in Fortran, so it needs a Fortran
compiler (gfortran) and the NetCDF and HDF5 libraries. The easiest way to
get these, on any Linux or macOS computer, is conda:

```bash
cd paper/fuse
conda env create -f environment.yml
conda activate fuse-build
./build_fuse.sh
conda activate kgecsi
```

This downloads the FUSE version used in the paper (see Section 4),
compiles it and places the program in `fuse/fuse_kgecomp/bin/fuse.exe`.
The `fuse-build` environment is only needed while building; everything
else runs in the `kgecsi` environment.

On an HPC cluster, the libraries can be loaded as modules instead. All
simulations of the paper were run on the University of Calgary ARC
cluster, where this is:

```bash
cd paper/fuse
module load gcc/14.2.0 netcdf-c/4.9.2 netcdf-fortran/4.6.1 hdf5/1.14.3
HDF5_DIR=$(dirname $(dirname $(which h5cc))) ./build_fuse.sh
```

Module names differ between clusters, and the same modules have to be
loaded every time FUSE is run.

The libraries can also be installed with the system package manager, on
Ubuntu or Debian with
`sudo apt install gfortran make git libnetcdf-dev libnetcdff-dev libhdf5-dev`
(then build with `HDF5_DIR=/usr/lib/x86_64-linux-gnu/hdf5/serial ./build_fuse.sh`),
or on macOS with Homebrew with `brew install gcc netcdf netcdf-fortran hdf5`
(then build with `HDF5_DIR=$(brew --prefix hdf5) ./build_fuse.sh`). These
two options have not been tested.

## 2. Example basin: CAN_10ND002

The example basin is CAN_10ND002 from CAMELS-SPAT (Knoben et al., 2025).
The river at this gauge is dry on 56 % of the days, so both parts of
KGE-CSI matter. The example uses FUSE model structure 126, which gave the
best KGE-CSI for this basin in the paper. The model is calibrated on
1990–1999 and validated on 2000–2009.

All commands below are run in `paper/example_basin/`, in the `kgecsi`
environment. The second line stores the path to the FUSE program built in
Section 1 as `$FUSE`, for use in the commands below; it prints nothing:

```bash
cd ../example_basin
FUSE=../fuse/fuse_kgecomp/bin/fuse.exe
```

### 2.1 Check the paper results

This check tests the installation and takes a few seconds; it does not
calibrate anything. In the paper, FUSE structure 126 was calibrated for
this basin once with KGE-CSI and once with KGEcomp. The check runs FUSE
with the two best parameter sets found by these calibrations and compares
each simulated flow, day by day, with the flow from the paper. Both the
parameters and the paper's flow are stored in
[`example_basin/reference/`](example_basin/reference/).

```bash
python check_paper_runs.py --fuse-exe $FUSE
```

If FUSE is installed correctly, the output is:

```
CAN_10ND002, FUSE structure 126, run with the best parameters of the paper's calibrations
Simulated flow compared day by day with the flow from the paper:
  parameters from the KGE-CSI calibration: largest relative difference 4.8e-10 -> identical
  parameters from the KGEcomp calibration: largest relative difference 4.7e-10 -> identical

Scores of the two simulations (tau = 7.155e-04)
  parameters from       period         KGE-CSI  KGEcomp
  KGE-CSI calibration   calibration      0.840    0.810
  KGE-CSI calibration   validation       0.812    0.788
  KGEcomp calibration   calibration      0.825    0.806
  KGEcomp calibration   validation       0.821    0.803

Both simulations are identical to those of the paper: FUSE is installed correctly.
```

The remaining differences of about 5e-10 come from rounding in the stored
flow of the paper.

The folder [`example_basin/reference/`](example_basin/reference/) holds
the results of the paper's two calibrations of this basin:

- `kgecsi_calibration_history.csv`: every parameter set tried by the
  KGE-CSI calibration (4,309 FUSE runs) with its scores, in the same
  format as the `evaluations.csv` written by `calibrate_kgecsi.py`;
- `kgecomp_para_sce.nc`: every parameter set tried by the KGEcomp
  calibration (5,000 FUSE runs) with its scores, as written by FUSE;
- `kgecsi_best_fuse_zConstraints_snow.txt`: the best KGE-CSI parameters, in
  FUSE's parameter file;
- `paper_simulations_decision_126.csv`: the simulated daily flow of both
  best parameter sets.

### 2.2 Calibrate with KGE-CSI

```bash
python ../calibration/calibrate_kgecsi.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecsi --max-evals 500
python plot_calibration.py results/kgecsi
```

The calibration runs FUSE for each parameter set, computes KGE-CSI with
the [`kgecsi`](../package/) package and searches for the best parameters
with the Python package [`sceua`](https://github.com/cheginit/sceua)
(SCE-UA algorithm, random seed 42). Because the seed is fixed, the
calibration tries the same parameter sets in the same order as in the
paper. On another computer, however, the last digits of the calculations
inside SCE-UA can be rounded slightly differently. In the tests for this
example, the first 1,700 to 2,000 FUSE runs were identical to the paper,
after which the search took a slightly different path. The final KGE-CSI
was the same to three decimals (0.840), but the best parameters and the
number of FUSE runs differed slightly.

### 2.3 Calibrate with KGEcomp

```bash
python ../calibration/calibrate_kgecomp.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecomp --max-evals 500
python plot_calibration.py results/kgecomp
```

KGEcomp is calibrated with FUSE's built-in SCE-UA, as in the paper. FUSE
does not set the random seed of this SCE-UA, so a calibration can follow a
different search and end at a different result: KGEcomp = 0.77 in a test,
against 0.81 in the paper. On some computers the search can also get
stuck; the script then stops FUSE after a time limit and says so.

### Run time and results

With `--max-evals 500`, both calibrations are a short test. Without this
option, they use the settings of the paper (at most 5000 FUSE runs):

| | Short test (`--max-evals 500`) | Settings of the paper |
|---|---|---|
| KGE-CSI | 510 FUSE runs, about 13 minutes, KGE-CSI = 0.79 | about 4,300–4,800 FUSE runs, about 2 hours, KGE-CSI = 0.840 (paper: 0.840) |
| KGEcomp | 500 FUSE runs, about 7 minutes, KGEcomp = 0.62 | 5000 FUSE runs, about 1 hour, KGEcomp = 0.77 in the test (paper: 0.81), differs from run to run |

SCE-UA in Python only stops at the end of a search cycle, so the KGE-CSI
test runs FUSE a few more times than 500.

Each calibration saves the best parameters, the best simulation and a
`summary.json` file with the scores in its output folder.
`plot_calibration.py` adds a figure of the observed and simulated flow in
both periods.

Other basins or model structures can be calibrated in the same way: the
basin folder needs the same layout as
[`example_basin/CAN_10ND002/`](example_basin/CAN_10ND002/), and
`--basin-dir`, `--basin` and `--decision` change accordingly. The
parameters calibrated in each of the 78 model structures, and their
ranges, are listed in
[`calibration/fuse_parameters.csv`](calibration/fuse_parameters.csv).

## 3. Figures of the paper

The figures of the paper can be drawn without FUSE, from the results of all
136 basins stored in three CSV files in [`figures/data/`](figures/data/):

- `basins.csv` has one row per basin: dataset, flow regime, location,
  aridity and evaporative index, F0, the best model structure for each
  objective function with its scores on all days and on the days with
  flow, and the results of the threshold sensitivity analysis.
- `runs.csv` has one row per calibrated model and period: KGE-CSI and
  KGEcomp of each of the 78 model structures, calibrated with each
  objective function, in the calibration and the validation period.
- `example_flows.csv` has the daily observed flow of the two CAMELS-IND
  gauges shown in the artefact figure.

The notebook [`figures/main_figures.ipynb`](figures/main_figures.ipynb)
draws the figures of the main text and
[`figures/supplementary_figures.ipynb`](figures/supplementary_figures.ipynb)
those of the supplement. Both can be viewed on GitHub with the figures
included, or run from the `figures/` folder:

```bash
cd paper/figures
jupyter notebook main_figures.ipynb
```

The figures are saved as PNG and PDF in `figures/output/`, and are
identical to those in the paper. The study-area map downloads the aridity
index of Knoben et al. (2018) and the country outlines of Natural Earth
(about 15 MB) the first time it runs.

The values in the CSV files come from the calibrations of the full study:
the 78 model structures calibrated with each objective function in each of
the 136 basins, scored in the calibration and the validation period.

## 4. FUSE version used in the paper

The paper uses the FUSE version of Cyril Thébault that includes KGEcomp
(Garcia et al., 2017) as a calibration metric (Thébault et al., 2026;
[archived on Zenodo](https://doi.org/10.5281/zenodo.20500504)), with
[one small change](https://github.com/Neharika-B/fuse/commit/fcd61b04ade321132624dfbf47f7c0a00f14ba56)
that returns a very bad score instead of NaN when a score cannot be
computed. [`fuse/build_fuse.sh`](fuse/build_fuse.sh) installs exactly this
version. Both objective functions use the same parameter ranges.

## References

- Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A., Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for Understanding Structural Errors (FUSE): A modular framework to diagnose differences between hydrological models. *Water Resources Research*, 44, W00B02. https://doi.org/10.1029/2007WR006735
- Garcia, F., Folton, N., and Oudin, L. (2017). Which objective function to calibrate rainfall–runoff models for low-flow index simulations? *Hydrological Sciences Journal*, 62(7), 1149–1166. https://doi.org/10.1080/02626667.2017.1308511
- Knoben, W. J. M., Keshavarz, K., Torres-Rojas, L., Thébault, C., Chaney, N. W., Pietroniro, A., and Clark, M. P. (2025). Catchment Attributes and MEteorology for Large-Sample SPATially distributed analysis (CAMELS-SPAT): Streamflow observations, forcing data and geospatial data for hydrologic studies across North America. *Hydrology and Earth System Sciences*, 29, 5791. https://doi.org/10.5194/hess-29-5791-2025
- Knoben, W. J. M., Woods, R. A., and Freer, J. E. (2018). A quantitative hydrological climate classification evaluated with independent streamflow data. *Water Resources Research*, 54(7), 5088–5109. https://doi.org/10.1029/2018WR022913
- Thébault, C., Knoben, W. J. M., Addor, N., Newman, A. J., Spieler, D., Vásquez, N. A., Song, Y., Gründemann, G. J., Carney, S., Kumar, M., van Werkhoven, K., Shen, C., Wood, A. W., and Clark, M. P. (2026). Comparing multi-model mosaic and multi-model combination methods to simulate streamflow across the contiguous USA. *Hydrology and Earth System Sciences*, 30, 3945–3977. https://doi.org/10.5194/hess-30-3945-2026
- Thébault, C., Addor, N., Gutmann, E., Uhe, P., and Clark, M. (2026). CyrilThebault/fuse: FUSE version for multi-model comparison paper (v1.0_MMpaper). Zenodo [code]. https://doi.org/10.5281/zenodo.20500504


### Contact
neharika.bhattarai@ucalgary.ca