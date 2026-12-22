"""Test the distributed offline boundary without needing the development data cache."""

from datetime import datetime, timedelta
import json
from pathlib import Path
import numpy as np
import pytest
import torch
import jsonschema
from pyproj import Transformer
from fireline.integration import Pipeline, IntegrationError

BASE = Path("integration/phase6")
CASE = "firefighting_intervention"
AR = "model_ar35846_2019"


def read(p):
    return json.loads(Path(p).read_text(encoding="utf8"))


def data(k=CASE):
    return read(BASE / "inputs" / (k + ".json"))


@pytest.fixture(scope="module")
def api():
    old = torch.get_num_threads()
    torch.set_num_threads(2)
    with Pipeline() as service:
        for k in [CASE, AR, "rapid_propagation", "high_susceptibility"]:
            service.register(data(k))
        yield service
    torch.set_num_threads(old)


def test_archive_closed_and_corrupt(tmp_path):
    f = tmp_path / "bad.zip"
    f.write_bytes(b"wrong")
    with pytest.raises(IntegrationError) as err:
        Pipeline(f)
    assert err.value.status == 503
    with Pipeline() as p:
        assert p.settings.contain == "both" and p.settings.physics == "anisotropic_ca"
        assert p.health()["models_loaded"] and p.capabilities()["device"] == "cpu"
    with pytest.raises(IntegrationError):
        p.register(data())


@pytest.mark.parametrize(
    "issue",
    [
        "locked",
        "split",
        "name",
        "future",
        "crs",
        "bounds",
        "weather",
        "nan",
        "shape",
        "slope",
        "unknown",
        "negative",
        "speed",
    ],
)
def test_reject_input(api, issue):
    d = data()
    d["scenario_id"] = "bad"
    w = d["weather_sequence"][0]
    if issue == "locked":
        d["year"] = 2024
    if issue == "split":
        d["split"] = "test"
    if issue == "name":
        d["incident_id"] = "AZ20240902"
    if issue == "future":
        w["timestamp_utc"] = "2023-07-15T19:00:00Z"
    if issue == "crs":
        d["spatial"]["crs"] = "EPSG:4326"
    if issue == "bounds":
        d["spatial"]["bounds"][2] += 1
    if issue == "weather":
        del w["wind_speed_ms"]
    if issue == "nan":
        w["wind_speed_ms"][2][3] = float("nan")
    if issue == "shape":
        d["elevation_m"].pop()
    if issue == "slope":
        d["slope_deg"][0][0] = 90
    if issue == "unknown":
        d["fuel_model_40"][0][0] = 255
    if issue == "negative":
        w["dead_fm_1h_pct"][0][0] = -1.0
    if issue == "speed":
        w["wind_speed_ms"][0][0] = 1e10
    with pytest.raises(IntegrationError) as err:
        api.register(d)
    assert err.value.status == (403 if issue in ["locked", "split", "name"] else 422)
    json.dumps(err.value.body, allow_nan=False)


def test_prior_contract_and_stable_numeric_parity(api):
    d = api.forecast(dict(scenario_id=AR))
    old = read("integration/mocks/phase52/react.json")
    jsonschema.validate(d, read("tests/contracts/react_v1.json"))
    assert d["model_version"] == "phase3_v1"
    for r, b in zip(d["horizons"], old["horizons"], strict=True):
        np.testing.assert_allclose(r["new_burn_probability"], b["new_burn_probability"], atol=1e-6)
        assert r["cumulative_mask"] == b["cumulative_mask"]
        assert r["target_time_utc"] == b["target_time_utc"]


def test_v1_requests_and_geo(api):
    a = api.prevent(read("integration/mocks/requests/prevent_analysis_request.json"))
    assert a["ignition_probability"] is None and sum(a["risk_class_counts"].values()) == 4096
    f = api.forecast(read("integration/mocks/requests/react_forecast_request.json"))
    jsonschema.validate(f, read("tests/contracts/react_v1.json"))
    assert len(f["physics_arrival_time_min"]) == 3
    assert f["horizons"][-1]["perimeter_geojson"]["features"]
    assert 0 <= api.proxy(read("integration/mocks/requests/prevent_proxy_request.json"))["score"] <= 1
    with pytest.raises(IntegrationError) as error:
        api.ignition_probability()
    assert error.value.status == 501


