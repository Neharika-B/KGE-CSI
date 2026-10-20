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

## What is in this repository

| Part | Folder | For whom |
|---|---|---|
| [1. Python package](#1-python-package) | [`src/kgecsi/`](src/kgecsi/), [`examples/`](examples/), [`tests/`](tests/) | Anyone who wants to use KGE-CSI with their own model |
| [2. Paper reproduction](#2-reproducing-the-paper) | [`paper/`](paper/) | Anyone who wants to check or repeat the results of the paper |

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

The paper compares KGE-CSI with KGEcomp (the mean of KGE on flows and
KGE on inverse flows) for 136 intermittent and ephemeral basins from
CAMELS-IND, CAMELS-AUS and CAMELS-SPAT, using the 78 model structures of
the FUSE framework.

The [`paper/`](paper/) folder will contain the code for each step, with
instructions in [`paper/README.md`](paper/README.md):

1. Building FUSE
2. Preparing model inputs
3. Selecting the basins
4. Calibrating with KGE-CSI and with KGEcomp (SCE-UA)
5. Selecting the best model structure per basin
6. Analysis
7. Figures

Work in progress.

## Citation

If you use KGE-CSI, please cite:

> Bhattarai, N., et al. (in preparation). *Title*. Journal.

## License

MIT, see [LICENSE](LICENSE).
