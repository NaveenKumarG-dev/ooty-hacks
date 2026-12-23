# REACT Wind Direction Arrow Visualization Verification

**Phase 10.4 Preliminary Task** · Branch: `feat/phase-10.4-interactive-contain` · Base commit: `6e633db`

## 1. Root Causes Identified

1. **Presentation marker issue:** Both [ReactForecast.jsx](file:///D:/ooty-hacks/frontend/src/ReactForecast.jsx) and [SatelliteReact.jsx](file:///D:/ooty-hacks/frontend/src/SatelliteReact.jsx) rendered wind tips as `L.circleMarker` circular dots instead of directional arrowheads, and rendered the legend swatch as a plain cyan square (`<i style={{ background: "#7fd4ff" }} />`).
2. **Projected-grid convergence skew (EPSG:5070 vs true north):** [geospatial.py](file:///D:/ooty-hacks/fireline/react_historical/geospatial.py) `build_wind_vectors_geojson()` previously added `(u_east * length_m, v_north * length_m)` directly inside `EPSG:5070` (Albers Equal Area Conic, central meridian `-96°`). Both Historical REACT and Satellite REACT pass meteorological direction FROM **true north** (`raw_wd` / `wd_true`). At Kelly Fire (`lon = -123.84°`, `lat = 41.85°`), EPSG:5070 meridian convergence skewed the displayed GeoJSON arrows by **−16.5° to −17.0°** relative to true WGS84 azimuth.
3. **Tooltip pointer-event shadowing on Satellite REACT:** Putting wind markers and the dashed S2 coverage polygon into the same custom Leaflet pane (`srVectorPane`, z-index `460`) caused the coverage polygon SVG path to intercept hover events over wind arrowheads.

## 2. Changes Made (Presentation Layer Only)

- **Shared renderer:** Added [windVectors.jsx](file:///D:/ooty-hacks/frontend/src/windVectors.jsx) exporting `computeWindScreenAngleDeg`, `renderWindVectors`, and `<WindArrowLegendIcon />`:
  - Preserves exact geographic `L.polyline` arrow shaft locations and wind-speed length scaling (`min(900 m, max(280 m, ws * 85))`).
  - Replaces `L.circleMarker` tips with crisp inline SVG chevron-triangle arrowheads anchored with tip exactly at `[lat1, lon1]` (`viewBox="-12 -8 16 16"`, `iconAnchor: [12, 8]`).
  - Computes conformal Web Mercator screen angle via `map.project(..., 16)` (zoom-invariant) and dynamically scales arrowhead size gently on `zoomend`.
  - Attaches informative tooltips (`Wind {ws} m/s · FROM {from}° → TO {to}°`) on both shafts and arrowheads.
- **Geodesic arrow tip projection:** Updated `build_wind_vectors_geojson()` in [geospatial.py](file:///D:/ooty-hacks/fireline/react_historical/geospatial.py) to advance along the true WGS84 geodesic (`pyproj.Geod(ellps="WGS84").fwd`) at azimuth `(wind_dir_from + 180) % 360`.
- **Map pane fix:** Added dedicated `srWindPane` (`zIndex: 620`) in [SatelliteReact.jsx](file:///D:/ooty-hacks/frontend/src/SatelliteReact.jsx) so arrowheads remain hoverable above coverage boundary paths.
- **Legends & styling:** Updated both Historical and Satellite REACT legends to use `<WindArrowLegendIcon color="#7fd4ff" />` with label `Wind (blowing toward)`, and added `.fl-wind-arrowhead`, `.fl-wind-arrow-svg`, and `.fl-wind-legend-icon` in [style.css](file:///D:/ooty-hacks/frontend/src/style.css).
- **Zero scientific changes:** Wind forcing arrays (`WeatherState.wind_dir_from_deg`), model inputs, propagation parameters, and frozen REACT artifacts were NOT modified.

## 3. Cardinal & Intercardinal Orientation Verification

Unit tests in [test_wind_vectors.py](file:///D:/ooty-hacks/tests/test_wind_vectors.py) verify all 8 cardinal/intercardinal directions plus wrap-around (`360°`) at Kelly Fire coordinates in `EPSG:5070`:

| Input `FROM` (true °) | Expected `TO` (°) | Old `EPSG:5070` WGS84 az (°) | Error before | Fixed `Geod.fwd` error |
|---:|---:|---:|---:|---:|
| 0.0 (N) | 180.0 (S) | 163.04 | −16.96° | < 0.05° |
| 45.0 (NE) | 225.0 (SW) | 208.47 | −16.53° | < 0.05° |
| 90.0 (E) | 270.0 (W) | 253.38 | −16.62° | < 0.05° |
| 135.0 (SE) | 315.0 (NW) | 297.96 | −17.04° | < 0.05° |
| 180.0 (S) | 0.0 (N) | 343.04 | −16.96° | < 0.05° |
| 225.0 (SW) | 45.0 (NE) | 28.48 | −16.52° | < 0.05° |
| 270.0 (W) | 90.0 (E) | 73.39 | −16.61° | < 0.05° |
| 315.0 (NW) | 135.0 (SE) | 117.96 | −17.04° | < 0.05° |

Pytest result: `2 passed in 0.50s` (`py -3.11 -m pytest tests/test_wind_vectors.py -v`).

## 4. Live Browser Verification

Executed [verify_wind_arrows.mjs](file:///D:/ooty-hacks/frontend/test/verify_wind_arrows.mjs) against live FastAPI (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173`):

- **Historical REACT (BEEHIVE):** `16` arrowheads, `0` circle tips, SVG arrow in legend = `true`, layer visibility toggle verified (`16 → 0 → 16`).
- **Satellite REACT (Kelly Fire Day 0):** `16` arrowheads, `0` circle tips, SVG arrow in legend = `true`, hover tooltip verified (`"Wind 2.78 m/s · FROM 300° → TO 120°"`), screen-space rotation `30.09°` (matches exact `120° - 90° = +30.0°` ESE bearing).
- **Errors:** `0` page errors, `0` console errors.

Screenshots:
- Before (Historical): [03_forecast_predicted_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_3/screenshots/03_forecast_predicted_1440x900.png)
- Before (Satellite): [04_kelly_day0_forecast_48h_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_3_7/screenshots/04_kelly_day0_forecast_48h_1440x900.png)
- After (Historical 1440×900): [after_historical_react_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/wind_arrows/after_historical_react_1440x900.png)
- After (Historical zoomed): [after_historical_react_zoomed.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/wind_arrows/after_historical_react_zoomed.png)
- After (Satellite 1440×900): [after_satellite_react_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/wind_arrows/after_satellite_react_1440x900.png)
- After (Satellite zoomed): [after_satellite_react_zoomed.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/wind_arrows/after_satellite_react_zoomed.png)

> REACT development is now frozen for Phase 10.4 (aside from minimal read-only handover context exposure required by CONTAIN integration).