@pytest.mark.parametrize("model", ["phase5_v2", "adaptive", "native_rank", "history", "context_rank"])
def test_opt_in(api, model):
    req = dict(scenario_id=CASE, max_horizon_hours=12, model_id=model)
    if model in ["context_rank", "history"]:
        with pytest.raises(IntegrationError):
            api.forecast(req)
        return
    a = api.forecast(req)
    assert a["model_version"] != "phase3_v1"
    jsonschema.validate(a, read("tests/contracts/react_v1.json"))


@pytest.mark.parametrize("model", ["logistic+guided_net", "phase5_v2"])
def test_hourly_explicit_and_available(api, model):
    d = data()
    w = d["weather_sequence"][0]
    start = datetime.fromisoformat(w["timestamp_utc"])
    fields = [
        dict(w, timestamp_utc=(start + timedelta(hours=i)).isoformat(), temporal_origin="forecast")
        for i in range(12)
    ]
    h = dict(
        source="synthetic-test", initialized=start.isoformat(), available=start.isoformat(), states=fields
    )
    r = dict(scenario_id=CASE, max_horizon_hours=12, model_id=model, hourly=h)
    assert api.forecast(r)["weather_mode"] == "hourly_series"
    h["available"] = fields[1]["timestamp_utc"]
    with pytest.raises(IntegrationError):
        api.forecast(r)


def test_legacy_ingest_and_no_future(api):
    d = read("integration/mocks/scenarios/firefighting_intervention/environment.json")
    d["scenario_id"] = "legacy"
    api.register(d)
    d["initial_fire_mask"][1][2] = True
    e = api.environment("legacy")
    assert len(e["weather_sequence"]) == 1 and e["domain_integrity"] is None
    assert not e["initial_fire_mask"][1][2]
    with pytest.raises(IntegrationError):
        api.register(d)
    with pytest.raises(IntegrationError):
        api.forecast(dict(scenario_id=CASE, max_horizon_hours=13))


def test_no_seed_prevent_only(api):
    d = data()
    d.update(scenario_id="no_seed", initial_fire_mask=None)
    api.register(d)
    q = {"scenario_id": "no_seed"}
    assert api.prevent(q)["valid_cell_count"] > 0
    with pytest.raises(IntegrationError):
        api.forecast(q)


def start(api, **opts):
    s = api.simulation(dict(scenario_id=CASE, **opts))
    s.transition({"action": "start"})
    return s


def test_checkpoint_replay_and_legacy_schemas(api):
    s = api.simulation(read("integration/mocks/requests/simulation_create_request.json"))
    with pytest.raises(IntegrationError):
        s.step()
    s.transition({"action": "start"})
    s.step({"steps": 3})
    cp = s.checkpoint()
    s.transition({"action": "pause"})
    with pytest.raises(IntegrationError) as err:
        s.step()
    assert err.value.status == 409
    s.transition({"action": "resume"})
    state = s.step({"steps": 15})
    obj = s.contain()
    jsonschema.validate(obj, read("integration/contracts/contain_v1_1.schema.json"))
    legacy = s.contain(legacy_synthetic=True)
    jsonschema.validate(legacy, read("tests/contracts/contain_v1.json"))
    assert obj["metrics"] == legacy["metrics"]
    assert s.snapshot()["status"] == "completed"
    seq = s.frame()["seq"]
    ref = {"checkpoint_id": cp["checkpoint_id"]}
    assert s.restore(ref)["current_step"] == 3 and s.frame()["seq"] > seq
    assert s.step({"steps": 15}) == state
    assert s.contain()["metrics"] == obj["metrics"]
    assert s.contain()["agents"] == obj["agents"]
    s.discard(ref)
    with pytest.raises(IntegrationError):
        s.restore(ref)
    s.transition({"action": "reset"})
    assert s.state()["step_index"] == 0 and len(s.history()["points"]) == 1


