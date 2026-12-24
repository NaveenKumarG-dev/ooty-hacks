# Regression Verification — Phase 11.0 Backend Modularization

**Branch:** `refactor/backend-modularization`  
**Base Commit:** `507f64a`

## 1. Automated Test Results

| Suite | Command | Result | Notes |
|---|---|---|---|
| **New Modularization & Backend API** | `py -3.11 -m pytest -q tests/test_backend_modularization.py tests/test_backend_api.py` | **PASS** | **`12 / 12` passed** (`0` failed) |
| **Full Python Suite** | `py -3.11 -m pytest -q` | **`341 passed, 2 skipped, 1 failed*`** | All 6 new tests passed; *only failure & 2 skips are absent gitignored local cache items (see §2)* |
| **OpenAPI Contract Comparison** | `openapi_before.json` vs `openapi_after.json` | **PASS** | `103` HTTP + `4` WS routes, **`0` structural diffs** |
| **Scientific Output Equivalence** | `baseline_before.json` vs `baseline_after.json` | **PASS** | **`SCIENCE_EXACT_MATCH: True`** (incl. exact SHA-256 of PREVENT FWI & BLACKOUT `CAL01 ck42`) |
| **Live E2E: Navigation + Offline Kelly** | `node frontend/test/e2e_phase10_8_2_workspace.mjs` | **PASS** | `PHASE_10_8_3_NAV_E2E_OK (offline_blocked=57)` on `uvicorn backend.app:app` |
| **Live E2E: CONTAIN Polish & Paths** | `node frontend/test/e2e_phase10_8_5_contain_polish.mjs` | **PASS** | `PHASE_10_8_5_POLISH_E2E_OK` on `uvicorn backend.app:app` |
| **Live E2E: BLACKOUT** | `node frontend/test/e2e_phase10_5.mjs` | **PASS** | `PHASE_10_5_E2E_OK` (`CAL01` + `BLIND01` isolation) |
| **Protected Artifacts SHA-256** | Python SHA-256 verifier | **PASS** | **`8 / 8` exact size & SHA-256 matches** |

## 2. Honest Root Cause of 1 Failure & 2 Skips in Full Pytest

1. **`test_satellite_rgb_comparison.py::test_kelly_fire_comparison_endpoints_alignment_and_offline_cache`:** Part 1 (`S2B_10TDM_20230815_0_L2A`) passed completely. Part 2 (`S2B_10TDM_20230818_0_L2A`, cloud-obscured secondary scene) returned `OFFLINE_SCENE_UNAVAILABLE` solely because only the primary `2023-08-15` scene (`f98c69065d0fe2292025.tif`) is currently present in gitignored `artifacts/react_satellite_cache/scenes/`.
2. **`test_phase10_8_unified_kelly.py` (2 skipped):** Local gitignored `artifacts/prevent_geospatial_cache/` currently holds `2023-08-14` (`wx_v3_7a3bdbe741eee759cb83.json`) without optional `2023-08-12` / `2023-08-13` weather caches.

Zero code inside `fireline/` was modified (`git diff --stat main -- fireline/` is empty). Neither issue originates from backend modularization.
