"""Real-pipeline integration tests for the FastAPI backend (Phase 7.1).

Exercises backend.app.create_app() against the ACTUAL frozen releases/phase52_v4.zip
and all four verified Phase 6 scenarios — zero FakePipeline mocks.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from fireline.integration import Pipeline

CONTRACTS = Path("integration/phase6/contracts")
SCENARIOS = [
    "firefighting_intervention",
    "model_ar35846_2019",
    "rapid_propagation",
    "high_susceptibility",
]


def _schema(name: str) -> dict:
    return json.loads((CONTRACTS / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def client():
    app = create_app(max_workers=2, max_sessions=8, max_jobs=8)
    with TestClient(app) as tc:
        yield tc


def test_real_health_and_frozen_capabilities(client: TestClient):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    hbody = h.json()
    jsonschema.validate(hbody, _schema("Health"))
    assert hbody["status"] == "ok"
    assert hbody["is_mock"] is False
    assert hbody["models_loaded"] is True

    cap = client.get("/api/v1/capabilities")
    assert cap.status_code == 200
    cbody = cap.json()
    jsonschema.validate(cbody, _schema("Capabilities"))
    assert cbody["release"] == "phase52_v4"
    assert cbody["device"] == "cpu"
    assert cbody["configuration"]["prevent"] == "within_grid_rank_v1"
    assert cbody["configuration"]["react"] == "logistic+guided_net"
    assert cbody["configuration"]["physics"] == "anisotropic_ca"
    assert cbody["configuration"]["contain"] == "both"
    assert cbody["configuration"]["weather"] == "issue_persistence"


def test_all_four_scenarios_registered_and_prevent(client: TestClient):
    cat = client.get("/api/v1/scenarios")
    assert cat.status_code == 200
    jsonschema.validate(cat.json(), _schema("Catalog"))
    ids = {item["scenario_id"] for item in cat.json()}
    assert set(SCENARIOS).issubset(ids)

    for sid in SCENARIOS:
        r = client.post("/api/v1/prevent/analyze", json={"scenario_id": sid, "include_factors": True})
        assert r.status_code == 200, f"PREVENT failed for {sid}: {r.text}"
        body = r.json()
        jsonschema.validate(body, _schema("PreventResult"))
        assert body["model"] == "within_grid_rank_v1"
        assert body["ignition_probability"] is None
        assert body["ignition_probability_availability"] == "unavailable"
        assert sum(body["risk_class_counts"].values()) == 4096

    # Explicit ignition probability endpoint remains 501 unavailable
    ig = client.post("/api/v1/prevent/ignition-probability")
    assert ig.status_code == 501
    assert ig.json()["error"]["code"] == "UNAVAILABLE"


def test_react_forecast_schema_and_direct_pipeline_parity(client: TestClient):
    req = {
        "scenario_id": "model_ar35846_2019",
        "max_horizon_hours": 48,
        "include_geojson_perimeters": True,
        "include_physics_arrival": True,
    }
    r = client.post("/api/v1/react/forecast", json=req)
    assert r.status_code == 200
    http_body = r.json()
    jsonschema.validate(http_body, _schema("ForecastResult"))
    jsonschema.validate(http_body, json.loads(Path("tests/contracts/react_v1.json").read_text(encoding="utf-8")))
    assert http_body["model_version"] == "phase3_v1"
    assert len(http_body["horizons"]) == 4

    # Parity against direct Python Pipeline
    with Pipeline("releases/phase52_v4.zip") as direct:
        env = json.loads(Path("integration/phase6/inputs/model_ar35846_2019.json").read_text(encoding="utf-8"))
        direct.register(env)
        py_body = direct.forecast(req)

    for rh, rp in zip(http_body["horizons"], py_body["horizons"], strict=True):
        np.testing.assert_allclose(rh["new_burn_probability"], rp["new_burn_probability"], atol=1e-6)
        assert rh["cumulative_mask"] == rp["cumulative_mask"]
        assert rh["target_time_utc"] == rp["target_time_utc"]


def test_locked_2024_and_invalid_inputs_rejected(client: TestClient):
    r24 = client.get("/api/v1/scenarios/AZ20240902")
    assert r24.status_code == 403
    assert r24.json()["error"]["code"] == "LOCKED_HOLDOUT"

    r_bad_h = client.post(
        "/api/v1/react/forecast",
        json={"scenario_id": "firefighting_intervention", "max_horizon_hours": 13},
    )
    assert r_bad_h.status_code == 422

    r_miss = client.get("/api/v1/scenarios/does_not_exist")
    assert r_miss.status_code == 404


def test_full_simulation_checkpoint_contain_and_cleanup_workflow(client: TestClient):
    cr = client.post(
        "/api/v1/simulations",
        json={"scenario_id": "firefighting_intervention", "max_steps": 18},
    )
    assert cr.status_code == 201
    snap = cr.json()
    jsonschema.validate(snap, _schema("Snapshot"))
    sid = snap["session_id"]

    # Step before start -> 409
    assert client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 1}).status_code == 409

    # Start -> step -> checkpoint -> pause -> blocked step -> resume -> complete
    assert client.post(f"/api/v1/simulations/{sid}/start").status_code == 200
    st1 = client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 3})
    assert st1.status_code == 200
    jsonschema.validate(st1.json(), _schema("State"))

    cp = client.post(f"/api/v1/simulations/{sid}/checkpoints")
    assert cp.status_code == 200
    jsonschema.validate(cp.json(), _schema("Checkpoint"))
    cp_id = cp.json()["checkpoint_id"]

    assert client.post(f"/api/v1/simulations/{sid}/pause").status_code == 200
    assert client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 1}).status_code == 409
    assert client.post(f"/api/v1/simulations/{sid}/resume").status_code == 200

    st_end = client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 15})
    assert st_end.status_code == 200
    assert st_end.json()["step_index"] == 18

    # Resources, agents, layers, history, compare, contain
    inv = client.get(f"/api/v1/simulations/{sid}/resources")
    assert inv.status_code == 200
    jsonschema.validate(inv.json(), _schema("Inventory"))
    assert len(client.get(f"/api/v1/simulations/{sid}/agents").json()) == len(inv.json()["agents"])

    lay = client.get(f"/api/v1/simulations/{sid}/layers")
    assert lay.status_code == 200
    jsonschema.validate(lay.json(), _schema("Layers"))

    hist = client.get(f"/api/v1/simulations/{sid}/history?from_step=0&to_step=5")
    assert hist.status_code == 200
    assert len(hist.json()["points"]) == 6

    cmp = client.get(f"/api/v1/simulations/compare?session_id={sid}")
    assert cmp.status_code == 200
    jsonschema.validate(cmp.json(), _schema("Compare"))

    plan = client.get(f"/api/v1/contain/plans/firefighting_intervention?session_id={sid}")
    assert plan.status_code == 200
    jsonschema.validate(plan.json(), json.loads(Path("integration/contracts/contain_v1_1.schema.json").read_text(encoding="utf-8")))

    # Restore -> verify step 3 -> delete checkpoint -> delete session
    res = client.post(f"/api/v1/simulations/{sid}/restore", json={"checkpoint_id": cp_id})
    assert res.status_code == 200
    assert res.json()["current_step"] == 3
    assert client.delete(f"/api/v1/simulations/{sid}/checkpoints/{cp_id}").status_code == 200
    assert client.delete(f"/api/v1/simulations/{sid}").status_code == 200
    assert client.get(f"/api/v1/simulations/{sid}").status_code == 404


def test_real_websocket_sync_commands_and_error_handling(client: TestClient):
    sid = client.post(
        "/api/v1/simulations",
        json={"scenario_id": "firefighting_intervention", "max_steps": 12},
    ).json()["session_id"]
    try:
        with client.websocket_connect(f"/api/v1/ws/simulations/{sid}?playback_speed=2") as ws:
            first = ws.receive_json()
            assert first["event_type"] == "fire.state_updated"
            assert first["payload"]["update_mode"] == "full"
            assert first["playback_speed"] == 2.0

            ws.send_json({"type": "ping"})
            assert ws.receive_json()["event_type"] == "heartbeat"

            # Malformed non-JSON text frame -> structured error (no crash!)
            ws.send_text("not-valid-json{{{")
            assert ws.receive_json()["error"]["code"] == "INVALID_JSON"

            # Bool playback speed rejected
            ws.send_json({"type": "set_playback_speed", "playback_speed": True})
            assert ws.receive_json()["error"]["code"] == "INVALID_PLAYBACK_SPEED"

            # Unknown command
            ws.send_json({"type": "bogus"})
            assert ws.receive_json()["error"]["code"] == "UNKNOWN_COMMAND"

            # Start via HTTP, step via HTTP -> WS receives broadcast frame
            assert client.post(f"/api/v1/simulations/{sid}/start").status_code == 200
            started_evt = ws.receive_json()
            assert started_evt["event_type"] == "fire.state_updated"

            assert client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 1}).status_code == 200
            step_evt = ws.receive_json()
            assert step_evt["seq"] > started_evt["seq"]

            # Pause & resume via WS
            ws.send_json({"type": "pause"})
            paused_evt = ws.receive_json()
            assert paused_evt["seq"] > step_evt["seq"]

            ws.send_json({"type": "resume"})
            resumed_evt = ws.receive_json()
            assert resumed_evt["seq"] > paused_evt["seq"]
    finally:
        client.delete(f"/api/v1/simulations/{sid}")


def test_session_isolation_and_missing_archive_failure(tmp_path: Path):
    s1 = create_app(max_workers=2, max_sessions=2)
    with TestClient(s1) as tc:
        a = tc.post("/api/v1/simulations", json={"scenario_id": "firefighting_intervention", "seed": 1}).json()["session_id"]
        b = tc.post("/api/v1/simulations", json={"scenario_id": "rapid_propagation", "seed": 2}).json()["session_id"]
        # Third session exceeds max_sessions=2 -> 429
        c = tc.post("/api/v1/simulations", json={"scenario_id": "high_susceptibility", "seed": 3})
        assert c.status_code == 429
        assert c.json()["error"]["code"] == "TOO_MANY_SESSIONS"
        assert tc.get(f"/api/v1/simulations/{a}").json()["scenario_id"] == "firefighting_intervention"
        assert tc.get(f"/api/v1/simulations/{b}").json()["scenario_id"] == "rapid_propagation"
        assert tc.delete(f"/api/v1/simulations/{a}").status_code == 200
        assert tc.delete(f"/api/v1/simulations/{b}").status_code == 200

    # Missing archive must fail startup cleanly with FileNotFoundError
    bad_app = create_app(archive=tmp_path / "missing_archive.zip")
    with pytest.raises(FileNotFoundError, match="missing_archive.zip"):
        with TestClient(bad_app):
            pass
