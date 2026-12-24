# Phase 10.3.7 — Authentic Sentinel-2 RGB Imagery & Active-Fire Segmentation Comparison

**Date:** 2026-12-23  
**Repository:** `D:\ooty-hacks`  
**Branch:** `feat/phase-10.3.5-satellite-react` (branched from `cf42e1f`, base before Phase 10.3.7: `402f112`)  
**Scope:** Final REACT visualization enhancement before freezing REACT development ahead of Phase 10.4 CONTAIN integration. No scientific engines added, no retraining performed, no detection thresholds (`0.60`, `T = 1.0047`) changed, and no locked 2024 holdout accessed.

---

## 1. Critical Remote-Sensing Fix Discovered During Implementation

While inspecting pixel percentiles of the Phase 10.3.5 cached Kelly Fire Day 0 Sentinel-2 L2A GeoTIFF (`S2B_10TDM_20230815_0_L2A`) before rendering RGB composites, **98.9% of `B04` (Red), 98.3% of `B02` (Blue), 97.9% of `B03` (Green), and 95.8% of `B12` (SWIR-2) pixels were clamped at `1` DN** — producing a near-black image.

### Root Cause
Element84 Earth Search v1 (`sentinel-2-l2a`) sets `earthsearch:boa_offset_applied: true` on PB `>= 04.00` items (including all 7 previously cached `PB 05.09` scenes), meaning the public COG pixel values are **already zero-baseline BOA reflectance × 10000**. Phase 10.3.5's `acquisition.py` checked only `s2:processing_baseline >= 4.0` and subtracted `-1000` DN a **second time**.

### Evidence (`S2B_10TDM_20230815_0_L2A`, primary Kelly Fire BBOX)
| Band | Stale double-subtracted (`p50` / `% == 1`) | Authentic zero-baseline COG (`p50` / `% == 1`) | Physical check |
|---|---:|---:|---|
| `B02` (Blue) | `1` / `98.3%` | `235` / `0.0%` | `0.024` conifer forest BOA |
| `B03` (Green) | `1` / `97.9%` | `438` / `0.0%` | `0.044` conifer forest BOA |
| `B04` (Red) | `1` / `98.9%` | `263` / `0.0%` | `0.026` conifer forest BOA |
| `B8A` (NIR) | `1849` / `0.0%` | `2849` / `0.0%` | `NDVI ≈ (2849−263)/(2849+263) = 0.83` |
| `B11` (SWIR-1) | `235` / `14.3%` | `1235` / `0.0%` | `0.124` conifer forest BOA |
| `B12` (SWIR-2) | `1` / `95.8%` | `536` / `0.0%` | `max = 13675` active fire core |

### Fix Applied (`fireline/react_satellite/acquisition.py`)
- Added `_provider_boa_offset_already_applied(props)` inspecting `earthsearch:boa_offset_applied is True`.
- Set `pb04_offset_required = _pb04_or_newer(props) and not _provider_boa_offset_already_applied(props)`.
- Versioned `_cache_key` with `|rad=zbo1|` so stale double-subtracted cache entries can never be reused.
- Removed 21 stale double-subtracted cache files inside gitignored `artifacts/react_satellite_cache/scenes/` and re-acquired all 6 documented Kelly Fire scenes cleanly.
- Updated `fireline/react_satellite/default_scenario.json` (`provider_boa_offset_applied: true`, `pb04_offset_applied: false`).

### Impact on Live Unchanged `SegFormerWildfire` v1.1 Detections (Kelly Fire BBOX)
| Date | Scene ID | Local SCL Cloud | Observable | Stale Double-Subtracted | Authentic Zero-Baseline | Regime | Stretch Hi (DN) | Det. Time (CPU) |
|---|---|---:|---:|---|---|---|---:|---:|
| `2023-08-15` (default) | `S2B_10TDM_20230815_0_L2A` | `0.0%` | `100.0%` | `33 px (1.32 ha)`, `3` reg | **`34 px (1.36 ha)`, `3` reg** | `L1C_TOA_or_offset` | `2500.0` | `108.0 ms` |
| `2023-08-18` | `S2B_10TDM_20230818_0_L2A` | `100.0%` | `0.0%` | `insufficient_usable_imagery` | `insufficient_usable_imagery` | `L1C_TOA_or_offset` | `12000.0` | `1.4 ms` |
| `2023-08-23` | `S2A_10TDM_20230823_0_L2A` | `12.53%` | `84.28%` | `127 px (5.08 ha)`, `14` reg | **`141 px (5.64 ha)`, `14` reg** | `L1C_TOA_or_offset` | `4568.6` | `161.7 ms` |
| `2023-08-25` | `S2B_10TDM_20230825_0_L2A` | `56.40%` | `30.09%` | `no_fire_detected` | `no_fire_detected` | `L1C_TOA_or_offset` | `6651.8` | `149.0 ms` |
| `2023-08-28` | `S2B_10TDM_20230828_0_L2A` | `92.15%` | `3.22%` | `insufficient_usable_imagery` | `insufficient_usable_imagery` | `L1C_TOA_or_offset` | `5703.6` | `3.2 ms` |
| `2023-08-30` | `S2A_10TDM_20230830_0_L2A` | `0.86%` | `99.14%` | `520 px (20.80 ha)`, `44` reg | **`613 px (24.52 ha)`, `46` reg** | `L1C_TOA_or_offset` | `2500.0` | `173.2 ms` |

