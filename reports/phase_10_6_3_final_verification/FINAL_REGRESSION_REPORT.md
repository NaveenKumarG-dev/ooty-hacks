# FIRELINE — Final Regression Report (Phase 10.6.3)

| Verification Command | Duration | Exit Code | Result |
|---|---:|---:|---|
| `py -3.11 -m pytest -q` | `2m 42s` | `0` | **`330 / 330` passed** (`2` benign SWIG deprecation warnings) |
| `npm --prefix frontend run build` | `4.57s` | `0` | **`PASS`** (`2277` modules transformed, `0` errors) |
| `node frontend/test/verify_wind_arrows.mjs` | ~12s | `0` | **`WIND_ARROW_VERIFICATION_OK`** (`16` hist + `16` sat arrows, `0` circle tips) |
| `node frontend/test/e2e_phase10_4.mjs` | ~40s | `0` | **`PHASE_10_4_E2E_OK`** (`+0.13 km²` std / `+0.08 km²` ltd, `0` errors) |
| `node frontend/test/e2e_phase10_5.mjs` | ~12s | `0` | **`PHASE_10_5_E2E_OK`** (8/8 checks, `BLIND01` isolated, `0` errors) |
| `node frontend/test/e2e_phase10_3_7.mjs` | ~18s | `0` | **`PASS`** (`34 px / 1.36 ha`, `551×554` = `551×554`, `858 ms`) |
| `node frontend/test/e2e_kelly_default.mjs` | ~13s | `0` | **`PASS`** (`34 px / 1.36 ha`, `validated_conus_fbfm40`, `+48h` forecast) |
| External-network-blocked offline rehearsal | ~11s | `0` | **`OFFLINE_REHEARSAL_OK`** (`114` external requests blocked, `0` errors) |
| Cross-module handover & negative API checks | ~13s | `0` | **`CROSS_MODULE_FAILURE_CHECKS_OK`** (`ho-*` T0/`+48h`, `HTTP 422`, cloud reject) |

## Test Selector Syncs Applied
- `frontend/test/e2e_phase10_5.mjs`: synced BLACKOUT layer tab labels (`New +60m`, `Unobserved`, `Entropy`, `Affected`) to approved Phase 10.6.2 UI.
- `frontend/test/e2e_kelly_default.mjs`: synced pre-PB05.09 assertion `/33\s*\(1\.32 ha\)/` → `/34\s*\(1\.36 ha\)/`.
- No application source code, CSS, APIs, models, or protected artifacts were modified.
