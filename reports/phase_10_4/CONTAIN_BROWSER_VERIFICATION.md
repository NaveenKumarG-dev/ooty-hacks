# CONTAIN Browser End-to-End Verification Report

**Milestone 10.4.8** · Script: [e2e_phase10_4.mjs](file:///D:/ooty-hacks/frontend/test/e2e_phase10_4.mjs) · Summary: [contain_browser_verification.json](file:///D:/ooty-hacks/reports/phase_10_4/contain_browser_verification.json)

## 1. Execution Result

- **Result:** **`PHASE_10_4_E2E_OK`**
- **Page errors:** `0`
- **Console errors:** `0`
- **Failed API requests (`>=400`):** `0`
- **Mobile horizontal overflow (`390×844`):** `false`

## 2. Verified User Workflows

| Workflow | Status |
|---|---|
| Open REACT Satellite tab, verify directional wind arrows (`16` arrows, `0` circles) | Passed |
| Execute genuine Kelly Fire Day 0 SegFormer detection & RGB comparison | Passed |
| Execute `logistic+guided_net` `+48h` forecast, select T0 frame | Passed |
| Click `Open in CONTAIN`, verify `sho-*` handover transfer & `active_fire_lower_bound_proxy` badge | Passed |
| Validate 5 auto-placed default units on terrain | Passed |
| Run matched 12 h `rolling` simulation (`0.07 → 0.30 km²` unc vs `0.17 km²` ctrl, `+0.13 km²`, `56.5%`, `18/18` interventions, `0` violations) | Passed |
| Inspect `Agents`, `Assign`, `Effect.` (`VERIFIED OK`), `Feasib.` tabs | Passed |
| Switch `Side-by-side` ↔ `Diff overlay` ↔ `Avoided area` with zero blank panes / zero `NaN` errors | Passed |
| Scrub timeline & play/pause confirming **`0` JSON API calls during playback** | Passed |
| Change fleet to `Limited`, rerun, verify changed output (`0.22 km²` ctrl, `+0.08 km²`, `34.8%`, `8/8` interventions) | Passed |
| Load synthetic `infeasible` fixture, verify honest warnings (`NOT declared contained` / `constrained`) | Passed |
| Load synthetic `wind` fixture with offline `Grid` basemap (`0.76` vs `0.11 km²`, `+0.65 km²`, `86.7%`) | Passed |
| Verify mobile `390×844` layout and bottom navigation stacking isolation | Passed |
| Cross-module navigation (`#overview`, `#risk`, `#blackout`) | Passed |

## 3. Defects Caught & Fixed During Browser Verification

1. **Duplicate `<ContainWorkspace />` mount in `main.jsx`:** Header subtitle ternary accidentally matched our edit target. Fixed cleanly.
2. **Stacked vertical basemap switcher:** Added explicit horizontal flex styling on `.ct-toolbar .rf-basemaps`, fitting the full timeline bar above the fold at `1440×900`.
3. **Detached Leaflet pane & `Invalid LatLng (NaN, NaN)`:** Toggling `Diff overlay` unmounted the left Leaflet `<div>`. Fixed by keeping both map panes mounted (`display: none` when single) and guarding `syncToPeer` on loaded state & finite center/zoom.
4. **Mobile bottom nav bleed-through:** Added `isolation: isolate; z-index: 1` on `.ct-map-card` so Leaflet panes never paint over fixed navigation bars.

## 4. Legacy `smoke.mjs` Note

Running `npm --prefix frontend test` (`frontend/test/smoke.mjs`, authored for the pre-Phase-10.2 static mock UI) exited at line 36 (`0 !== 5` expecting 5 `.band` divs on `#risk` after `PreventRegion` replaced the mock panel). This is an expected pre-existing selector mismatch unrelated to Phase 10.4 regressions; `e2e_phase10_4.mjs` and `verify_wind_arrows.mjs` cover the active production workspaces.

## 5. Screenshots

- [01_react_kelly_ready_for_handover.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/01_react_kelly_ready_for_handover.png)
- [02_contain_kelly_imported_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/02_contain_kelly_imported_1440x900.png)
- [03_contain_kelly_standard_overview_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/03_contain_kelly_standard_overview_1440x900.png)
- [04_contain_kelly_agents_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/04_contain_kelly_agents_1440x900.png)
- [05_contain_kelly_feasibility_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/05_contain_kelly_feasibility_1440x900.png)
- [06_contain_kelly_diff_overlay_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/06_contain_kelly_diff_overlay_1440x900.png)
- [07_contain_kelly_mid_timeline_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/07_contain_kelly_mid_timeline_1440x900.png)
- [08_contain_infeasible_warning_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/08_contain_infeasible_warning_1440x900.png)
- [09_contain_wind_offline_grid_1440x900.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/09_contain_wind_offline_grid_1440x900.png)
- [10_contain_mobile_390x844.png](file:///D:/ooty-hacks/reports/phase_10_4/screenshots/contain/10_contain_mobile_390x844.png)
