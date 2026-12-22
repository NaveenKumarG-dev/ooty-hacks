# FIRELINE — Phase 10.1 End-to-End Test Results

Executed live against real `uvicorn backend.app:app` (Python 3.11, `contract_version: "1.1.0"`, **no mocked API responses**), plus full pytest regression suite and direct frozen-artifact verification.

- **Overall Verdict:** **CONDITIONAL GO** — All **backend, AI engine, profile, submission-integrity, and 283/283 regression** checks passed; **actual React frontend & browser UI checks are BLOCKED** because `frontend/` contains only `.gitkeep`.

---

## 1. Automated Regression Suite

- **Command:** `py -3.11 -m pytest -ra -q`
- **Result:** **`283 / 283 PASSED`** (exit code `0`, `2m41s`, `72 + 72 + 72 + 67 = 283` tests).
- **Includes:** `tests/test_phase10_release.py`, `tests/test_backend_api.py`, `tests/test_backend_integration_real.py`, `tests/test_blackout.py`, `tests/test_blackout_phase2.py`, `tests/test_phase83_api.py`, `tests/test_phase9*.py`, and all physics/data/containment tests.

---

## 2. Requested 10 End-to-End Workflows

| # | Workflow | Backend / Engine Result | Live Measured Evidence | Frontend UI / Browser |
|---|---|---|---|---|
| 1 | **PREVENT risk assessment** | **PASS** | `GET /api/v1/prevent/scenarios/model_ar35846_2019` → `200` (`83.0 ms`); `POST /api/v1/prevent/ignition-probability` → `501 UNAVAILABLE` | **BLOCKED** (no UI) |
| 2 | **REACT wildfire progression** | **PASS** | `POST /api/v1/react/forecast` → `200` (`646.7 ms`, `logistic+guided_net`, `4` horizons); WebSocket `fire.state_updated` (`seq: 1`) + `ping`/`heartbeat` | **BLOCKED** (no UI) |
| 3 | **CONTAIN heterogeneous resource deployment** | **PASS** | Session lifecycle (`create 201` → `start 200` → `step(3) 200` → `pause 200` → `resume 200` → `compare 200` → `reset 200` → `delete 200`); `POST /api/v1/contain/optimize` (`horizon_hours=12`) → `200` (`1305.9 ms`), baseline `85` vs treated `50` cells (`0.35 km²` / **`41.18%` avoided**), `constraint_violations: []`, `status: "resource_exhausted"` | **BLOCKED** (no UI) |
| 4 | **BLACKOUT delayed observations** | **PASS** | `thermal_packets.csv`: `46,716 / 60,533` delayed; `weather_packets.csv`: `2,791 / 4,087` delayed. At `BLIND01 ck42`: `10,683` available, `7,375` delayed used causally | **BLOCKED** (no UI) |
| 5 | **BLACKOUT conflicting sensor measurements** | **PASS** | `BLIND01 ck18`: `40` conflict cells (`75` conflicts); `BLIND01 ck42`: `57` (`124`); `BLIND02 ck30`: `51` (`102`); `BLIND02 ck66`: `94` (`205`) | **BLOCKED** (no UI) |
| 6 | **BLACKOUT wind shift** | **PASS** | Detected shifts via `/diagnostics`: `CAL01` steps `23` (`40.2°`, `5.31 m/s`) & `44` (`29.7°`, `4.68 m/s`); `BLIND01` steps `26` (`87.4°`, `7.56 m/s`) & `50` (`49.9°`, `6.33 m/s`); `BLIND02` steps `20` (`59.8°`, `6.56 m/s`) & `44` (`74.6°`, `8.83 m/s`) | **BLOCKED** (no UI) |
| 7 | **BLACKOUT complete sensor blackout** | **PASS (engine)** | Direct `assimilate_state` + `generate_paired_forecast` with `0` thermal & `0` weather packets: `any_nan=False`, `burn<=aff=True`, `new3<=new6=True`, `cutoff_sigma_uv_ms=3.5`, `E[burning]=60.54`, `E[affected]=96.38`, `E[new_30m]=53.77`, `E[new_60m]=102.48` *(no HTTP toggle exists on router)* | **BLOCKED** (no UI) |
| 8 | **BLACKOUT forecast visualization (parity)** | **PASS (API vs CSV)** | Live `/state` + `/forecast` vs frozen `outputs/blackout/blackout_submission.csv`: `max_abs_diff = 0.00005` (`5e-5`, exact 4-decimal rounding) across `BLIND01_ck18`, `BLIND01_ck42`, `BLIND02_ck30`, `BLIND02_ck66` | **BLOCKED** (no UI) |
| 9 | **BLACKOUT fixed-six containment** | **PASS** | `default_compat`: `200`, `plan=121.2 ms`, `viol=0`; **`v2_candidate_gen_only` (`h=6, multiperiod=false`)**: `CAL01 ck18` `plan=55.1 ms`, `BLIND01 ck42` `plan=50.9 ms`, `viol=0`; **`v2_marginal_expected` (`h=12, multiperiod=true`)**: `CAL01 ck18` `plan=3820.1 ms`, `viol=0`; **`generalized_fast`**: **`422` rejected** (`1.4 ms`) | **BLOCKED** (no UI) |
| 10 | **Offline demonstration** | **PASS (backend)** | Static scan confirms zero runtime outbound HTTP calls; all archives & frozen weights load locally | **PENDING** (frontend assets unavailable) |

