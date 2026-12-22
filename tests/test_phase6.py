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
