"""Phase 10.8: Genuine historical PREVENT assessment probe over Kelly Fire BBOX (Aug 12-15, 2023)."""

from __future__ import annotations

import json
from pathlib import Path

from fireline.prevent_geospatial.pipeline import run_region_analysis
from fireline.prevent_geospatial.spec import compute_grid_geometry
from fireline.prevent_geospatial.weather_v3 import fetch_historical_and_forecast_weather


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    scenario = json.loads((repo / "fireline" / "react_satellite" / "default_scenario.json").read_text(encoding="utf-8"))
    bbox = list(scenario["bbox"])
    dates = ["2023-08-12", "2023-08-13", "2023-08-14", "2023-08-15"]
    out: dict = {
        "scenario_id": scenario["scenario_id"],
        "bbox": bbox,
        "satellite_acquisition_utc": scenario["acquisition_timestamp_utc"],
        "dates": {},
        "spinup_sensitivity_2023_08_14": {},
        "spinup_sensitivity_2023_08_13": {},
    }

    for d in dates:
        print(f"=== Running {d} (spinup=120d) ===", flush=True)
        res, _ = run_region_analysis(
            bbox,
            grid_size=64,
            horizon_hours=0,
            analysis_date=d,
            spinup_days=120,
            include_sentinel_context=True,
            include_legacy_relative=True,
        )
        veg = res["sources"].get("vegetation_context") or {}
        wx = res["weather_summary"]
        fwi = res["raw_fwi_indices"]
        out["dates"][d] = {
            "analysis_date_local": res["analysis_date_local"],
            "analysis_mode": res["analysis_mode"],
            "valid_time_utc": wx["observation_timestamp_utc"],
            "retrieved_utc": wx["retrieved_utc"],
            "day_data_origin": wx["day_data_origin"],
            "weather_native_resolution": res["resolution_metadata"]["weather_resolution"],
            "distinct_native_cells": res["resolution_metadata"]["distinct_native_weather_cells"],
            "spatial_mode": res["resolution_metadata"]["weather_spatial_mode"],
            "temp_c_mean": wx["temperature_c_mean"],
            "rh_pct_mean": wx["relative_humidity_pct_mean"],
            "wind_kmh_mean": wx["wind_speed_kmh_mean"],
            "wind_ms_mean": wx["wind_speed_ms_mean"],
            "wind_dir_deg_mean": wx["wind_dir_from_deg_mean"],
            "precip_24h_mm_mean": wx["precipitation_24h_mm_mean"],
            "vpd_kpa": wx["vpd_kpa"],
            "ffmc": fwi["ffmc"],
            "ffmc_class": fwi["ffmc_class"],
            "dmc": fwi["dmc"],
            "dmc_class": fwi["dmc_class"],
            "dc": fwi["dc"],
            "dc_class": fwi["dc_class"],
            "isi": fwi["isi"],
            "isi_class": fwi["isi_class"],
            "bui": fwi["bui"],
            "bui_class": fwi["bui_class"],
            "fwi": fwi["fwi"],
            "fwi_mean": fwi["fwi_mean"],
            "fwi_min": fwi["fwi_min"],
            "fwi_max": fwi["fwi_max"],
            "fwi_class_label": fwi["fwi_class_label"],
            "dfmc_pct": fwi["dfmc_pct"],
            "dsr": fwi["dsr"],
            "diag_afternoon_peak_fwi": fwi["diag_afternoon_peak_fwi"],
            "diag_afternoon_peak_tmax_c": fwi["diag_afternoon_peak_tmax_c"],
            "diag_afternoon_peak_rhmin_pct": fwi["diag_afternoon_peak_rhmin_pct"],
            "severity_class_counts": res["severity_class_counts"],
            "severity_class_areas_km2": res["severity_class_areas_km2"],
            "landscape_summary": res["landscape_summary"],
            "s2_veg_scene_id": veg.get("scene_id"),
            "s2_veg_datetime_utc": veg.get("datetime_utc"),
            "s2_veg_causal_cutoff": veg.get("causal_cutoff_utc"),
            "s2_veg_cloud_pct": veg.get("cloud_cover_pct"),
            "s2_ndvi_mean": veg.get("ndvi_mean"),
            "s2_ndmi_mean": veg.get("ndmi_mean"),
            "ignition_probability": res["ignition_probability"],
            "spinup_metadata": res["spinup_metadata"],
            "geometry": {
                "area_km2": res["geometry"]["area_km2"],
                "projected_crs": res["geometry"]["projected_crs"],
                "res_x_m": res["geometry"]["resolution_x_m"],
                "res_y_m": res["geometry"]["resolution_y_m"],
            },
            "recent_fwi_history": res["recent_fwi_history"],
            "timings_ms": res["timings_ms"],
        }
        print(
            json.dumps(
                {
                    "date": d,
                    "valid_utc": wx["observation_timestamp_utc"],
                    "T_c": wx["temperature_c_mean"],
                    "RH_pct": wx["relative_humidity_pct_mean"],
                    "W_kmh": wx["wind_speed_kmh_mean"],
                    "W_dir": wx["wind_dir_from_deg_mean"],
                    "R24_mm": wx["precipitation_24h_mm_mean"],
                    "FFMC": fwi["ffmc"],
                    "DMC": fwi["dmc"],
                    "DC": fwi["dc"],
                    "ISI": fwi["isi"],
                    "BUI": fwi["bui"],
                    "FWI": fwi["fwi"],
                    "cls": fwi["fwi_class_label"],
                    "peak_FWI": fwi["diag_afternoon_peak_fwi"],
                    "veg_scene": veg.get("scene_id"),
                    "veg_dt": veg.get("datetime_utc"),
                }
            ),
            flush=True,
        )

    geom = compute_grid_geometry(bbox, 64)
    for target in ("2023-08-14", "2023-08-13"):
        key = f"spinup_sensitivity_{target.replace('-', '_')}"
        for sp in (120, 180, 240, 365):
            wb = fetch_historical_and_forecast_weather(geom, spinup_days=sp, analysis_date=target)
            h0 = wb["cells"][0]["horizons"]["0"]
            s_start = wb["spinup_start_date"]
            miss = wb["cells"][0]["daily_stats"]["missing_days"]
            out[key][str(sp)] = {
                "spinup_start_date": s_start,
                "missing_days": miss,
                "ffmc": h0["ffmc"],
                "dmc": h0["dmc"],
                "dc": h0["dc"],
                "isi": h0["isi"],
                "bui": h0["bui"],
                "fwi": h0["fwi"],
                "distinct_cells": wb["distinct_native_cells"],
            }
            print(
                f"SPINUP {target} {sp}d (start {s_start}, miss={miss}): "
                f"FFMC={h0['ffmc']} DMC={h0['dmc']} DC={h0['dc']} ISI={h0['isi']} BUI={h0['bui']} FWI={h0['fwi']}",
                flush=True,
            )

    out_dir = repo / "reports" / "phase_10_8_unified_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "kelly_prefire_raw_results.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"SAVED {out_path}", flush=True)


if __name__ == "__main__":
    main()