**Day 0 Offline Spread Forecast Verification (`S2B_10TDM_20230815_0_L2A`, cached raw source, live inference):**
- `logistic+guided_net` (`phase3_v1`, `+24h`): `0.07 → 2.86 km²` (`555.28 ms`); `+48h` in browser: `0.07 → 4.62 km²` (`327 ms`).
- `rothermel_travel_time` (`+24h`): `0.07 → 0.56 km²` (`26.96 ms`).
- `anisotropic_ca` (`+24h`): `0.07 → 0.95 km²` (`49.44 ms`).
- `isotropic_ca` (`+24h`): `0.07 → 0.63 km²` (`17.65 ms`).

> **Note:** Active-fire detection counts are **never hardcoded** anywhere in application code; the UI and tests read live output directly from `SegFormerWildfire` v1.1. The previously reported `33 px (1.32 ha)` reflected the double-subtracted cache; authentic zero-baseline Sentinel-2 L2A produces `34 px (1.36 ha)`.

---

## 2. Implementation Summary

### Backend (`fireline/react_satellite/`)
- **`overlays.py`** — Added display-only native-CRS PNG generators (zero mutation of model input tensors):
  - `render_native_natural_rgb_rgba(arr6, valid_mask)`: Natural-colour composite `R=B04, G=B03, B=B02` from the already-acquired 6-band 20 m stack (`[B02, B03, B04, B8A, B11, B12]`), standard Sentinel-2 `[0, 2500]` DN (`0.00–0.25` reflectance) with sRGB `γ = 1/2.2` on land/clear scenes, adaptive ceiling up to `12000` DN when `p98 > 3000` so clouds retain detail instead of clipping pure white. NoData rendered transparent (`alpha = 0`).
  - `build_fire_overlay_rgba(fire_mask)`: Exact 1:1 native 20 m RGBA overlay (`#ff451c`), using **8-connected inner-boundary erosion** (`mask & ~binary_erosion(mask)`) for a 1-px opaque contour inside predicted pixels + semi-transparent fill on interior pixels — **zero dilation / zero enlargement**.
  - `composite_annotated_rgb_png(rgb_rgba, fire_mask, opacity)`: Server-side alpha composite for downloadable annotated PNG matching the user's current opacity slider.
  - `build_native_comparison_artifacts(...)`: Disk-caches **only** the pure unannotated RGB PNG (`artifacts/react_satellite_cache/rgb_composites/<sha20>.png`). The active-fire overlay PNG and `segmentation_result_id` (`sha256(fire_mask.tobytes())[:16]`) are always generated live from the current inference result.
- **`service.py`** — Comparison generation runs inside `try/except` in `_execute_detection(...)` so a rendering failure sets `comparison.status = "failed"` without invalidating an otherwise successful detection job. Handles `ready`, `no_fire_detected`, `insufficient_usable_imagery`, `missing_rgb_bands`, and `failed`. Stores lightweight PNG bytes inside the owner-scoped LRU cache (never embedding base64 blobs in detection JSON).
- **`api.py`** — Added owner-scoped endpoints:
  - `GET /api/v1/react/satellite/detections/{detection_id}/comparison`
  - `GET /api/v1/react/satellite/detections/{detection_id}/images/original-rgb.png?download=0|1`
  - `GET /api/v1/react/satellite/detections/{detection_id}/images/fire-overlay.png`
  - `GET /api/v1/react/satellite/detections/{detection_id}/images/annotated-rgb.png?opacity=0.72&download=0|1`
  - Response headers carry `X-Detection-Id`, `X-Scene-Id`, `X-Segmentation-Result-Id`, `X-Prediction-Cached: false`, and `X-Source-Cached: true|false`.

