"""Additional checkpoint guarantees."""

import numpy as np
import pytest
from scripts.p51_dispatch import start
from fireline.contain.scenarios import build
from fireline.contain.simulation import settled
from fireline.selection.dispatch import perimeter, passive


def test_seal_requires_confirmation():
    c = build("wind", None)
    s = start(c, "sealed")
    assert not perimeter(s.env).any()
    for _ in range(13):
        passive(s, c.weather[0])
        assert s.contained is None
    passive(s, c.weather[0])
    assert settled(s.env) and s.contained == 14


def test_gap_is_not_a_seal():
    c = build("wind", None)
    s = start(c, "gap")
    assert perimeter(s.env).sum() == 1
    for _ in range(15):
        passive(s, c.weather[0])
    assert s.contained is None


def test_delay_prevents_orders():
    c = build("wind", None)
    s = start(c, "delayed")
    for _ in range(6):
        s.step(c.weather[0])
    assert not s.jobs and not s.events


def test_rollout_is_private_and_repeatable():
    c = build("wind", None)
    plans = []
    for _ in range(2):
        s = start(c, "sequence")
        s.plan(c.weather[0])
        assert s.now == 0 and not s.events and not s.rolling_out
        assert all(t.assigned == 0 for t in s.jobs)
        plans.append([t.target for t in s.jobs])
    assert plans[0] and plans[0] == plans[1]


@pytest.mark.parametrize(
    "arm", ["budget110", "budget440", "twin", "slow_build", "no_refill", "lines_only", "distant"]
)
def test_sensitivity_does_not_change_strength(arm):
    case = build("wind", None)
    s = start(case, arm)
    for a in s.units.values():
        assert a.spec.strength == next(b for b in case.fleet if b.kind == a.kind).spec.strength


from dataclasses import replace
import pandas as pd
from fireline.selection.forecast import Candidate, motion, decide
from fireline.selection.forcing import Sequence as ForecastSequence
from scripts.p51_heads import observed


def test_motion_zero_and_direction():
    p = np.zeros((64, 64), bool)
    p[32, 32] = True
    assert not motion(p, p).any()
    cur = p.copy()
    cur[32, 33] = True
    rate, recent, axis = motion(cur, p)
    assert rate.min() > 0 and axis[32, 35] > 0 and axis[32, 30] < 0
    assert recent[32, 33] == 1
    with pytest.raises(ValueError):
        motion(cur, ~np.ones_like(p))


def test_past_only():
    c = build("wind", None)
    for t in ["2023-01-02T01Z", "2023-01-01T12", "2023-01-01T11Z"]:
        with pytest.raises(ValueError):
            Candidate("history").predict(
                c.scenario,
                c.weather[0],
                hours=12,
                previous=c.scenario.initial_fire_mask,
                previous_at=t,
                as_of="2023-01-02T00Z",
            )
    with pytest.raises(ValueError):
        observed("OR12320240701_0", 0)


def test_different_cuts_preserve_past():
    p = np.ones((2, 2, 2)) * 0.3
    assert decide(p, np.ones(2), dict(cuts=[[0.2, 0], [0.4, 0]])).all()


@pytest.mark.parametrize("mode", ["adaptive", "joint", "direct_cal", "fusion", "single", "history"])
def test_prefix_probability_and_mask(mode):
    c = build("wind", None)
    model = Candidate(mode)
    kw = (
        dict(previous=c.scenario.initial_fire_mask, previous_at="2023-07-01T00Z", as_of="2023-07-01T12Z")
        if mode == "history"
        else {}
    )
    a = model.predict(c.scenario, c.weather[0], hours=12, **kw)
    b = model.predict(c.scenario, c.weather[0], hours=24, **kw)
    np.testing.assert_allclose(a.new_burn_probability[0], b.new_burn_probability[0], atol=2e-6)
    assert not (b.cumulative_mask[0] & ~b.cumulative_mask[1]).any()
    assert np.all(np.diff(b.new_burn_probability, axis=0) >= 0)
    assert np.isfinite(b.uncertainty).all()
    assert not b.new_burn_mask[:, 32, 32].any()
    if mode == "joint":
        assert (b.new_burn_probability <= b.growth_probability[:, None, None]).all()


def test_weather_release_validity_and_kind():
    times = tuple(pd.date_range("2023-01-02T00Z", periods=12, freq="h"))
    w = build("wind", None).weather[0]
    s = ForecastSequence("2023-01-01T12Z", "2023-01-01T19Z", times, (w,) * 12, "test")
    assert s.hourly(times[0], 12)[-1] is w
    for bad in [
        dict(kind="replay"),
        dict(available="2023-01-02T01Z"),
        dict(available="2023-01-01T10Z"),
        dict(initialized="2023-01-01"),
        dict(valid=times[::-1]),
        dict(states=(w,) * 11),
        dict(states=(replace(w, wind_speed_ms=np.full((64, 64), np.nan)),) * 12),
    ]:
        with pytest.raises(ValueError):
            replace(s, **bad).hourly(times[0], 12)


def test_geographic_warning_and_range():
    from fireline.selection.occurrence import applicability

    spec = dict(ranges={"t": [0, 20]})
    assert applicability("medford", {"t": 10}, spec)["geographic_transfer"]
    assert applicability("roseburg", {"t": 21}, spec)["outside_training_range"] == ["t"]
    with pytest.raises(ValueError):
        applicability("unknown", {"t": 1}, spec)
    with pytest.raises(ValueError):
        applicability("bend", {"t": np.nan}, spec)


def test_local_offset_cutoff():
    from scripts.p51_odf import offset
    from fireline.selection.occurrence import adjust

    d = pd.DataFrame(dict(date=pd.date_range("2019-01-01", periods=365), p=0.1, y=[1] * 73 + [0] * 292))
    assert adjust(0.1, offset(d)) == pytest.approx(0.15)
    d.loc[0, "date"] = pd.Timestamp("2020-01-01")
    with pytest.raises(ValueError):
        offset(d)
