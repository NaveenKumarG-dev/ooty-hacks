"""Phase 7.1 Backend Benchmarks, OpenAPI Export, Postman Collection & Real Examples."""

from __future__ import annotations

import json
import time
import tracemalloc
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.app import create_app

OUT_DIR = Path("reports/phase_7_1")
HANDOVER_DIR = Path("integration/phase7_1")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    HANDOVER_DIR.mkdir(parents=True, exist_ok=True)
    (HANDOVER_DIR / "examples").mkdir(parents=True, exist_ok=True)

    app = create_app(max_workers=2, max_sessions=16, max_jobs=16)

    # 1. Export OpenAPI schema (exact live FastAPI specification)
    openapi = app.openapi()
    (HANDOVER_DIR / "openapi.json").write_text(json.dumps(openapi, indent=2), encoding="utf-8")

    # 2. Generate Postman v2.1 collection covering all key endpoints
    def pm_item(name: str, method: str, path: str, body: dict | None = None) -> dict:
        req: dict = {
            "method": method,
            "header": [{"key": "Content-Type", "value": "application/json"}],
            "url": {
                "raw": "{{baseUrl}}" + path,
                "host": ["{{baseUrl}}"],
                "path": [seg for seg in path.strip("/").split("/")],
            },
        }
        if body is not None:
            req["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2)}
        return {"name": name, "request": req}

    postman = {
        "info": {
            "name": "FIRELINE Backend API (Phase 7.1)",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": [
            {"key": "baseUrl", "value": "http://127.0.0.1:8000"},
            {"key": "session_id", "value": ""},
        ],
        "item": [
            pm_item("Health", "GET", "/api/v1/health"),
            pm_item("Capabilities", "GET", "/api/v1/capabilities"),
            pm_item("List Scenarios", "GET", "/api/v1/scenarios"),
            pm_item("PREVENT Analyze", "POST", "/api/v1/prevent/analyze", {"scenario_id": "firefighting_intervention", "include_factors": True}),
            pm_item("PREVENT Ignition Probability (501)", "POST", "/api/v1/prevent/ignition-probability"),
            pm_item("REACT Forecast (48h)", "POST", "/api/v1/react/forecast", {"scenario_id": "model_ar35846_2019", "max_horizon_hours": 48, "include_geojson_perimeters": True}),
            pm_item("Create Simulation", "POST", "/api/v1/simulations", {"scenario_id": "firefighting_intervention", "max_steps": 72}),
            pm_item("Start Simulation", "POST", "/api/v1/simulations/{{session_id}}/start"),
            pm_item("Step Simulation (+1)", "POST", "/api/v1/simulations/{{session_id}}/step", {"steps": 1}),
            pm_item("Pause Simulation", "POST", "/api/v1/simulations/{{session_id}}/pause"),
            pm_item("Resume Simulation", "POST", "/api/v1/simulations/{{session_id}}/resume"),
            pm_item("Simulation Layers", "GET", "/api/v1/simulations/{{session_id}}/layers"),
            pm_item("Simulation Resources", "GET", "/api/v1/simulations/{{session_id}}/resources"),
            pm_item("Simulation Compare", "GET", "/api/v1/simulations/compare?session_id={{session_id}}"),
            pm_item("Delete Simulation", "DELETE", "/api/v1/simulations/{{session_id}}"),
        ],
    }
    (HANDOVER_DIR / "fireline_phase7_1.postman_collection.json").write_text(
        json.dumps(postman, indent=2), encoding="utf-8"
    )

    # 3. Live HTTP latency & memory benchmarks against the actual frozen pipeline
    benchmarks: dict[str, dict] = {}
    with TestClient(app) as client:
        tracemalloc.start()

        def bench(name: str, fn, n: int = 5):
            _ = fn()  # warmup
            times = []
            last = None
            for _ in range(n):
                t0 = time.perf_counter()
                last = fn()
                times.append((time.perf_counter() - t0) * 1000.0)
            benchmarks[name] = {
                "n": n,
                "median_ms": round(float(np.median(times)), 2),
                "p95_ms": round(float(np.percentile(times, 95)), 2),
                "min_ms": round(float(np.min(times)), 2),
                "max_ms": round(float(np.max(times)), 2),
                "status": last.status_code if last is not None else None,
            }
            return last

        r_h = bench("GET /api/v1/health", lambda: client.get("/api/v1/health"), n=10)
        r_cap = bench("GET /api/v1/capabilities", lambda: client.get("/api/v1/capabilities"), n=5)
        r_prev = bench(
            "POST /api/v1/prevent/analyze",
            lambda: client.post("/api/v1/prevent/analyze", json={"scenario_id": "firefighting_intervention", "include_factors": True}),
            n=5,
        )
        r_fc = bench(
            "POST /api/v1/react/forecast (48h+geojson)",
            lambda: client.post("/api/v1/react/forecast", json={"scenario_id": "model_ar35846_2019", "max_horizon_hours": 48, "include_geojson_perimeters": True}),
            n=3,
        )

        # Simulation create + step + compare
        cr = client.post("/api/v1/simulations", json={"scenario_id": "firefighting_intervention", "max_steps": 12})
        sid = cr.json()["session_id"]
        client.post(f"/api/v1/simulations/{sid}/start")
        bench("POST /api/v1/simulations/{sid}/step (1 tick)", lambda: client.post(f"/api/v1/simulations/{sid}/step", json={"steps": 1}), n=5)
        r_cmp = bench("GET /api/v1/simulations/compare", lambda: client.get(f"/api/v1/simulations/compare?session_id={sid}"), n=5)
        client.delete(f"/api/v1/simulations/{sid}")

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # Save real inference-generated JSON examples
        (HANDOVER_DIR / "examples" / "health.json").write_text(json.dumps(r_h.json(), indent=2), encoding="utf-8")
        (HANDOVER_DIR / "examples" / "capabilities.json").write_text(json.dumps(r_cap.json(), indent=2), encoding="utf-8")
        (HANDOVER_DIR / "examples" / "prevent_analyze.json").write_text(json.dumps(r_prev.json()), encoding="utf-8")
        (HANDOVER_DIR / "examples" / "react_forecast_48h.json").write_text(json.dumps(r_fc.json()), encoding="utf-8")
        (HANDOVER_DIR / "examples" / "simulation_compare.json").write_text(json.dumps(r_cmp.json(), indent=2), encoding="utf-8")

    summary = {
        "openapi_paths": len(openapi.get("paths", {})),
        "postman_items": len(postman["item"]),
        "peak_python_mb_during_bench": round(peak_bytes / (1024 * 1024), 2),
        "benchmarks": benchmarks,
    }
    (OUT_DIR / "benchmarks.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
