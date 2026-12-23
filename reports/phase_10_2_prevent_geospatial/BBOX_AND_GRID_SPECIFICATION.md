# Phase 10.2 — BBOX & Metric Grid Specification

- **Convention:** `[west, south, east, north]` in WGS84 (`EPSG:4326`).
- **Default Mudumalai Region (proposed, NOT official reserve boundary):**
  - Center: `11.5800° N, 76.5700° E`
  - BBOX: `[76.5407, 11.5512, 76.5993, 11.6088]`
  - Auto-selected projected CRS: **`EPSG:32643`** (WGS 84 / UTM Zone 43N)
  - Actual metric extent: **`6,426.12 m × 6,406.49 m` (`41.17 km²`)**
  - Target grid: **`64 × 64` (`4,096` cells)**
  - Actual resolution: **`100.41 m × 100.10 m`** (`0.41%` / `0.10%` from nominal 100 m)
- **Orientation:** `row_0_north_col_0_west` (matches Core FIRELINE & Leaflet `L.imageOverlay` north-up convention).
- **Validation Limits (`fireline/prevent_geospatial/spec.py`):**
  - `west < east` (antimeridian crossing rejected), `south < north`, finite WGS84 coordinates
  - Latitude range: `[-60.0, 83.0]` (Copernicus DEM / WorldCover coverage)
  - Minimum side length: `0.5 km`
  - Maximum area: `2,500 km²`
  - Maximum aspect ratio: `6:1`
  - Grid dimension bounds: `16..128` (default `64`)
- **Non-distortion guarantee:** Exact projected `dx_m = width_m / grid_w` and `dy_m = height_m / grid_h` are computed and displayed; warnings trigger automatically for non-square cells (`>10%`), deviation from 100 m (`>15 m`), or cells finer than 30 m DEM.
