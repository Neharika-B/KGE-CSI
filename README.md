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
flows, FA (false alarm) = model flows while the river is dry. The weights
follow the flow regime: a perennial river (F0 = 0) is scored with KGE
alone, a river that is dry most of the time mostly with CSI.

## This repository

| Folder | What it contains | For whom |
|---|---|---|
| [`package/`](package/) | The KGE-CSI Python package: install, usage, examples, tests | Anyone who wants to use KGE-CSI with their own model and optimiser |
| [`paper/`](paper/) | Code and data to reproduce the paper: FUSE setup, calibration, an example basin | Reviewers and anyone who wants to check or repeat the paper's results |

Each folder has its own README with instructions. The paper code uses the
package, so both compute KGE-CSI in exactly the same way.

Quick start for the package:

```bash
pip install "git+https://github.com/Neharika-B/KGE-CSI.git#subdirectory=package"
```

```python
from kgecsi import kge_csi
score = kge_csi(obs, sim)
```

## Citation

If you use KGE-CSI, please cite:

> Bhattarai, N., et al. (in preparation). *Title*. Journal.

## License

MIT, see [LICENSE](LICENSE).