### Frontend (`frontend/src/`)
- **`SatelliteComparison.jsx`** (new) — Placed directly below `.sr-workspace` under title **`Satellite imagery & fire detection`**:
  - Desktop equal-width 2-column grid (`Original Sentinel-2 imagery` | `Detected active-fire regions`); vertically stacked at `≤ 860px`.
  - Authenticated blob loading (`Authorization: Bearer` when token present in `sessionStorage`), `AbortController` cancellation, immediate `URL.revokeObjectURL` cleanup on change/unmount.
  - Controls: overlay visibility toggle, opacity slider (`10%–100%`, client-side only — zero server calls), synchronized zoom (`100%–1000%`, `image-rendering: pixelated` at `≥ 200%`) & pointer-drag pan, reset view, fullscreen expand modal (`createPortal` to `document.body`, `z-index: 2500`, `Esc` closes), Download RGB, and Download Annotated (at current opacity).
  - Compact 13-field metadata grid beneath panels (product ID, UTC timestamp, platform, product type, `B04/B03/B02`, native `10 m (20 m stack)`, detection `20 m native`, observable coverage, local SCL cloud cover, live fire pixels, native footprint ha, model identity + short SHA-256, source cache status).
- **`SatelliteReact.jsx`** — Mounted `SatelliteComparison` below `.sr-workspace`; cleared stale detection/comparison state immediately on BBOX redraw/clear, preset switch, date edit, or scene switch.
- **`style.css`** — Added `.sc-*` theme styles matching FIRELINE dark theme and orange accents; fixed `.sr-wrap .rf-chart` sizing/overflow so X-axis horizon labels (`T0`..`+48h`) render unclipped; added `.sc-meta-item.wide` so `Product ID`, `Model`, and `Source cache` stay readable without ellipsis truncation.

---

## 3. Spatial Alignment & Provenance Verification

- **Same acquisition & exact grid:** Both panels render the exact same `original-rgb.png` blob (`sameSrc: true`, `324 × 326 px`, `EPSG:32610`, row 0 = North).
- **Resolution disclosure:** Source Sentinel-2 L2A `B02/B03/B04` are `10 m` native; reused bilinearly from the acquired `20 m` 6-band detection stack so RGB and the `20 m` `SegFormerWildfire` mask align 1:1 with zero reprojection or mask distortion.
- **No basemap substitution:** Esri/Google/stock basemaps are never used in the comparison panels. Live browser canvas sampling measured `meanGreen = 118.32` (authentic vegetated canyon terrain).
- **Zero mask dilation:** Verified by unit test (`np.array_equal(ov[..., 3] > 0, fire_mask > 0)`) and live Kelly Fire API test (`(ov[..., 3] > 0).sum() == 34`, unmarked pixels byte-identical between `original_rgb` and `annotated_rgb`).
- **Cache transparency:** Cached raw Sentinel-2 COGs remain valid source inputs for offline demos; `source_imagery_from_cache = true` and `prediction_is_cached = false` are surfaced explicitly in both API headers and UI metadata (`Cached raw source · Live inference`).

---

## 4. Automated Verification & Protected Assets

| Check | Result |
|---|---|
| Full Python regression suite (`py -3.11 -m pytest -ra -q`) | **`319 / 319` passed** (`2m36s`, 0 failures; 314 prior + 5 new Phase 10.3.7 tests in `tests/test_satellite_rgb_comparison.py`) |
| Frontend production build (`npm run build` / Vite `6.4.6`) | **Passed** (`4.88 s`, `index-Cv92ofDm.js 577.81 kB`, `index-BThQqqnP.css 74.07 kB`) |
| `outputs/blackout/blackout_submission.csv` SHA-256 | `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a` (MATCH) |
| `releases/phase52_v4.zip` SHA-256 | `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` (MATCH) |
| `releases/phase3_v1.zip` SHA-256 | `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf` (MATCH) |
| `releases/fireline_phase6_integration.zip` SHA-256 | `50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8` (MATCH) |
| `best_checkpoint.pt` SHA-256 | `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` (MATCH) |
| `norm_stats.json` SHA-256 | `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659` (MATCH) |
| `D:\Pyro Gaurd` source repository | `CLEAN` (read-only, untouched) |

---

## 5. Live Chrome Browser E2E Verification (`frontend/test/e2e_phase10_3_7.mjs`)

