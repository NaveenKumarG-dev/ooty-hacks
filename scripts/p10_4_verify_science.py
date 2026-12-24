"""Phase 10.4 scientific benchmark, constraint verification, offline check, and manifest audit."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import create_app
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import LINE, RET, WATER
from fireline.contain_interactive.resources import validate_fleet_on_terrain
from fireline.contain_interactive.schemas import AutoPlaceRequest, DepotReservesConfig, FleetConfig, PlannerSettingsConfig, StartContainRunRequest
from fireline.contain_interactive.service import InteractiveContainService
from fireline.predictive.inputs import engines
from fireline.react.environment import WildfireSimEnv

OUT = ROOT / "reports/phase_10_4"
OUT.mkdir(parents=True, exist_ok=True)


def wait_run(client: TestClient, run_id: str, timeout: float = 60.0) -> dict:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        st = client.get(f"/api/v1/contain/interactive/runs/{run_id}/status").json()
        if st["status"] in ("completed", "failed", "cancelled"):
            return st
        time.sleep(0.05)
    raise TimeoutError(run_id)


def run_case(client: TestClient, label: str, sref: str, fleet: dict, strategy: str = "rolling", engine: str = "aniso", horizon_ticks: int = 72) -> dict:
    t0 = time.perf_counter()
    resp = client.post(
        "/api/v1/contain/interactive/runs",
        json={
            "scenario_ref": sref,
            "strategy": strategy,
            "engine": engine,
            "seed": 2026,
            "fleet": fleet,
            "planner": {"horizon_ticks": horizon_ticks, "interval_ticks": 6, "preview_ticks": 18, "dispatch_budget_ticks": 220},
        },
    )
    assert resp.status_code == 202, f"{label}: {resp.status_code} {resp.text}"
    rid = resp.json()["run_id"]
    st = wait_run(client, rid)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    assert st["status"] == "completed", f"{label} failed: {st}"
    res = client.get(f"/api/v1/contain/interactive/runs/{rid}/result").json()
    c = res["comparison_summary"]
    return {
        "case": label,
        "source_type": res["scenario_summary"]["source_type"],
        "state_semantics": res["scenario_summary"]["state_semantics"],
        "engine": engine,
        "strategy": strategy,
        "horizon_h": round(horizon_ticks / 6.0, 2),
        "initial_km2": c["initial_affected_area_km2"],
        "uncontrolled_km2": c["uncontrolled_area_km2"],
        "controlled_km2": c["controlled_area_km2"],
        "uncontrolled_new_km2": c["uncontrolled_new_growth_km2"],
        "controlled_new_km2": c["controlled_new_growth_km2"],
        "net_avoided_km2": c["net_avoided_area_km2"],
        "new_growth_reduction_pct": c["new_growth_reduction_pct"],
        "spatially_avoided_km2": c["spatially_avoided_area_km2"],
        "spatially_worse_km2": c["spatially_worse_area_km2"],
        "interventions": c["intervention_count"],
        "aborted_tasks": c["aborted_task_count"],
        "violations": c["constraint_violations"],
        "contained": c["controlled_contained"],
        "boundary_crossed": c["controlled_boundary_crossed"],
        "conservation_ok": res["conservation"]["ok"],
        "water_l": c["water_used_l"],
        "retardant_l": c["retardant_used_l"],
        "line_m": c["line_built_m"],
        "travel_km": c["total_travel_km"],
        "initial_feasibility": res["initial_feasibility"]["status"],
        "final_feasibility": res["final_feasibility"]["status"],
        "timings_ms": res["timings_ms"],
        "wall_ms": round(wall_ms, 1),
    }


def main() -> None:
    app = create_app(max_workers=2)
    rows: list[dict] = []
    timings_pipeline: dict[str, float] = {}

    with TestClient(app) as client:
        # 1. Kelly Fire offline satellite replay -> detection -> forecast -> sho-* handover
        t_det0 = time.perf_counter()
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
        assert det.status_code == 200, det.text
        det_j = det.json()
        timings_pipeline["kelly_offline_detect_ms"] = round((time.perf_counter() - t_det0) * 1000.0, 1)
        det_res = client.get(f"/api/v1/react/satellite/detections/{det_j['detection_id']}/result").json()

        t_fc0 = time.perf_counter()
        sf = client.post(
            "/api/v1/react/satellite/forecasts",
            json={
                "detection_id": det_j["detection_id"],
                "model_id": "logistic+guided_net",
                "horizon_hours": 48,
                "acknowledge_active_fire_proxy": True,
                "offline_only": True,
                "sync": True,
            },
        )
        assert sf.status_code == 200, sf.text
        sf_j = sf.json()
        timings_pipeline["kelly_offline_forecast_48h_ms"] = round((time.perf_counter() - t_fc0) * 1000.0, 1)
        sf_res = client.get(f"/api/v1/react/satellite/forecasts/{sf_j['forecast_id']}/result").json()

        t_ho0 = time.perf_counter()
        sho = client.post(f"/api/v1/react/satellite/forecasts/{sf_j['forecast_id']}/contain-handover", json={"frame_index": 0}).json()
        imp_k = client.post("/api/v1/contain/interactive/scenarios/import-handover", json={"handover_id": sho["handover_id"]}).json()
        timings_pipeline["kelly_handover_import_ms"] = round((time.perf_counter() - t_ho0) * 1000.0, 1)
        k_ref = imp_k["scenario_ref"]

        # Presets on Kelly Fire (matched 12 h horizon)
        for preset in ("no_intervention", "limited", "standard", "expanded"):
            ap = client.post(f"/api/v1/contain/interactive/scenarios/{k_ref}/resources/auto-place", json={"preset": preset}).json()
            strat = "none" if preset == "no_intervention" else "rolling"
            rows.append(run_case(client, f"kelly_{preset}", k_ref, ap["fleet"], strategy=strat, engine="aniso", horizon_ticks=72))

        # Strategy comparison on Kelly Fire standard fleet (12 h)
        std_k = client.post(f"/api/v1/contain/interactive/scenarios/{k_ref}/resources/auto-place", json={"preset": "standard"}).json()["fleet"]
        rows.append(run_case(client, "kelly_standard_hungarian", k_ref, std_k, strategy="hungarian", engine="aniso", horizon_ticks=72))
        rows.append(run_case(client, "kelly_standard_grouped_rothermel", k_ref, std_k, strategy="rolling", engine="grouped", horizon_ticks=72))

        # 2. Eligible historical incident (PyroStack) -> direct load + ho-* handover
        hist_items = client.get("/api/v1/react/historical/incidents?eligible_only=true&showcase_only=true&page_size=5").json()["items"]
        h_id = hist_items[0]["incident_id"] if hist_items else "CA4186612267020190905"
        h_sc = client.post("/api/v1/contain/interactive/scenarios/historical", json={"incident_id": h_id, "checkpoint_index": 0}).json()
        rows.append(run_case(client, f"hist_{h_id}_standard", h_sc["scenario_ref"], h_sc["default_fleet"], strategy="rolling", engine="aniso", horizon_ticks=72))

        # 3. Synthetic diagnostic controls (12 h)
        for syn in ("wind", "slow", "limited", "exhaustion", "inaccessible", "infeasible", "boundary", "clusters"):
            sc = client.post("/api/v1/contain/interactive/scenarios/synthetic", json={"name": syn}).json()
            if syn == "exhaustion":
                fl = client.post(
                    f"/api/v1/contain/interactive/scenarios/{sc['scenario_ref']}/resources/auto-place",
                    json={"preset": "custom", "counts": {"hand_crew": 0, "dozer": 0, "engine": 1, "helicopter": 0, "air_tanker": 0}, "depot": {"control_line": 0, "water": 0, "retardant": 0}},
                ).json()["fleet"]
            elif syn == "limited":
                fl = client.post(
                    f"/api/v1/contain/interactive/scenarios/{sc['scenario_ref']}/resources/auto-place",
                    json={"preset": "limited"},
                ).json()["fleet"]
            else:
                fl = sc["default_fleet"]
            rows.append(run_case(client, f"synth_{syn}", sc["scenario_ref"], fl, strategy="rolling", engine="aniso", horizon_ticks=72))

        # 4. Protected artifact hashes check
        det_manifest = json.loads((ROOT / "fireline/detection/manifests/pyro_guard_react_stage1_v1_1.json").read_text(encoding="utf-8"))
        artifact_checks = {}
        # Check releases/phase52_v4.zip & blackout submission unchanged
        for rel in [
            "releases/phase52_v4.zip",
            "reports/phase_3/training.json",
            "outputs/blackout_submission.csv",
        ]:
            p = ROOT / rel
            if p.is_file():
                artifact_checks[rel] = {
                    "exists": True,
                    "bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                }
        for name, info in det_manifest.get("artifacts", {}).items():
            if isinstance(info, dict) and info.get("path") and info.get("sha256"):
                p = Path(info["path"])
                if not p.is_absolute():
                    p = ROOT / p
                if p.is_file():
                    actual = hashlib.sha256(p.read_bytes()).hexdigest()
                    artifact_checks[f"detection:{name}"] = {
                        "exists": True,
                        "expected_sha256": info["sha256"],
                        "actual_sha256": actual,
                        "match": actual.lower() == str(info["sha256"]).lower(),
                    }

        payload = {
            "kelly_live_detection": {
                "scene_id": "S2B_10TDM_20230815_0_L2A",
                "total_fire_pixels": det_res["detection"]["total_fire_pixels"],
                "nominal_area_ha": round(det_res["detection"]["total_fire_pixels"] * 0.04, 2),
                "model_id": det_res["detection"].get("model_id"),
            },
            "kelly_live_forecast_48h": {
                "model_id": sf_res.get("model_id"),
                "frames": sf_res.get("frames", []),
            },
            "pipeline_timings_ms": timings_pipeline,
            "scenarios": rows,
            "artifact_integrity": artifact_checks,
        }
        (OUT / "science_verification_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps({"timings": timings_pipeline, "num_scenarios": len(rows), "kelly_px": det_res["detection"]["total_fire_pixels"], "all_conserved": all(r["conservation_ok"] for r in rows)}, indent=2))
        for r in rows:
            print(f"{r['case']:34s} init={r['initial_km2']:.2f} unc={r['uncontrolled_km2']:.2f} ctrl={r['controlled_km2']:.2f} avoid={r['net_avoided_km2']:+.2f} red={r['new_growth_reduction_pct']} int={r['interventions']} feas={r['initial_feasibility']} cons={r['conservation_ok']} ms={r['wall_ms']}")


if __name__ == "__main__":
    main()
