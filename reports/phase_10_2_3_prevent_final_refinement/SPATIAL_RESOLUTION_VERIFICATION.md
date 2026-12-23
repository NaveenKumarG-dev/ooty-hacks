# Phase 10.2.3 — Spatial Resolution Verification

- **Wording Inconsistency Fixed:** `spec.py` warning previously claimed Open-Meteo fields were `"interpolated over this grid"`, contradicting `weather_v3.py` (`nearest_native_weather_cell`). Updated to accurately state: *"assigned from the nearest native weather grid cell (never fabricated sub-grid ripples) and do NOT represent independent 100 m measurements."*
- **Native Cell Transparency Added:**
  - `pipeline.py` exposes `layers.native_weather_boundaries` (exact WGS84 edge polylines between adjacent native cells), `native_cells` metadata (`snapped_lat`, `snapped_lon`, `fwi`, severity), and `cells.native_cell_index`.
  - Leaflet draws crisp white dashed native-cell boundaries (toggleable via `Layers → Native weather cell edges`).
  - Clicking any display cell displays its exact contributing **`Native wx cell #id (lat, lon)`**.
- **Distinct Resolutions:** Weather (`~9–25 km` native) vs Landscape (`10 m` WorldCover / `20 m` S2 NDMI / `30 m` DEM) vs Display grid (`64 × 64`, `100.41 × 100.10 m` for Mudumalai).
