# FIRELINE — Page-Specific UI Refinements (Phase 10.6.2)

Scope: Desktop and laptop resolutions (`1920×1080`, `1440×900`, `1366×768`). Zero scientific, API, model, or coordinate changes.

## 1. Overview Dashboard (`#overview`)
- Replaced detached unlabeled purple circular SVG gauge in `Growth probability` with a clean inline horizontal progress bar tied directly to `growth_probability`.
- Tightened KPI card padding, quick-link padding, and map minimum height (`clamp(380px, 28vw, 510px)`).
- **Measured result (`1920×1080`):** `scroll_h` reduced from `1088px` → `1080px` (exact single-screen fit).

## 2. PREVENT — Risk Analysis (`#risk`)
- Preserved the authentic stepped weather-cell boundary inside the mudumalai FWI overlay (verified real boundary between 2 coarse `~9–25 km` weather grid cells — not smoothed or altered).
- Standardized shell spacing (`--rail: 200px`), header sizing, and tabular KPI formatting (`1080px` exact fit at `1920×1080`).

## 3. REACT — Historical Incident Forecasting (`#forecast`)
- Added `fitToModelWindow()` computing bounds from `envData.spatial.model_extent_geojson`.
- Auto-fits the `6.4×6.4 km` REACT computation window when loading/completing forecasts so spread plumes and cyan wind arrows are immediately legible even on large incidents (`KELLY` `120×90 @ 300 m`).
- Added dual camera controls: **Fit forecast window** (`Scan`) and **Fit full incident** (`LocateFixed`).

## 4. REACT — Satellite Wildfire Detection (`#forecast`, Satellite mode)
- Grouped `.sr-toolbar` into two logical `.sr-tb-group` clusters so `Run detection` no longer orphans onto a second row alone at `1366×768`.
- Added user-initiated **`View RGB comparison ↓`** smooth-scroll button inside the `Detect` tab when comparison imagery is ready.
- **RGB Comparison Redesign (`SatelliteComparison.jsx` + `style.css`):** Removed `max-height: 520px` mismatch on `.sc-viewport`; constrained `.sc-grid` (`max-width: 1120px; margin: 0 auto`) so both square `324×326` Sentinel-2 panels render edge-to-edge with **zero black side letterboxing**, identical pixel scale, zero cropping, and exact mask alignment.
- Balanced `.sc-meta-grid` into a **symmetrical 6-column × 3-row layout** (`2+2+2`, `1+1+1+1+1+1`, `1+1+2+2`), eliminating trailing empty space and untruncating `Product type` (`Sentinel-2 L2A (BOA COG)`) and `Acquired (UTC)` (`2023-08-15 19:13:02 UTC`).

## 5. CONTAIN — Autonomous Wildfire Containment (`#contain`)
- **Fixed P1 KPI clipping:** Added `sideBodyRef` in `ContainWorkspace.jsx` resetting `.ct-side-body.scrollTop = 0` on tab change and run completion so all 8 KPI cards (`Initial proxy`, `Uncontrolled`, `Controlled`, `Net avoided`, `Growth red.`, `Interventions`, `Violations`, `Optimizer`) are immediately visible.
- **Fixed P1/P2 Diff Overlay black rectangle:** Replaced delayed single `setTimeout(80)` invalidation in `ContainMaps.jsx` with double-`requestAnimationFrame` + fallback `invalidateSize({ animate: false, pan: false })` and explicit `redraw()` on tile layers when switching between `Side-by-side`, `Diff overlay`, `Avoided area`, and fullscreen.
- **Viewport-aware workspace height:** Replaced rigid `.ct-maps-wrap { height: 416px }` / `.ct-side-panel { max-height: 540px }` with `clamp(390px, calc(100vh - 290px), 660px)` and `clamp(470px, calc(100vh - 210px), 740px)`.
- Grouped `.ct-toolbar` into two clean `.ct-toolbar-group` clusters for crisp `1366×768` laptop wrapping.
- Added subtle drop-shadow & hover scale on agent markers (zero coordinate offsets!).
- Replaced plain offline notice with structured 3-column card (`Unavailable` / `Why` / `Next step`) and left-aligned heading icon.

## 6. Simulation Workspace (`#simulation`)
- Clarified misleading scrubber range (`Step 6 / 72` looked 100% filled): kept `<input type="range">` honestly bound to computed history (`Rewind computed: 6 / 6`) and added explicit horizon readout (`Horizon: 6 / 72 (8.3%)`) plus a sleek 3px full-horizon progress bar beneath the playback bar.

## 7. BLACKOUT Workspace (`#blackout`)
- Compacted `.bo-layer-tabs` labels/padding so all **9 layer tabs** fit on **one clean row** at both `1920×1080` and `1366×768` (eliminated orphaned `Conflicts` tab).
- Replaced stretched `.stack` with `.bo-right-stack` (`display: flex; flex-direction: column; align-self: start;`) so `Evaluation status` uses natural content height — **compacting total page height by −135 px at `1920×1080` (`1940px → 1805px`) and −141 px at `1366×768` (`2174px → 2033px`)**.
- Shortened planner dropdown labels (`Tactical · 60 min (v2_candidate_gen_only)`, `Strategic · 120 min (v2_marginal_expected)`) so they never truncate even at `1366×768`.
- Added explicit `+30m` / `+60m` labels beside both values in `E[new spread]`.
- Fixed missing space typo (`or outputs/blackout/blackout_submission.csv`).
- Prevented isolated `Safe` wrap on `Observed ≠ Inferred ≠ Predicted · Unobserved ≠ Safe` via `.bo-sem-line`.
- Applied `tabular-nums` and right-aligned numeric columns on Sensor Reliability and Official U1–U6 Fleet tables.
- Upgraded offline fallback notice to the standardized 3-column structured card.
