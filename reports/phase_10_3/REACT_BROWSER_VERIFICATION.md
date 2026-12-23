# FIRELINE — Phase 10.3: Real Chrome Browser Verification Report

**Date:** 2026-12-23  
**Browser:** Google Chrome via `playwright-core` (`frontend/test/e2e_phase10_3.mjs`)  
**Stack:** Live FastAPI backend (`127.0.0.1:8000`, `releases/phase52_v4.zip`) + live Vite React dev server (`127.0.0.1:5173`)  
**Structured Results:** [`browser_e2e_results.json`](browser_e2e_results.json)

## 1. Executed Workflows (`11 / 11` Passed)

| # | Workflow | Status | Verified Behavior |
|---|---|---|---|
| 1 | Open `#forecast`, connect live API, auto-select incident | **PASS** | Auto-loads `BEEHIVE` (`AZ3150111115820230701`, `60×30 @ 300 m`), fits tilted `EPSG:5070` extent on satellite terrain with wind arrows |
| 2 | Inspect `Env` tab & causal band audit | **PASS** | Shows `fire_bands_read`, `future_fire_bands_read: false` |
| 3 | Trigger live production REACT inference | **PASS** | Runs `logistic+guided_net`, displays real execution time (`181 ms`!), area trajectory chart, frame-synchronized KPIs (`1.26 km² → 8.17 km²`) |
| 4 | Timeline play, pause, next, restart & scrub | **PASS** | Smooth discrete stepping (`T0`, `+12h`, `+24h`, `+36h`, `+48h`) with synchronized KPIs & chart |
| 5 | Environmental underlay (`Fuel group FBFM40`) & `New-burn probability` overlay | **PASS** | Renders crisp probability heatmap above fuel groups with legend & opacity slider |
| 6 | Load isolated retrospective evaluation | **PASS** | Loads native `300 m` comparison (`TP hit`/`FP false`/`FN missed`), `Cumulative IoU: 0.283`, `Growth IoU: 0.245`, exposure & off-tile warnings |
| 7 | `Open in CONTAIN` handover transfer | **PASS** | Navigates to `#contain` and displays `REACT handover context` banner (`ho-...`, `Simulated (+48h)`, `8.17 km²`, `Ground-truth labels: Excluded`) |
| 8 | Browse full 850-incident catalogue, search `KELLY`, forecast `120×90` CA wildfire | **PASS** | Finds `CA4185912384020230815`, renders tilted Northern CA coastline extent, runs `211 ms` live CPU forecast (`0.63 → 4.63 km²`) |
| 9 | Offline `Grid` basemap fallback | **PASS** | Clean dark local coordinate grid with vector & raster overlays intact |
| 10 | Cross-module navigation regression | **PASS** | `Overview`, `Risk analysis` (PREVENT v3), `Containment`, `Simulation`, `Blackout` all render cleanly |
| 11 | Disconnected API mode (`page.route` abort) | **PASS** | Honest `Backend API offline` banner appears and `Run forecast` stays disabled |

## 2. Errors & Responsive Checks

- **`page_errors`:** `[]` (**0**)
- **`console_errors`:** `[]` (**0** — external tile errors filtered separately)
- **`failed_api_requests`:** `[]` (**0**)
- **Layout metrics:**
  - `1440×900`: `scrollWidth=1440`, `scrollHeight=1090`, map `779×540 px`
  - `1280×720`: `scrollWidth=1280`, `scrollHeight=1004`, map `627×410 px`
- **Horizontal overflow (`scrollWidth > innerWidth + 2`):**
  - `1440×900`: `false` · `1280×720`: `false` · `1024×768`: `false` · `768×1024`: `false` · `390×844`: **`false`** (fixed after initial pass detected `390×844` overflow!)

## 3. Issues Found & Fixed During Visual Screenshot Audit

1. Timeline `Play` button contrast bug (`.rf-timeline button` overrode `.primary` orange background) — fixed via `.rf-timeline .rf-play-btn`.
2. Config-row `<select>` overflow under `Cache` checkbox — fixed by switching `.rf-config-row` to CSS Grid with `min-width: 0; width: 100%`.
3. Mobile `390×844` horizontal overflow — fixed with responsive 2-column chip grid and stacked controls.
4. `New-burn probability` overlay stacking order — raised above solid mask fill (`zIndex: 278`) when explicitly toggled on.
5. `CONTAIN` handover header wrapping (`ho-...` ID) — stacked cleanly with `word-break: break-all`.

## 4. Captured Screenshots

- [`01_forecast_loaded_1440x900.png`](screenshots/01_forecast_loaded_1440x900.png)
- [`02_forecast_1280x720_fold.png`](screenshots/02_forecast_1280x720_fold.png)
- [`03_forecast_predicted_1440x900.png`](screenshots/03_forecast_predicted_1440x900.png)
- [`04_forecast_prob_fuel_1440x900.png`](screenshots/04_forecast_prob_fuel_1440x900.png)
- [`05_forecast_evaluation_1440x900.png`](screenshots/05_forecast_evaluation_1440x900.png)
- [`06_contain_handover_1440x900.png`](screenshots/06_contain_handover_1440x900.png)
- [`07_forecast_ca_large_1440x900.png`](screenshots/07_forecast_ca_large_1440x900.png)
- [`08_forecast_offline_grid.png`](screenshots/08_forecast_offline_grid.png)
- [`09_forecast_mobile_390x844.png`](screenshots/09_forecast_mobile_390x844.png)
