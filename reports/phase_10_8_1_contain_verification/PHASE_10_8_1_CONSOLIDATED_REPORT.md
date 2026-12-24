# FIRELINE — Phase 10.8.1 Consolidated Report: CONTAIN Handover & Simulation Integrity Audit

**Branch:** `feat/phase-10.8.1-contain-handover-audit` (branched from `a4a214d`)  
**Verdict:** **GO** — Handover selection is now permanently decoupled from REACT playback, effective start timestamps are accurate (`2023-08-16 07:13 UTC` for `+12h`), genuine computation is verified across 32 matrix scenarios, zero scientific code or protected artifacts were modified, and the `T0` early-intervention baseline reproduces verbatim.

---

## 1. Root-Cause Verdict (Explicit Answer)

Was the observed `3.0%` effectiveness (`2.24 → 3.56 vs 3.52 km²`, `+0.04 km²`, `11/11`, `1` violation) caused by:
- **Backend caching?** **NO.** `InteractiveContainService` has zero simulation-result cache; every run invokes `WildfireSimEnv` fresh with a new `run_id`.
- **Simulation engine / physics bug?** **NO.** Uncontrolled CONTAIN matches REACT physics-only rollouts **to 0.00 km²** (`aniso` `0.30 / 0.95 km²`, `grouped` `0.22 / 0.56 km²`).
- **Insufficient duration?** **NO.** Extending the delayed `+12h` run from `12h → 24h` lowers new-growth reduction further (`3.03% → 1.23%`).
- **Delayed initialization + resource scarcity + model gap?** **YES (EXACT CAUSE).** Starting from the `+12h` hybrid mask (`224` cells / `2.24 km²` — **32× larger** than `T0`'s `7` cells / `0.07 km²`, and **7.5× larger** than `aniso`'s own `+12h` growth) drops `capacity_ratio` from **`1.60 → 0.43`** (`resource_constrained`) and causes **`1` fire-contact unit loss**.
- **Handover coupling & misleading timestamp bugs?** **YES (FIXED).** Pre-Phase-10.8 code (`ReactForecast.jsx`, and `SatelliteReact.jsx` prior to `0bb1ac7`) sent playback `frameIndex` as `frame_index`; `scenario_loader.py` labeled delayed handovers with `forecast_origin_utc` (`2023-08-15 19:13 UTC`) instead of `selected_frame_timestamp_utc` (`2023-08-16 07:13 UTC`); and `ContainWorkspace.jsx` lacked clear `start`/`obs`/`init` summary tags. All three are now fixed cleanly.

---

## 2. Verified Decoupling Matrix (Fresh Browser Session)
| REACT Playback Frame | Explicit Checkpoint Selected | CONTAIN Received | Effective Start UTC | Result (`aniso`, `12h`, `standard`) |
|---|---|---|---|---|
| **`+12h`** (`2.24 km²`) | **`T0 observed`** *(default)* | **`0.07 km²` (`7` cells)** | `2023-08-15 19:13 UTC` | **`0.30 vs 0.17 (+0.13 km², 56.5%, 18/18, viol=0)`** |
| **`+24h`** (`2.86 km²`) | **`T0 observed`** *(default)* | **`0.07 km²` (`7` cells)** | `2023-08-15 19:13 UTC` | Verified |
| **`T0`** (`0.07 km²`) | **`+12h simulated`** | **`2.24 km²` (`224` cells)** | **`2023-08-16 07:13 UTC`** (`obs: 08-15 19:13 UTC`) | **`3.56 vs 3.52 (+0.04 km², 3.0%, 11/11, viol=1)`** |

---

## 3. Deliverables (`reports/phase_10_8_1_contain_verification/`)
1. [`HANDOVER_ROOT_CAUSE_ANALYSIS.md`](HANDOVER_ROOT_CAUSE_ANALYSIS.md)
2. [`CACHE_AND_STATE_VERIFICATION.md`](CACHE_AND_STATE_VERIFICATION.md)
3. [`REACT_CONTAIN_MODEL_COMPATIBILITY.md`](REACT_CONTAIN_MODEL_COMPATIBILITY.md)
4. [`EARLY_VS_DELAYED_INTERVENTION.md`](EARLY_VS_DELAYED_INTERVENTION.md)
5. [`CONTAIN_VERIFICATION_MATRIX.csv`](CONTAIN_VERIFICATION_MATRIX.csv)
6. [`REGRESSION_REPORT.md`](REGRESSION_REPORT.md)
7. [`PHASE_10_8_1_CONSOLIDATED_REPORT.md`](PHASE_10_8_1_CONSOLIDATED_REPORT.md)
- Supporting raw evidence: `verification_matrix_raw.json`, `handover_e2e_results.json`
- Screenshots (`5` captures): `screenshots/01_react_playback_12h_checkpoint_T0_1920x1080.png` through `05_offline_contain_T0_grid_1440x900.png`

*No merge, push, release publication, or external submission performed. Awaiting user approval.*
