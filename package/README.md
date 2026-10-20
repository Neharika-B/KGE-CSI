# KGE-CSI Python package

This package computes KGE-CSI, an objective function for calibrating
hydrological models in intermittent and ephemeral rivers, i.e. rivers
that stop flowing for part of the year. It works with any model that
simulates streamflow, and its only dependency is NumPy.

## What KGE-CSI measures

KGE-CSI combines two scores, weighted by how often the river is dry:

```
KGE-CSI = F0 · CSI + (1 − F0) · KGE_nz
```

A day counts as a no-flow day when the flow is at or below a small
threshold τ, set to 0.1 % of the mean observed flow on days with flow
(Q_obs > 0). F0 is the fraction of observed days with no flow.

- **CSI** (Critical Success Index) scores how well the model reproduces
  the no-flow days: CSI = H / (H + M + FA), where H (hit) is a day on
  which both the river and the model are dry, M (miss) a day on which the
  model is dry but the river flows, and FA (false alarm) a day on which
  the model flows but the river is dry.
- **KGE_nz** is the Kling–Gupta efficiency on the days on which the river
  flows (Q_obs > τ).

For a river that never dries up (F0 = 0), KGE-CSI is simply the KGE. The
drier the river, the more weight goes to CSI. KGE-CSI ranges from −∞ to
1, where 1 is a perfect simulation.

## Installation

```bash
pip install "git+https://github.com/Neharika-B/KGE-CSI.git#subdirectory=package"
```

## Usage

`obs` and `sim` are arrays of observed and simulated flow of the same
length, for example daily flow. Days on which either value is missing are
ignored.

```python
from kgecsi import kge_csi, kge_csi_components

score = kge_csi(obs, sim)

# the score and the parts it is made of
r = kge_csi_components(obs, sim)
print(r.kge_csi, r.csi, r.kge_nz, r.f0, r.tau, r.hits, r.misses, r.false_alarms)
```

### In a calibration

τ and F0 depend only on the observations, so they are computed once for
the calibration period and passed to the score. Most optimisation
algorithms minimise, so the function they call returns the negative
score:

```python
from kgecsi import kge_csi, no_flow_fraction, no_flow_threshold

tau = no_flow_threshold(obs_cal)
f0 = no_flow_fraction(obs_cal, tau)

def loss(params):
    sim_cal = run_model(params)        # your model
    return -kge_csi(obs_cal, sim_cal, tau=tau, f0=f0)
```

To evaluate another period, such as a validation period, τ is kept from
the calibration period and F0 is computed from the observations of that
period:

```python
score_val = kge_csi(obs_val, sim_val, tau=tau)
```

The script
[`examples/calibrate_bucket_model_sceua.py`](examples/calibrate_bucket_model_sceua.py)
shows a complete calibration of a simple bucket model with SCE-UA, using
the Python package [`sceua`](https://github.com/cheginit/sceua)
(`pip install sceua`). It uses synthetic data and runs in about 20
seconds.

## Using KGE-CSI with your own model and optimiser

KGE-CSI only needs observed and simulated flow, so in the example above
only `run_model` changes from one model to another.

If your model is written in Python (for example GR4J or HBV),
`run_model` simply calls it:

```python
def run_model(params):
    return my_model.simulate(params, forcing)[cal_days]
```

If your model is a separate program (for example FUSE, SWAT, VIC, or any
model written in Fortran, C or R), `run_model` writes the parameters to
the model's input file, runs the program and reads the simulated flow
back:

```python
import subprocess

def run_model(params):
    write_parameter_file(params, "params.txt")          # in your model's format
    subprocess.run(["./my_model", "config.txt"], check=True)
    return read_simulated_flow("output.nc")[cal_days]
```

The same `loss` function can be passed to any optimisation algorithm that
only needs the value of the score, such as SCE-UA, DDS, differential
evolution or genetic algorithms. `bounds` is a list of (min, max) pairs,
one for each parameter:

```python
import sceua
result = sceua.minimize(loss, bounds, seed=42)          # SCE-UA

from scipy.optimize import differential_evolution
result = differential_evolution(loss, bounds, seed=42)  # differential evolution
```

Some optimisation algorithms maximise instead of minimise (for example
some algorithms in SPOTPY and several implementations of DDS). For these,
`loss` should return the score itself, without the minus sign.

KGE-CSI cannot be used directly with gradient-based methods, such as
L-BFGS or the training of neural networks by backpropagation. CSI counts
days, so the score changes in steps rather than smoothly when a simulated
flow crosses τ, and its gradient is not defined.

KGE-CSI is short enough to be rewritten in other languages such as R,
MATLAB or Fortran. The rules below and the reference values in
[`tests/test_core.py`](tests/test_core.py) can be used to check that such a
version gives the same numbers.

## Details

- If KGE_nz cannot be computed, because there are fewer than 10 days with
  flow or the simulation is constant, it is replaced by −9999. This
  steers the optimisation away from such parameter sets instead of
  rewarding them for a good CSI. The value can be changed with
  `nan_penalty=`.
- CSI is 0 when neither the observations nor the simulation have a
  no-flow day. Its weight F0 is then also 0.
- The threshold can be changed with `no_flow_threshold(obs, fraction=...)`;
  the default is 0.001 (0.1 %).

These are the rules used in the paper (see [`../paper/`](../paper/)), and
the tests check that the package gives the same scores as the paper's
calibration code.

## Tests

From this folder:

```bash
pip install -e ".[test]"
pytest
```

## License

MIT, see [LICENSE](../LICENSE).
