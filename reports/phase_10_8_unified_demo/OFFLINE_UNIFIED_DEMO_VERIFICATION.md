# Offline Unified Demonstration Verification (Phase 10.8)

## 1. Cached Raw Source Inputs (Zero Cached Predictions)

| Module | Cached Raw Source Location (Gitignored) | Live Computation Executed Offline |
|---|---|---|
| **PREVENT (`Kelly 2023-08-12/13/14`)** | `artifacts/prevent_geospatial_cache/` (`wx_v3_*.json` raw daily ERA5 + `static_v3_*.npz` DEM/WorldCover/causal pre-date S2 NDVI/NDMI) | **YES** — `recomputed_cffdrs_from_raw: true`, `inference_origin: "newly_executed"` |
| **REACT Stage 1 (`Kelly 2023-08-15`)** | `artifacts/react_satellite_cache/scenes/` (`rad=zbo1` zero-baseline 6-band + SCL COGs) | **YES** — live CPU `SegFormerWildfire` v1.1 (`34 px / 1.36 ha`, `X-Prediction-Cached: false`) |
| **REACT Stage 2 (`Kelly +48h`)** | Static US `FBFM40` + cached raw Open-Meteo `t0` weather JSON | **YES** — live `logistic+guided_net` (`0.07 → 4.62 km²`) |
| **CONTAIN (`12 h aniso`)** | In-memory `sho-*` handover from live REACT | **YES** — live matched simulation (`0.30 vs 0.17 km²`, `+0.13 km²`, `56.5%`, `18/18`, `0` violations) |

## 2. Strict Network-Blocked Playwright Rehearsal

- **Script:** [`frontend/test/e2e_phase10_8_unified.mjs`](../../frontend/test/e2e_phase10_8_unified.mjs) (Pass 2)
- **Method:** Playwright route interceptor aborted **every** non-`127.0.0.1`/non-`localhost` request (`data:`/`blob:` permitted).
- **External requests blocked:** **`66`** (primarily Esri ArcGIS basemap tiles)
- **Offline basemap used:** Built-in **`Grid`** basemap on PREVENT, REACT, and CONTAIN
- **Result:** **`PHASE_10_8_UNIFIED_E2E_OK`** — `0` page errors, `0` console errors, `0` failed API calls
- **Screenshots:** `screenshots/11_offline_prevent_grid_1440x900.png`, `screenshots/12_offline_contain_grid_1440x900.png`

> **Transparency note:** External Esri/Topo/Street map tiles and *new uncached* BBOXes/dates require internet. The unified Kelly Fire lifecycle executes 100% offline using cached raw inputs + live CPU computation + built-in `Grid` basemap.
