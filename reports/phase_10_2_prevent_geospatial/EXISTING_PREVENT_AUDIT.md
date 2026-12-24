# Phase 10.2 — Existing PREVENT Pipeline Audit

- **Primary Production Model:** `within_grid_rank_v1` in [`fireline/predictive/prevent.py`](../../fireline/predictive/prevent.py) (`environmental_vulnerability()`).
- **Phase 6.1 Experimental Archive:** `releases/phase61_prevent_v1.zip` (`unet_core_sp`, `dilated_net_core_sp`, `lgbm_core_sp_wf`, `logistic_core_sp`) — **NOT** the default; trained strictly on 2019 CONUS PyroStack active-fire cubes (`CORE_SPATIAL`, 48 features) and not validated for arbitrary Indian regions.
- **UCI Lagged Proxy:** `FireDayProxy` — diagnostic only; Platt-calibrated XGBoost reverses ranking.

## Exact Inputs Required by `environmental_vulnerability()`
1. `fuel_model_40` (Scott & Burgan 2005 FBFM40 code — validated via `build_fuel_arrays()` in [`fireline/react/fuel_models.py`](../../fireline/react/fuel_models.py)).
2. `slope_deg` (`0 <= slope < 90`, degrees).
3. `dead_fm_1h_pct` (`>= 0`, % dry weight).
4. `wind_speed_ms` (`>= 0`, m/s at 10 m).
5. `temperature_c` (°C, finite).
6. `precipitation_24h_mm` (`>= 0`, mm trailing 24 h).
7. `valid_mask` (optional matching bool mask).

## Existing Endpoints Preserved
- `POST /api/v1/prevent/analyze`
- `GET /api/v1/prevent/scenarios/{scenario_id}`
- `POST /api/v1/prevent/ignition-probability` (`501 UNAVAILABLE`)
- `POST /api/v1/prevent/proxy/fire-day`
- `POST /api/v1/prevent/recorded-start`

**Key Audit Finding:** Existing `Scene` (`fireline/integration/scenario.py`) restricted bounds to **CONUS** (`-135 < lon < -55`, `17 < lat < 55`) and fixed `EPSG:5070` 6.4 km synthetic/PyroStack scenes. Phase 10.2 adds an isolated additive geospatial module (`fireline/prevent_geospatial/`) without modifying any existing model or endpoint.
