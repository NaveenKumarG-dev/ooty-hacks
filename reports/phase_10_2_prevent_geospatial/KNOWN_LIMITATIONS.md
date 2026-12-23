# Phase 10.2 — Known Limitations

1. **Provisional Fuel Mapping (India):** No validated public Indian Scott & Burgan FBFM40 fuel model map exists; `ESA WorldCover 10 m v200` crosswalk is **experimental and unvalidated**.
2. **Dead Fuel Moisture Proxy:** `dead_fm_1h_pct` uses Simard (1968) NFDRS Equilibrium Moisture Content derived from Open-Meteo `T`/`RH` — not direct station/fuel-stick observations, NDVI, or soil moisture.
3. **Coarse Weather Resolution:** Open-Meteo operates at `~9–11 km` native resolution; IDW interpolation onto a 100 m grid does not create independent 100 m weather measurements.
4. **Within-Grid Percentile Semantics:** Five bands contain ~20% of valid cells each by mathematical construction. Absolute ignition probability remains **`null` (`unavailable`)**.
5. **Cold Acquisition Latency:** Uncached remote BBOXes take `~15–34 s` depending on AWS COG & Sentinel-2 STAC network throughput.
6. **Basemap Licensing Offline:** Satellite/Terrain/Street basemaps require internet; switch to **`Offline Grid`** for fully offline demos.
7. **Proposed Default Boundary:** `[76.5407, 11.5512, 76.5993, 11.6088]` is a proposed ~6.4 × 6.4 km forest-region selection, not an official Mudumalai Tiger Reserve boundary.
8. **Phase 6.1 Learned Models Not Enabled on India BBOXes:** `unet_core_sp` et al. were trained solely on 2019 CONUS PyroStack cubes and remain preserved as opt-in US/CONUS research artifacts.
9. **Windows PROJ DB Skew:** Addressed internally via `_safe_rasterio_crs()` direct UTM proj4 strings (no external env change needed).
