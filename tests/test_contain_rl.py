from copy import deepcopy

import numpy as np
import pytest

from fireline.contain.rl_env import ContainmentPlannerEnv
from fireline.contain.scenarios import build
from fireline.contain.simulation import Settings


def make_env(horizon=5):
    case = build("slow", None, Settings(horizon=horizon, interval=2))
    return ContainmentPlannerEnv([case])


def test_seeded_reset_and_transitions_are_deterministic():
    first = make_env()
    second = make_env()
    obs_a, _ = first.reset(seed=42)
    obs_b, _ = second.reset(seed=42)
    np.testing.assert_array_equal(obs_a, obs_b)
    transition_a = first.step(0)
    transition_b = second.step(0)
    np.testing.assert_array_equal(transition_a[0], transition_b[0])
    assert transition_a[1:4] == transition_b[1:4]
    assert transition_a[4]["new_cells"] == transition_b[4]["new_cells"]


def test_invalid_action_falls_back_and_reward_tracks_area_and_safety():
    env = make_env()
    env.reset(seed=7)
    before = int(env.simulation.env.burned_or_burning_mask.sum())
    valid = int(env.simulation.env.valid_mask.sum())
    obs, reward, terminated, truncated, info = env.step(None)
    after = int(env.simulation.env.burned_or_burning_mask.sum())
    assert info["fallback"]
    assert info["action"] == "physics_only"
    assert reward == pytest.approx(-(after - before) / valid - 0.01)
    assert not terminated and not truncated
    assert obs.shape == env.observation_space.shape


def test_environment_checkpoint_replays_exactly():
    env = make_env(horizon=7)
    env.reset(seed=9)
    env.step(0)
    checkpoint = env.checkpoint()
    checkpoint_obs = env._observation().copy()
    expected = env.step(1)
    restored_obs = env.restore(checkpoint)
    np.testing.assert_array_equal(restored_obs, checkpoint_obs)
    replayed = env.step(1)
    np.testing.assert_array_equal(expected[0], replayed[0])
    assert expected[1:4] == replayed[1:4]
    assert expected[4]["new_cells"] == replayed[4]["new_cells"]
    assert expected[4]["violations"] == replayed[4]["violations"]


def test_time_limit_truncates_and_completed_episode_rejects_steps():
    env = make_env(horizon=3)
    env.reset(seed=11)
    assert env.step(0)[3] is False
    _, _, terminated, truncated, _ = env.step(0)
    assert not terminated and truncated
    with pytest.raises(RuntimeError, match="Episode is complete"):
        env.step(0)


def test_action_mask_preserves_a_safe_action_without_resources():
    case = build("slow", None, Settings(horizon=5, interval=2))
    case.fleet = []
    env = ContainmentPlannerEnv([case])
    env.reset(seed=5)
    np.testing.assert_array_equal(env.action_masks(), [True, False, False, False])
    _, _, _, _, info = env.step(3)
    assert info["fallback"] and info["action"] == "physics_only"


def test_observation_does_not_expose_future_weather_schedule():
    first = build("veer", None, Settings(horizon=12, interval=2))
    second = deepcopy(first)
    second.weather[1].wind_speed_ms[:] += 5.0
    obs_a, _ = ContainmentPlannerEnv([first]).reset(seed=17)
    obs_b, _ = ContainmentPlannerEnv([second]).reset(seed=17)
    np.testing.assert_array_equal(obs_a, obs_b)