---

## 3. Additional Findings During Live Testing

- **Initial stress timeout (`task-73`):** Hitting `GET /api/v1/blackout/state/BLIND01/18` immediately after 15 sequential `/diagnostics` calls timed out at `60 s` (in isolated sequential execution in `task-92`, the same request succeeded in `1,855.3 ms`). Root cause candidate: uncached `_run_checkpoint` in `fireline/blackout/api.py` (logged in [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md)).
- **Error handling & CORS:** Unknown BLACKOUT scenario → `404`; invalid checkpoint `99` → `422`; CORS preflight for `http://localhost:5173` → `200` with `Access-Control-Allow-Origin: http://localhost:5173`.
- **Submission integrity:**
  - `outputs/blackout/blackout_submission.csv`: **SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` (EXACT MATCH)**
  - `40,960` rows, `7` columns (`scenario_id`, `cutoff_step`, `cell_id`, `burning_now`, `affected_now`, `new_affected_3`, `new_affected_6`), `40,960` unique keys, scenarios `['BLIND01', 'BLIND02']`, checkpoints `[18, 30, 42, 54, 66]`
  - `NaN=False`, `all_finite=True`, range `[0.0, 1.0]`, `burn<=aff=True`, `new3<=new6=True`, `new6+aff<=1=True`
  - `206` rock cells (`land_cover == "rock"`): **`all_zero = True`**
  - `calibration_truth.csv` contains **only `["CAL01"]`**
  - **15 / 15** SHA-256 hashes (6 Phase 1 + 9 preserved releases/Phase 9–9.2 artifacts) verified **EXACT MATCH**.

---

## 4. Live API Parity Sample (`API` vs `blackout_submission.csv`)

| Scenario / Checkpoint | `state` ms | `forecast` ms | `E[burn]` | `E[aff]` | `E[new 30m]` | `E[new 60m]` | Max Abs Diff |
|---|---|---|---|---|---|---|---|
| `BLIND01_ck18` | `1,855.3` | `1,051.3` | `63.39` | `112.08` | `53.42` | `108.19` | **`0.00005`** |
| `BLIND01_ck42` | `1,800.8` | `1,676.8` | `262.93` | `963.30` | `158.93` | `288.97` | **`0.00005`** |
| `BLIND02_ck30` | `1,382.1` | `1,380.0` | `160.63` | `460.64` | `96.24` | `183.00` | **`0.00005`** |
| `BLIND02_ck66` | `2,186.2` | `2,381.3` | `406.78` | `2,825.34` | `175.10` | `277.38` | **`0.00005`** |
