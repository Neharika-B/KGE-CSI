"""KGE-CSI: an objective function for rivers that stop flowing.

    KGE-CSI = F0 * CSI + (1 - F0) * KGE_nz

F0 is the share of observed days with no flow (Q_obs <= tau). CSI scores
how well the model reproduces those no-flow days, and KGE_nz is the
Kling-Gupta efficiency on the days the river flows (Q_obs > tau). The
weights therefore follow the flow regime of the basin: a perennial river
(F0 = 0) is scored with KGE alone, an ephemeral river mostly with CSI.

All rules below (threshold, minimum sample size, penalty for undefined
KGE) are the ones used for the calibrations in the KGE-CSI paper.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

#: tau as a fraction of the mean observed flow on days with Q_obs > 0 (0.1 %).
DEFAULT_TAU_FRACTION = 1e-3

#: KGE needs at least this many days to be computed.
MIN_DAYS = 10

#: Value used for KGE_nz when it cannot be computed (e.g. a constant
#: simulation). It is very low so that optimisers move away from such
#: parameter sets instead of being rewarded by a good CSI.
KGE_NAN_PENALTY = -9999.0

# Lower bound for tau, so that a river with almost no flow still gets a
# threshold above zero.
_MIN_TAU = 1e-12

# Mean flow assumed when no observed day has Q_obs > 0.
_FALLBACK_MEAN_FLOW = 1e-6


@dataclass(frozen=True)
class KGECSIResult:
    """KGE-CSI score and the parts it is made of."""

    kge_csi: float
    csi: float
    kge_nz: float
    f0: float
    tau: float
    hits: int
    misses: int
    false_alarms: int
    n_days: int


def _as_1d_float(x, name: str) -> np.ndarray:
    arr = np.asarray(x, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional, got shape {arr.shape}")
    return arr


def no_flow_threshold(obs, fraction: float = DEFAULT_TAU_FRACTION) -> float:
    """Flow threshold tau below which a day counts as a no-flow day.

    tau = fraction * mean(Q_obs on days with Q_obs > 0). Using a small
    positive threshold instead of exactly zero absorbs gauge noise and
    rounding in records that report "almost zero" instead of zero.

    Compute tau from the calibration-period observations and keep it
    fixed for evaluation in other periods (F0 is then computed for each
    period from its own observations).
    """
    obs = _as_1d_float(obs, "obs")
    flowing = obs[np.isfinite(obs) & (obs > 0)]
    mean_flow = float(np.mean(flowing)) if flowing.size else _FALLBACK_MEAN_FLOW
    return max(fraction * mean_flow, _MIN_TAU)


def no_flow_fraction(obs, tau: float) -> float:
    """F0: share of observed days with Q_obs <= tau (missing days ignored)."""
    obs = _as_1d_float(obs, "obs")
    obs = obs[np.isfinite(obs)]
    return float(np.mean(obs <= tau)) if obs.size else 0.0


def kge(obs, sim) -> float:
    """Kling-Gupta efficiency (Gupta et al., 2009).

    Returns NaN when it is undefined: fewer than MIN_DAYS days, constant
    observations, zero mean observed flow, or a constant simulation.
    """
    obs = _as_1d_float(obs, "obs")
    sim = _as_1d_float(sim, "sim")
    if obs.size < MIN_DAYS or np.nanstd(obs) < 1e-12:
        return float("nan")
    mean_obs = float(np.nanmean(obs))
    if abs(mean_obs) <= 1e-12:
        return float("nan")
    with np.errstate(invalid="ignore", divide="ignore"):
        r = float(np.corrcoef(obs, sim)[0, 1])
    alpha = float(np.nanstd(sim) / np.nanstd(obs))
    beta = float(np.nanmean(sim) / mean_obs)
    return float(1.0 - np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (beta - 1) ** 2))


def kge_nonzero(obs, sim, tau: float) -> float:
    """KGE on the days with observed flow (Q_obs > tau)."""
    obs = _as_1d_float(obs, "obs")
    sim = _as_1d_float(sim, "sim")
    flowing = obs > tau
    if int(np.sum(flowing)) < MIN_DAYS:
        return float("nan")
    return kge(obs[flowing], sim[flowing])


def _contingency(obs: np.ndarray, sim: np.ndarray, tau: float) -> tuple[int, int, int]:
    obs_dry = obs <= tau
    sim_dry = sim <= tau
    hits = int(np.sum(obs_dry & sim_dry))
    misses = int(np.sum(~obs_dry & sim_dry))         # model dry, river flows
    false_alarms = int(np.sum(obs_dry & ~sim_dry))   # model flows, river dry
    return hits, misses, false_alarms


def csi(obs, sim, tau: float) -> float:
    """Critical Success Index of no-flow days: H / (H + M + FA).

    H = both dry, M = model dry while the river flows, FA = model flows
    while the river is dry. Days that flow in both do not enter CSI.
    Returns 0 when neither series has a no-flow day; with F0 = 0 the CSI
    term then has no weight anyway.
    """
    obs = _as_1d_float(obs, "obs")
    sim = _as_1d_float(sim, "sim")
    hits, misses, false_alarms = _contingency(obs, sim, tau)
    n = hits + misses + false_alarms
    return hits / n if n > 0 else 0.0


def kge_csi_components(obs, sim, tau: float | None = None, f0: float | None = None,
                       nan_penalty: float = KGE_NAN_PENALTY) -> KGECSIResult:
    """KGE-CSI and its parts.

    Parameters
    ----------
    obs, sim : array-like
        Observed and simulated flow on the same days (same length, same
        units). Days where either value is missing or not finite are
        dropped before scoring.
    tau : float, optional
        No-flow threshold. Default: no_flow_threshold(obs).
    f0 : float, optional
        Weight of the CSI term. Default: no_flow_fraction(obs, tau).
        tau and F0 depend on the observations only, so compute them once
        from the calibration period when scoring many simulations.
    nan_penalty : float
        Value used for KGE_nz when it is undefined (see KGE_NAN_PENALTY).
    """
    obs = _as_1d_float(obs, "obs")
    sim = _as_1d_float(sim, "sim")
    if obs.shape != sim.shape:
        raise ValueError(f"obs and sim differ in length: {obs.size} vs {sim.size}")

    if tau is None:
        tau = no_flow_threshold(obs)
    if f0 is None:
        f0 = no_flow_fraction(obs, tau)

    paired = np.isfinite(obs) & np.isfinite(sim)
    obs, sim = obs[paired], sim[paired]

    hits, misses, false_alarms = _contingency(obs, sim, tau)
    csi_value = csi(obs, sim, tau)
    kge_nz = kge_nonzero(obs, sim, tau)
    kge_term = nan_penalty if np.isnan(kge_nz) else kge_nz
    score = float(f0 * csi_value + (1.0 - f0) * kge_term)

    return KGECSIResult(kge_csi=score, csi=csi_value, kge_nz=kge_nz, f0=float(f0),
                        tau=float(tau), hits=hits, misses=misses,
                        false_alarms=false_alarms, n_days=int(obs.size))


def kge_csi(obs, sim, tau: float | None = None, f0: float | None = None,
            nan_penalty: float = KGE_NAN_PENALTY) -> float:
    """KGE-CSI score (higher is better, 1 is perfect).

    Most optimisers minimise, so pass ``-kge_csi(...)`` to them.
    See kge_csi_components for the parameters.
    """
    return kge_csi_components(obs, sim, tau=tau, f0=f0, nan_penalty=nan_penalty).kge_csi