- **Errors:** `0` page errors, `0` console errors, `0` failed `/api/` requests.
- **Measured Day 0 end-to-end UI detection + PNG load:** `1345 ms` (cached RGB composite, live model inference); `2384 ms` on cold RGB composite write.
- **Panel geometry (1440×900):** Original `[552, 520]` vs Annotated `[552, 520]`, natural image `[324, 326]`, `sameSrc: true`, `leftHasOverlay: false`, `rightHasOverlay: true`, `meanGreen: 118.32`.
- **Client-side controls:** Opacity slider (`0.40` verified), mask toggle (`off`/`on`), synchronized zoom (`244%`, identical CSS transform on both panels), fullscreen modal (`Esc` close), reset view, and PNG downloads (`S2B_10TDM_20230815_0_L2A_original_rgb.png`, `S2B_10TDM_20230815_0_L2A_fire_detected_rgb.png`) — **zero extra `/api/` calls** for opacity/toggle/zoom/pan.
- **Workflows verified:** Day 0 detection (`34 px · 1.36 ha`), all 13 metadata fields, `+48h` `logistic+guided_net` forecast (`0.07 → 4.62 km²`), stale-image clearing on preset switch to `2023-08-30` (`613 px · 24.52 ha`), cloud-obscured `2023-08-18` (`100.0%` SCL cloud, zero markings), mobile `390×844` vertical stacking (`stackedVertically: true`, `overflowX: false`).

### Bugs Caught & Fixed During Visual Screenshot Inspection
1. **Fullscreen modal z-index bleed:** Leaflet controls/legend rendered over `.sc-modal-backdrop` (`z-index: 60`). Fixed via `createPortal(..., document.body)` + `z-index: 2500`.
2. **Chart X-axis label clipping:** `.sr-wrap .rf-chart` had `overflow: hidden`, slicing `T0`..`+48h` labels vertically. Fixed with `flex-shrink: 0; min-height: 185px; overflow-x: clip; overflow-y: visible;` and `.sr-wrap .rf-plot` bottom margin.
3. **Metadata truncation:** Applied `.sc-meta-item.wide` (`grid-column: span 2`) to `Product ID`, `Model`, and `Source cache`.

### Captured Screenshots (`reports/phase_10_3_7/screenshots/`)
- `01_kelly_day0_comparison_1440x900.png` — Side-by-side Day 0 natural-colour RGB & active-fire front at smoke plume root + 13-field metadata grid.
- `02_kelly_day0_zoomed_in_1440x900.png` — Synchronized `244%` pixelated 20 m inspection.
- `03_kelly_day0_fullscreen_1440x900.png` — Fullscreen portal modal (zero z-index bleed).
- `04_kelly_day0_forecast_48h_1440x900.png` — Live `+48h` `logistic+guided_net` forecast with unclipped X-axis chart labels.
- `05_kelly_day15_20230830_1440x900.png` — Multi-cluster Day 15 progression (`613 px · 24.52 ha`).
- `06_kelly_cloud_20230818_1440x900.png` — Cloud-obscured scene (`100.0%` local SCL cloud, honest warning, zero markings).
- `07_kelly_day0_comparison_390x844.png` — Responsive mobile vertical stacking with zero horizontal overflow.
- `08_kelly_day0_fullpage_1440x900.png` — Full-page layout from header through metadata footer.

---

## 6. Known Limitations & Exposure Disclosures

- **Display resolution:** `B02/B03/B04` are displayed at `20 m` (reused from the acquired 6-band detection stack) rather than re-streaming separate `10 m` COGs; native `10 m` source resolution is explicitly disclosed alongside `20 m` display/detection resolution.
- **No-fire / cloud semantics:** `no_fire_detected` and `insufficient_usable_imagery` never prove absence of wildfire (sub-pixel, smoldering, or smoke/cloud-obscured fires can be missed).
- **Kelly Fire exposure:** Detection model (`SegFormerWildfire` v1.1, trained Aug 2020) is **unexposed**; spread hybrid model (`logistic+guided_net`, `phase3_v1`) classifies Kelly Fire as **`val_2023_wildfire`** (not 2019 training set, not locked 2024 holdout). This curated replay is **not** independent scientific validation.
- **Pre-existing local demo files:** Optional read-only Indian `D:\Pyro Gaurd` subsets remain unaffected. Any Element84 scene cached before Phase 10.3.7 without `rad=zbo1` in its key is automatically bypassed by the new cache key.
- **Freeze notice:** REACT development is now frozen upon commit of Phase 10.3.7, awaiting approval before beginning Phase 10.4 CONTAIN integration.
