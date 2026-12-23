# Phase 10.2 — PREVENT Feature Compatibility Matrix

| Required PREVENT Feature | Original Source | Original Units | Real-World Source (Phase 10.2) | Resampling / Transform | Verdict | Limitation |
|---|---|---|---|---|---|---|
| `fuel_model_40` | LANDFIRE FBFM40 (US CONUS, 30 m) | Scott & Burgan code | ESA WorldCover 10 m v200 (2021) provisional crosswalk | Nearest-neighbour (categorical) | **`PROVISIONAL_UNVALIDATED`** | Land cover ≠ calibrated surface fuel model; unvalidated for India |
| `slope_deg` | PyroStack / USGS DEM (30 m → 100 m) | degrees `[0, 90)` | Copernicus DEM GLO-30 (30 m COG) | Bilinear elevation → UTM central-diff gradient | **`COMPATIBLE`** | DSM includes canopy height offset (~5–20 m over dense forest) |
| `dead_fm_1h_pct` | HRRR / NFDRS `fm1` (~3 km) | % dry weight | Simard (1968) / USDA NFDRS EMC proxy from Open-Meteo `T`, `RH` | Bilinear/IDW weather → EMC formula `[1, 40]%` | **`PROXY_APPROXIMATION`** | Equilibrium only; omits rain lag, solar heating, canopy shading |
| `wind_speed_ms` | HRRR / GridMET 10 m wind | m/s | Open-Meteo 10 m wind (~9–11 km) | Circular `u/v` IDW across 5 BBOX points | **`COMPATIBLE_COARSE_RES`** | Coarse model grid; not independent 100 m wind |
| `temperature_c` | GridMET / HRRR 2 m T | °C | Open-Meteo 2 m T (~9–11 km) | IDW across 5 BBOX points | **`COMPATIBLE_COARSE_RES`** | Near-uniform across 6.4 km BBOX |
| `precipitation_24h_mm` | GridMET / HRRR 24 h sum | mm / 24 h | Open-Meteo trailing 24 completed hourly sum | IDW across 5 BBOX points | **`COMPATIBLE_COARSE_RES`** | Model reanalysis/nowcast, not local gauge |
| `ndvi` *(optional)* | Not in `within_grid_rank_v1` | unitless `[-1, 1]` | Sentinel-2 L2A B04/B08 COG | Bilinear | **`CONTEXT_ONLY`** | Never substituted for `dead_fm_1h_pct` |
