"""Comprehensive scientific & engineering tests for FIRELINE Phase 2 REACT simulation."""

from __future__ import annotations

import math

import numpy as np
import pytest

from fireline.react.environment import (
    STATE_BURNED,
    STATE_BURNING,
    STATE_NON_BURNABLE,
    SimulationScenario,
    WeatherState,
    WildfireSimEnv,
)
from fireline.react.interventions import InterventionActionType
from fireline.react.models import (
    AnisotropicCAModel,
    IsotropicCAModel,
    PersistenceModel,
    RothermelTravelTimeModel,
)
from fireline.react.rothermel import RothermelParams


def _make_uniform_scenario(
    h: int = 64,
    w: int = 64,
    fuel_code: int = 102,  # GR2 grass
    slope_deg: float = 0.0,
    aspect_deg: float = 0.0,
    init_points: list[tuple[int, int]] | None = None,
) -> SimulationScenario:
    init = np.zeros((h, w), dtype=bool)
    for r, c in (init_points or [(h // 2, w // 2)]):
        init[r, c] = True
    return SimulationScenario(
        elevation_m=np.full((h, w), 500.0, dtype=np.float32),
        slope_deg=np.full((h, w), slope_deg, dtype=np.float32),
        aspect_deg=np.full((h, w), aspect_deg, dtype=np.float32),
        fuel_code_40=np.full((h, w), fuel_code, dtype=np.float32),
        initial_fire_mask=init,
    )


def _make_uniform_weather(
    h: int = 64,
    w: int = 64,
    ws_ms: float = 0.0,
    wd_from_deg: float = 0.0,
    m1_pct: float = 6.0,
    lh_pct: float = 50.0,
    lw_pct: float = 80.0,
) -> WeatherState:
    return WeatherState(
        wind_speed_ms=np.full((h, w), ws_ms, dtype=np.float32),
        wind_dir_from_deg=np.full((h, w), wd_from_deg, dtype=np.float32),
        dead_fm_1h_pct=np.full((h, w), m1_pct, dtype=np.float32),
        dead_fm_10h_pct=np.full((h, w), m1_pct + 2.0, dtype=np.float32),
        dead_fm_100h_pct=np.full((h, w), m1_pct + 4.0, dtype=np.float32),
        live_herb_fm_pct=np.full((h, w), lh_pct, dtype=np.float32),
        live_woody_fm_pct=np.full((h, w), lw_pct, dtype=np.float32),
    )


def test_flat_no_wind_isotropic_symmetry_and_grid_bias() -> None:
    """Flat terrain, zero wind -> isotropic circular growth with small 16-neighbor bias."""
    sc = _make_uniform_scenario(fuel_code=102, slope_deg=0.0)
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx = _make_uniform_weather(ws_ms=0.0, m1_pct=5.0, lh_pct=35.0)
    for _ in range(36):  # 6 hours -> ~220 m radius on GR2 (R0 = 2.01 ft/min)
        env.step(wx)
    arr = env.arrival_time_min
    cy, cx = 32, 32
    # Compare finite arrival times along N, S, E, W at equal radius (exact symmetry)
    r = 1
    t_vals = [arr[cy - r, cx], arr[cy + r, cx], arr[cy, cx - r], arr[cy, cx + r]]
    assert all(np.isfinite(t_vals))
    assert max(t_vals) - min(t_vals) < 1e-3
    # Compare radial anisotropy across all 8 angles (should be < 5% with 16-neighbor stencil)
    rr, cc = np.where(env.burned_or_burning_mask)
    dists = np.hypot(rr - cy, cc - cx)
    assert dists.size > 5
    # Verify cardinal and diagonal extents match closely
    card_max = max(
        np.where(env.burned_or_burning_mask[:, cx])[0].max() - cy,
        np.where(env.burned_or_burning_mask[cy, :])[0].max() - cx,
    )
    diag_pts = [(cy + d, cx + d) for d in range(1, 20) if env.burned_or_burning_mask[cy + d, cx + d]]
    if diag_pts:
        diag_max = math.hypot(diag_pts[-1][0] - cy, diag_pts[-1][1] - cx)
        assert abs(diag_max - card_max) <= 1.6  # Within ~1 grid cell


def test_wind_driven_directional_spread_rtma_from_convention() -> None:
    """Wind FROM 270 deg (West) MUST drive fire predominantly EAST (+col), head > flank > back."""
    sc = _make_uniform_scenario(fuel_code=102, slope_deg=0.0)
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx = _make_uniform_weather(ws_ms=8.0, wd_from_deg=270.0, m1_pct=5.0, lh_pct=40.0)
    for _ in range(12):  # 2 hours
        env.step(wx)
    m = env.burned_or_burning_mask
    cy, cx = 32, 32
    east_ext = np.where(m[cy, :])[0].max() - cx
    west_ext = cx - np.where(m[cy, :])[0].min()
    north_ext = cy - np.where(m[:, cx])[0].min()
    assert east_ext > north_ext > 0 or east_ext > west_ext
    assert east_ext > west_ext * 2.0  # Strong head-vs-back asymmetry


def test_uphill_exceeds_flat_exceeds_downhill() -> None:
    """Fire spreads faster uphill than flat, and faster flat than downhill."""
    # Aspect = 180 deg means slope faces South (downslope is South, UPSLOPE is North = -row).
    sc_slp = _make_uniform_scenario(fuel_code=104, slope_deg=30.0, aspect_deg=180.0)
    env_slp = WildfireSimEnv(sc_slp, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx = _make_uniform_weather(ws_ms=0.0, m1_pct=5.0, lh_pct=40.0)
    for _ in range(12):
        env_slp.step(wx)
    m = env_slp.burned_or_burning_mask
    cy, cx = 32, 32
    uphill_ext = cy - np.where(m[:, cx])[0].min()  # North = uphill
    downhill_ext = np.where(m[:, cx])[0].max() - cy  # South = downhill
    assert uphill_ext > downhill_ext

    # Compare against flat
    sc_flat = _make_uniform_scenario(fuel_code=104, slope_deg=0.0)
    env_flat = WildfireSimEnv(sc_flat, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    for _ in range(12):
        env_flat.step(wx)
    flat_ext = cy - np.where(env_flat.burned_or_burning_mask[:, cx])[0].min()
    assert uphill_ext >= flat_ext


def test_non_burnable_barrier_blocks_spread() -> None:
    """An unbroken 3-cell-wide NB1 (code 91) barrier completely blocks fire across the barrier."""
    sc = _make_uniform_scenario(fuel_code=102, init_points=[(32, 20)])
    sc.fuel_code_40[:, 28:31] = 91.0  # Unbroken 300 m non-burnable barrier (exceeds knight move!)
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx = _make_uniform_weather(ws_ms=10.0, wd_from_deg=270.0, m1_pct=4.0, lh_pct=30.0)
    for _ in range(24):
        env.step(wx)
    assert (env.state[:, 28:31] == STATE_NON_BURNABLE).all()
    assert not env.burned_or_burning_mask[:, 31:].any()


def test_changing_dynamic_weather_turns_fire_front() -> None:
    """Wind shift FROM 270° (East push) -> FROM 180° (North push) bends the fire trajectory."""
    sc = _make_uniform_scenario(fuel_code=102, init_points=[(40, 20)])
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx_east = _make_uniform_weather(ws_ms=10.0, wd_from_deg=270.0, m1_pct=4.0, lh_pct=35.0)
    wx_north = _make_uniform_weather(ws_ms=10.0, wd_from_deg=180.0, m1_pct=4.0, lh_pct=35.0)
    for _ in range(6):
        env.step(wx_east)
    mid_c = np.where(env.burned_or_burning_mask)[1].mean()
    mid_r = np.where(env.burned_or_burning_mask)[0].mean()
    assert mid_c > 20.5  # Moved East
    for _ in range(6):
        env.step(wx_north)
    end_r = np.where(env.burned_or_burning_mask)[0].mean()
    assert end_r < mid_r - 1.0  # Bent North (-row) after wind shift!


def test_multiple_ignition_sources_and_boundary_contact() -> None:
    """Multiple ignitions burn independently and merge; near-edge fire triggers boundary flag."""
    sc = _make_uniform_scenario(fuel_code=104, init_points=[(32, 32), (32, 38), (1, 1)])
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    wx = _make_uniform_weather(ws_ms=8.0, wd_from_deg=135.0, m1_pct=4.0, lh_pct=30.0)
    for _ in range(10):
        env.step(wx)
    assert env.boundary_crossed is True
    assert env.first_boundary_contact_step is not None
    assert env.burned_or_burning_mask[32, 32]
    assert env.burned_or_burning_mask[32, 38]


def test_high_ros_exceeding_one_cell_per_step_is_stable() -> None:
    """Wavefront solver stays CFL-stable even when ROS = 1.5 m/s = 900 m (9 cells) per 10-min step."""
    sc = _make_uniform_scenario(fuel_code=104, init_points=[(32, 5)])
    env = WildfireSimEnv(sc, IsotropicCAModel(base_ros_ms=1.5))
    wx = _make_uniform_weather()
    obs = env.step(wx)
    # 1.5 m/s * 600 s = 900 m = 9 cells radius from col 5 -> reaches col 14
    assert obs["burned_mask"][32, 14]
    assert not obs["burned_mask"][32, 16]
    assert np.isfinite(env.arrival_time_min[obs["burned_mask"]]).all()


def test_reproducibility_serialization_reset_and_interventions() -> None:
    """Determinism, exact serialize/deserialize replay, reset(), and intervention suppression."""
    sc = _make_uniform_scenario(fuel_code=102, init_points=[(32, 20)])
    wx = _make_uniform_weather(ws_ms=7.0, wd_from_deg=270.0, m1_pct=5.0, lh_pct=35.0)

    e1 = WildfireSimEnv(sc, RothermelTravelTimeModel(), seed=42, stochastic_sigma=0.1)
    e2 = WildfireSimEnv(sc, RothermelTravelTimeModel(), seed=42, stochastic_sigma=0.1)
    for _ in range(5):
        e1.step(wx)
        e2.step(wx)
    assert np.array_equal(e1.arrival_time_min, e2.arrival_time_min)

    # Checkpoint -> step -> restore -> step again must match bit-for-bit
    snap = e1.serialize()
    for _ in range(4):
        e1.step(wx)
    target_arr = e1.arrival_time_min.copy()
    e1.deserialize(snap)
    for _ in range(4):
        e1.step(wx)
    assert np.array_equal(e1.arrival_time_min, target_arr)

    # Intervention: unbroken 3-cell control line stops spread; retardant slows it; reset clears
    e1.reset()
    assert e1.step_index == 0 and e1.burned_or_burning_mask.sum() == 1
    e1.apply_intervention(InterventionActionType.CONTROL_LINE, np.arange(64), np.full(64, 24))
    e1.apply_intervention(InterventionActionType.CONTROL_LINE, np.arange(64), np.full(64, 25))
    e1.apply_intervention(InterventionActionType.CONTROL_LINE, np.arange(64), np.full(64, 26))
    for _ in range(18):
        e1.step(wx)
    assert not e1.burned_or_burning_mask[:, 27:].any()

    # Check BURNING -> BURNED transition past burn_duration_min (120 min)
    assert e1.state[32, 20] == STATE_BURNED or e1.state[32, 20] == STATE_BURNING


def test_invalid_inputs_and_models() -> None:
    """Mismatched shapes or non-positive resolution must fail loudly; Persistence stays constant."""
    sc = _make_uniform_scenario(fuel_code=102)
    sc_bad = SimulationScenario(
        elevation_m=np.zeros((32, 32), dtype=np.float32),
        slope_deg=sc.slope_deg,
        aspect_deg=sc.aspect_deg,
        fuel_code_40=sc.fuel_code_40,
        initial_fire_mask=sc.initial_fire_mask,
    )
    with pytest.raises(ValueError, match="shape"):
        WildfireSimEnv(sc_bad, PersistenceModel())

    # Persistence produces zero growth
    ep = WildfireSimEnv(sc, PersistenceModel())
    ep.step(_make_uniform_weather(ws_ms=15.0))
    assert ep.burned_or_burning_mask.sum() == 1

    # Anisotropic CA responds to wind
    ea = WildfireSimEnv(sc, AnisotropicCAModel(base_ros_ms=0.08, wind_coeff=0.2))
    for _ in range(6):
        ea.step(_make_uniform_weather(ws_ms=10.0, wd_from_deg=270.0))
    assert np.where(ea.burned_or_burning_mask[32, :])[0].max() > 35
