"""Comprehensive validation suite for FIRELINE Shared Integration Kit v1.0.0."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
INT_ROOT = REPO_ROOT / "integration"
MOCKS_ROOT = INT_ROOT / "mocks"
SCEN_ROOT = MOCKS_ROOT / "scenarios"
MODEL_GEN_ROOT = MOCKS_ROOT / "model_generated"

sys.path.insert(0, str(INT_ROOT / "schemas" / "python"))

import geo as G  # noqa: E402
import models as M  # noqa: E402
from integration.mock_server.main import app  # noqa: E402


def _strict_load(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")

    def reject_const(val: str) -> Any:
        raise ValueError(f"Non-RFC-8259 token '{val}' found in {path}")

    return json.loads(text, parse_constant=reject_const)


def _check_4096(grid: Any, name: str) -> None:
    assert isinstance(grid, list) and len(grid) == 64, f"{name}: expected 64 rows"
    total = 0
    for r, row in enumerate(grid):
        assert isinstance(row, list) and len(row) == 64, f"{name}[{r}]: expected 64 cols"
        total += len(row)
    assert total == 4096


def _check_geojson_wgs84(fc: dict[str, Any]) -> None:
    assert fc["type"] == "FeatureCollection"
    assert fc["crs_standard"] == "EPSG:4326"

    def walk_coords(coords: Any) -> None:
        if isinstance(coords, (list, tuple)) and coords and isinstance(coords[0], (int, float)):
            lon, lat = coords[0], coords[1]
            assert -180.0 <= lon <= 180.0, f"Longitude out of WGS84 range: {lon}"
            assert -90.0 <= lat <= 90.0, f"Latitude out of WGS84 range: {lat}"
        elif isinstance(coords, (list, tuple)):
            for item in coords:
                walk_coords(item)

    for feat in fc["features"]:
        walk_coords(feat["geometry"]["coordinates"])


def test_all_json_and_geojson_parse_strictly() -> None:
    files = list(INT_ROOT.rglob("*.json")) + list(INT_ROOT.rglob("*.geojson"))
    assert len(files) >= 50
    for path in files:
        data = _strict_load(path)
        assert data is not None


def test_openapi_yaml_valid_and_versioned() -> None:
    spec = yaml.safe_load((INT_ROOT / "contracts" / "openapi.yaml").read_text(encoding="utf-8"))
    assert spec["openapi"] == "3.1.0"
    assert spec["info"]["version"] == "1.0.0"
    assert len(spec["paths"]) >= 20
    for path_key in spec["paths"]:
        assert path_key.startswith("/api/v1/"), f"Unversioned path: {path_key}"


def test_json_schemas_valid_draft_2020_12() -> None:
    from jsonschema import Draft202012Validator

    schema_files = list((INT_ROOT / "contracts" / "json_schema").glob("*.schema.json")) + [
        INT_ROOT / "contracts" / "websocket_events.schema.json"
    ]
    assert len(schema_files) == 8
    for sf in schema_files:
        schema = _strict_load(sf)
        Draft202012Validator.check_schema(schema)


def test_python_and_typescript_enums_and_constants_agree() -> None:
    ts_models = (INT_ROOT / "schemas" / "typescript" / "models.ts").read_text(encoding="utf-8")
    ts_ws = (INT_ROOT / "schemas" / "typescript" / "websocket.ts").read_text(encoding="utf-8")
    for const_line in (
        'CONTRACT_VERSION = "1.0.0"',
        "GRID_HEIGHT = 64",
        "GRID_WIDTH = 64",
        "GRID_CELL_COUNT = 4096",
        "TIME_STEP_MINUTES = 10",
        "SIMULATION_AREA_KM2 = 40.96",
        'CANONICAL_CRS = "EPSG:5070"',
    ):
        assert const_line in ts_models, f"Missing constant in models.ts: {const_line}"

    for enum_cls in (
        M.DataOrigin,
        M.TemporalOrigin,
        M.WeatherMode,
        M.InterventionActionType,
        M.ModelAvailability,
        M.SimulationStatus,
        M.AgentType,
        M.AgentStatus,
        M.ContainTaskType,
    ):
        for member in enum_cls:
            assert f'"{member.value}"' in ts_models, f"Missing {enum_cls.__name__}.{member.value} in models.ts"

    for member in M.WsEventType:
        assert f'"{member.value}"' in ts_ws, f"Missing WsEventType.{member.value} in websocket.ts"


def test_all_scenarios_validate_and_invariants_hold() -> None:
    catalog = M.ScenarioListResponse.model_validate(_strict_load(SCEN_ROOT / "catalog.json"))
    assert catalog.count == 10
    assert (SCEN_ROOT / "invalid_input_errors" / "errors.json").is_file()
    assert (SCEN_ROOT / "unsupported_capability" / "errors.json").is_file()

    for summary in catalog.scenarios:
        sdir = SCEN_ROOT / summary.scenario_id
        # Environment
        env = M.EnvironmentResponse.model_validate(_strict_load(sdir / "environment.json"))
        _check_4096(env.elevation_m, "elevation_m")
        _check_4096(env.burnable_mask, "burnable_mask")
        _check_4096(env.valid_domain_mask, "valid_domain_mask")
        _check_4096(env.initial_fire_mask, "initial_fire_mask")
        assert env.spatial.bounds_wgs84 is not None
        if env.water_sources_geojson:
            _check_geojson_wgs84(env.water_sources_geojson.model_dump())

        # PREVENT invariant: ignition_probability MUST always be null
        prev = M.PreventAnalysisResponse.model_validate(_strict_load(sdir / "prevent.json"))
        assert prev.ignition_probability is None
        _check_4096(prev.relative_percentile, "relative_percentile")
        _check_4096(prev.risk_class, "risk_class")
        assert sum(prev.risk_class_counts.values()) == 4096

        # REACT invariants: monotonic cumulative masks, consistent areas, valid GeoJSON
        react = M.ReactForecastResponse.model_validate(_strict_load(sdir / "react.json"))
        assert [int(h.horizon_hours) for h in react.horizons] == [12, 24, 36, 48]
        prev_cum = np.array(react.initial_fire_mask, dtype=bool)
        for h in react.horizons:
            _check_4096(h.new_burn_probability, "new_burn_probability")
            _check_4096(h.uncertainty_entropy_bits, "uncertainty_entropy_bits")
            cum = np.array(h.cumulative_mask, dtype=bool)
            nb = np.array(h.new_burn_mask, dtype=bool)
            assert (cum | prev_cum).sum() == cum.sum(), f"{summary.scenario_id}: cumulative mask shrank!"
            assert int(nb.sum()) == h.new_burned_cells
            assert math.isclose(h.new_burned_area_km2, h.new_burned_cells * 0.01, abs_tol=1e-4)
            assert int(cum.sum()) == h.cumulative_burned_cells
            assert math.isclose(h.cumulative_burned_area_km2, h.cumulative_burned_cells * 0.01, abs_tol=1e-4)
            if not h.growth_gate_open:
                assert h.new_burned_cells == 0
            if h.perimeter_geojson:
                _check_geojson_wgs84(h.perimeter_geojson.model_dump())
            prev_cum = cum

        # Simulation state invariants
        sim = M.SimulationSession.model_validate(_strict_load(sdir / "simulation.json"))
        assert sim.state is not None
        assert math.isclose(sim.simulation_time_min, sim.current_step * 10.0, abs_tol=1e-6)
        bmask = np.array(sim.state.burned_mask, dtype=bool)
        assert int(bmask.sum()) == sim.state.burned_cells
        assert math.isclose(sim.state.burned_area_km2, sim.state.burned_cells * 0.01, abs_tol=1e-4)
        if sim.state.perimeter_geojson:
            _check_geojson_wgs84(sim.state.perimeter_geojson.model_dump())

        # History monotonic burn check
        hist = M.SimulationStepHistoryResponse.model_validate(_strict_load(sdir / "history.json"))
        prev_burned = -1
        for pt in hist.points:
            assert pt.burned_cells >= prev_burned
            assert math.isclose(pt.simulation_time_min, pt.step_index * 10.0, abs_tol=1e-6)
            prev_burned = pt.burned_cells

        # CONTAIN provisional checks
        cpath = sdir / "contain.json"
        if cpath.is_file():
            contain = M.ContainOptimizationResponse.model_validate(_strict_load(cpath))
            assert contain.is_provisional is True
            assert contain.data_origin == M.DataOrigin.PROVISIONAL_SYNTHETIC
            for ag in contain.agents:
                assert 0.0 <= ag.row < 64.0 and 0.0 <= ag.col < 64.0
                assert ag.remaining_water_l >= 0.0 and ag.remaining_retardant_l >= 0.0
                assert ag.remaining_line_cells >= 0
            if contain.agents_geojson:
                _check_geojson_wgs84(contain.agents_geojson.model_dump())
            if contain.routes_geojson:
                _check_geojson_wgs84(contain.routes_geojson.model_dump())
            if contain.interventions_geojson:
                _check_geojson_wgs84(contain.interventions_geojson.model_dump())


def test_real_model_generated_outputs_and_no_2024() -> None:
    files = list(MODEL_GEN_ROOT.glob("*.json"))
    assert len(files) == 4
    for f in files:
        assert "2024" not in f.name

    ar = M.ReactForecastResponse.model_validate(
        _strict_load(MODEL_GEN_ROOT / "ar35846_2019_react_forecast.json")
    )
    assert ar.data_origin == M.DataOrigin.MODEL_GENERATED
    assert ar.model_id == "logistic+guided_net"
    # Match Phase 3 consolidated report smoke check verbatim!
    gprobs = [h.growth_probability for h in ar.horizons]
    new_px = [h.new_burned_cells for h in ar.horizons]
    assert np.allclose(gprobs, [0.666937, 0.714720, 0.756619, 0.794268], atol=1e-5)
    assert new_px == [0, 315, 407, 516]

    ar_prev = M.PreventAnalysisResponse.model_validate(
        _strict_load(MODEL_GEN_ROOT / "ar35846_2019_prevent_susceptibility.json")
    )
    assert ar_prev.data_origin == M.DataOrigin.MODEL_GENERATED
    assert ar_prev.ignition_probability is None


def test_websocket_event_sequence_and_types() -> None:
    raw_events = _strict_load(INT_ROOT / "mocks" / "websocket" / "simulation_timeline_events.json")
    parsed = [M.WsEnvelope.model_validate(ev) for ev in raw_events]
    seqs = [ev.seq for ev in parsed]
    assert seqs == sorted(seqs) and len(seqs) == len(set(seqs))
    seen_types = {ev.event_type for ev in parsed}
    # Verify all required lifecycle types (failed is stored in standalone file)
    required = {
        M.WsEventType.SIMULATION_INITIALIZED,
        M.WsEventType.SIMULATION_STARTED,
        M.WsEventType.SIMULATION_STEP_COMPLETED,
        M.WsEventType.FIRE_STATE_UPDATED,
        M.WsEventType.WEATHER_UPDATED,
        M.WsEventType.AGENT_DEPLOYED,
        M.WsEventType.AGENT_MOVED,
        M.WsEventType.AGENT_TASK_ASSIGNED,
        M.WsEventType.INTERVENTION_APPLIED,
        M.WsEventType.RESOURCE_DEPLETED,
        M.WsEventType.SIMULATION_PAUSED,
        M.WsEventType.SIMULATION_RESUMED,
        M.WsEventType.SIMULATION_COMPLETED,
    }
    assert required.issubset(seen_types)
    failed = M.WsEnvelope.model_validate(
        _strict_load(INT_ROOT / "mocks" / "websocket" / "simulation_failed_event.json")
    )
    assert failed.event_type == M.WsEventType.SIMULATION_FAILED


def test_geo_roundtrip_utilities() -> None:
    arr = np.arange(4096, dtype=np.float32).reshape(64, 64)
    arr[5, 7] = np.nan
    arr[10, 12] = np.inf
    j = G.array_to_json_grid(arr, decimals=2)
    assert j[5][7] is None and j[10][12] is None
    restored = G.json_grid_to_array(j)
    assert np.isnan(restored[5, 7]) and np.isnan(restored[10, 12])
    assert float(restored[0, 1]) == 1.0

    flat = G.flatten_row_major(np.arange(4096).reshape(64, 64))
    assert flat[2 * 64 + 3] == 2 * 64 + 3
    assert G.unflatten_row_major(flat)[2, 3] == 2 * 64 + 3

    u, v = G.wind_met_from_to_uv(10.0, 270.0)  # West wind -> blowing East
    assert math.isclose(u, 10.0, abs_tol=1e-6) and math.isclose(v, 0.0, abs_tol=1e-6)

    tr = (100.0, 0.0, 218800.0, 0.0, -100.0, 1430300.0)
    x, y = G.cell_center_crs(3, 5, tr)
    r, c = G.crs_to_cell_index(x, y, tr)
    assert math.isclose(r, 3.0, abs_tol=1e-6) and math.isclose(c, 5.0, abs_tol=1e-6)


def test_mock_server_rest_and_websocket_endpoints() -> None:
    client = TestClient(app)

    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.headers["X-Fireline-Mock"] == "true"
    assert r.json()["is_mock"] is True

    r = client.get("/api/v1/capabilities")
    assert r.status_code == 200
    assert r.json()["supported_interventions"]["burnout"] is False

    r = client.get("/api/v1/scenarios")
    assert r.status_code == 200 and r.json()["count"] == 10

    # Holdout blocked
    r = client.get("/api/v1/scenarios/pyrostack_TX20240226")
    assert r.status_code == 403

    # Unknown scenario
    r = client.get("/api/v1/scenarios/does_not_exist")
    assert r.status_code == 404

    # Ignition probability unavailable
    r = client.post("/api/v1/prevent/ignition-probability")
    assert r.status_code == 501

    # Real model_generated REACT
    r = client.get("/api/v1/react/forecasts/ar35846_2019?source=model_generated&max_horizon_hours=24")
    assert r.status_code == 200
    assert r.json()["data_origin"] == "model_generated"
    assert len(r.json()["horizons"]) == 2

    # Unsupported horizon
    r = client.get("/api/v1/react/forecasts/active_slow_fire?max_horizon_hours=60")
    assert r.status_code == 422

    # Create + lifecycle + burnout 501 + valid intervention
    r = client.post(
        "/api/v1/simulations",
        json={"scenario_id": "firefighting_intervention", "max_steps": 12, "playback_speed": 4.0},
    )
    assert r.status_code == 201
    sid = r.json()["session_id"]
    assert client.post(f"/api/v1/simulations/{sid}/start").status_code == 200
    assert client.post(f"/api/v1/simulations/{sid}/resume").status_code == 409  # already running
    assert client.post(f"/api/v1/simulations/{sid}/pause").status_code == 200
    assert client.post(f"/api/v1/simulations/{sid}/resume").status_code == 200
    assert client.post(f"/api/v1/simulations/{sid}/stop").status_code == 200
    assert client.post(f"/api/v1/simulations/{sid}/reset").status_code == 200

    # Burnout returns 501
    r = client.post(
        f"/api/v1/simulations/{sid}/interventions",
        json={"action_type": "burnout", "rows": [30], "cols": [30], "strength": 1.0},
    )
    assert r.status_code == 501

    # Valid control_line
    r = client.post(
        f"/api/v1/simulations/{sid}/interventions",
        json={"action_type": "control_line", "rows": [30, 31], "cols": [37, 37], "strength": 1.0},
    )
    assert r.status_code == 200 and r.json()["cells_modified"] == 2

    # Compare endpoint
    r = client.get("/api/v1/simulations/compare?scenario_id=firefighting_intervention")
    assert r.status_code == 200 and r.json()["is_provisional"] is True

    # WebSocket replay check
    with client.websocket_connect(f"/api/v1/ws/simulations/{sid}?playback_speed=60.0") as ws:
        first = ws.receive_json()
        assert first["event_type"] == "simulation.initialized"
        assert first["seq"] == 1
        assert first["session_id"] == sid
