# KGE-CSI

An objective function for calibrating hydrological models in rivers that
stop flowing (intermittent and ephemeral rivers).

```
KGE-CSI = F0 · CSI + (1 − F0) · KGE_nz
```

| Term | Meaning |
|---|---|
| τ | No-flow threshold: 0.1 % of the mean observed flow on days with Q_obs > 0 |
| F0 | Share of observed days with no flow (Q_obs ≤ τ) |
| CSI | Critical Success Index of no-flow days, H / (H + M + FA) |
| KGE_nz | Kling–Gupta efficiency on days with observed flow (Q_obs > τ) |

With H = model and river both dry, M (miss) = model dry while the river
flows, FA (false alarm) = model flows while the river is dry.

The weights follow the flow regime: a perennial river (F0 = 0) is scored
with KGE alone, a river that is dry most of the time mostly with CSI.
Unlike KGE of inverse flows, KGE-CSI needs no ε offset for zero flows.
KGE-CSI ranges from −∞ to 1 (perfect).

## Contents

1. [Python package](#1-python-package): use KGE-CSI with your own model
   ([`src/kgecsi/`](src/kgecsi/), [`examples/`](examples/), [`tests/`](tests/))
2. [Reproducing the paper](#2-reproducing-the-paper): FUSE setup,
   calibration and an example basin ([`paper/`](paper/))
   - [2.1 Installation](#21-installation)
   - [2.2 FUSE version used in the paper](#22-fuse-version-used-in-the-paper)
   - [2.3 Example basin: CAN_10ND002](#23-example-basin-can_10nd002)
3. [References](#references), [Citation](#citation), [License](#license)

The paper code uses the package, so both compute KGE-CSI in exactly the
same way.

## 1. Python package

### Install

```bash
pip install git+https://github.com/Neharika-B/KGE-CSI.git
```

The only dependency is NumPy.

### Use

```python
from kgecsi import kge_csi, kge_csi_components, no_flow_threshold, no_flow_fraction

score = kge_csi(obs, sim)              # tau and F0 computed from obs

r = kge_csi_components(obs, sim)       # score and its parts
r.kge_csi, r.csi, r.kge_nz, r.f0, r.tau, r.hits, r.misses, r.false_alarms
```

`obs` and `sim` are arrays of the same length (e.g. daily flow). Days
where either value is missing are dropped.

**In a calibration**, compute τ and F0 once from the calibration-period
observations and pass them in. Most optimisers minimise, so return the
negative score:

```python
tau = no_flow_threshold(obs_cal)
f0 = no_flow_fraction(obs_cal, tau)

def loss(params):
    sim_cal = run_model(params)        # your model
    return -kge_csi(obs_cal, sim_cal, tau=tau, f0=f0)
```

**In another period** (e.g. validation), keep τ from the calibration
period and let F0 be computed from that period's observations:

```python
score_val = kge_csi(obs_val, sim_val, tau=tau)
```

[`examples/calibrate_bucket_model_sceua.py`](examples/calibrate_bucket_model_sceua.py)
calibrates a toy bucket model with SCE-UA on synthetic data. It runs in
about 20 seconds and needs no data files.

### Using KGE-CSI with your own model

KGE-CSI only needs observed and simulated flow, so it works with any model
and any optimiser. Only `run_model` in the pattern above changes.

**Model written in Python** (e.g. GR4J, HBV, an LSTM): call it directly.

```python
def run_model(params):
    return my_model.simulate(params, forcing)[cal_days]
```

**Model run as an external program** (e.g. FUSE, SWAT, VIC, or any
Fortran, C or R model): write the parameters, run the program, read the
simulated flow back.

```python
import subprocess

def run_model(params):
    write_parameter_file(params, "params.txt")          # your model's format
    subprocess.run(["./my_model", "config.txt"], check=True)
    return read_simulated_flow("output.nc")[cal_days]
```

**Optimiser.** Pass the same `loss` function:

```python
import sceua
result = sceua.minimize(loss, bounds, seed=42)          # SCE-UA

from scipy.optimize import differential_evolution
result = differential_evolution(loss, bounds, seed=42)  # differential evolution
```

`bounds` is a list of (min, max) pairs, one per parameter. Most optimisers
minimise, which is why `loss` returns −KGE-CSI. Some (e.g. some SPOTPY
algorithms, several DDS implementations) maximise instead; for those,
return +KGE-CSI. Check which one your optimiser does.

**Other programming languages.** The formula is short enough to port to
R, MATLAB, Fortran, etc. Follow the rules in [Details](#details) and
compare with the reference values in
[`tests/test_core.py`](tests/test_core.py) to check that the port gives
the same numbers.

### Details

- If KGE_nz cannot be computed (fewer than 10 flowing days, or a
  constant simulation), it is replaced by −9999, so that an optimiser
  moves away from such parameter sets instead of being rewarded by a
  good CSI. Change this with `nan_penalty=`.
- CSI is 0 when neither series has a no-flow day; with F0 = 0 it has no
  weight.
- The threshold fraction can be changed with
  `no_flow_threshold(obs, fraction=...)`.

These rules are the ones used in the paper; the tests check the package
against the calibration code used there.

### Tests

```bash
pip install -e .[test]
pytest
```

## 2. Reproducing the paper

The paper compares KGE-CSI with KGEcomp (the mean of KGE on flows and KGE
on inverse flows, with ε = mean observed flow / 100) for 136 intermittent
and ephemeral basins from CAMELS-IND, CAMELS-AUS and CAMELS-SPAT, each
calibrated with the 78 model structures of the FUSE modelling framework
(Clark et al., 2008).

| Folder | Contents |
|---|---|
| [`paper/fuse/`](paper/fuse/) | script and conda environment to build FUSE |
| [`paper/calibration/`](paper/calibration/) | KGE-CSI calibration script and FUSE parameter table |
| [`paper/example_basin/`](paper/example_basin/) | data and scripts for the example basin CAN_10ND002 |

Calibration of all basins with KGEcomp, basin selection, analysis and
figures will be added.

### 2.1 Installation

**Python packages** (from the repository root):

```bash
pip install -e . -r paper/requirements.txt
```

**FUSE** is written in Fortran and needs gfortran and the NetCDF-C,
NetCDF-Fortran and HDF5 libraries. Install them with one of the options
below, then build FUSE with
[`paper/fuse/build_fuse.sh`](paper/fuse/build_fuse.sh); the program is
then `paper/fuse/fuse_kgecomp/bin/fuse.exe`.

| Option | Install the libraries | Build |
|---|---|---|
| conda (any Linux or macOS machine, recommended) | `conda env create -f paper/fuse/environment.yml`<br>`conda activate fuse-build` | `HDF5_DIR=$CONDA_PREFIX ./build_fuse.sh` |
| HPC cluster with modules (as used for the paper, University of Calgary ARC) | `module load gcc/14.2.0 netcdf-c/4.9.2 netcdf-fortran/4.6.1 hdf5/1.14.3` | `HDF5_DIR=$(dirname $(dirname $(which h5cc))) ./build_fuse.sh` |
| Ubuntu or Debian | `sudo apt install gfortran make git libnetcdf-dev libnetcdff-dev libhdf5-dev` | `HDF5_DIR=/usr/lib/x86_64-linux-gnu/hdf5/serial ./build_fuse.sh` |
| macOS with Homebrew | `brew install gcc netcdf netcdf-fortran hdf5` | `HDF5_DIR=$(brew --prefix hdf5) ./build_fuse.sh` |

Run the build commands in `paper/fuse/`. NetCDF is found with `nc-config`
and `nf-config`; if these are missing, set `NETCDF_C_DIR` and
`NETCDF_FORTRAN_DIR` to the folders that contain `lib/` and `include/`.
Module names differ between clusters, and the modules must also be loaded
when FUSE runs. The conda and module builds were tested and reproduce the
paper simulations exactly; the Ubuntu and macOS commands use the standard
package names but were not tested.

### 2.2 FUSE version used in the paper

The paper used branch `FUSE_KGECOMP` of
[CyrilThebault/fuse](https://github.com/CyrilThebault/fuse/tree/FUSE_KGECOMP)
by Cyril Thébault, which adds KGEcomp as a calibration metric for FUSE's
built-in SCE-UA optimiser. The exact version is kept as tag
[`kgecsi-paper-v1`](https://github.com/Neharika-B/fuse/tree/kgecsi-paper-v1)
in Neharika-B/fuse: Cyril Thébault's branch up to commit `e6e23a4`,
unchanged, plus
[one commit](https://github.com/Neharika-B/fuse/commit/fcd61b04ade321132624dfbf47f7c0a00f14ba56)
to `metrics.f90` that returns a very bad score (−10⁶) instead of NaN when a
metric cannot be computed, e.g. for a constant simulation, so that SCE-UA
does not compare NaN with real scores. The KGE and KGEcomp formulas are
unchanged, and normal simulations score the same with and without it.

The two objective functions use FUSE differently:

- **KGEcomp**: FUSE's built-in SCE-UA (`calib_sce` mode, 5000 FUSE runs at
  most). This optimiser has no fixed random seed, so these calibrations
  cannot be repeated exactly.
- **KGE-CSI**: [`paper/calibration/calibrate_kgecsi.py`](paper/calibration/calibrate_kgecsi.py)
  runs FUSE (`run_def` mode) for each parameter set, scores it with the
  `kgecsi` package and optimises with the Python `sceua` package (5000 FUSE
  runs at most, seed 42). These calibrations are deterministic.

Both use the same parameter bounds
([`paper/calibration/fuse_parameters.csv`](paper/calibration/fuse_parameters.csv)),
and running a saved parameter set gives the same flow, to the last digit,
as in the paper.

### 2.3 Example basin: CAN_10ND002

A small, complete example for one basin and one model structure.

| | |
|---|---|
| Basin | CAN_10ND002, CAMELS-SPAT (Water Survey of Canada gauge 10ND002) |
| Flow regime | ephemeral: no flow on 56 % of the calibration days (F0 = 0.56), so both CSI (weight 0.56) and KGE_nz (weight 0.44) matter |
| Model | FUSE structure 126 (20 calibrated parameters), the best structure for this basin with KGE-CSI in the paper |
| Periods | warm-up 1987–1989, calibration 1990–1999, validation 2000–2009 |
| Data | [`paper/example_basin/CAN_10ND002/`](paper/example_basin/CAN_10ND002/): forcing and observed flow from CAMELS-SPAT (Knoben et al., 2025), FUSE settings |
| Paper results | [`paper/example_basin/reference/`](paper/example_basin/reference/): the two calibrated models of the paper for this basin and structure |

Run the commands below in `paper/example_basin/`, with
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
- Knoben, W. J. M., et al. (2025). CAMELS-SPAT. *Full reference to be added.*

## Citation

If you use KGE-CSI, please cite:

> Bhattarai, N., et al. (in preparation). *Title*. Journal.

## License

MIT, see [LICENSE](LICENSE).
