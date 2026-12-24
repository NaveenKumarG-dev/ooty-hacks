# Frontend Regression Report — Phase 10.8.4

**Branch:** `feat/phase-10.8.4-contain-visualization-polish`  
**Base Commit:** `7458358` (`feat/phase-10.8.3-navigation-simplification`)

## 1. Test Suite Results

| Suite | Command | Result | Notes |
|---|---|---|---|
| **Production Build** | `npm --prefix frontend run build` | **PASS** | `vite v6.4.6`, `2275` modules, `4.90s`, `index-2gbtTDTN.css` (`99.98 kB`), `index-vhcpQuHF.js` (`646.44 kB`) |
| **Phase 10.8.4 CONTAIN E2E** | `node frontend/test/e2e_phase10_8_4_contain.mjs` | **PASS** | `PHASE_10_8_4_CONTAIN_E2E_OK (offline_blocked=42)`, 6 scenarios, wind pill + sparse toggle, comparison modes, agent selection, zero playback JSON calls, `0` errors |
| **Handover Integrity E2E** | `node frontend/test/e2e_phase10_8_1_handover.mjs` | **PASS** | `PHASE_10_8_1_HANDOVER_E2E_OK (offline_blocked=42)` (updated 3 selectors for redesigned header) |
| **Navigation E2E (4-workspace)** | `node frontend/test/e2e_phase10_8_2_workspace.mjs` | **PASS** | `PHASE_10_8_3_NAV_E2E_OK (offline_blocked=57)` |
| **Wind Arrows E2E (REACT)** | `node frontend/test/verify_wind_arrows.mjs` | **PASS** | `WIND_ARROW_VERIFICATION_OK` (`16` historical + `16` satellite arrows preserved) |
| **Kelly Default E2E** | `node frontend/test/e2e_kelly_default.mjs` | **PASS** | `ALL KELLY FIRE BROWSER VERIFICATION WORKFLOWS PASSED!` |
| **Satellite RGB Comparison E2E** | `node frontend/test/e2e_phase10_3_7.mjs` | **PASS** | `34 px`, `1.36 ha`, `sameSrc: true` |
| **BLACKOUT E2E** | `node frontend/test/e2e_phase10_5.mjs` | **PASS** | `PHASE_10_5_E2E_OK` (`CAL01` + `BLIND01` isolation) |
| **Full Python Regression Suite** | `py -3.11 -m pytest -q` | **PASS** | **`338 / 338` passed** (`4m20s`, `0` failed, 2 benign SwigPy warnings) |
| **Deterministic Equivalence** | `baseline_outputs_before.json` vs `after.json` | **PASS** | **`EQUIVALENCE_MISMATCHES: 0`** |
| **Protected Artifacts SHA-256** | Python SHA-256 verifier | **PASS** | **`8 / 8` exact matches** |

*(Note: legacy `e2e_phase10_4.mjs` asserted old default wind arrowheads visible on CONTAIN load prior to Phase 10.8.4 making them optional; `e2e_phase10_8_4_contain.mjs` supersedes it with full default-off + toggle-on wind verification.)*

## 2. Desktop Layout Overflow (`scrollWidth <= clientWidth + 2`)

- `1920×1080`: **PASS** (`0 px` overflow)
- `1440×900`: **PASS** (`0 px` overflow)
- `1366×768`: **PASS** (`0 px` overflow)
