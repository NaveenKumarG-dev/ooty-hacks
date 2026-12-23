# FIRELINE — Phase 10.3: Geospatial Verification Report

**Date:** 2026-12-23  
**Core Raster Orientation:** `row 0 = North` (strictly distinct from BLACKOUT `row 0 = South`)

## 1. CRS, Transform, Resolution & Resampling Strategy

- **Native PyroStack CRS:** `EPSG:5070` (NAD83 / Conus Albers Equal Area Conic). Note: Windows Python `3.11.9` / `rasterio 1.4.4` reads raw PyroStack WKT as `LOCAL_CS["NAD83 / Conus Albers", ...]`; `loader.py` resolves this explicit documented string to `EPSG:5070` via `_resolve_src_crs()` and verifies CONUS lon/lat bounds.
- **Native grid dimensions & cell spacing:** Preserved verbatim (`30×30`, `60×30`, `60×60`, `120×90`, etc., all `300.0 × 300.0 m` → `0.09 km²/cell`).
- **Model window:** North-up `64×64 @ 100.0 m` (`6.4 × 6.4 km`, `0.01 km²/cell`) snapped to exact 100 m multiples around the **origin checkpoint's** observed `farea` centroid (never future boundaries). Large fires honestly report partial coverage (e.g., `CA4185912384020230815` `KELLY`: `58.33%` of origin inside tile).
- **Resampling:**
  - Categorical & binary masks (`fbfm40`, `farea`, `roads`, `evt`, `fbfm13`): **nearest-neighbor** (no invented classes).
  - Continuous terrain/weather layers (`elev`, `slpd`, `ws`, `m1..lw`, `t2m`, `tp`): mask-aware normalized bilinear (inherited from `PyroStackAdapter._reproject_layer_to_grid`).
  - Leaflet display overlays: **reprojected directly from `EPSG:5070` into north-up `EPSG:3857`** via `rasterio.warp.calculate_default_transform` + `reproject(..., resampling=Resampling.nearest)`. Leaflet receives the exact `EPSG:4326` bounds of the **already-warped `EPSG:3857` raster** — eliminating 4-corner Albers meridian-convergence skew across CONUS!
  - Vector extent polygons: densified along all 4 projected edges (`16` segments/edge) before transforming to `EPSG:4326`.

## 2. Quantitative Reprojection Alignment Evidence

Measured across 4 geographically extreme CONUS locations (including high Albers meridian convergence in Northern California and Maine) using single-pixel markers at `(r=5,c=32)`, `(r=58,c=32)`, `(r=32,c=5)`, and `(r=32,c=58)` on a `64×64 @ 100 m` `EPSG:5070` grid:

| Location (lon, lat) | Warped PNG Size (px) | Max Error (EPSG:3857 m) | Per-Point Errors (m) | North-Up Check |
|---|---:|---:|---|---:|
| Northern CA (`-123.5°, 41.8°`) | `160×158` | **16.82 m** | `16.82, 4.53, 14.42, 6.52` | PASS (`r=5` north of `r=58`) |
| Maine (`-68.5°, 45.2°`) | `158×160` | **29.60 m** | `8.42, 29.60, 14.42, 18.90` | PASS |
| Florida (`-81.2°, 27.5°`) | `144×148` | **22.77 m** | `3.63, 22.77, 15.90, 13.10` | PASS |
| Central TX (`-97.5°, 31.0°`) | `130×130` | **13.19 m** | `13.19, 8.22, 11.85, 9.68` | PASS |

All errors are **`< 0.30` of a single 100 m cell** across the entire contiguous United States.

## 3. Seed Projection & Area Math Integrity

Across all 6 structurally diverse showcase incidents (including rectangular `60×30` `BEEHIVE` and `120×90` `KELLY`):
- `seed_projection_disagreement_px = 0` on **6 / 6** incidents (`exact_area_fraction` `overlap()`/`project()` projection matches native `300 m` origin identically).
- All areas are computed strictly from projected cell counts (`count × 0.01 km²` on 100 m model tile; `count × 0.09 km²` on native 300 m FEDS grid), never from screen pixels or warped PNG dimensions.
- Visual browser inspection confirms exact alignment of tilted `EPSG:5070` rectangles and `TP`/`FP`/`FN` cells against Esri satellite terrain ridges (`03_forecast_predicted_1440x900.png`, `05_forecast_evaluation_1440x900.png`, `07_forecast_ca_large_1440x900.png`).
