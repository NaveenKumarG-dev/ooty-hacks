"""Phase 10.4 scientific & API verification tests for interactive CONTAIN."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from fireline.contain.scenarios import build as build_synth
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import LINE, RET, SPECS, WATER
from fireline.contain_interactive.resources import auto_place_fleet, resolve_spec, validate_fleet_on_terrain
from fireline.contain_interactive.schemas import (
    AgentSpecOverrides,
    DepotReservesConfig,
    FleetConfig,
    PlannerSettingsConfig,
    StartContainRunRequest,
    UnitConfig,
)
from fireline.contain_interactive.service import InteractiveContainService
from fireline.predictive.inputs import engines
from fireline.react.environment import WildfireSimEnv

REPO_ROOT = Path(__file__).resolve().parents[1]


def _wait_run(client: TestClient, run_id: str, timeout_s: float = 45.0) -> dict:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        st = client.get(f"/api/v1/contain/interactive/runs/{run_id}/status").json()
        if st["status"] in ("completed", "failed", "cancelled"):
            return st
        time.sleep(0.08)
    raise AssertionError(f"Run {run_id} did not finish within {timeout_s}s")


def test_direct_engine_numerical_parity_on_synthetic_wind() -> None:
    """Application-integrated run MUST match direct Simulation execution bit-for-bit."""
    svc = InteractiveContainService(repo_root=REPO_ROOT, max_workers=1)
    try:
        loaded = svc.load_synthetic("wind", "local")
        sref = loaded["scenario_ref"]
        fleet_cfg = FleetConfig.model_validate(loaded["default_fleet"])
        planner = PlannerSettingsConfig(horizon_ticks=24, interval_ticks=6, preview_ticks=18, dispatch_budget_ticks=220)
        run = svc.start_run(
            StartContainRunRequest(
                scenario_ref=sref, strategy="rolling", engine="aniso", seed=2026, fleet=fleet_cfg, planner=planner
            ),
            "local",
        )
        t0 = time.monotonic()
        while time.monotonic() - t0 < 30:
            st = svc.get_run_status(run["run_id"], "local")
            if st["status"] == "completed":
                break
            time.sleep(0.05)
        assert st["status"] == "completed", st
        res = svc.get_run_result(run["run_id"], "local")

        # Compare against direct canonical Simulation run using identical scenario, agents, depot, seed
        sc_obj = svc._get_scenario(sref, "local")
        val = validate_fleet_on_terrain(fleet_cfg, sc_obj.terrain, sc_obj.initial_fire_mask)
        cfg = Settings(horizon=24, interval=6, preview=18, margin=1, top=18, budget=220, timeout=0.3, withdrawal_ticks=24)
        e_unc = WildfireSimEnv(sc_obj.simulation_scenario, engines(sc_obj.default_physics_params)[1], seed=2026)
        e_ctrl = WildfireSimEnv(sc_obj.simulation_scenario, engines(sc_obj.default_physics_params)[1], seed=2026)
        s_unc = Simulation(e_unc, sc_obj.terrain, [], {LINE: 0, WATER: 0, RET: 0}, "none", cfg, None, None, record=False)
        s_ctrl = Simulation(e_ctrl, sc_obj.terrain, val["_agents"], val["_depot"], "rolling", cfg, None, None, record=False)
        for _ in range(24):
            s_unc.step(sc_obj.weather_issue)
            s_ctrl.step(sc_obj.weather_issue)

        cmp = res["comparison_summary"]
        assert cmp["uncontrolled_cells"] > cmp["initial_affected_cells"], "Uncontrolled wind fire must actually grow!"
        assert cmp["uncontrolled_cells"] == int(s_unc.env.burned_or_burning_mask.sum())
        assert cmp["controlled_cells"] == int(s_ctrl.env.burned_or_burning_mask.sum())
        assert cmp["net_avoided_cells"] == cmp["uncontrolled_cells"] - cmp["controlled_cells"]
        assert cmp["water_used_l"] == sum(a.consumed for a in s_ctrl.units.values() if a.spec.action == WATER)
        assert cmp["retardant_used_l"] == sum(a.consumed for a in s_ctrl.units.values() if a.spec.action == RET)
        assert cmp["line_built_m"] == sum(a.consumed for a in s_ctrl.units.values() if a.spec.action == LINE) * 100
        assert cmp["intervention_count"] == len(s_ctrl.events)
        assert res["conservation"]["ok"] is True
        assert res["configuration"]["matched_branches"] is True
        assert res["configuration"]["learned_react_used_as_baseline"] is False
    finally:
        svc.close()


def test_resource_validation_rejects_invalid_without_silent_reposition() -> None:
    svc = InteractiveContainService(repo_root=REPO_ROOT, max_workers=1)
    try:
        loaded = svc.load_synthetic("inaccessible", "local")
        sref = loaded["scenario_ref"]
        # (32, 32) is on fire; (32, 36) is slope 55 deg (exceeds engine limit 20 deg); (35, 10) is water
        bad_fleet = FleetConfig(
            preset="custom",
            units=[
                UnitConfig(id="eng-fire", kind="engine", row=32, col=32),
                UnitConfig(id="eng-steep", kind="engine", row=32, col=36),
                UnitConfig(id="eng-water", kind="engine", row=35, col=10),
                UnitConfig(id="heli-ok", kind="helicopter", row=32, col=36),  # aerial allowed over steep/water
            ],
            depot=DepotReservesConfig(control_line=0, water=2000, retardant=0),
        )
        v = svc.validate_resources(sref, bad_fleet, "local")
        assert v["valid"] is False
        assert v["valid_units"] == 1
        assert v["invalid_units"] == 3
        by_id = {u["id"]: u for u in v["units"]}
        assert by_id["eng-fire"]["row"] == 32 and by_id["eng-fire"]["col"] == 32  # NOT repositioned!
        assert any("active fire" in msg.lower() for msg in by_id["eng-fire"]["issues"])
        assert any("slope" in msg.lower() for msg in by_id["eng-steep"]["issues"])
        assert any("water" in msg.lower() for msg in by_id["eng-water"]["issues"])
        assert by_id["heli-ok"]["valid"] is True

        # Starting run with invalid fleet must fail fast with ValueError
        with pytest.raises(ValueError, match="Invalid firefighting resource deployment"):
            svc.start_run(
                StartContainRunRequest(scenario_ref=sref, fleet=bad_fleet),
                "local",
            )
    finally:
        svc.close()


def test_canonical_specs_preserved_and_overrides_validated() -> None:
    assert set(SPECS.keys()) == {"hand_crew", "dozer", "engine", "helicopter", "air_tanker"}
    assert resolve_spec("engine", None) == SPECS["engine"]
    custom = resolve_spec("engine", AgentSpecOverrides(speed=5.5, capacity=4000, dose=1000))
    assert custom.speed == 5.5 and custom.capacity == 4000
    with pytest.raises(ValueError):
        resolve_spec("engine", AgentSpecOverrides(capacity=500, dose=1000))


def test_honest_infeasibility_exhaustion_and_none_baseline() -> None:
    svc = InteractiveContainService(repo_root=REPO_ROOT, max_workers=1)
    try:
        # 1. Infeasible fixture (blocked everywhere except (36, 28))
        inf = svc.load_synthetic("infeasible", "local")
        r_inf = svc.start_run(
            StartContainRunRequest(
                scenario_ref=inf["scenario_ref"],
                strategy="rolling",
                fleet=FleetConfig.model_validate(inf["default_fleet"]),
                planner=PlannerSettingsConfig(horizon_ticks=12),
            ),
            "local",
        )
        t0 = time.monotonic()
        while time.monotonic() - t0 < 20:
            if svc.get_run_status(r_inf["run_id"], "local")["status"] == "completed":
                break
            time.sleep(0.05)
        res_inf = svc.get_run_result(r_inf["run_id"], "local")
        assert res_inf["comparison_summary"]["controlled_contained"] is False
        assert res_inf["initial_feasibility"]["status"] in (
            "accessibility_constrained",
            "resource_constrained",
            "time_constrained",
            "no_feasible_plan_found_within_candidate_set",
        )
        assert res_inf["comparison_summary"]["net_avoided_area_km2"] == 0.0

        # 2. Exhaustion fixture (single engine, zero depot)
        exh = svc.load_synthetic("exhaustion", "local")
        exh_fleet = svc.auto_place(exh["scenario_ref"], {"preset": "custom", "counts": {"engine": 1}, "depot": {"control_line": 0, "water": 0, "retardant": 0}}, "local") if False else None
        from fireline.contain_interactive.schemas import AutoPlaceRequest
        ap = svc.auto_place(
            exh["scenario_ref"],
            AutoPlaceRequest(
                preset="custom",
                counts={"hand_crew": 0, "dozer": 0, "engine": 1, "helicopter": 0, "air_tanker": 0},
                depot=DepotReservesConfig(control_line=0, water=0, retardant=0),
            ),
            "local",
        )
        r_exh = svc.start_run(
            StartContainRunRequest(
                scenario_ref=exh["scenario_ref"],
                strategy="rolling",
                fleet=FleetConfig.model_validate(ap["fleet"]),
                planner=PlannerSettingsConfig(horizon_ticks=36),
            ),
            "local",
        )
        t0 = time.monotonic()
        while time.monotonic() - t0 < 20:
            if svc.get_run_status(r_exh["run_id"], "local")["status"] == "completed":
                break
            time.sleep(0.05)
        res_exh = svc.get_run_result(r_exh["run_id"], "local")
        assert res_exh["conservation"]["ok"] is True
        assert res_exh["comparison_summary"]["water_used_l"] <= 3000  # never exceeds onboard capacity with 0 depot!

        # 3. No-intervention baseline (`strategy="none"`)
        r_none = svc.start_run(
            StartContainRunRequest(
                scenario_ref=exh["scenario_ref"],
                strategy="none",
                planner=PlannerSettingsConfig(horizon_ticks=12),
            ),
            "local",
        )
        t0 = time.monotonic()
        while time.monotonic() - t0 < 20:
            if svc.get_run_status(r_none["run_id"], "local")["status"] == "completed":
                break
            time.sleep(0.05)
        res_none = svc.get_run_result(r_none["run_id"], "local")
        assert res_none["comparison_summary"]["net_avoided_area_km2"] == 0.0
        assert res_none["comparison_summary"]["intervention_count"] == 0
    finally:
        svc.close()


def test_api_handovers_kelly_satellite_historical_and_grouped_engine() -> None:
    """Full API contract check including ho-* and sho-* handovers, overlays, and WebSocket."""
    app = create_app(max_workers=2)
    with TestClient(app) as client:
        # 1. Capabilities
        cap = client.get("/api/v1/contain/interactive/capabilities")
        assert cap.status_code == 200
        cdata = cap.json()
        assert len(cdata["agent_types"]) == 5
        assert cdata["default_strategy"] == "rolling"
        assert "burnout" in cdata["unsupported_interventions"]

        # 2. Synthetic list & overlay PNG
        syn_list = client.get("/api/v1/contain/interactive/scenarios/synthetic").json()["items"]
        assert any(it["name"] == "wind" for it in syn_list)

        # 3. Historical incident -> REACT forecast -> ho-* handover -> CONTAIN import -> grouped run
        incs = client.get("/api/v1/react/historical/incidents?eligible_only=true&page_size=5").json()["items"]
        assert len(incs) >= 1
        inc_id = incs[0]["incident_id"]
        # Direct historical scenario load
        h_sc = client.post("/api/v1/contain/interactive/scenarios/historical", json={"incident_id": inc_id, "checkpoint_index": 0})
        assert h_sc.status_code == 200, h_sc.text
        hs_data = h_sc.json()
        assert hs_data["future_ground_truth_included"] is False
        assert hs_data["state_semantics"] == "observed_initial_state"
        assert hs_data["grid"]["crs"] == "EPSG:5070"
        # Static overlay PNG check
        ov_png = client.get(f"/api/v1/contain/interactive/scenarios/{hs_data['scenario_ref']}/overlay/initial_fire.png")
        assert ov_png.status_code == 200 and ov_png.content[:8] == b"\x89PNG\r\n\x1a\n"

        # Historical handover import (ho-*)
        hf = client.post(
            "/api/v1/react/historical/forecasts",
            json={"incident_id": inc_id, "checkpoint_index": 0, "max_horizon_hours": 12, "use_cache": True},
        )
        assert hf.status_code in (200, 202), hf.text
        fid = hf.json()["forecast_id"]
        for _ in range(120):
            fst = client.get(f"/api/v1/react/historical/forecasts/{fid}").json()
            if fst["status"] in ("completed", "failed"):
                break
            time.sleep(0.15)
        assert fst["status"] == "completed", fst
        ho = client.post(f"/api/v1/react/historical/forecasts/{fid}/contain-handover", json={"frame_index": 0})
        assert ho.status_code == 200, ho.text
        ho_id = ho.json()["handover_id"]
        assert ho_id.startswith("ho-")
        imp_ho = client.post("/api/v1/contain/interactive/scenarios/import-handover", json={"handover_id": ho_id})
        assert imp_ho.status_code == 200, imp_ho.text
        assert imp_ho.json()["future_ground_truth_included"] is False

        # Run matched grouped Rothermel containment on historical handover
        run_h = client.post(
            "/api/v1/contain/interactive/runs",
            json={
                "scenario_ref": imp_ho.json()["scenario_ref"],
                "strategy": "hungarian",
                "engine": "grouped",
                "fleet": imp_ho.json()["default_fleet"],
                "planner": {"horizon_ticks": 12, "interval_ticks": 6, "preview_ticks": 12},
            },
        )
        assert run_h.status_code == 202, run_h.text
        rid_h = run_h.json()["run_id"]
        st_h = _wait_run(client, rid_h)
        assert st_h["status"] == "completed", st_h
        cmp_h = client.get(f"/api/v1/contain/interactive/runs/{rid_h}/comparison").json()
        assert cmp_h["comparison_summary"]["uncontrolled_area_km2"] >= cmp_h["comparison_summary"]["initial_affected_area_km2"]

        # 4. Kelly Fire Satellite Replay -> sho-* handover -> CONTAIN import -> rolling run + WS + PNG overlays
        det = client.post(
            "/api/v1/react/satellite/detections",
            json={
                "bbox": [-123.884, 41.829, -123.807, 41.887],
                "requested_date": "2023-08-15",
                "scene_id": "S2B_10TDM_20230815_0_L2A",
                "offline_only": True,
                "sync": True,
            },
        )
        assert det.status_code in (200, 202), det.text
        det_job = det.json()
        det_id = det_job["detection_id"]
        det_res = client.get(f"/api/v1/react/satellite/detections/{det_id}/result").json()
        assert det_res["detection"]["total_fire_pixels"] > 0

        sf = client.post(
            "/api/v1/react/satellite/forecasts",
            json={
                "detection_id": det_id,
                "model_id": "logistic+guided_net",
                "horizon_hours": 48,
                "acknowledge_active_fire_proxy": True,
                "offline_only": True,
                "sync": True,
            },
        )
        assert sf.status_code in (200, 202), sf.text
        sf_id = sf.json()["forecast_id"]
        sho = client.post(f"/api/v1/react/satellite/forecasts/{sf_id}/contain-handover", json={"frame_index": 0})
        assert sho.status_code == 200, sho.text
        sho_id = sho.json()["handover_id"]
        assert sho_id.startswith("sho-")

        imp_sho = client.post("/api/v1/contain/interactive/scenarios/import-handover", json={"handover_id": sho_id})
        assert imp_sho.status_code == 200, imp_sho.text
        ks = imp_sho.json()
        assert ks["state_semantics"] == "active_fire_lower_bound_proxy"
        assert ks["future_ground_truth_included"] is False
        assert ks["grid"]["crs"].startswith("EPSG:")

        # Run rolling containment on Kelly Fire
        run_k = client.post(
            "/api/v1/contain/interactive/runs",
            json={
                "scenario_ref": ks["scenario_ref"],
                "strategy": "rolling",
                "engine": "aniso",
                "fleet": ks["default_fleet"],
                "planner": {"horizon_ticks": 36, "interval_ticks": 6, "preview_ticks": 18},
            },
        )
        assert run_k.status_code == 202, run_k.text
        rid_k = run_k.json()["run_id"]
        with client.websocket_connect(f"/api/v1/ws/contain/runs/{rid_k}") as ws:
            first_msg = ws.receive_json()
            assert first_msg["run_id"] == rid_k
            ws.send_json({"type": "ping"})
            hb = ws.receive_json()
            assert hb.get("event_type") in ("heartbeat", None) or "run_id" in hb
        st_k = _wait_run(client, rid_k)
        assert st_k["status"] == "completed", st_k

        # Exercise all logical endpoints
        for suffix in ("result", "frames", "frames/0", "frames/36", "agents", "interventions", "assignments", "resources", "comparison"):
            rr = client.get(f"/api/v1/contain/interactive/runs/{rid_k}/{suffix}")
            assert rr.status_code == 200, f"{suffix}: {rr.status_code} {rr.text}"
        for kind in ("uncontrolled", "controlled", "diff", "avoided"):
            png = client.get(f"/api/v1/contain/interactive/runs/{rid_k}/frames/36/overlay/{kind}.png")
            assert png.status_code == 200 and png.content[:8] == b"\x89PNG\r\n\x1a\n"
