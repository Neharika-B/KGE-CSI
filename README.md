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

## Install

```bash
pip install git+https://github.com/Neharika-B/KGE-CSI.git
```

The only dependency is NumPy.

## Use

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

KGE-CSI works with any optimiser (SCE-UA, DDS, differential evolution, …).
[`examples/calibrate_bucket_model_sceua.py`](examples/calibrate_bucket_model_sceua.py)
calibrates a toy bucket model with SCE-UA.

## Details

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

## Reproducing the paper

The [`paper/`](paper/) folder will contain the scripts and notebooks that
produce the results and figures of the paper (in preparation).

## Citation

If you use KGE-CSI, please cite:

> Bhattarai, N., et al. (in preparation). *Title*. Journal.

## Tests

```bash
pip install -e .[test]
pytest
```

## License

MIT, see [LICENSE](LICENSE).
