# Phase 10.2 — Offline Execution Report

- **Cache Implementation:** [`fireline/prevent_geospatial/cache.py`](../../fireline/prevent_geospatial/cache.py) stores compressed `.npz` + provenance `.json` under `artifacts/prevent_geospatial_cache/` keyed by SHA-256 of `(bbox_rounded, grid_size, data_sources_version, preprocessing_version, weather_bucket)`.
- **Atomic writes & bounded size:** Uses `.tmp_*` + `os.replace` and prunes beyond `64` entries.
- **Actual Offline Inference Verification:**
  - Direct pipeline (`offline_only=True, force_recompute_inference=True` on Mudumalai): `data_origin = "cached_real_data"`, `inference_origin = "newly_executed"`, **`54.0 ms` total** (`acquisition_ms = 0.0`, **`inference_ms = 7.6`**, `overlay_ms = 3.1`).
  - API offline cache miss on uncached BBOX `[78.0, 12.0, 78.06, 12.06]`: returns honest **`404 CACHE_MISS_OFFLINE`** (never fabricates data).
  - Browser Test E (`Offline Grid` basemap + `Offline cache only` checkbox): executed live PREVENT against cached real Mudumalai data, displaying badge **`Cached real data (newly executed)`** ([`07_risk_mudumalai_offline_cached_run.png`](screenshots/07_risk_mudumalai_offline_cached_run.png)).
- **Note on Satellite Tiles Offline:** Esri / OpenTopoMap / OSM tiles require internet; users switch to **`Offline Grid`** for zero-network local demos while retaining full cached raster overlays and cell inspection.
