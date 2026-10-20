import numpy as np
import pytest

from kgecsi import (
    KGE_NAN_PENALTY,
    csi,
    kge,
    kge_csi,
    kge_csi_components,
    kge_nonzero,
    no_flow_fraction,
    no_flow_threshold,
)


@pytest.fixture
def intermittent_obs():
    """Two years of synthetic daily flow with a long dry season each year."""
    rng = np.random.default_rng(0)
    obs = rng.gamma(0.8, 2.0, 730)
    obs[(np.arange(730) % 365) > 200] = 0.0
    return obs


def test_perfect_simulation_scores_one(intermittent_obs):
    result = kge_csi_components(intermittent_obs, intermittent_obs)
    assert result.kge_csi == pytest.approx(1.0)
    assert result.csi == pytest.approx(1.0)
    assert result.kge_nz == pytest.approx(1.0)
    assert result.misses == result.false_alarms == 0


def test_threshold_is_fraction_of_mean_flowing_flow():
    obs = np.array([0.0, 0.0, 1.0, 3.0, np.nan])
    assert no_flow_threshold(obs) == pytest.approx(2.0e-3)
    assert no_flow_threshold(obs, fraction=0.01) == pytest.approx(2.0e-2)


def test_threshold_has_positive_floor_for_dry_records():
    assert no_flow_threshold(np.zeros(100)) > 0


def test_f0_ignores_missing_days():
    obs = np.array([0.0, 0.0, 1.0, 2.0, np.nan, np.nan])
    assert no_flow_fraction(obs, tau=1e-3) == pytest.approx(0.5)


def test_csi_counts_hits_misses_and_false_alarms():
    tau = 0.1
    obs = np.array([0, 0, 0, 1, 1, 1], dtype=float)
    sim = np.array([0, 0, 1, 0, 1, 1], dtype=float)
    # 2 hits, 1 false alarm (model flows, river dry), 1 miss (model dry, river flows)
    assert csi(obs, sim, tau) == pytest.approx(2 / 4)
    result = kge_csi_components(obs, sim, tau=tau, f0=0.5)
    assert (result.hits, result.misses, result.false_alarms) == (2, 1, 1)


def test_csi_is_zero_without_any_no_flow_day():
    obs = np.ones(20)
    assert csi(obs, obs, tau=0.1) == 0.0


def test_perennial_river_reduces_to_kge():
    rng = np.random.default_rng(1)
    obs = rng.gamma(2.0, 1.0, 365) + 0.5
    sim = obs * 1.1 + rng.normal(0, 0.1, 365)
    result = kge_csi_components(obs, sim)
    assert result.f0 == 0.0
    assert result.kge_csi == pytest.approx(kge(obs, sim))


def test_kge_nonzero_uses_flowing_days_only(intermittent_obs):
    sim = intermittent_obs.copy()
    dry = intermittent_obs == 0
    sim[dry] = 5.0  # errors on dry days must not change KGE_nz
    assert kge_nonzero(intermittent_obs, sim, tau=1e-3) == pytest.approx(1.0)


def test_constant_simulation_is_penalised(intermittent_obs):
    result = kge_csi_components(intermittent_obs, np.zeros_like(intermittent_obs))
    assert np.isnan(result.kge_nz)
    expected = result.f0 * result.csi + (1 - result.f0) * KGE_NAN_PENALTY
    assert result.kge_csi == pytest.approx(expected)
    assert result.kge_csi < -1000


def test_kge_undefined_for_short_or_constant_series():
    assert np.isnan(kge(np.arange(5.0), np.arange(5.0)))
    assert np.isnan(kge(np.ones(50), np.ones(50)))


def test_missing_days_are_dropped(intermittent_obs):
    sim = intermittent_obs * 0.9
    obs_gap = intermittent_obs.copy()
    obs_gap[:30] = np.nan
    sim_gap = sim.copy()
    sim_gap[100:110] = np.nan
    keep = np.isfinite(obs_gap) & np.isfinite(sim_gap)
    tau = no_flow_threshold(obs_gap)
    f0 = no_flow_fraction(obs_gap, tau)
    assert kge_csi(obs_gap, sim_gap) == pytest.approx(
        kge_csi(obs_gap[keep], sim_gap[keep], tau=tau, f0=f0))


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        kge_csi(np.ones(10), np.ones(11))


def test_matches_paper_calibration_scripts():
    """Reference values computed with the objective function in the
    calibration scripts used for the paper (external_sceua_camels_*.py)."""
    rng = np.random.default_rng(42)
    obs = rng.gamma(0.6, 3.0, 1000)
    obs[rng.random(1000) < 0.4] = 0.0
    sim = np.clip(obs * rng.normal(1.0, 0.3, 1000) + rng.normal(0, 0.2, 1000), 0, None)
    result = kge_csi_components(obs, sim)
    assert result.tau == pytest.approx(REFERENCE["tau"], rel=1e-12)
    assert result.f0 == pytest.approx(REFERENCE["f0"], rel=1e-12)
    assert result.csi == pytest.approx(REFERENCE["csi"], rel=1e-12)
    assert result.kge_nz == pytest.approx(REFERENCE["kge_nz"], rel=1e-12)
    assert result.kge_csi == pytest.approx(REFERENCE["kge_csi"], rel=1e-12)


REFERENCE = {
    "tau": 0.0016557151668890133,
    "f0": 0.408,
    "csi": 0.45788336933045354,
    "kge_nz": 0.9438422982090408,
    "kge_csi": 0.7455710552265773,
}
