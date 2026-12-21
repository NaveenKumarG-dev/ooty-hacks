# FIRELINE Data Dictionary (`v1.0.0`)

Every field is labeled with its exact implementation status:
- **`[IMPLEMENTED]`** — Directly exists in Phase 1–3 repository code.
- **`[DERIVED]`** — Computed deterministically from implemented outputs.
- **`[PROPOSED]`** — Added for REST/WebSocket API integration.
- **`[PROVISIONAL]`** — Reserved for future Phase 4 `CONTAIN` (synthetic placeholders only).

## 1. Competition Grid & Geospatial Conventions

| Constant | Value | Description |
| :--- | :--- | :--- |
| `GRID_HEIGHT × GRID_WIDTH` | `64 × 64` (`4096` cells) | Official simulation grid |
| `SPATIAL_RESOLUTION_M` | `100.0` m | Square cell width/height |
| `SIMULATION_AREA_KM2` | `40.96` km² | `6.4 km × 6.4 km` |
| `TIME_STEP_MINUTES` | `10` min | Physics simulation tick (`6` steps/hour) |
| `SUPPORTED_FORECAST_HORIZONS_H` | `[12, 24, 36, 48]` h | Supported AI REACT horizons (`72, 144, 216, 288` physics steps) |
| `CANONICAL_CRS` | `EPSG:5070` | NAD83 / Conus Albers (projected meters) |
| Grid ordering | Row-major (`C` order) | `row 0` = northmost/top, `col 0` = westmost/left, flat index = `row * 64 + col` |
| Affine transform | `(a, b, c, d, e, f)` | North-up: `(100.0, 0.0, left_m, 0.0, -100.0, top_m)` |
| Cell center `(r, c)` | `(x, y)` in CRS m | `x = c + (col + 0.5)*a + (row + 0.5)*b`, `y = f + (col + 0.5)*d + (row + 0.5)*e` |
| GeoJSON order | `[lon, lat]` (`EPSG:4326`) | RFC 7946 WGS84; transformed via `pyproj.Transformer(..., always_xy=True)` |
| Wind direction | Degrees CW from True North (**FROM**) | `0/360°`=N→blowing S; `90°`=E→blowing W; `180°`=S→blowing N; `270°`=W→blowing E |
| Missing/nodata/unreached | `null` in JSON | Converted from `np.nan` / `np.inf` on serialization |

## 2. Environment Fields (`EnvironmentResponse`)

| Field | Status | Type / Shape | Units | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `elevation_m` | `[IMPLEMENTED]` | `float\|null[64][64]` | m | Downsampled from 30 m LANDFIRE |
| `slope_deg` | `[IMPLEMENTED]` | `float\|null[64][64]` | deg | `[0, 90)` |
| `aspect_deg` | `[IMPLEMENTED]` | `float\|null[64][64]` | deg | Azimuth CW from N; `-1` for flat |
| `canopy_cover_pct` | `[IMPLEMENTED]` | `float\|null[64][64]` | % | `[0, 100]` |
| `fuel_model_40` | `[IMPLEMENTED]` | `int\|null[64][64]` | class ID | Scott & Burgan FBFM40 (`91–99` NB, `101–204` burnable) |
| `roads_mask` | `[IMPLEMENTED]` | `int\|null[64][64]` | class ID | Optional; unavailable in Alaska |
| `burnable_mask` | `[DERIVED]` | `bool[64][64]` | binary | Valid terrain & burnable FBFM40 |
| `valid_domain_mask` | `[IMPLEMENTED]` | `bool[64][64]` | binary | `True` where terrain/fuel valid |
| `water_sources_mask` | `[PROPOSED]` | `bool[64][64]` | binary | Optional; derived from NB8 (98) or GIS |
| `water_sources_geojson` | `[PROPOSED]` | `GeoJsonFC\|null` | WGS84 | Optional water source polygons/points |
| `wind_speed_ms` | `[IMPLEMENTED]` | `float\|null[64][64]` | m/s | 20-ft wind speed (600 m native upsampled) |
| `wind_dir_from_deg` | `[IMPLEMENTED]` | `float\|null[64][64]` | deg | Meteorological FROM true north |
| `dead_fm_{1,10,100}h_pct` | `[IMPLEMENTED]` | `float\|null[64][64]` | % | Dead fuel moisture |
| `live_{herb,woody}_fm_pct` | `[IMPLEMENTED]` | `float\|null[64][64]` | % | Live fuel moisture |
| `temperature_c` / `dewpoint_c` | `[IMPLEMENTED]` | `float\|null[64][64]` | °C | ERA5-Land 9 km native upsampled |
| `surface_pressure_hpa` | `[IMPLEMENTED]` | `float\|null[64][64]` | hPa | Converted from Pa |
| `precipitation_24h_mm` | `[DERIVED]` | `float\|null[64][64]` | mm | Note: repo `tp` resets daily at 01:00 UTC |
| `initial_fire_mask` | `[IMPLEMENTED]` | `bool[64][64]` | binary | Earliest observed fire pixels |
| `initial_frp_w_m2` | `[IMPLEMENTED]` | `float\|null[64][64]` | W/m² | Fire radiative power |

