# Phase 10.2.2 — Backend Integration Report

**Files updated:** [`spec.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/spec.py), [`cache.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cache.py), [`pipeline.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/pipeline.py), [`api.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/api.py), [`acquisition.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/acquisition.py)  
**New modules:** [`cffdrs.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cffdrs.py), [`weather_v3.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/weather_v3.py), [`landscape.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/landscape.py)  
**Untouched:** `backend/app.py`, `fireline/predictive/prevent.py`, `REACT`, `CONTAIN`, `BLACKOUT`.

---

## 1. API Contract (Additive Router `/api/v1/prevent/region/*`)

| Route | Method | Key v3 Fields Returned |
|---|---|---|
| `/api/v1/prevent/region/default` | `GET` | `model_id: "cffdrs_fwi_v3"`, `legacy_model_id: "within_grid_rank_v1"`, `classification_spec: "effis_gwis_harmonized_2021_6class"`, `classification_breakpoints`, `fwi_legend`, `supported_horizons_hours: [0,24,48,72,96]`, `default_spinup_days: 120`, `ignition_probability: null`, `ignition_probability_message`, `cache`, `feature_compatibility` |
| `/api/v1/prevent/region/validate` | `POST` | Projected UTM metric geometry, tile IDs, resolution warnings, v3/legacy cache status |
| `/api/v1/prevent/region/analyze` | `POST` | Accepts `bbox`, `grid_size`, **`horizon_hours`**, **`analysis_date`**, **`spinup_days` (`15–365`)**, `include_sentinel_context`, `include_legacy_relative`, `force_recompute_inference`, `offline_only`, `sync`. Rejects unsupported horizons/invalid BBOX with HTTP `422`; uncached offline requests return HTTP `404`. |
| `/api/v1/prevent/region/jobs/{job_id}` | `GET` | Progress stages (`validating → acquiring_terrain → acquiring_landcover → acquiring_vegetation → acquiring_weather → executing_cffdrs → building_overlay → succeeded/failed`) |
| `/api/v1/prevent/region/results/{analysis_id}` | `GET` | Full structured result (`raw_fwi_indices`, `severity_class_counts`, `severity_class_areas_km2`, `legacy_relative_counts`, `landscape_summary`, `resolution_metadata`, `spinup_metadata`, `weather_summary`, `sources`, `warnings`, `limitations`, `ignition_probability: null`, `is_stale_forecast`, `cells`) |
| `/api/v1/prevent/region/results/{analysis_id}/layers` | `GET` | Pixel-exact RGBA PNG data URLs (`fwi_danger` default, `ffmc`, `drought_dc`, `isi`, `veg_moisture_ndmi`, `landscape`, `legacy_relative`, plus `elevation`, `slope`, `land_cover`, `ndvi`), exact `bounds_wgs84`, per-layer `resolution_tag` & `legend` |

## 2. Explicit Model & Ignition Identifiers

- Primary `model_id` is **`cffdrs_fwi_v3`** (never silently reuses `within_grid_rank_v1`).
- Optional preserved legacy layer explicitly records `legacy_model_id: "within_grid_rank_v1"`.
- `ignition_probability: null`, `ignition_probability_availability: "unavailable"`, `ignition_probability_message: "Calibrated ignition probability is not available for this region."`.
- Schema preserves additive extension points for a future validated regional ignition head without changing existing keys.

## 3. Verification

- Tested via `TestClient` in [`test_prevent_v3_cffdrs.py`](file:///d:/ooty-hacks/tests/test_prevent_v3_cffdrs.py) and [`test_prevent_geospatial.py`](file:///d:/ooty-hacks/tests/test_prevent_geospatial.py): **`15 / 15` passed** (including real cached v3 Mudumalai offline execution & PNG magic-header check).
- Full repo regression suite: **`298 / 298` passed**.

**Verdict: `GO`**