def test_resources_and_manual_dispatch(api):
    s = api.simulation({"scenario_id": CASE})
    inv = s.update_resources(read("integration/mocks/requests/resource_config_update_request.json"))
    assert len(inv["agents"]) == 8
    a = inv["agents"][0]
    r = dict(agent_id=a["agent_id"], action_type="control_line", rows=[a["row"]], cols=[a["col"]])
    assert s.intervene(r)["cells_modified"] == 0
    s.transition({"action": "start"})
    s.step({"steps": 4})
    assert s.snapshot()["interventions_applied"]
    assert s.outage({"agent_id": a["agent_id"]})["agents"][0]["status"] == "out_of_service"
    with pytest.raises(IntegrationError):
        s.update_resources({"resources": {}})
    with pytest.raises(IntegrationError):
        api.simulation({"scenario_id": CASE, "resources": {"total_water_liters": 1}})
    s.transition({"action": "stop"})
    with pytest.raises(IntegrationError):
        s.step()


@pytest.mark.parametrize("engine", ["isotropic_ca", "anisotropic_ca", "rothermel_travel_time"])
def test_physics_and_delta(api, engine):
    s = start(api, mode="physics_only", model_id=engine, n_substeps=2, stochastic_sigma=0.02)
    cp = s.checkpoint()
    original = s.state()
    t = s.step()
    assert s.compare()["metrics"]["burned_area_avoided_km2"] == 0
    for r, col, code, arrival in s.frame()["payload"]["delta"]["changed_cells"]:
        original["state_grid"][r][col] = code
        original["arrival_time_min"][r][col] = arrival
    assert (
        original["state_grid"] == t["state_grid"] and original["arrival_time_min"] == t["arrival_time_min"]
    )
    s.restore({"checkpoint_id": cp["checkpoint_id"]})
    assert t == s.step()
    for action, v in [("water", 50.0), ("retardant", 0.8), ("control_line", 1.0)]:
        assert s.intervene(dict(action_type=action, rows=[3], cols=[4], strength=v))["cells_modified"] == 1
    assert s.state()["firebreak_mask"][3][4]
    assert s.frame()["payload"]["update_mode"] == "full"
    for a in [
        dict(action_type="burnout", rows=[2], cols=[3]),
        dict(action_type="water", rows=[64], cols=[2]),
        dict(action_type="water", rows=[1, 2], cols=[2]),
    ]:
        with pytest.raises(IntegrationError):
            s.intervene(a)


def test_historical_end_to_end_geo_and_time(api):
    s = api.simulation(dict(scenario_id=AR, max_steps=12))
    assert s.compare()["react_model"] == "logistic+guided_net"
    assert s.compare()["policy"] == "both"
    s.transition({"action": "start"})
    s.step({"steps": 12})
    assert s.history()["points"][-1]["simulation_timestamp_utc"] == "2019-04-22T21:00:00Z"
    assert s.layers()["treated"]["features"]
    with pytest.raises(IntegrationError):
        s.contain(True)
    obj = s.contain()
    jsonschema.validate(obj, read("integration/contracts/contain_v1_1.schema.json"))
    l, b, r, t = s.snapshot()["spatial"]["bounds"]
    tr = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    for agent in obj["agents"]:
        x, y = tr.transform(agent["lon"], agent["lat"])
        assert x == pytest.approx(l + 100 * agent["col"] + 50, abs=0.05)
        assert y == pytest.approx(t - 100 * agent["row"] - 50, abs=0.05)
    assert s.compare()["treated"]["burned_km2"] == s.state()["burned_area_km2"]


def test_determinism_and_isolation(api):
    s = start(api)
    b = start(api)
    assert s.id != b.id and s.step({"steps": 12}) == b.step({"steps": 12})
    assert s.contain()["agents"] == b.contain()["agents"]
    with pytest.raises(IntegrationError):
        b.restore({"checkpoint_id": s.checkpoint()["checkpoint_id"]})
    with pytest.raises(IntegrationError):
        s.step({"steps": 72})
    assert s.state()["step_index"] == 12
    assert s.compare()["metrics"] == b.compare()["metrics"]


def test_optimizer_and_research_opt_in(api):
    plan = api.optimize(read("integration/mocks/requests/contain_optimization_request.json"))
    assert plan["metrics"]["horizon_steps"] == 18
    s = start(api, policy="constrained")
    s.step()
    assert s.compare()["policy"] == "constrained"
    with pytest.raises(IntegrationError):
        start(api, policy="constrained", max_steps=8)


def contract(key, raw):
    jsonschema.validate(raw, read(BASE / "contracts" / (key + ".json")))
    return raw


