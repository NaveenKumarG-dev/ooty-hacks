# Phase 10.2.2 — Actual Chrome Browser Verification Report

**Script:** [`frontend/test/e2e_phase10_2_2.mjs`](file:///d:/ooty-hacks/frontend/test/e2e_phase10_2_2.mjs)  
**Machine-readable results:** [`browser_e2e_results.json`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/browser_e2e_results.json)  
**Browser:** Headless Google Chrome (`playwright-core`, `channel: "chrome"`)  
**Servers tested:** Isolated fresh PREVENT v3 FastAPI (`127.0.0.1:8005`) + Vite preview (`127.0.0.1:5175` proxied via `FIRELINE_BACKEND`) serving rebuilt `dist/assets/index-OPaFMeTf.js` + `index-BsAoK1Ve.css`. Both temporary daemons terminated cleanly after testing.  
**Timestamp:** `2026-12-23T09:04:55Z` · **Duration:** `39 s` · **Exit code:** **`0`** · **`page_errors`:** **`[]`**

---

## 1. Functional Check Matrix

| Workflow Tested | Result | Measured Evidence |
|---|---|---|
| Button renamed (`Run risk analysis`) | **PASS** | `checks.button_renamed: true` (other pages untouched) |
| Default Mudumalai live/cached run | **PASS** | `FWI = 27.96` (`High`), `4,096 / 4,096 (100.0% · 41.17 km²)` |
| No forced ~20% quintile distribution | **PASS** | `checks.not_forced_20pct: true` (`0%` Low/Moderate/Very High/Extreme) |
| Honest ignition probability notice | **PASS** | `"Ignition probability: Unavailable — Calibrated ignition probability is not available for this region."` |
| Forecast horizon switching (`Current→96h`) | **PASS** | Current `27.96`, 24h `24.42`, 48h `25.52`, 72h `26.46`, 96h `26.13` (all enabled) |
| All 7 primary layer switches | **PASS** | `Fire weather danger`, `FFMC`, `Drought (DC)`, `ISI`, `Veg. moisture (NDMI)`, `Local landscape`, `Relative (legacy)` all enabled & clickable |
| Legacy warning banner | **PASS** | Explicit `"NOT absolute fire danger"` & `"~20%"` warning displayed |
| Cell inspection (dual resolution) | **PASS** | `R39C24 · 11.5733°N, 76.5631°E` separates `Fire weather (~9–25 km)` from `Local landscape (10–30 m)` |
| Zoom / pan / center controls | **PASS** | Zoom in + Center map exercised before click |
| BBOX edit & dynamic subtitle (**Ooty**) | **PASS** | Subtitle switched to `Custom region (11.410°N, 76.713°E)`; `FWI = 15.29 Moderate` (`4,072` land, `24` masked water) |
| 3rd distinct region (**Gadchiroli**) | **PASS** | Subtitle `Custom region (19.980°N, 80.252°E)`; `FWI = 29.57 High` (`4,096`, `100%`) |
| Historical monsoon (`2026-06-03`) | **PASS** | `FWI = 0.04` (**`Low`, `4,096 / 4,096 = 100%`**); `+72 h` button disabled (causal!) |
| Historical dry peak (`2026-03-15`) | **PASS** | `FWI = 58.63` (**`Extreme`, `4,096 / 4,096 = 100%`**); `+72 h` button disabled (causal!) |
| Offline Grid + local recomputation | **PASS** | `Offline Grid` basemap + `Cached real inputs` badge verified |
| Uncached offline error (`404`) | **PASS** | Honest alert: `"Offline mode requested, but no cached v3 static terrain/land-cover bundle exists for BBOX [78.0, 12.0, 78.06, 12.06]."` |
| Backend disconnection | **PASS** | `"Recorded data"` dot shown; `Run risk analysis` button disabled |
| Responsive overflow (`1440 / 768 / 320`) | **PASS** | **`0 px` / `0 px` / `0 px`** horizontal overflow |

---

## 2. Captured Browser Screenshots (`reports/phase_10_2_2_prevent_v3/screenshots/`)

- [`01_mudumalai_fwi_default.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/01_mudumalai_fwi_default.png) — Default Mudumalai (`FWI = 27.96 High`, `100%` High, zero forced quintiles)
- [`02_mudumalai_72h.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/02_mudumalai_72h.png) — `+72 h` forecast (`FWI = 26.46 High`)
- [`03_mudumalai_landscape.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/03_mudumalai_landscape.png) — Separate local landscape layer (`10–30 m` DEM slope + WorldCover)
- [`04_mudumalai_ndmi.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/04_mudumalai_ndmi.png) — Sentinel-2 L2A `NDMI` (`20 m`, SCL cloud-masked)
- [`05_mudumalai_legacy_relative.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/05_mudumalai_legacy_relative.png) — Optional legacy `within_grid_rank_v1` layer with relative-only warning
- [`06_cell_inspection.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/06_cell_inspection.png) — Cell `R39C24` dual-resolution inspection card
- [`07_ooty_custom.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/07_ooty_custom.png) — Custom Ooty region (`FWI = 15.29 Moderate`, `24` masked water pixels, dynamic subtitle)
- [`08_gadchiroli_distinct.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/08_gadchiroli_distinct.png) — Distinct Central India Gadchiroli forest (`FWI = 29.57 High`)
- [`09_mudumalai_monsoon_20260603.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/09_mudumalai_monsoon_20260603.png) — Monsoon peak `2026-06-03` (`FWI = 0.04 Low`, `100%` Low, future horizons disabled)
- [`10_mudumalai_dry_20260315.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/10_mudumalai_dry_20260315.png) — Dry peak `2026-03-15` (`FWI = 58.63 Extreme`, `100%` Extreme, future horizons disabled)
- [`11_offline_miss_error.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/11_offline_miss_error.png) — `Offline Grid` uncached BBOX `404` alert
- [`12_backend_disconnected.png`](file:///d:/ooty-hacks/reports/phase_10_2_2_prevent_v3/screenshots/12_backend_disconnected.png) — Disconnected backend fallback state

*Visual QA issue caught & fixed during review:* Global `strong { display: block; font-size: 31px; }` enlarged inline `<strong>` tags inside `.pg-ign-box`, `.pg-warn-box`, and `.pg-res-list`; resolved in `frontend/src/style.css`, rebuilt, and re-verified cleanly.

*Console note:* The `8` `422 (Unprocessable Entity)` browser console entries occurred strictly during sequential single-field edits in `setBboxInputs()` when intermediate coordinates temporarily violated `west < east` or `south < north` (e.g., setting Gadchiroli `West=80.22` before updating `East=76.745`) — confirming backend validation rejected invalid intermediate states cleanly. Zero runtime JS errors (`page_errors: []`).

**Verdict: `GO`**