## 3. PREVENT Fields (`PreventAnalysisResponse`)

| Field | Status | Type / Shape | Units / Range | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `relative_percentile` | `[IMPLEMENTED]` | `float\|null[64][64]` | `0–100` pct | **Within-grid relative rank ONLY** |
| `valid_mask` | `[IMPLEMENTED]` | `bool[64][64]` | binary | Mapped burnable & finite inputs |
| `sensitivity_points` | `[IMPLEMENTED]` | `float\|null[64][64]` | pct pts | Leave-one-factor-out max shift |
| `factor_percentiles.{heat,dry_day,wind,slope,dryness,fine_load}` | `[IMPLEMENTED]` | `float\|null[64][64]` | `0–100` pct | Six equal-weight ranked factors |
| `risk_class` | `[DERIVED]` | `int\|null[64][64]` | `0–5` | `0=invalid, 1=<20, 2=20-40, 3=40-60, 4=60-80, 5>=80` |
| `ignition_probability` | `[IMPLEMENTED]` | **`null`** | — | **ALWAYS `null`** in `phase3_v1` (HTTP 403 blocker) |

## 4. REACT Fields (`ReactForecastResponse`)

| Field | Status | Type / Shape | Units / Range | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `model_id` | `[IMPLEMENTED]` | `string` | — | Default `"logistic+guided_net"` |
| `weather_mode` | `[IMPLEMENTED]` | enum | — | `"issue_persistence"` for offline `phase3_v1` |
| `horizons[].horizon_hours` | `[IMPLEMENTED]` | `12\|24\|36\|48` | hours | Distinct from 10-min sim ticks |
| `horizons[].growth_probability` | `[IMPLEMENTED]` | `float` | `[0, 1]` | Incident-level growth gate score (`thr=0.67`) |
| `horizons[].growth_gate_open` | `[DERIVED]` | `bool` | — | `growth_probability >= growth_gate_threshold` |
| `horizons[].new_burn_probability` | `[IMPLEMENTED]` | `float[64][64]` | `[0, 1]` | Monotonically accumulated across horizons; `0` on seed |
| `horizons[].new_burn_mask` | `[IMPLEMENTED]` | `bool[64][64]` | binary | History-safe & gated |
| `horizons[].cumulative_mask` | `[IMPLEMENTED]` | `bool[64][64]` | binary | `initial OR new_burn_mask` (never shrinks) |
| `horizons[].uncertainty_entropy_bits` | `[IMPLEMENTED]` | `float[64][64]` | bits `[0, 1]` | Binary Shannon entropy `H(p)` |
| `physics_arrival_time_min` | `[DERIVED]` | `dict[str, float\|null[64][64]]` | min | Arrival from issue; `null` = unreached (`+inf`) |

## 5. Simulation State Codes (`BurnStateCode`)

From `fireline/react/environment.py`:
- `0` = `UNBURNED`
- `1` = `BURNING` (remains burning for `burn_duration_min`, default `120.0 min`)
- `2` = `BURNED`
- `3` = `NON_BURNABLE` (includes water/NB fuel or constructed `control_line`)
- `4` = `INVALID` (missing/nodata terrain)

## 6. CONTAIN Fields (`ContainOptimizationResponse`) — ALL `[PROVISIONAL]`

All agent states (`agent_id`, `agent_type`, `status`, `row`/`col`, `lon`/`lat`, water/retardant/line capacities & remaining amounts, `cooldown_remaining_min`, `task_progress`, `planned_route`), `recommendations`, `constraint_violations`, and `metrics` (`burned_area_avoided_km2`, `containment_progress_pct`, utilization %) are **provisional synthetic placeholders** pending Phase 4 implementation.
