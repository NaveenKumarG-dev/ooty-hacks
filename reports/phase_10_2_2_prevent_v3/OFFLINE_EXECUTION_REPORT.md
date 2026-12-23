# Phase 10.2.2 — Offline Execution & Cache Isolation Report

**Module:** [`fireline/prevent_geospatial/cache.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cache.py)  
**Cache directory:** `artifacts/prevent_geospatial_cache/` *(pre-existing dirty v1 `env_*` files left strictly untouched)*.

---

## 1. Dual-Layer v3 Cache Architecture

| Layer | Key Format | Stored Contents | Freshness Policy |
|---|---|---|---|
| **Static terrain + land cover + S2** | `static_v3_<sha256[:20]>.{npz,json}` | DEM `elevation_m`, `slope_deg`, `aspect_deg`, `worldcover_class`, `fuel_model_40_provisional`, `ndvi`, `ndmi`, masks & provenance | Spatial-only (`bbox`, `grid_size`, versions) |
| **Historical + forecast weather** | `wx_v3_<sha256[:20]>.json` | Raw 120+ day `daily_inputs` (12:00 LST), per-horizon CFFDRS indices, snapped coords, merge/gap stats, `retrieved_utc`, `mode` | Historical: immutable. Operational: `3 h` live TTL; **`> 6 h` flagged `is_stale_forecast = true`**! |

---

## 2. Offline Recomputation & Provenance Integrity

- When `offline_only=True` (or `force_recompute_inference=True` or cache hit), `pipeline.py` passes `force_recompute_cffdrs=True` to `map_weather_cells_to_grid()`, **genuinely recomputing all 6 CFFDRS indices from the stored raw daily `daily_inputs` locally with zero outbound HTTP calls**.
- Strict origin labels distinguish:
  - `data_origin`: `"live_acquired"` vs `"cached_real_data"` (`static_origin` and `weather_origin` reported separately)
  - `analysis_mode`: `"operational_forecast"` vs `"historical_reanalysis"`
  - `inference_origin`: `"newly_executed"` (`recomputed_cffdrs_from_raw: true`)
  - `is_stale_forecast` & `weather_cache_age_hours`: prevents stale cached forecasts from masquerading as current forecasts.
- Cache key isolation verified by unit test `test_weather_cache_key_isolation()` across distinct BBOX, `analysis_date`, and `spinup_days`. Uncached offline BBOX returns honest HTTP **`404 CACHE_MISS_OFFLINE`**.

---

## 3. Cached v3 Demo Bundles Ready on Disk (`1.44 MB` total)

| File | Bytes | Region / Mode |
|---|---:|---|
| `static_v3_53cce15e6390be03b1e7.{json,npz}` | `78,204` | Mudumalai (DEM + WorldCover + S2 NDVI/NDMI) |
| `static_v3_710b2846a6ea1d60d3a4.{json,npz}` | `76,903` | Ooty (DEM + WorldCover + S2 NDVI/NDMI) |
| `static_v3_821ba4c2f2717231810d.{json,npz}` | `79,734` | Gadchiroli (DEM + WorldCover + S2 NDVI/NDMI) |
| `wx_v3_0ee537e990f300e5e9cc.json` | `130,692` | Mudumalai operational (`2026-12-23`, 2 cells, +0..+96 h) |
| `wx_v3_2c800746a7422ce3aee6.json` | `119,236` | Mudumalai hist `2026-03-15` (dry peak) |
| `wx_v3_bc4704769aece98c31dc.json` | `119,411` | Mudumalai hist `2026-07-15` (rain-shadow break) |
| `wx_v3_d1bce2754c8555c457fa.json` | `119,315` | Mudumalai hist `2026-06-03` (monsoon peak) |
| `wx_v3_7292e1763ac4c593bfd7.json` | `66,179` | Ooty operational (1 cell, +0..+96 h) |
| `wx_v3_03ea264be0a9be8d9d63.json` | `259,534` | Gadchiroli operational (4 cells, +0..+96 h) |

**Total v3 offline cache size:** `~1.05 MB` (compact, JSON + compressed NPZ, zero pickle!).

**Verdict: `GO`**
