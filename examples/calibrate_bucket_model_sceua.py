"""Calibrate a toy bucket model with KGE-CSI and SCE-UA.

The point of this example is how KGE-CSI plugs into a calibration loop;
the model itself is deliberately simple. Replace `bucket_model` with a
call to your own model. Any optimiser that minimises a function of a
parameter vector can be used instead of SCE-UA.

Run:  pip install kgecsi[examples]   then   python calibrate_bucket_model_sceua.py
"""

import numpy as np
import sceua

from kgecsi import kge_csi_components, no_flow_fraction, no_flow_threshold

SEED = 42
MAX_EVALS = 5000
# SCE-UA stops after this many iterations without improvement. Its default
# (30) stops this example early, before the parameters have settled.
MAX_TOLERANT_ITER = 100

# Parameters: storage capacity (mm), outflow threshold (mm), outflow rate (1/day)
PARAM_NAMES = ["capacity", "threshold", "rate"]
BOUNDS = [(10.0, 500.0), (0.0, 200.0), (0.001, 0.5)]
TRUE_PARAMS = np.array([250.0, 60.0, 0.05])


def bucket_model(params, rain, pet):
    """Single store; flow only while storage is above a threshold, so the
    river dries up in long dry spells."""
    capacity, threshold, rate = params
    storage = 0.0
    flow = np.empty_like(rain)
    for t in range(rain.size):
        storage += rain[t]
        storage -= min(storage, pet[t] * storage / capacity)
        spill = max(storage - capacity, 0.0)
        storage -= spill
        baseflow = rate * max(storage - threshold, 0.0)
        storage -= baseflow
        flow[t] = spill + baseflow
    return flow


def synthetic_forcing(n_years=8, seed=SEED):
    """Daily rain with one wet season per year, and seasonal PET."""
    rng = np.random.default_rng(seed)
    day = np.arange(365 * n_years)
    wet_season = 0.5 + 0.5 * np.cos(2 * np.pi * day / 365)
    rain = rng.gamma(0.7, 12.0, day.size) * (rng.random(day.size) < 0.6 * wet_season)
    pet = 2.0 + 3.0 * (1 - wet_season)
    return rain, pet


def main():
    rain, pet = synthetic_forcing()
    rng = np.random.default_rng(SEED)
    obs = bucket_model(TRUE_PARAMS, rain, pet) * rng.lognormal(0.0, 0.2, rain.size)

    warmup = 365
    cal = slice(warmup, 365 * 5)
    val = slice(365 * 5, None)

    # tau and F0 come from the calibration observations and stay fixed.
    tau = no_flow_threshold(obs[cal])
    f0 = no_flow_fraction(obs[cal], tau)
    print(f"tau = {tau:.4g}, F0 = {f0:.3f} (share of no-flow days in calibration)")

    def loss(params):
        sim = bucket_model(params, rain, pet)
        return -kge_csi_components(obs[cal], sim[cal], tau=tau, f0=f0).kge_csi

    result = sceua.minimize(loss, BOUNDS, seed=SEED, max_evals=MAX_EVALS,
                            max_tolerant_iter=MAX_TOLERANT_ITER)

    sim = bucket_model(result.x, rain, pet)
    # The observations are noisy, so the calibrated values come close to,
    # but need not equal, the values used to make them.
    print("\nCalibrated parameters (value used to make the observations in brackets):")
    for name, value, true in zip(PARAM_NAMES, result.x, TRUE_PARAMS):
        print(f"  {name:<10} {value:9.3f}  ({true})")

    # In another period tau stays the calibration value, while F0 is the
    # share of no-flow days of that period (computed when f0 is not given).
    for label, period in [("calibration", cal), ("validation", val)]:
        r = kge_csi_components(obs[period], sim[period], tau=tau)
        print(f"\n{label}: KGE-CSI = {r.kge_csi:.3f}  CSI = {r.csi:.3f}  "
              f"KGE_nz = {r.kge_nz:.3f}  (hits {r.hits}, misses {r.misses}, "
              f"false alarms {r.false_alarms})")


if __name__ == "__main__":
    main()
