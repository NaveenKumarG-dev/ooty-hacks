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


@pytest.fixture(scope="module")
def extracted(tmp_path_factory):
    import json, zipfile, hashlib
    from pathlib import Path
    from fireline.selection.offline import verify

    root = tmp_path_factory.mktemp("models")
    archive = Path("releases/phase51_v3.zip")
    spec = json.loads(Path("reports/phase_5_1/release.json").read_text())
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == spec["sha256"]
    with zipfile.ZipFile(archive) as z:
        assert hashlib.sha256(z.read("model_selection.json")).hexdigest() == spec["manifest_sha256"]
        z.extractall(root)
    manifest = json.loads((root / "model_selection.json").read_text())
    assert verify(root, manifest)
    assert not manifest["locked_test_authorized"]
    return root


def test_past_only(extracted):
    c = build("wind", None)
    for t in ["2023-01-02T01Z", "2023-01-01T12", "2023-01-01T11Z"]:
        with pytest.raises(ValueError):
            Candidate("history", extracted / "phase51_v3", extracted / "phase3_v1").predict(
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
def test_prefix_probability_and_mask(mode, extracted):
    c = build("wind", None)
    model = Candidate(mode, extracted / "phase51_v3", extracted / "phase3_v1")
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


def test_offline_defaults_and_corruption(extracted, tmp_path):
    from fireline.selection.offline import load_model, verify

    assert load_model(root=extracted).spatial == "guided_net"
    assert load_model("phase5_v2", extracted).name == "expanded_fusion"
    assert load_model("phase51_v3", extracted, "adaptive").mode == "adaptive"
    with pytest.raises(ValueError):
        load_model("phase51_v3", extracted)
    (tmp_path / "head").write_text("changed")
    with pytest.raises(ValueError):
        verify(tmp_path, {"files": {"head": "0" * 64}})


def test_checkpoint_outputs():
    from scripts.p51_release import EX, read, OUT
    import jsonschema

    for key in ("react", "adaptive", "contain"):
        doc = read(EX / (key + ".json"))
        typ = "contain" if key == "contain" else "react"
        jsonschema.validate(doc, read(f"tests/contracts/{typ}_v1.json"))
    assert read(EX / "recorded_start.json")["ignition_probability"] is None
    assert read(EX / "capabilities.json")["ignition_probability"] is None
    assert set(pd.read_csv(OUT / "initial.csv").event_id.str[-8:-4]) == {"2023"}
    d = pd.read_csv(OUT / "dispatch.csv").query(
        "source=='held' and h==24 and arm in ['none','rolling','guarded']"
    )
    assert len(d) == 93 and d.contained.sum() == 0 and d.pending.min() > 0
    assert (d.observed_min == 1440).all()
    g = pd.read_csv(OUT / "gfs.csv")
    assert (pd.to_datetime(g.available, utc=True) <= pd.to_datetime(g.issue, utc=True)).all()


def test_wire_treatment_of_hourly_forecast(extracted):
    from fireline.selection.offline import react_v1, load_model
    from scripts.p51_release import EX, read
    from fireline.predictive.forecast import Prediction
    import jsonschema

    d = read(EX / "react.json")

    def values(k):
        return np.array([h[k] for h in d["horizons"]])

    p = Prediction(
        (12, 24, 36, 48),
        values("growth_probability"),
        values("new_burn_probability"),
        values("new_burn_mask"),
        values("cumulative_mask"),
        values("uncertainty_entropy_bits"),
        d["model_id"],
        "supplied_hourly_forecast",
    )
    out = react_v1(d, p, load_model(root=extracted), 30.0)
    assert out["weather_mode"] == "hourly_series"
    jsonschema.validate(out, read("tests/contracts/react_v1.json"))


def test_deployment_strategy_parity():
    from fireline.selection.offline import dispatch

    c = build("wind", None)
    for label in ["both", "rolling", "sequence", "linked", "top64"]:
        a, b = dispatch(c, label), start(c, label)
        a.step(c.weather[0])
        b.step(c.weather[0])
        assert a.jobs == b.jobs and a.cfg == b.cfg


def test_cardinal_minimum_separator():
    from scripts.p51_edges import line_bound

    seed = np.zeros((7, 7), bool)
    seed[3, 3] = True
    assert line_bound(~seed, seed) == 4
    strip = np.zeros_like(seed)
    strip[3, 4:] = True
    assert line_bound(strip, seed) == 1
    assert line_bound(np.zeros_like(seed), seed) == 0
    seed[0, 0] = True
    assert line_bound(~seed, seed) is None
