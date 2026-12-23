# FIRELINE — Phase 10.1 End-to-End Test Results

Executed live against the **real FastAPI backend** (`uvicorn backend.app:app`, `127.0.0.1:8000`, `contract_version: "1.1.0"`) + **real Vite production build** (`frontend/dist`, `127.0.0.1:5173`) in **real headless Chrome (Playwright)**, plus the full pytest regression suite and frozen-artifact verification.

- **Overall Verdict:** **`GO`** — All backend, AI engine, React frontend, browser E2E, offline bundle, submission-integrity, and 283/283 regression gates **PASSED**.

---

## 1. Test Suites Summary

| Suite | Command | Result | Duration |
|---|---|---|---|
| **Backend + AI Regression** | `py -3.11 -m pytest -ra -q` | **`283 / 283 PASSED`** (exit `0`) | `1m54s` |
| **Frontend Production Build** | `npm --prefix frontend run build` | **PASS** (`2,265` modules, local fonts/icons/recordings) | `1.69s` |
| **Teammates' Smoke Suite** | `node frontend/test/smoke.mjs --live` | **PASS** (`Recorded smoke test passed` & `API smoke test passed`) | `<10s` |
| **Phase 10.1 Full-Stack Playwright E2E** | `node frontend/test/e2e_phase10_1.mjs` | **PASS** (`12` screenshots, `0` console errors, `0` page errors, `0` external requests, `0` overflow `320–1440 px`) | `~35s` |

---

## 2. Requested 10 End-to-End Workflows

| # | Workflow | Result | Verified Evidence (Live Backend + Browser UI) |
|---|---|---|---|
| 1 | **PREVENT risk assessment** | **PASS** | `GET /api/v1/prevent/scenarios/model_ar35846_2019` (`200`, `83.0 ms`); `5` susceptibility bands rendered; `ignition_probability: null` (`501`) displayed honestly as unavailable. Shot: [`02_prevent_risk_analysis.png`](screenshots/02_prevent_risk_analysis.png). |
| 2 | **REACT wildfire progression** | **PASS** | `POST /api/v1/react/forecast` (`200`, `646.7 ms`, `logistic+guided_net`, `4` horizons); interactive `+24h` tab & WebSocket `fire.state_updated` (`seq: 1`) + `ping`/`heartbeat`. Shot: [`03_react_forecast.png`](screenshots/03_react_forecast.png). |
| 3 | **CONTAIN heterogeneous resource deployment** | **PASS** | Session lifecycle (`create 201` → `start 200` → `step(3) 200` → `pause 200` → `resume 200` → `compare 200` → `reset 200` → `delete 200`); live UI optimize (`5` units, `Area avoided 0.14 km² (9.40%)`); API `horizon_hours=12` (`0.35 km²` / `41.18%` avoided, `constraint_violations: []`); playback step & rewind (`Step 2` → `Step 0 / 72`). Shots: [`04_contain_heterogeneous.png`](screenshots/04_contain_heterogeneous.png), [`05_simulation_playback.png`](screenshots/05_simulation_playback.png). |
| 4 | **BLACKOUT delayed observations** | **PASS** | `BLIND01 ck42`: `10,683` available, `7,375` delayed packets used causally (rendered in Causal diagnostics panel & KPI subtitle). Shot: [`06_blackout_blind01_ck42_affected.png`](screenshots/06_blackout_blind01_ck42_affected.png). |
| 5 | **BLACKOUT conflicting sensor measurements** | **PASS** | `BLIND01 ck42`: `124` conflict flags (`57` cells) rendered on dedicated **Sensor conflicts** layer. Shot: [`07_blackout_conflicts_layer.png`](screenshots/07_blackout_conflicts_layer.png). |
| 6 | **BLACKOUT wind shift** | **PASS** | `BLIND01 ck42` displays `Shift @ step 26 · 87.4° (7.6 m/s)`; `BLIND02 ck66` displays **2 shifts** (`step 20: 59.8°`, `step 44: 74.6°`). Shots: [`06_blackout_blind01_ck42_affected.png`](screenshots/06_blackout_blind01_ck42_affected.png), [`11_blackout_blind02_ck66_coverage.png`](screenshots/11_blackout_blind02_ck66_coverage.png). |
| 7 | **BLACKOUT complete sensor blackout** | **PASS (engine)** | Direct `assimilate_state` + `generate_paired_forecast` with `0` thermal & `0` weather packets: `any_nan=False`, `burn<=aff=True`, `new3<=new6=True`, `cutoff_sigma_uv_ms=3.5`, `E[burning]=60.54`, `E[affected]=96.38`, `E[new_30m]=53.77`, `E[new_60m]=102.48`. *(No HTTP toggle on router — documented in `KNOWN_LIMITATIONS.md`.)* |
| 8 | **BLACKOUT forecast visualization (parity)** | **PASS** | **Exact live UI-vs-API parity:** `BLIND01 ck42` UI `E[affected] = 963.3` == API `963.3` (`diff = 0.00`). API vs frozen `blackout_submission.csv`: `max_abs_diff = 0.00005` (`5e-5`, exact 4-decimal rounding) across 4 tested scenario/checkpoints. Shot: [`08_blackout_forecast_60m.png`](screenshots/08_blackout_forecast_60m.png). |
| 9 | **BLACKOUT fixed-six containment** | **PASS** | Fast demo `v2_candidate_gen_only` (`h=6, allow_multiperiod=false`): `0` violations, `60.7 ms`, **6 targets plotted** on exact `U1–U6` grid. Optional strategic `v2_marginal_expected` (`h=12, allow_multiperiod=true`, labeled 120-min experiment): `0` violations, `3,382.3 ms`. Incompatible `generalized_fast`: rejected `422` (`1.4 ms`). Shots: [`09_blackout_fast_v2_fixed6.png`](screenshots/09_blackout_fast_v2_fixed6.png), [`10_blackout_strategic_12tick.png`](screenshots/10_blackout_strategic_12tick.png). |
| 10 | **Offline demonstration** | **PASS** | Production bundle scan: only 1 plain Zenodo `<a href>` citation link (never fetched). Chrome offline run with all `/api` & external traffic aborted: `Recorded data`, `0` external requests, `0` page errors, honest BLACKOUT backend-required fallback. Shot: [`12_offline_recorded_mode.png`](screenshots/12_offline_recorded_mode.png). |

---

## 3. Frozen Submission & Artifact Integrity

- `outputs/blackout/blackout_submission.csv`: **SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` (EXACT MATCH)**
- `40,960` rows, `7` exact columns, `40,960` unique keys, scenarios `['BLIND01', 'BLIND02']`, checkpoints `[18, 30, 42, 54, 66]`
- `NaN=False`, `all_finite=True`, bounds `[0.0, 1.0]`, `burn<=aff`, `new3<=new6`, `new6+aff<=1`, all `206` rock cells = `0.0`
- `calibration_truth.csv` contains only `["CAL01"]`
- **All `15 / 15` SHA-256 hashes verified intact** (`6/6` Phase 1 + `9/9` preserved releases & Phase 9–9.2 artifacts).

---

## 4. Machine-Readable Evidence

- Browser E2E report: [`browser_e2e_results.json`](browser_e2e_results.json)
- Screenshots directory: [`screenshots/`](screenshots/) (12 PNGs)
