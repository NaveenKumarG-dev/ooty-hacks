# Phase 10.2 — Geospatial Preprocessing Report

Implemented in [`fireline/prevent_geospatial/acquisition.py`](../../fireline/prevent_geospatial/acquisition.py) and [`pipeline.py`](../../fireline/prevent_geospatial/pipeline.py):

1. **PROJ Database Skew Fix:** Direct UTM proj4 CRS construction (`_safe_rasterio_crs`) avoids the Windows `pyproj` (PROJ minor 4) vs `rasterio 1.4.4` (PROJ minor ≥ 5) `proj.db` version conflict.
2. **Continuous Raster Alignment:** Copernicus DEM GLO-30 (30 m) and Sentinel-2 B04/B08 (10 m) are reprojected to the UTM metric grid via **`Resampling.bilinear`**.
3. **Categorical Raster Alignment:** ESA WorldCover 10 m v200 is reprojected via **`Resampling.nearest`** (preserves discrete class IDs without inventing invalid fractional codes).
4. **Terrain Derivatives:** Computed directly in projected meters (`np.gradient(elev_clean, dy_m, dx_m)` with `dz_dy = -dz_drow` for north-up orientation). Isolated nodata cells remain strictly masked in `terrain_valid`.
5. **Weather Interpolation:** 5-point BBOX Open-Meteo batch (`center + 4 inner corners`) interpolated via inverse-distance squared (`_idw_grid`); wind direction interpolated circularly via `(u, v)` components. Trailing 24 completed hourly precipitation summed cleanly.
6. **1-h Dead Fuel Moisture Proxy:** `simard_emc_pct(temp_c, rh_pct)` implementing Simard (1968) piecewise USDA NFDRS EMC equation, clamped `[1.0, 40.0]%`.
7. **Asymmetric Orientation Test:** `test_asymmetric_idw_north_up_orientation` verified NW value stays at `[0, 0]` and SE value stays at `[-1, -1]`.
