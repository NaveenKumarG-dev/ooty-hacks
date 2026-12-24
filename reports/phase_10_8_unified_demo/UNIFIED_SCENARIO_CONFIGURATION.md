# Unified Kelly Fire Scenario Configuration (Phase 10.8)

## 1. Single Source of Truth

- **Canonical JSON:** [`fireline/react_satellite/default_scenario.json`](../../fireline/react_satellite/default_scenario.json) (extended with `prevent_unified_replay`)
- **Shared Reader Module:** [`fireline/demo_scenario.py`](../../fireline/demo_scenario.py) (`get_kelly_bbox()`, `get_kelly_center()`, `get_unified_demo_scenario()`)
- **Backend Consumers:** `fireline/prevent_geospatial/spec.py` & `api.py` (`GET /api/v1/prevent/region/default`), `fireline/react_satellite/service.py` (`GET /api/v1/react/satellite/capabilities`).
- **Secondary Preserved Preset:** Mudumalai (`[76.5407, 11.5512, 76.5993, 11.6088]`, proposed India box, live/cached operational mode).

## 2. Exact Shared Geometry & Grid Comparison

| Stage / Module | CRS / Grid | Resolution | Area / Extent | Source Layers |
|---|---|---|---|---|
| **Shared Input BBOX** | `EPSG:4326` | WGS84 degrees | `[-123.8840, 41.8290, -123.8070, 41.8870]` | `default_scenario.json` |
| **PREVENT Weather** | Open-Meteo ERA5 native | `~25 km` (`1` cell) | Covers full BBOX uniformly | Hourly ERA5 (120 d spin-up, 12:00 LST) |
| **PREVENT Display / Landscape** | `EPSG:32610`, `64×64` | `100.85 × 101.60 m` | `41.9713 km²` | Copernicus DEM `30 m`, WorldCover `10 m`, causal S2 `NDVI/NDMI` |
| **REACT Stage 1 Detection** | `EPSG:32610`, `324×326` | `20.0 × 20.0 m` | `6.48 × 6.52 km` | Sentinel-2 L2A 6-band + `SCL` (`S2B_10TDM_20230815_0_L2A`) |
| **REACT Stage 2 Spread** | `EPSG:5070`, `64×64` | `100.0 × 100.0 m` | `6.4 × 6.4 km` | Validated static US `FBFM40` (`CA4185912384020230815`, **no fire masks**) + `t0` weather |
| **CONTAIN Matched Sim** | `EPSG:5070`, `64×64` | `100.0 × 100.0 m` | `6.4 × 6.4 km` | Exact `sho-*` handover from REACT `T0` (`future_gt_included = false`) |

## 3. FBFM40 Reuse Decision for PREVENT

We evaluated reusing the static US PyroStack `FBFM40` layers (`elev`, `slpd`, `asp`, `fbfm40`, `cc` — never `farea`/`fline`/`frp`) inside PREVENT. **Decision:** Keep PREVENT v3's existing `Copernicus DEM 30 m + ESA WorldCover 10 m + causal S2 NDVI/NDMI` stack unchanged because:
1. CFFDRS/FWI is strictly meteorology-based and does **not** use `FBFM40` fuel codes.
2. Preserving the exact PREVENT v3 landscape stack avoids altering engine architecture or risking accidental coupling to PyroStack incident-window files.
3. Validated `FBFM40` remains right where it belongs — inside **REACT Stage 2** (`validated_conus_fbfm40` compatibility gate) and **CONTAIN**.
