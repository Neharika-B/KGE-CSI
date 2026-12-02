# KGE-CSI

KGE-CSI is an objective function for calibrating hydrological models in
intermittent and ephemeral rivers, i.e. rivers that stop flowing for part
of the year. It scores a simulation on two things: whether the model is
dry on the days the river is dry, and how well it simulates the flow on
the days the river flows.

```
KGE-CSI = F0 · CSI + (1 − F0) · KGE_nz
```

Here F0 is the fraction of days on which the river is dry, CSI (Critical
Success Index) measures how well the model reproduces these no-flow days,
and KGE_nz is the Kling–Gupta efficiency on the days with flow. For a
river that never dries up, KGE-CSI is the same as the KGE.

## This repository

The repository has two parts:

- [`package/`](package/) contains the KGE-CSI Python package. Use it if you
  want to calibrate your own model with KGE-CSI. It works with any model
  that simulates streamflow and with the optimisation algorithms commonly
  used to calibrate hydrological models, such as SCE-UA or DDS.
- [`paper/`](paper/) contains the code and data to reproduce the results
  of the KGE-CSI paper, which compares KGE-CSI with KGEcomp for
  calibrating the FUSE model.

Each folder has its own README with instructions. The paper code uses the
package, so both compute KGE-CSI in exactly the same way.

To install the package:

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

## Contact

Neharika Bhattarai (cez238134@iitd.ac.in). Questions and bug reports can also be opened as a GitHub issue.

## License

MIT, see [LICENSE](LICENSE).
