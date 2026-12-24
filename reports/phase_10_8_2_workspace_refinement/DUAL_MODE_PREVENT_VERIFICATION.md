# Dual-Mode PREVENT Verification — Phase 10.8.2

**Branch:** `feat/phase-10.8.2-workspace-refinement`  
**Component:** `frontend/src/PreventRegion.jsx` (reusing existing `fireline/prevent_geospatial/` backend unchanged)

## 1. Summary

PREVENT now provides two cleanly separated assessment modes via a segmented control (`.rf-mode-bar`) directly below the page heading, matching the REACT workspace pattern:

| Mode | Default Region | Temporal Semantics | Supported Horizons | Data Source | Verified Live E2E Output |
|---|---|---|---|---|---|
| **`Current conditions`** *(default)* | Mudumalai Forest Region (proposed BBOX `[76.5407, 11.5512, 76.5993, 11.6088]`, Tamil Nadu, India) | Current date & resolved local timezone (`12:00 LST`) | `Current (0h)`, `+24h`, `+48h`, `+72h`, `+96h` *(gated by backend `horizon_availability`)* | `forecast_open_meteo` (live or fresh v3 cache) | `24.74 High` (`Range 23.5–30.3`, `+24h` screenshot `26.03 High`, `28.8 °C`, `42% RH`, `7.3 km/h`, `2026-12-25 07:00 UTC`) |
| **`Historical replay`** | Kelly Fire (`[-123.8840, 41.8290, -123.8070, 41.8870]`, Del Norte County, CA, USA) | Pre-fire `2023-08-14` (`12:00 LST` / `20:00 UTC`), quick pills for `T−3d` (`2023-08-12`), `T−2d` (`2023-08-13`), `T−1d` (`2023-08-14`) | `0h` only *(future horizons disabled to preserve strict temporal causality)* | `reanalysis_era5` (`120d` spin-up, retrospective reanalysis) | **`57.82 Extreme`** (`35.8 °C`, `21% RH`, `12.6 km/h`, `DFMC est. 5.0%`, `2023-08-14 20:00 UTC`) |

## 2. Scientific Integrity Checks

- **`ignition_probability: null` preserved** in both modes (rendered explicitly as `Unavailable (null)`).
- **Fixed EFFIS/GWIS 2021 thresholds unchanged** — no rescaling, tuning, or artificial score amplification.
- **No silent stale/historical substitution:** `Current conditions` shows `forecast_open_meteo` valid time (`2026-12-25 07:00 UTC`) and cache age metadata; `Historical replay` clearly labels `Retrospective ERA5` and distinguishes reanalysis from an archived operational forecast.
- **Coarse resolution honesty:** Mudumalai clearly displays `~9–25 km (2 cells)`; Kelly Fire displays `~9–25 km (1 cell)`.
- **Mode-appropriate handover:**
  - *Current conditions → REACT:* transfers current BBOX **only** with `searchLatest: true`, sets search date to today UTC, clears stale scene selection, and displays Sentinel-2 revisit disclaimer (`~5 days`, *not continuous real-time monitoring*).
  - *Historical replay (Kelly preset) → REACT:* transfers exact shared Kelly BBOX + curated `2023-08-15` / `S2B_10TDM_20230815_0_L2A` context with explicit banner stating PREVENT did not predict exact ignition timing.
  - *Historical replay (arbitrary custom BBOX) → REACT:* transfers BBOX + explicit `searchDate` only; never assumes a future wildfire.

## 3. Visual Evidence

- Before: `screenshots/before_02_prevent_1920x1080.png`
- After (`Current conditions`, Mudumalai `+24h`): `screenshots/after_02_prevent_current_mudumalai_1920x1080.png`
- After (`Historical replay`, Kelly `2023-08-14`): `screenshots/after_03_prevent_historical_kelly_1920x1080.png`
- After (`1366×768` dual-mode layout): `screenshots/after_07_prevent_dual_mode_1366x768.png`
