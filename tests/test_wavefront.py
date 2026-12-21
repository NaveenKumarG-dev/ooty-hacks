"""Analytical travel times, geometric barriers and causal intervention tests."""

import numpy as np
import pytest

from fireline.react.environment import STATE_BURNED, WildfireSimEnv
from fireline.react.models import (
    _advance_travel_time_wavefront,
    IsotropicCAModel,
    RothermelTravelTimeModel,
)
from test_react_physics import _make_uniform_scenario, _make_uniform_weather


def advance(a, progress, speeds, start, end, e=0.0):
    u = np.ones_like(a)
    _advance_travel_time_wavefront(
        a, progress, np.isfinite(speeds), speeds, e * u, u, 0 * u, float(start), float(end), 100.0
    )


@pytest.mark.parametrize("steps", [1, 3, 60])
def test_forward_slowness_in_both_regimes(steps):
    a = np.full((1, 5), np.inf)
    a[0, 2] = 0.0
    progress = np.zeros((16, 1, 5))
    speeds = np.array([[0.5, 0.25, 0.5, 0.25, 0.5]])
    for i in range(steps):
        advance(a, progress, speeds, i * 60 / steps, (i + 1) * 60 / steps, 0.6)
    # 50/.5 + 50/.25 = 300 s per eastward edge. Backing takes 4x.
    np.testing.assert_allclose(a, [[40, 20, 0, 5, 10]], atol=1e-10)


def test_no_borrowing_after_weather_shift():
    a = np.array([[0.0, np.inf, 0.0]])
    prog = np.zeros((16, 1, 3))
    advance(a, prog, np.array([[1.0, 1.0, 0.01]]), 0, 1)
    advance(a, prog, np.array([[0.01, 1.0, 1.0]]), 1, 2)
    assert np.isinf(a[0, 1])  # independent 60% and ~1.19%, then reversed
    advance(a, prog, np.array([[0.01, 1.0, 1.0]]), 2, 3)
    assert a[0, 1] == pytest.approx(1 + (1 - 60 / 5050) * 100 / 60)


@pytest.mark.parametrize("speed", [0.05, 1.5])
@pytest.mark.parametrize("barrier", ["line", "invalid", "fuel", "unknown"])
def test_thin_wall(speed, barrier):
    sc = _make_uniform_scenario(9, 9, init_points=[(4, 2)])
    if barrier == "invalid":
        sc.elevation_m[:, 4] = np.nan
    if barrier in ("fuel", "unknown"):
        sc.fuel_code_40[:, 4] = 91 if barrier == "fuel" else 777
    env = WildfireSimEnv(sc, IsotropicCAModel(speed))
    if barrier == "line":
        env.apply_intervention("control_line", np.arange(9), [4] * 9)
    for _ in range(15):
        env.step(_make_uniform_weather(9, 9))
    assert env.burned_or_burning_mask[:, 3].any()
    assert not env.burned_or_burning_mask[:, 4:].any()


def test_no_corner_cutting():
    a = np.array([[0.0, np.inf], [np.inf, np.inf]])
    advance(a, np.zeros((16, 2, 2)), np.array([[1.0, np.nan], [np.nan, 1.0]]), 0, 10)
    assert np.isinf(a[1, 1])


def test_history_survives_masks_and_dynamic_line():
    sc = _make_uniform_scenario(1, 7, init_points=[(0, 0), (0, 1), (0, 6)])
    sc.elevation_m[0, 0] = np.nan
    sc.fuel_code_40[0, 6] = 98
    env = WildfireSimEnv(sc, IsotropicCAModel(0.1))
    wx = _make_uniform_weather(1, 7)
    env.step(wx)
    assert env.burned_or_burning_mask.sum() == 3
    assert (env.state[0, [0, 6]] == STATE_BURNED).all()
    assert env.apply_intervention("control_line", [0, 0, 0], [1, 2, 2]) == 1
    assert not env.active_front_mask.any()
    for _ in range(5):
        env.step(wx)
    np.testing.assert_array_equal(env.burned_or_burning_mask, sc.initial_fire_mask)


@pytest.mark.parametrize("action,strength,half", [("water", 100.0, 90.0), ("retardant", 0.99, 240.0)])
def test_suppression_and_restore(action, strength, half):
    sc = _make_uniform_scenario(1, 12, init_points=[(0, 0)])
    wx = _make_uniform_weather(1, 12, 10, 270, 4, 30)
    base, env = [WildfireSimEnv(sc, RothermelTravelTimeModel()) for _ in range(2)]
    env.apply_intervention(action, [0], [1], strength)
    env.step(wx)
    snap = env.serialize()
    for _ in range(3):
        env.step(wx)
        base.step(wx)
    assert base.burned_or_burning_mask.sum() > env.burned_or_burning_mask.sum()
    target = env.arrival_time_min.copy()
    env.deserialize(snap)
    assert len(env.interventions.history) == 1
    for _ in range(3):
        env.step(wx)
    np.testing.assert_array_equal(target, env.arrival_time_min)
    buf = env.interventions
    buf.step_decay(half - 40)
    value = buf.water_moisture_bonus_pct if action == "water" else 1 - buf.retardant_damping
    assert value[0, 1] == pytest.approx(strength / 2, abs=1e-5)
    buf.step_decay(20 * half)
    assert not buf.has_water and not buf.has_retardant


def test_substeps_and_launch_lifetime():
    sc = _make_uniform_scenario(7, 7)
    sc.burn_duration_min = 5
    wx = _make_uniform_weather(7, 7)
    single, split = [WildfireSimEnv(sc, IsotropicCAModel(0.08), n_substeps=n) for n in (1, 7)]
    for env in (single, split):
        for _ in range(5):
            env.step(wx)
    np.testing.assert_allclose(single.arrival_time_min, split.arrival_time_min)
    assert single.arrival_time_min[3, 5] == pytest.approx(200 / 60 / 0.08)
    # A consumed source cannot launch when fuel dries later.
    env = WildfireSimEnv(sc, IsotropicCAModel(0))
    env.step(wx)
    env.model.base_ros_ms = 1
    env.step(wx)
    assert env.burned_or_burning_mask.sum() == 1


def test_weather_content_cache_and_wrong_shape():
    env = WildfireSimEnv(_make_uniform_scenario(), RothermelTravelTimeModel())
    wx = _make_uniform_weather(ws_ms=4, lh_pct=30)
    env.step(wx)
    first = env.model._last_field.ros_head_ms.copy()
    wx.live_herb_fm_pct[:] = 120
    env.step(wx)
    assert not np.allclose(first, env.model._last_field.ros_head_ms)
    with pytest.raises(ValueError, match="shape"):
        env.step(_make_uniform_weather(3, 4))


def test_crossed_or_reinforcing_wind_and_slope():
    sc = _make_uniform_scenario(slope_deg=20, aspect_deg=180)
    env = WildfireSimEnv(sc, RothermelTravelTimeModel())

    def vector(direction):
        env.step(_make_uniform_weather(ws_ms=3, wd_from_deg=direction))
        field = env.model._last_field
        return (field.head_dir_u[0, 0], field.head_dir_v[0, 0], field.ros_head_ms[0, 0])

    u, v, cross = vector(270)
    assert u > 0 and v > 0 and u * u + v * v == pytest.approx(1)
    assert vector(180)[2] > cross > vector(0)[2]
