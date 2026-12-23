# Satellite REACT Scientific Verification Report

**Date:** 2026-12-23  
**Scope:** Real-data end-to-end verification of `BBOX + Date → Sentinel-2 L2A → SegFormer-B0 v1.1 Detection → Environmental Acquisition → Compatibility Gate → Spread Forecast → CONTAIN Handover`.

---

## 1. End-to-End Real Test Scenarios Executed

### Scenario 1 — Indian Wildfire Complex (Uttarakhand, `EVT_IND_2021_22b3878183_during_12km`)
- **Imagery:** Read-only cached 6-band Sentinel-2 L2A `600 × 600` (`12 × 12 km` @ `20 m`, `EPSG:32644`, `S2A_44RKU_20210330_0_L2A`, `2021-03-30T05:40 UTC`) from `D:\Pyro Gaurd` (zero source modifications).
- **Detection (CPU, extracted `ActiveFireDetector`):**
  - Status: **`fire_detected`** (`400 ms` standalone / `1,270–1,288 ms` with full PNG overlay warps)
  - Confirmed active fire: **`433` px (`17.32 ha`)**, Watchlist `[0.30, 0.60)`: `75` px, Regions: **`16`**
  - Top region `#1`: `138` px (`5.52 ha`), mean `p = 0.9521`, max `p = 1.0`, centroid **`(78.215955°E, 29.891101°N)`**
  - Observable coverage: `100.0%` (`SCL` unavailable in pre-cached subset; honestly reported)
- **Environmental Acquisition (Live):**
  - Terrain: Copernicus DEM GLO-30 (`267–590 m`, slope `8.9°` avg / `33.6°` max)
  - Fuels: ESA WorldCover 10 m → provisional FBFM40 (`timber_understory: 3,775`, `grass: 270`, `shrub: 9`, `non_burnable: 42`) — flagged `fuel_validated = false`
  - Weather (Open-Meteo Historical Archive, causal `<= acquisition UTC`): `30.48 °C`, `37.8% RH`, `5.6 km/h` wind FROM `207.8°`, `0.0 mm` 24h rain, Simard `1h EMC = 7.0%`
- **Aggregation & Clipping:** `65` seed cells @ `100 m` (`65/65` burnable), **`98.38%`** in-window (`7` px outside `6.4 × 6.4 km` tile, explicitly flagged and visible on map!)
- **Engine Compatibility:**
  - `logistic+guided_net`: **BLOCKED** (outside CONUS `EPSG:5070` + provisional unvalidated WorldCover fuels)
  - `rothermel_travel_time`, `anisotropic_ca`, `isotropic_ca`: **ALLOWED** (experimental proxy + provisional fuels acknowledgements required)
- **Spread Forecasts (48 h, causal persistence):**
  - `rothermel_travel_time`: `0.65 → 0.65 → 0.65 → 0.65 → 0.66 km²` (genuinely slow sheltered `TU1` surface spread at `5.6 km/h` wind)
  - `anisotropic_ca`: `0.65 → 2.31 → 5.18 → 7.55 → 10.25 km²`
  - `isotropic_ca`: `0.65 → 2.14 → 4.93 → 7.46 → 9.89 km²`
- **CONTAIN Handover:** `sho-5bfcf07433bf4aa9` (`react_contain_handover_v2_satellite`), `future_ground_truth_included: false`, `mask_cells: 65`, `EPSG:32644`, verified via public `get_handover_context()`.

### Scenario 2 — Live CONUS Sentinel-2 L2A Acquisition (Arizona 2023, `S2A_12RVV_20230703_0_L2A`)
- **Live STAC Search:** Requested `2023-07-05` (`bbox = [-111.58, 31.42, -111.46, 31.54]`). Exact date unavailable → returned **`earlier_date_available`**, top scene `S2A_12RVV_20230703_0_L2A` (`2023-07-03T18:15:40Z`, `2.24` days earlier, `0.0%` cloud, `100%` coverage). Zero future scenes queried.
- **Live COG Stream-Clip + PB04 Offset + SCL:** 6 bands + `SCL.tif` fetched anonymously from Element84 AWS COGs; `pb04_offset_applied = true`, `cloud_fraction_scl = 0.0`, `observable_pixel_fraction = 1.0`.
- **Live Detection:** **`fire_detected`**, **`4` confirmed px (`0.16 ha`)**, mean `p = 0.9786`, max `p = 0.9997`, `1` watchlist px, centroid `(-111.532886, 31.473117)`, `467.1 ms` CPU.
- **Environmental Check:** Static PyroStack `AZ3150111115820230701` cube did not strictly enclose the full centered `6.4 × 6.4 km` tile, so it honestly fell back to live Copernicus DEM + WorldCover (`provisional_worldcover_fbfm40`) and **blocked `logistic+guided_net`** rather than fabricating edge padding.
- **Live Forecasts (48 h, causal persistence):**
  - `rothermel_travel_time` (`294.4 ms` CPU): `0.04 → 0.04 → 0.06 → 0.14 → 0.17 km²` (`+0.13 km²`)
  - `anisotropic_ca` (`112.3 ms` CPU): `0.04 → 0.24 → 0.67 → 1.39 → 2.34 km²` (`+2.30 km²`)

### Scenario 3 — Live STAC Search: Bandipur / Mudumalai (India, `2023-03-10`)
- Returned **`earlier_date_available`**, `7` scenes, top scene `S2B_43PFN_20230309_0_L2A` (`2023-03-09T05:25:55Z`, `1` day earlier, `34.43%` scene cloud, `98.3%` coverage, `SCL = true`, `PB04 = true`).

---

## 2. Negative & Edge-Case Verification (`tests/test_satellite_react.py`)
- Wrong band count (`3` bands) rejected.
- Normalized `[0, 1]` reflectance input rejected.
- No-fire vegetated patch returns `no_fire_detected` with explicit `"NOT proof"` warning and blocks forecasting.
- Full cloud cover (`SCL = 9`) returns `insufficient_usable_imagery`.
- Missing required `B12` band marked ineligible & raises `MISSING_SPECTRAL_BANDS`.
- Future STAC timestamp flagged non-causal (`observation_age_days = -1`, ineligible).
- Oversized BBOX (`> 900 km²`) rejected with `BBOX_TOO_LARGE`.
- Conservative `Resampling.max` aggregation preserves single 20 m fire pixel and reports `out_of_window_native_fire_pixels` clipping.
- Non-burnable seed (`seed_on_burnable_cells = 0`) blocks all engines.

---

## 3. Scientific Disclaimer
- **No Indian wildfire accuracy claim is made.** Detection ran cleanly on Uttarakhand Sentinel-2 imagery and `rothermel_travel_time` / `anisotropic_ca` executed with provisional WorldCover→FBFM40 fuels, but independent Indian ground-truth spread validation was not performed.
- **No historical REACT accuracy metrics** (`phase3_v1` PyroStack benchmarks) apply to this satellite-initialized proxy workflow.
- **No ground-truth evaluation metrics are fabricated** for custom satellite scenarios.
