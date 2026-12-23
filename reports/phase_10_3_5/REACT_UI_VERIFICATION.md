# REACT UI Verification Report (Phase 10.3.5)

**Browser:** Real Google Chrome via Playwright (`frontend/test/e2e_phase10_3_5.mjs`)  
**Backend:** Live FastAPI `uvicorn` (`127.0.0.1:8000`)  
**Frontend:** Live Vite dev server (`127.0.0.1:5173`)  
**Result:** **`12 / 12` workflows PASSED** (`0` page errors, `0` console errors, `0` failed `/api/` requests)

---

## 1. Existing Map Overlay Audit (Resolved in Legend & Tooltips)

| Visual Element | Actual Source Meaning | Label / Fix Applied |
|---|---|---|
| **Blue dots** | Arrowhead tips of origin weather wind vector lines (`L.circleMarker([lat1, lon1])`, `#7fd4ff`) | Tooltip updated to `"Wind tip (blowing TOWARD ...)"`; legend adds `Wind (→)` |
| **Directional markers** | Origin weather wind vectors (`FROM → TO` meteorological direction) | Tooltip explicitly states `FROM deg → TO deg` |
| **Orange square** | Production REACT `64 × 64 @ 100 m` (`6.4 × 6.4 km`) computation window | Legend adds solid orange line swatch `6.4×6.4 km window` |
| **White dashed boundary** | Native `300 m` PyroStack raster extent (historical) or `20 m` Sentinel-2 coverage (satellite) | Legend distinguishes `Native 300 m` vs `S2 coverage` |
| **Orange-red filled area** | `Observed t0` (`#ff3b1f`), `Pred. cum.` (`#ff921c`), `Pred. new` (`#ffd648`), and `Active fire (20 m)` (`#ff2d55`) | Distinct accessible swatches in persistent dynamic legend |

---

## 2. Layout Refinements Verified (`1440×900` & `390×844`)

- Header height compacted to **`54 px`** (`rf-heading-compact`).
- Historical demo examples moved into a single unified dropdown row alongside Origin, Engine, Horizon, Weather forcing, `All (850)`, and Cache toggle.
- Empty pre-forecast KPI strip hidden until a forecast executes (`emptyKpiVisible: false`).
- Map viewport expanded to **`540 px`** (historical) and **`560 px`** (satellite) at `1440×900`, `0 px` horizontal overflow (`scrollWidth = 1440 === innerWidth = 1440`).
- Dedicated Leaflet vector pane (`srVectorPane`, `z-index: 460`) ensures the orange `6.4×6.4 km` window, white dashed S2 coverage box, cyan wind arrows, and detected fire region markers always render cleanly **above** Sentinel-2 raster composites.
- Single-row satellite map toolbar (`S2 SWIR (B12/11/04)`, `Env: None`, `Layers`, `Opac.`, `Sat | Topo | Street | Grid`).
- Scrollable right side panel (`overflow-y: auto`) eliminated bottom text clipping.
- Mobile (`390×844`) responsive layout verified with clean wrapping and zero horizontal overflow.

---

## 3. Screenshots Captured (`reports/phase_10_3_5/screenshots/`)

1. `01_historical_refined_1440x900.png`
2. `02_historical_predicted_1440x900.png`
3. `03_satellite_mode_initial_1440x900.png`
4. `04_satellite_stac_search_1440x900.png`
5. `05_satellite_detection_india_1440x900.png`
6. `06_satellite_env_compat_1440x900.png`
7. `07_satellite_forecast_india_1440x900.png`
8. `08_satellite_layers_legend_1440x900.png`
9. `09_contain_satellite_handover_1440x900.png`
10. `10_satellite_mobile_390x844.png`