def test_public_shapes(api):
    contract("Capabilities", api.capabilities())
    contract("Health", api.health())
    contract("Catalog", api.scenarios())
    s = api.simulation({"scenario_id": CASE, "max_steps": 6})
    contract("Inventory", s.inventory())
    contract("Snapshot", s.snapshot())
    contract("Frame", s.frame())
    contract("Action", s.transition({"action": "start"}))
    contract("Checkpoint", s.checkpoint())
    contract("State", s.step())
    contract("Frame", s.frame())
    contract("History", s.history())
    contract("Compare", s.compare())
    contract("Layers", s.layers())


@pytest.mark.parametrize("model", ["original", "adapted", "site_weather"])
def test_recorded_is_separate(api, model):
    rows = [
        dict(date=f"2021-06-{i:02}", T2M_MAX=20.0, RH2M=72.0, WS10M=2.0, PRECTOTCORR=0.0)
        for i in range(1, 31)
    ]
    req = dict(model=model, site="roseburg", day="2021-07-02", weather=rows)
    study = contract("RecordedResult", api.recorded_start(req))
    assert study["ignition_probability"] is None and 0 <= study["recorded_start_probability"] <= 1
    with pytest.raises(IntegrationError):
        api.recorded_start(dict(req, day="2021-07-01"))


def test_complete_context_and_history(api):
    e = data()
    t = datetime.fromisoformat(e["forecast_issue_time_utc"])
    e.update(
        scenario_id="clock",
        context=dict(
            line=e["initial_fire_mask"],
            detections=e["initial_fire_mask"],
            timestamps=[(t - timedelta(hours=i)).isoformat() for i in range(6, -1, -1)],
            temperature_c=[26.0] * 7,
            dewpoint_c=[9.0] * 7,
        ),
    )
    api.register(e)
    q = dict(scenario_id="clock", max_horizon_hours=12)
    ctx = contract("ForecastResult", api.forecast(dict(q, model_id="context_rank")))
    assert ctx["model_id"] == "context_rank"
    req = dict(
        q,
        model_id="history",
        previous=e["initial_fire_mask"],
        previous_at=(t - timedelta(hours=12)).isoformat(),
    )
    assert contract("ForecastResult", api.forecast(req))["model_id"] == "history"
    with pytest.raises(IntegrationError):
        api.forecast(dict(req, previous_at=t.isoformat()))


def test_nodata_and_recovery(api):
    d = data()
    d["scenario_id"] = "partial"
    d["weather_sequence"][0]["temperature_c"] = None
    api.register(d)
    req = dict(scenario_id="partial")
    with pytest.raises(IntegrationError) as err:
        api.prevent(req)
    contract("Error", err.value.body)
    v = api.prevent(dict(req, override_temperature_c=32.0, include_factors=False))
    assert v["factor_percentiles"] is None
    assert api.simulation(dict(req, mode="physics_only")).state()["step_index"] == 0


def test_same_session_concurrent_final_tick(api):
    from concurrent.futures import ThreadPoolExecutor

    session = start(api, max_steps=1)

    def run(_):
        try:
            return session.step()["step_index"]
        except IntegrationError as exc:
            return exc.status

    with ThreadPoolExecutor(2) as workers:
        assert sorted(workers.map(run, range(2))) == [1, 409]
    assert session.compare()["baseline"]["steps"] == 1


def test_allowed_layer_orientation(api):
    e = api.environment(CASE)
    w = e["weather_sequence"][0]
    s = api._scene(CASE)
    np.testing.assert_allclose(
        (np.asarray(w["wind_dir_from_deg"]) + e["spatial"]["grid_north_offset_deg"]) % 360,
        s.wx.wind_dir_from_deg,
        atol=0.0001,
    )
    a = s.xy(0, 0)
    assert s.xy(0, 63)[0] > a[0] and s.xy(63, 0)[1] < a[1]
    with pytest.raises(IntegrationError):
        api.forecast({"scenario_id": CASE, "issue_time_utc": "2023-07-15T18:00:00"})


def test_checkpoint_limit_and_reset(api):
    s = start(api, mode="physics_only")
    keys = [s.checkpoint() for _ in range(8)]
    with pytest.raises(IntegrationError):
        s.checkpoint()
    s.transition({"action": "reset"})
    with pytest.raises(IntegrationError):
        s.restore({"checkpoint_id": keys[0]["checkpoint_id"]})
