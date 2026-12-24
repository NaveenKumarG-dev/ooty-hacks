# PREVENT Temporal Causality Verification (Phase 10.8)

## 1. Subtle Causality Defect Discovered & Fixed During Phase 10.8

During our Phase 10.8 code audit of `fireline/prevent_geospatial/`, we identified a **real temporal causality leak** in optional Sentinel-2 vegetation context loading:
- Previously, `fetch_sentinel2_veg_indices_optional(geom)` queried Element84 STAC sorted descending by `properties.datetime` with **no upper datetime cutoff** (`analysis_date` was not passed into it), and `make_static_v3_key(bbox, grid_size)` ignored `analysis_date`.
- On a historical `2023-08-14` Kelly Fire replay, that would have fetched a **post-fire** Sentinel-2 scene (`2026` imagery showing burned vegetation!).

### Fix Implemented (Zero Algorithm Changes)
1. **`fireline/prevent_geospatial/acquisition.py`:** Added optional `max_datetime_utc` enforcing `"datetime": f"../{cap_iso}"` on STAC queries plus a hard post-response guard rejecting any scene with `sdt > ref_dt`.
2. **`fireline/prevent_geospatial/cache.py`:** Extended `make_static_v3_key`, `save_static_v3_bundle`, `load_static_v3_bundle`, and `describe_cached_region` to isolate historical bundles by `analysis_date` (operational `analysis_date=None` keys remain 100% backward-compatible).
3. **`fireline/prevent_geospatial/pipeline.py`:** Passes `s2_cap = f"{analysis_date}T23:59:59Z"` whenever `analysis_date` is set.

## 2. Causality Checklist — Verified Evidence

| Check | Requirement | Result | Evidence |
|---|---|---|---|
| **Weather cutoff** | No post-assessment weather used | **PASS** | `weather_v3.py` sets `series_end = d0` when `is_historical=True`; disables `+24h..+96h` forecast horizons. |
| **Satellite overpass ordering** | Pre-fire assessment strictly precedes `2023-08-15T19:13:02Z` | **PASS** | `2023-08-14T20:00:00Z` = **`−23.22 h`**; `2023-08-15T20:00:00Z` (`+0.78 h` after overpass) flagged & excluded as default. |
| **Sentinel-2 NDVI/NDMI cutoff** | No post-date or post-fire imagery | **PASS** | `2023-08-12` used `S2A_10TDM_20230810` (`-48.8 h`); `2023-08-13` & `2023-08-14` used `S2A_10TDM_20230813` (`2023-08-13T19:22:58Z`). Monkeypatch test confirms post-cutoff scene rejected (`test_sentinel2_veg_rejects_post_cutoff_scene`). |
| **No fire-outcome inputs** | No `farea`, `fline`, `frp`, perimeters, or S2 active-fire masks | **PASS** | PREVENT acquires only ERA5 meteorology, Copernicus DEM GLO-30, ESA WorldCover 10 m, and causal optical NDVI/NDMI. |
| **No calibrated ignition probability claim** | `ignition_probability = null` | **PASS** | Verified in unit tests, API response, and live Chrome E2E (`Unavailable (null)`). |
| **Locked 2024 holdout** | Untouched | **PASS** | Never referenced or accessed. |
| **Retrospective reanalysis disclosure** | Do not equate ERA5 with historical operational forecast | **PASS** | UI header pill reads **`Retrospective ERA5`** and notice bar states *"not an archived operational forecast"*. |
