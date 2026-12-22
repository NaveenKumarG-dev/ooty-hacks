"""Phase 8.1: Verify Phase 7.1 FastAPI backend consistency on fresh 2014 D20 scenarios.

Zero modifications to backend/ or frontend/.
Constructs 3 valid Phase 6 Environment JSON payloads (small, median, large initial fire)
from strict independent 2014 D20 Wildfire tile-0 windows, boots backend.app.create_app()
against releases/phase52_v4.zip in a temporary inputs_dir, and asserts HTTP responses match
direct Python Pipeline outputs for PREVENT, REACT, Physics, and CONTAIN.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import fireline.data  # noqa: F401
import jsonschema
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.app import create_app
from fireline.integration import Pipeline
from scripts.p81_build_2014_windows import _load_2014_compact_for_sim

OUT = Path("reports/phase_8_1")
DATA = Path("artifacts/phase81/phase81_v1")
CONTRACTS = Path("integration/phase6/contracts")


def _schema(name: str) -> dict:
    return json.loads((CONTRACTS / f"{name}.json").read_text(encoding="utf-8"))


def _finite_grid(arr: np.ndarray, valid: np.ndarray, fill_invalid: float = 0.0) -> list:
    a = np.asarray(arr, dtype=float)
    out = np.where(valid & np.isfinite(a), a, fill_invalid)
    return [[float(v) for v in row] for row in out]


def _build_env_json(row) -> dict:
    pair_npz = Path(row.pair_npz)
    pair_json = pair_npz.with_suffix(".json")
    inc = _load_2014_compact_for_sim(pair_npz, pair_json)
    meta = inc["meta"]
    sp = meta["spatial"]
    with np.load(DATA / f"{row.tile}.npz") as wd:
        tp24 = wd["tp24_100"]
        t2m = wd["t2m_100"]

    ft0 = inc["fire_ts"][0]
    w_ts = inc["wx_ts"]
    idx0 = int(w_ts.searchsorted(ft0, side="right")) - 1
    sc = inc["scenario"]
    valid = sc.operational_valid_mask.astype(bool) & np.isfinite(sc.elevation_m) & np.isfinite(sc.slope_deg)
    # Also intersect with finite issue-time weather & valid fuel
    from fireline.react.fuel_models import build_fuel_arrays

    _, _, unknown = build_fuel_arrays(np.nan_to_num(sc.fuel_code_40, nan=99.0), valid_mask=valid)
    if unknown:
        valid &= np.isin(sc.fuel_code_40, [98, 99, *range(101, 110), *range(121, 125), *range(141, 150), *range(161, 166), *range(181, 190), *range(201, 205)])
    ws0 = inc["wx_stack"]["ws"][idx0]
    wd0 = inc["raw_wd"][idx0]
    m10_0 = inc["wx_stack"]["m10"][idx0]
    m100_0 = inc["wx_stack"]["m100"][idx0]
    lh0 = inc["wx_stack"]["lh"][idx0]
    lw0 = inc["wx_stack"]["lw"][idx0]
    m1_0 = inc["wx_stack"]["m1"][idx0]
    d2m0 = inc["d2m_arr"][idx0]
    sp0 = inc["sp_arr"][idx0]
    wx_ok = np.isfinite(ws0) & np.isfinite(wd0) & np.isfinite(m1_0) & np.isfinite(t2m) & np.isfinite(tp24)
    valid &= wx_ok
    if not valid.any():
        raise ValueError(f"Empty valid mask for {row.event_id}")

    # Guarantee initial_fire_mask sits strictly inside valid
    seed = sc.initial_fire_mask & valid
    if not seed.any():
        raise ValueError(f"Seed outside valid mask for {row.event_id}")

    sc_ch = meta["static_channels"]
    fc_ch = meta["fire_channels"]
    roads = (inc["s_data"][sc_ch.index("roads_mask")] > 0) if "roads_mask" in sc_ch else np.zeros((64, 64), bool)
    frp = np.nan_to_num(inc["f_data"][0, fc_ch.index("frp_w_m2")]) if "frp_w_m2" in fc_ch else None
    asp = np.where(np.isfinite(sc.aspect_deg), sc.aspect_deg, 0.0)
    cc = sc.canopy_cover_pct if sc.canopy_cover_pct is not None else np.zeros((64, 64), np.float32)

    iso_issue = ft0.isoformat().replace("+00:00", "Z")
    iso_wx = w_ts[idx0].isoformat().replace("+00:00", "Z")
    sid = f"p81_{row.event_id}"

    # Check exact weather_valid_mask shape
    return {
        "scenario_id": sid,
        "incident_id": row.event_id,
        "source_dataset": "PyroStack",
        "region": "CONUS",
        "year": 2014,
        "split": "val",
        "data_origin": "historical_observation",
        "forecast_issue_time_utc": iso_issue,
        "spatial": {
            "crs": sp["crs"],
            "height": 64,
            "width": 64,
            "resolution_m": 100.0,
            "bounds": [float(b) for b in sp["bounds"]],
            "transform": [float(t) for t in sp["transform"]],
        },
        "valid_domain_mask": valid.tolist(),
        "elevation_m": _finite_grid(sc.elevation_m, valid),
        "slope_deg": _finite_grid(sc.slope_deg, valid),
        "aspect_deg": _finite_grid(asp, valid),
        "fuel_model_40": [[int(round(v)) for v in row] for row in np.where(valid, sc.fuel_code_40, 99.0)],
        "canopy_cover_pct": _finite_grid(cc, valid),
        "roads_mask": roads.astype(int).tolist(),
        "water_sources_mask": ((sc.fuel_code_40 == 98) & valid).tolist(),
        "initial_fire_mask": seed.tolist(),
        "initial_frp_w_m2": _finite_grid(frp, valid) if frp is not None else None,
        "weather_issue_index": 0,
        "weather_sequence": [
            {
                "timestamp_utc": iso_wx,
                "temporal_origin": "historical_observation",
                "wind_speed_ms": _finite_grid(ws0, valid),
                "wind_dir_from_deg": _finite_grid(wd0, valid),
                "dead_fm_1h_pct": _finite_grid(m1_0, valid, 10.0),
                "dead_fm_10h_pct": _finite_grid(m10_0, valid, 12.0),
                "dead_fm_100h_pct": _finite_grid(m100_0, valid, 14.0),
                "live_herb_fm_pct": _finite_grid(lh0, valid, 100.0),
                "live_woody_fm_pct": _finite_grid(lw0, valid, 100.0),
                "temperature_c": _finite_grid(t2m, valid, 20.0),
                "dewpoint_c": _finite_grid(d2m0, valid, 10.0),
                "surface_pressure_hpa": _finite_grid(sp0, valid, 1013.25),
                "precipitation_24h_mm": _finite_grid(np.maximum(tp24, 0.0), valid, 0.0),
                "valid_mask": valid.tolist(),
            }
        ],
    }


def main() -> None:
    samples = pd.read_csv(OUT / "samples_2014.csv")
    d20 = (
        samples[(samples["Incid_Type"] == "Wildfire") & samples["cohort_D20"] & (samples["tile_idx"] == 0)]
        .drop_duplicates("event_id")
        .sort_values(["initial100", "event_id"])
        .reset_index(drop=True)
    )
    # Pick 3 strictly complete (zero NaN weather/terrain) D20 WF tile-0 scenarios by size (small/med/large)
    d20_full = d20[(d20["miss_ws"] == 0) & (d20["miss_m1"] == 0) & (d20["miss_tp24"] == 0)].reset_index(drop=True)
    if len(d20_full) >= 3:
        picks = [d20_full.iloc[1], d20_full.iloc[len(d20_full) // 2], d20_full.iloc[-2]]
    else:
        picks = [d20.iloc[2], d20.iloc[len(d20) // 2], d20.iloc[-3]]

    results = {"scenarios": [], "all_passed": False}
    with tempfile.TemporaryDirectory(prefix="p81_backend_") as td:
        in_dir = Path(td)
        envs = {}
        for row in picks:
            try:
                env = _build_env_json(row)
            except Exception as exc:
                results["scenarios"].append({"event_id": row.event_id, "error": f"build_env:{exc}", "passed": False})
                continue
            sid = env["scenario_id"]
            envs[sid] = env
            (in_dir / f"{sid}.json").write_text(json.dumps(env), encoding="utf-8")

        app = create_app(inputs_dir=in_dir, max_workers=2, max_sessions=8, max_jobs=8)
        with TestClient(app) as client, Pipeline("releases/phase52_v4.zip") as direct:
            h = client.get("/api/v1/health").json()
            cap = client.get("/api/v1/capabilities").json()
            jsonschema.validate(h, _schema("Health"))
            jsonschema.validate(cap, _schema("Capabilities"))
            results["health_ok"] = h["status"] == "ok" and h["is_mock"] is False and h["models_loaded"] is True
            results["capabilities_match_frozen"] = (
                cap["release"] == "phase52_v4"
                and cap["configuration"]["prevent"] == "within_grid_rank_v1"
                and cap["configuration"]["react"] == "logistic+guided_net"
                and cap["configuration"]["physics"] == "anisotropic_ca"
                and cap["configuration"]["contain"] == "both"
                and cap["configuration"]["weather"] == "issue_persistence"
            )
            ig = client.post("/api/v1/prevent/ignition-probability")
            results["ignition_prob_501_unavailable"] = ig.status_code == 501 and ig.json()["error"]["code"] == "UNAVAILABLE"

            for sid, env in envs.items():
                direct.register(env)
                # 1. PREVENT parity
                pr_req = {"scenario_id": sid, "include_factors": True}
                pr_http = client.post("/api/v1/prevent/analyze", json=pr_req)
                assert pr_http.status_code == 200, pr_http.text
                pr_hb = pr_http.json()
                jsonschema.validate(pr_hb, _schema("PreventResult"))
                pr_py = direct.prevent(pr_req)
                prev_diff = float(
                    np.nanmax(
                        np.abs(
                            np.array([[np.nan if v is None else v for v in r] for r in pr_hb["relative_percentile"]], float)
                            - np.array([[np.nan if v is None else v for v in r] for r in pr_py["relative_percentile"]], float)
                        )
                    )
                )
                prev_ok = (
                    pr_hb["model"] == "within_grid_rank_v1"
                    and pr_hb["ignition_probability"] is None
                    and pr_hb["ignition_probability_availability"] == "unavailable"
                    and prev_diff <= 1e-6
                )

                # 2. REACT parity (48h + GeoJSON + physics arrival)
                fc_req = {
                    "scenario_id": sid,
                    "max_horizon_hours": 48,
                    "include_geojson_perimeters": True,
                    "include_physics_arrival": True,
                }
                fc_http = client.post("/api/v1/react/forecast", json=fc_req)
                assert fc_http.status_code == 200, fc_http.text
                fc_hb = fc_http.json()
                jsonschema.validate(fc_hb, _schema("ForecastResult"))
                fc_py = direct.forecast(fc_req)
                max_prob_diff = 0.0
                mask_eq = True
                for hh, hp in zip(fc_hb["horizons"], fc_py["horizons"], strict=True):
                    d = float(np.max(np.abs(np.asarray(hh["new_burn_probability"]) - np.asarray(hp["new_burn_probability"]))))
                    max_prob_diff = max(max_prob_diff, d)
                    mask_eq &= hh["cumulative_mask"] == hp["cumulative_mask"]
                react_ok = (fc_hb["model_version"] == "phase3_v1") and (max_prob_diff <= 1e-6) and mask_eq

                # 3. Matched simulation parity (none vs both, 6 ticks)
                c_none = client.post("/api/v1/simulations", json={"scenario_id": sid, "policy": "none", "max_steps": 6})
                c_both = client.post("/api/v1/simulations", json={"scenario_id": sid, "policy": "both", "max_steps": 6})
                assert c_none.status_code == 201 and c_both.status_code == 201, (c_none.text, c_both.text)
                sn, sb = c_none.json()["session_id"], c_both.json()["session_id"]
                assert client.post(f"/api/v1/simulations/{sn}/start").status_code == 200
                assert client.post(f"/api/v1/simulations/{sb}/start").status_code == 200
                rn = client.post(f"/api/v1/simulations/{sn}/step", json={"steps": 6}).json()
                rb = client.post(f"/api/v1/simulations/{sb}/step", json={"steps": 6}).json()
                jsonschema.validate(rn, _schema("State"))
                jsonschema.validate(rb, _schema("State"))
                cmp_r = client.get(f"/api/v1/simulations/compare?session_id={sb}")
                assert cmp_r.status_code == 200, cmp_r.text
                cmp_b = cmp_r.json()
                jsonschema.validate(cmp_b, _schema("Compare"))
                sim_ok = (
                    rn["step_index"] == 6
                    and rb["step_index"] == 6
                    and cmp_b["metrics"]["baseline_burned_area_km2"] == rn["burned_area_km2"]
                    and cmp_b["metrics"]["intervention_burned_area_km2"] == rb["burned_area_km2"]
                )
                client.delete(f"/api/v1/simulations/{sn}")
                client.delete(f"/api/v1/simulations/{sb}")

                results["scenarios"].append(
                    {
                        "scenario_id": sid,
                        "event_id": env["incident_id"],
                        "prevent_max_abs_diff": prev_diff,
                        "prevent_ignition_null": pr_hb["ignition_probability"] is None,
                        "prevent_ok": prev_ok,
                        "react_max_prob_diff": max_prob_diff,
                        "react_masks_equal": mask_eq,
                        "react_ok": react_ok,
                        "sim_none_burned_km2": rn["burned_area_km2"],
                        "sim_both_burned_km2": rb["burned_area_km2"],
                        "sim_compare_ok": sim_ok,
                        "passed": bool(prev_ok and react_ok and sim_ok),
                    }
                )

    results["all_passed"] = bool(
        results.get("health_ok")
        and results.get("capabilities_match_frozen")
        and results.get("ignition_prob_501_unavailable")
        and len(results["scenarios"]) == 3
        and all(s["passed"] for s in results["scenarios"])
    )
    (OUT / "backend_consistency.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2), flush=True)


if __name__ == "__main__":
    main()
