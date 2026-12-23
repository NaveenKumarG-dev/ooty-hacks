# Phase 10.2.1 — Environmental Input Provenance & Domain Gap Audit

**Status:** `[VERIFIED]` from [`acquisition.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/acquisition.py), [`spec.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/spec.py), and 5 real cached bundles in `artifacts/prevent_geospatial_cache/`.

---

## 1. End-to-End Trace of Every Input Variable

| Pipeline Field | Used in `within_grid_rank_v1`? | Actual Provider & Endpoint | Native Spatio-Temporal Resolution | Transform / Resampling | Type |
|---|---|---|---|---|---|
| `elevation_m` | Indirectly (derives `slope_deg`) | Copernicus DEM GLO-30 COG (`copernicus-dem-30m.s3.amazonaws.com`) | `30 m` static DSM (2010–2015 Radar) | Bilinear reprojection to UTM (`EPSG:326xx`) | Real satellite DSM *(includes canopy height)* |
| `slope_deg` | **Yes** (`slope`) | Derived from `elevation_m` via `np.gradient` | `30 m → grid_m` | Central-difference gradient in UTM meters; row 0 = North (`dz/dy = -dz/drow`) | Real derived terrain |
| `aspect_deg` | No (display/cell inspect only) | Derived from `elevation_m` via `arctan2(-dz/dx, -dz/dy)` | `30 m → grid_m` | Masked NaN where `slope <= 0.1°` | Real derived terrain |
| `worldcover_class` | Indirectly (maps to `fuel_model_40`) | ESA WorldCover 10 m v200 COG (`esa-worldcover.s3.eu-central-1.amazonaws.com`, 2021) | `10 m` static (2021 epoch) | Nearest-neighbour categorical reprojection | Real land-cover map *(5-year lag in Dec 2026)* |
| `fuel_model_40_provisional` | **Yes** (`waf_default`, `mx_dead_pct`, `fine_load`) | **Hardcoded provisional crosswalk** `WORLDCOVER_TO_FBFM40_PROVISIONAL` | Lookup table | Exact integer substitution (default `99` NB9 if unmapped) | **UNVALIDATED PROXY** |
| `temperature_c` | **Yes** (`heat`, `dead_fm_1h_pct`) | Open-Meteo Forecast API (`api.open-meteo.com/v1/forecast`, `current.temperature_2m`) | **`~9–11 km`** hourly NWP analysis/nowcast | Squared inverse-distance weighting (`1/(d²+1e-10)`) from 5 BBOX points | Real coarse NWP estimate |
| `relative_humidity_pct` | Indirectly (`dead_fm_1h_pct`) | Open-Meteo `current.relative_humidity_2m` | `~9–11 km` hourly | 5-pt IDW² in WGS84 degrees | Real coarse NWP estimate |
| `dewpoint_c` | No (stored in cache only) | Open-Meteo `current.dew_point_2m` | `~9–11 km` hourly | 5-pt IDW² | Real coarse NWP estimate |
| `surface_pressure_hpa` | No (stored in cache only) | Open-Meteo `current.surface_pressure` | `~9–11 km` hourly | 5-pt IDW² | Real coarse NWP estimate |
| `wind_speed_ms` | **Yes** (`wind = ws * waf`) | Open-Meteo `current.wind_speed_10m` (`wind_speed_unit=ms`) | `~9–11 km` hourly | 5-pt IDW² (scalar speed) | Real coarse NWP estimate |
| `wind_dir_from_deg` | No (weather summary & cell inspect) | Open-Meteo `current.wind_direction_10m` | `~9–11 km` hourly | Vector `(u, v)` IDW² → `arctan2(-u, -v)` | Real coarse NWP estimate |
| `precipitation_24h_mm` | **Yes** (`dry_day = -rain`) | Open-Meteo `hourly.precipitation` (`past_days=1`) | `~9–11 km` hourly | Sum of trailing 24 completed hours, then 5-pt IDW² | Real coarse NWP estimate |
| `dead_fm_1h_pct` | **Yes** (`dryness = -fm1 / mx`) | **Simard (1968) / USDA NFDRS EMC formula** computed from `temperature_c` & `relative_humidity_pct` | Inherited `~9–11 km` instantaneous | Piecewise polynomial clipped to `[1.0, 40.0]%` | **PROXY APPROXIMATION** |
| `ndvi` | **No** (context overlay only) | Sentinel-2 L2A STAC (`earth-search.aws.element84.com`, B04/B08, `eo:cloud_cover < 25`) | `10 m` latest low-cloud scene | Bilinear COG reprojection; `(NIR-RED)/(NIR+RED)` | Real optical context *(date lags 2–8 days)* |

