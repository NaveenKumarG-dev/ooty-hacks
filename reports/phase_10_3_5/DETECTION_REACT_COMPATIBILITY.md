# Detection-to-REACT Scientific Compatibility Analysis

**Module:** `fireline/react_satellite/compatibility.py`, `fireline/react_satellite/env_provider.py`

---

## 1. Fundamental Semantic Gap

| Property | Pyro Gaurd Detector (`v1.1`) | Production Hybrid REACT (`logistic+guided_net`) | Physics-Only REACT (`Phase 2.1`) |
|---|---|---|---|
| **Fire state meaning** | Instantaneous **active fire** (SWIR thermal emission) | Cumulative affected area (`farea`, FEDS) | Any active/initial burning mask |
| **Native resolution** | `20 m` (`0.04 ha / px`) | `300 m` FEDS → `100 m` model grid | `100 m` model grid |
| **Domain / CRS** | Global local UTM | **CONUS `EPSG:5070` only** (`64×64 = 6.4×6.4 km`) | Any metric north-up CRS (`64×64 = 6.4×6.4 km`) |
| **Fuel requirement** | None | Validated US **Scott & Burgan FBFM40** | FBFM40 parameter table (or provisional crosswalk) |
| **FRP requirement** | Not produced | `frp_w_m2` (zero placeholder if missing) | Not used |
| **Historical sequence** | Single overpass | Single origin (`history` needs `-12h` cumulative) | Single origin |

**Core scientific rule:** An active-fire mask is **NOT** equivalent to a complete cumulative burned-area mask (previously burned cool interiors may be dark in SWIR-2). Every satellite-initialized handover is therefore explicitly labeled:
`initial_state_semantics = "active_fire_lower_bound_proxy"`.

---

## 2. Resolution Aggregation (`20 m → 100 m`)

Each `100 m × 100 m` (`1.0 ha`) REACT cell spans `5 × 5 = 25` native `20 m` (`0.04 ha`) satellite pixels.
- Binary state seed uses **conservative any-hit union** (`rasterio.warp.reproject(..., Resampling.max)`), preserving small valid active-fire detections without bilinear smearing.
- Sub-cell fraction (`Resampling.average`) is computed alongside it so the UI reports both **native 20 m fire footprint (ha)** and **nominal 100 m seed cells**.
- Explicit warning forbids equating every tagged 100 m cell with a fully burning 1 ha physical patch.
- For BBOXes exceeding `6.4 × 6.4 km`, users select a detected `region_id`; exact `in_window` vs `out_of_window` fire pixel counts and `window_fire_coverage_fraction` are reported with clipping warnings.

---

## 3. Engine Compatibility Matrix (Zero Silent Substitution)

| Engine | Tier | Non-CONUS / Provisional WorldCover Fuels | CONUS + Validated Static FBFM40 | Required Acknowledgements |
|---|---|---|---|---|
| `rothermel_travel_time` | Phase 2.1 physics | **Allowed (experimental)** | **Allowed (experimental proxy)** | `active_fire_proxy` (+ `provisional_fuels` outside US) |
| `anisotropic_ca` | Phase 2.1 physics | **Allowed (experimental)** | **Allowed (experimental proxy)** | `active_fire_proxy` (+ `provisional_fuels` outside US) |
| `isotropic_ca` | Phase 2.1 physics | **Allowed (experimental)** | **Allowed (experimental proxy)** | `active_fire_proxy` (+ `provisional_fuels` outside US) |
| `logistic+guided_net` | Frozen `phase3_v1` hybrid | **BLOCKED** | **Allowed (experimental proxy)** | `active_fire_proxy` |
| `history`, `native_rank`, `phase5_v2`, `adaptive` | Retained / specialized | **BLOCKED** | **BLOCKED** | Incompatible single-frame active-fire inputs |

---

## 4. Environmental Input Provenance & Causality

1. **Validated CONUS Static FBFM40 Matcher:** Checks allowlisted 2019/2023 PyroStack cubes strictly for **static** rasters (`elev`, `slpd`, `asp`, `fbfm40`, optional `cc`). **Zero `farea`/`fline`/`frp` bands opened; locked 2024 holdout strictly excluded.**
2. **Global Terrain & Provisional Fuels:** Reuses `fireline.prevent_geospatial.acquisition` (`Copernicus DEM GLO-30` bilinear + UTM central-difference slope/aspect; `ESA WorldCover 10 m v200` nearest-neighbor → unvalidated provisional FBFM40 crosswalk).
3. **Causal Weather (`issue_persistence`):** Open-Meteo Historical Archive (`<= origin_hour`, trailing 24 h rain) for historical scenes (`> 2.5 d` old) or Open-Meteo Forecast API for current scenes.
4. **Moisture Proxies (Explicitly Disclosed):** `dead_fm_1h_pct` via Simard (1968) EMC from T & RH; `10h = emc + 2%`, `100h = emc + 4%`, `live_herb = 90%`, `live_woody = 110%` reference defaults — **never presented as observed sensors**.
5. **Retrospective Weather Mode:** Explicitly separated (`is_causal_weather = False`, non-causal hindcast).
