# CONTAIN Offline Demonstration Verification

**Milestone 10.4.7**

## 1. End-to-End Offline Pipeline Verification

Executed via `scripts/p10_4_verify_science.py` and `tests/test_contain_interactive.py` with `offline_only=True` (zero external network calls for imagery, weather, forecasting, handover, or containment):

1. Loaded cached Sentinel-2 source bands for `S2B_10TDM_20230815_0_L2A` (Kelly Fire, `[-123.8840, 41.8290, -123.8070, 41.8870]`, `2023-08-15`).
2. Executed **live SegFormer inference** (`pyro_guard_react_stage1_v1_1`, CPU, `556.1 ms`) → **`34` active-fire pixels (`1.36 ha` nominal 20 m footprint)**.
3. Loaded cached compatible CONUS FBFM40 terrain/fuel/weather inputs.
4. Executed **live REACT forecasting** (`logistic+guided_net`, `+48h`, `3,100.0 ms`) → `0.07 km²` T0 seed → `4.62 km²` at `+48h`.
5. Created validated `sho-*` handover (`71.4 ms`, zero future ground truth).
6. Executed **live matched uncontrolled baseline (`0.30 km²`) + controlled containment (`0.17 km²`, `+0.13 km²` avoided, `56.5%` growth reduction, `18` actions, conservation OK)** in `375.2 ms`.
7. Verified the built-in `Grid` basemap mode renders crisp grid geometry, fire progression, wind arrows, agent trajectories, and interventions with zero external map tile dependencies ([09_contain_wind_offline_grid_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/09_contain_wind_offline_grid_1440x900.png)).

> **No cached predictions or prerecorded plans:** Detection, spread forecasting, baseline simulation, and multi-agent MILP optimization all run live on CPU during the offline demo.

## 2. Local Dependencies Required for Offline Mode

- Python `3.11.9` with `fastapi`, `pydantic`, `scipy` (HiGHS MILP), `numpy`, `rasterio`, `pyproj`, `torch`.
- `releases/phase52_v4.zip` (`4,127,873` bytes, SHA-256 `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`).
- `artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt` + `norm_stats.json` (SHA-256 verified).
- `reports/phase_3/training.json` (frozen physics parameters).
- Local Sentinel-2 & environmental caches under `artifacts/` for Kelly Fire (`2023-08-15`).
- Node/Vite frontend build (`frontend/dist`) using `Grid` basemap when offline (Esri/OpenTopoMap/OSM tiles require internet).