> **Zero synthetic fallback check:** `[VERIFIED]` — On HTTP failure or offline cache miss, `acquisition.py` and `pipeline.py` raise `DataAcquisitionError` (`422`/`502`) or `FileNotFoundError` (`404`) rather than injecting synthetic defaults. One minor numeric floor exists: `simard_emc_pct` clips output to `[1.0, 40.0]%`, and `build_fuel_arrays` converts non-finite/non-integer fuel codes to `99` (non-burnable).

---

## 2. Detailed Audit of Proxies, Approximations & Geographic Incompatibilities

### 2.1 Provisional Land Cover → FBFM40 Crosswalk (`PROVISIONAL_UNVALIDATED`)
Mapping in [`spec.py:62-74`](file:///d:/ooty-hacks/fireline/prevent_geospatial/spec.py#L62-L74):

| ESA WorldCover Class | Mapped FBFM40 Code | Name | `load_1h` / `lh` / `lw` (t/ac) | `fine_load` (t/ac) | `mx_dead` (%) | `waf` | Scientific Issue for India |
|---:|---:|---|---:|---:|---:|---:|---|
| `10` Tree cover | `161` | `TU1` | `0.20 / 0.20 / 0.90` | `1.30` | `20%` | `0.20` | Collapses **all** Indian forests (tropical wet evergreen shola, dry deciduous teak/sal, bamboo, lantana-invaded forest, Himalayan chir pine!) into **one** low-load US understory class. Dry deciduous litter in Mudumalai behaves radically differently from montane shola or evergreen rainforest. |
| `20` Shrubland | `142` | `SH2` | `1.35 / 0.00 / 3.85` | `5.20` | `15%` | `0.30` | Treats *Lantana camara* thickets, alpine scrub, and thorn scrub identically. |
| `30` Grassland | `102` | `GR2` | `0.10 / 1.00 / 0.00` | `1.10` | `15%` | `0.40` | Does not distinguish frost-cured Nilgiris tussock grass from green monsoon grass (no curing fraction!). |
| `40` Cropland | `101` | `GR1` | `0.10 / 0.30 / 0.00` | `0.40` | `15%` | `0.40` | Paddy/tea/vegetable estates ≠ dry short grass; agricultural stubble vs evergreen tea plantations in Ooty are severely conflated. |
| `50` Built-up | `91` | `NB1` | `0` | `0` | `0` | `0` | Valid non-burnable mask. |
| `60` Bare / sparse | `99` | `NB9` | `0` | `0` | `0` | `0` | Valid non-burnable mask. |
| `70` Snow / ice | `92` | `NB2` | `0` | `0` | `0` | `0` | Valid non-burnable mask. |
| `80` Water | `98` | `NB8` | `0` | `0` | `0` | `0` | Valid non-burnable mask. |
| `90` Wetland | `103` | `GR3` | `0.10 / 1.50 / 0.00` | `1.60` | `30%` | `0.40` | Unvalidated tropical wetland fuel assumption. |
| `95` Mangroves | `98` | `NB8` | `0` | `0` | `0` | `0` | Reasonable tidal mask. |
| `100` Moss / lichen | `181` | `TL1` | `1.00 / 0.00 / 0.00` | `1.00` | `30%` | `0.15` | Minor class in India. |

**Real-world collapse observed in cache:** Across the 4,092 valid Mudumalai cells, **89.3%** map to a single code (`161: TU1`), **10.7%** to `102: GR2`, and **0.02%** (1 cell) to `101: GR1`. Across Kodagu (`env_03a4939ab04327ef8eaf.json`), **98.6%** map to `TU1` and **1.4%** to `GR2`. Thus `fine_load` collapses to 2–3 discrete values across the entire grid.

### 2.2 Simard (1968) Equilibrium Moisture Content Proxy (`PROXY_APPROXIMATION`)
Implemented in [`acquisition.py:58-66`](file:///d:/ooty-hacks/fireline/prevent_geospatial/acquisition.py#L58-L66):
- Uses **only instantaneous** Open-Meteo `T` and `RH`.
- **Ignores:** precipitation wetting/saturation memory (a cell 1 hour after 30 mm rain gets the same EMC as a dry cell with equal RH), solar radiation / fuel temperature elevation, canopy shading, wind drying rate, and 10-h / 100-h / 1000-h / duff / soil moisture lags.
- **Note on exact Simard (1968) breakpoints:** `acquisition.py` uses `rh <= 10` and `rh <= 50` (consistent with `D:\Pyro Gaurd`'s `environmental.py`, which uses `< 10` and `< 50`). Difference at boundaries is negligible (`< 0.05%`), and outputs match expected USDA NFDRS EMC values.

### 2.3 Weather Spatial Interpolation Artifacts (`IDW²` at ~10 km → ~100 m)
- Five sample points inside a `6.4 km × 6.4 km` BBOX span **less than one native Open-Meteo grid cell** (~9–11 km). Small differences between the 5 points arise primarily from Open-Meteo's internal elevation correction or interpolation across neighboring ~10 km model nodes — **NOT** independent 100 m weather measurements.
- **Verified subtle bug / artifact:** Because `temperature_c`, `relative_humidity_pct`, and `wind_speed_ms` are interpolated in WGS84 degrees with `IDW²` onto a `64 × 64` grid without checking whether variation exceeds sensor/model noise (`~0.5 °C`, `~3% RH`, `~0.5 m/s`), the downstream `rankdata()` operator turns **sub-percent interpolation ripples into full `[0.01, 99.99]` ranks** (see `PERCENTILE_CLASSIFICATION_DIAGNOSIS.md`).

### 2.4 Missing Variables Required for True Environmental Fire Danger & Ignition Modeling
1. **Antecedent multi-day weather (60–180 days):** Needed for CFFDRS (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`) and `KBDI` spin-up.
2. **Surface solar radiation / cloud cover / diurnal `T_max` and `RH_min`:** Current Open-Meteo call fetches `current` snapshot at query UTC time (`07:45–08:15 UTC = 13:15–13:45 IST` in cached runs; would dramatically understate danger if queried at `03:00 IST`!).
3. **Canopy structure & fuel type:** Forest type (deciduous vs evergreen vs pine), *Lantana*/invasive load, canopy cover, canopy bulk density.
4. **Live fuel moisture / spectral moisture (`NDMI`, `SWIR`, `NDVI` anomalies):** Sentinel-2 B11/B12 are not fetched yet; NDVI is context-only.
5. **Ignition-source & accessibility covariates:** Roads, settlements/population density, WUI distance, cropland burning pressure, lightning stroke density, and causal historical fire detections (NASA FIRMS).
6. **Soil moisture & deep drought:** ERA5-Land volumetric soil water or GLDAS/SMAP.

### 2.5 Minor Provenance Note on Cached Bundles
- `git status` at audit start showed pre-existing runtime cache updates in `artifacts/prevent_geospatial_cache/` (`env_eb746d84a8af4bf3625a.{json,npz}` modified and 3 additional Nilambur/Kodagu BBOX caches created at `2026-12-23T08:12–08:18Z`). All 5 were inspected strictly read-only and left untouched/uncommitted.
