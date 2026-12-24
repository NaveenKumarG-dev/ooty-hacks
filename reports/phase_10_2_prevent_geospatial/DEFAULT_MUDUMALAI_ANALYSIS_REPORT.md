# Phase 10.2 — Default Mudumalai Analysis Report

- **Region:** Proposed Mudumalai forest-region selection, Tamil Nadu, India (**NOT** an official protected-area boundary).
- **Center / BBOX:** `11.5800° N, 76.5700° E` | `[76.5407, 11.5512, 76.5993, 11.6088]` (`EPSG:32643`, `6,426.12 × 6,406.49 m`, **`41.17 km²`**, resolution **`100.41 × 100.10 m`**).
- **Live Run ID:** `prevgeo-642a3cb7ad60` (`data_origin: live_acquired`, `inference_origin: newly_executed`).

## Real Environmental Summary
- **Copernicus DEM GLO-30 (30 m):** `793.7 – 1,250.6 m` elevation.
- **ESA WorldCover 10 m v200 (2021):** Tree cover `3,655`, Grassland `436`, Cropland `1`, Built-up `1`, Bare/sparse `3` (`4,092` valid / `4` masked).
- **Open-Meteo Weather (`2026-12-23T07:45:00Z`):** `27.47 °C`, RH `39.2%`, Wind `3.05 m/s` from `71.7°`, 24h precip `0.0 mm`, Simard EMC 1-h dead FM proxy `7.30%`.
- **Sentinel-2 L2A Context:** Scene `S2A_43PFN_20261215_0_L2A` (`24.3%` cloud), mean NDVI **`0.667`** (context only).
- **Relative Susceptibility Bands (`within_grid_rank_v1`, ~20% each by construction):** Low `818`, Moderate `819`, High `818`, Very high `819`, Extreme `818`, Invalid `4`.
- **Timings:** Cold live total **`34.3 s`** (acquisition `34.3 s`, **PREVENT `11.4 ms`**, overlay `5.8 ms`). Cached offline recompute **`54.0 ms`** (**PREVENT `7.6 ms`**).
- **Screenshot:** [`02_risk_mudumalai_susceptibility.png`](screenshots/02_risk_mudumalai_susceptibility.png).
