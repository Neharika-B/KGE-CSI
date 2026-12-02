# Reproducing the KGE-CSI paper

The paper compares two objective functions, KGE-CSI and KGEcomp, for
calibrating the FUSE hydrological model (Clark et al., 2008) in 136
intermittent and ephemeral basins from CAMELS-IND, CAMELS-AUS and
CAMELS-SPAT. This folder reproduces the model results for one example basin
(Section 2) and all figures of the paper (Section 3).

| Folder | Contents |
|---|---|
| [`fuse/`](fuse/) | script that installs FUSE |
| [`calibration/`](calibration/) | calibration scripts for KGE-CSI and KGEcomp, parameter ranges of the 78 FUSE model structures |
| [`example_basin/`](example_basin/) | data of basin CAN_10ND002, the paper's results for it, check and plot scripts |
| [`figures/`](figures/) | results of all 136 basins as three CSV files, notebooks that draw the figures |

## 1. Installation

The steps use conda, which installs Python and the Fortran compiler and
libraries that FUSE needs. If conda is not installed,
[Miniforge](https://github.com/conda-forge/miniforge) is a free installer
for it. The steps work on Linux and macOS; on Windows, run them inside
[WSL](https://learn.microsoft.com/windows/wsl/install), which provides
Linux within Windows.

```bash
git clone https://github.com/Neharika-B/KGE-CSI.git
cd KGE-CSI
conda env create -f paper/environment.yml
conda activate kgecsi
pip install -e package -r paper/requirements.txt
cd paper/fuse
./build_fuse.sh
```

`build_fuse.sh` downloads the FUSE version used in the paper (Section 4)
and compiles it in about a minute; the compiler warnings it prints are
normal. All later steps run in the `kgecsi` environment. The paper's
simulations were run on the University of Calgary ARC cluster with gcc
14.2.0, NetCDF-C 4.9.2, NetCDF-Fortran 4.6.1 and HDF5 1.14.3; newer versions
from conda give the same simulations.

## 2. Example basin: CAN_10ND002

The river at gauge CAN_10ND002 of CAMELS-SPAT (Knoben et al., 2025) is dry
on 56 % of the days, so both parts of KGE-CSI matter. The example uses FUSE
structure 126, which gave the best KGE-CSI for this basin in the paper. The
model runs from 1987, with 1987–1989 as warm-up, 1990–1999 for calibration
and 2000–2009 for validation.

The commands run in `paper/example_basin/`. The second line stores the path
to FUSE as `$FUSE`; it prints nothing.

```bash
cd ../example_basin
FUSE=../fuse/fuse_kgecomp/bin/fuse.exe
```

### 2.1 Check the paper results

This test of the installation takes a few seconds and calibrates nothing.
It runs FUSE with the two best parameter sets of the paper's calibrations
of this basin, one with KGE-CSI and one with KGEcomp, and compares each
simulated flow, day by day, with the paper's flow:

```bash
python check_paper_runs.py --fuse-exe $FUSE
```

If FUSE is installed correctly, the output ends with:

```
  parameters from       period         KGE-CSI  KGEcomp
  KGE-CSI calibration   calibration      0.840    0.810
  KGE-CSI calibration   validation       0.812    0.788
  KGEcomp calibration   calibration      0.825    0.806
  KGEcomp calibration   validation       0.821    0.803

Both simulations are identical to those of the paper: FUSE is installed correctly.
```

The paper's parameters, simulated flow and the full history of both
calibrations are in [`example_basin/reference/`](example_basin/reference/).

### 2.2 Calibrate with KGE-CSI and KGEcomp

Calibrate with KGE-CSI:

```bash
python ../calibration/calibrate_kgecsi.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecsi --max-evals 500
```

Calibrate with KGEcomp:

```bash
python ../calibration/calibrate_kgecomp.py --basin-dir CAN_10ND002 --basin CAN_10ND002 \
    --decision 126 --fuse-exe $FUSE --output-dir results/kgecomp --max-evals 500
```

Plot the observed and simulated flow of both calibrations:

```bash
python plot_calibration.py results/kgecsi
python plot_calibration.py results/kgecomp
```

`--max-evals 500` gives a short test; without it, the calibrations use the
paper's settings. Each saves the best parameters, the best simulation and
its scores (`summary.json`).

| | Short test | Paper settings (at most 5000 FUSE runs) |
|---|---|---|
| KGE-CSI | 510 FUSE runs, about 13 min, KGE-CSI = 0.79 | about 4,300–4,800 FUSE runs, about 2 h, KGE-CSI = 0.840 (paper: 0.840) |
| KGEcomp | 500 FUSE runs, about 7 min, KGEcomp = 0.62 | 5000 FUSE runs, about 1 h, KGEcomp = 0.77 in a test (paper: 0.81) |

KGE-CSI is calibrated with the [`kgecsi`](../package/) package and the
Python package [`sceua`](https://github.com/cheginit/sceua) with a fixed
random seed, so the search is the same as in the paper; rounding
differences between computers can change its later steps slightly.
KGEcomp is calibrated with FUSE's built-in SCE-UA, as in the paper. FUSE
does not set its random seed, so the result can differ from the paper's,
and on some computers the search can get stuck; the script then stops FUSE
after a time limit and says so.

Other basins and structures need a folder with the same layout as
[`example_basin/CAN_10ND002/`](example_basin/CAN_10ND002/); the parameters
of the 78 structures are listed in
[`calibration/fuse_parameters.csv`](calibration/fuse_parameters.csv).

## 3. Figures of the paper

The figures are drawn without FUSE, from the results of all 136 basins.
The commands run in `paper/figures/`:

```bash
cd ../figures
jupyter notebook main_figures.ipynb
```

`main_figures.ipynb` draws the figures of the main text and
`supplementary_figures.ipynb` those of the supplement (run all cells). The
figures are shown in the notebooks and saved in `figures/output/`. They are
drawn from three CSV files in [`figures/data/`](figures/data/), which come
from the paper's calibrations of all 136 basins:

- `basins.csv`: one row per basin, with its location, flow regime, F0,
  aridity, best structure and scores for each objective function, and the
  threshold sensitivity results;
- `runs.csv`: KGE-CSI and KGEcomp of every calibrated model (78 structures,
  two objective functions, calibration and validation period);
- `example_flows.csv`: daily flow of the two gauges in the artefact figure.

On its first run, the study-area map downloads the aridity index of Knoben
et al. (2018) and country outlines from Natural Earth (about 15 MB).

## 4. FUSE version used in the paper

The paper uses the FUSE version of Cyril Thébault that includes KGEcomp
(Garcia et al., 2017) as a calibration metric (Thébault et al., 2026a;
archived on Zenodo, Thébault et al., 2026b), with
[one small change](https://github.com/Neharika-B/fuse/commit/fcd61b04ade321132624dfbf47f7c0a00f14ba56)
that returns a very bad score instead of NaN when a score cannot be
computed. Both objective functions use the same parameter ranges.

## References

- Clark, M. P., Slater, A. G., Rupp, D. E., Woods, R. A., Vrugt, J. A., Gupta, H. V., Wagener, T., and Hay, L. E. (2008). Framework for Understanding Structural Errors (FUSE): A modular framework to diagnose differences between hydrological models. *Water Resources Research*, 44, W00B02. https://doi.org/10.1029/2007WR006735
- Garcia, F., Folton, N., and Oudin, L. (2017). Which objective function to calibrate rainfall–runoff models for low-flow index simulations? *Hydrological Sciences Journal*, 62(7), 1149–1166. https://doi.org/10.1080/02626667.2017.1308511
- Knoben, W. J. M., Keshavarz, K., Torres-Rojas, L., Thébault, C., Chaney, N. W., Pietroniro, A., and Clark, M. P. (2025). Catchment Attributes and MEteorology for Large-Sample SPATially distributed analysis (CAMELS-SPAT): Streamflow observations, forcing data and geospatial data for hydrologic studies across North America. *Hydrology and Earth System Sciences*, 29, 5791. https://doi.org/10.5194/hess-29-5791-2025
- Knoben, W. J. M., Woods, R. A., and Freer, J. E. (2018). A quantitative hydrological climate classification evaluated with independent streamflow data. *Water Resources Research*, 54(7), 5088–5109. https://doi.org/10.1029/2018WR022913
- Thébault, C., Knoben, W. J. M., Addor, N., Newman, A. J., Spieler, D., Vásquez, N. A., Song, Y., Gründemann, G. J., Carney, S., Kumar, M., van Werkhoven, K., Shen, C., Wood, A. W., and Clark, M. P. (2026a). Comparing multi-model mosaic and multi-model combination methods to simulate streamflow across the contiguous USA. *Hydrology and Earth System Sciences*, 30, 3945–3977. https://doi.org/10.5194/hess-30-3945-2026
- Thébault, C., Addor, N., Gutmann, E., Uhe, P., and Clark, M. (2026b). CyrilThebault/fuse: FUSE version for multi-model comparison paper (v1.0_MMpaper). Zenodo [code]. https://doi.org/10.5281/zenodo.20500504


### Contact
Neharika Bhattarai (cez238134@iitd.ac.in). Questions and bug reports can also be opened as a GitHub issue.