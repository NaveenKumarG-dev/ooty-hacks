"""Real-pipeline FastAPI & WebSocket integration tests for opt-in Phase 8.3 modes."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app(max_workers=2, max_sessions=8, max_jobs=8)
    with TestClient(app) as tc:
        yield tc


def test_experimental_predictive_session_diagnostics_and_ws(client: TestClient):
    # Production default remains untouched.
    cap = client.get("/api/v1/capabilities").json()
    assert cap["configuration"]["contain"] == "both"
    assert "predictive_rollout_v1" in cap["policies"]

    # Create opt-in experimental session.
    created = client.post(
        "/api/v1/simulations",
        json={
            "scenario_id": "firefighting_intervention",
            "policy": "predictive_rollout_v1",
            "max_steps": 18,
        },
    )
    assert created.status_code == 201, created.text
    sid = created.json()["session_id"]

    assert client.post(f"/api/v1/simulations/{sid}/start").status_code == 200
    step = client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 6})
    assert step.status_code == 200

    # Existing v1.1 contain schema stays strictly valid!
    plan = client.get(f"/api/v1/contain/plans/firefighting_intervention?session_id={sid}")
    assert plan.status_code == 200
    v11 = json.loads(Path("integration/contracts/contain_v1_1.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(plan.json(), v11)

    # New additive Phase 8.3 diagnostics endpoint separates predicted vs realized outcomes!
    diag = client.get(f"/api/v1/contain/diagnostics/firefighting_intervention?session_id={sid}")
    assert diag.status_code == 200, diag.text
    db = diag.json()
    assert db["contract_extension"] == "phase_8_3_diagnostics_v1"
    assert db["planner_mode"] == "predictive_rollout_v1"
    assert db["predicted_rollout_summary"] is not None
    assert "observed_simulation_outcome" in db
    assert db["feasibility"]["strict_containment_claimed"] is False
    assert len(db["agents"]) >= 1
    assert all("lifecycle_state" in a and "provenance" in a for a in db["agents"])

    # Existing compare endpoint remains strictly Phase 6 schema-compatible (no unapproved keys).
    cmp = client.get(f"/api/v1/simulations/compare?session_id={sid}")
    assert cmp.status_code == 200
    assert "metrics" in cmp.json() and "feasibility" not in cmp.json()

    # WebSocket snapshot remains compatible.
    with client.websocket_connect(f"/api/v1/ws/simulations/{sid}") as ws:
        frame = ws.receive_json()
        assert frame["event_type"] == "fire.state_updated"
        assert frame["payload"]["update_mode"] == "full"

    client.delete(f"/api/v1/simulations/{sid}")
