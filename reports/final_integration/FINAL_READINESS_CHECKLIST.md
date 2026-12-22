# FIRELINE — Phase 10.1 Final Readiness Checklist

## Verdict: **`CONDITIONAL GO`**

> All backend, AI engine, profile separation, live API E2E, frozen submission integrity, and 283/283 regression gates **PASS**. Full **`GO`** is **withheld** solely because the teammates' actual React frontend source code is not yet present in the repository (`frontend/` contains only `.gitkeep`).

---

## Acceptance Criteria Gate Matrix

| Gate | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Actual frontend & backend run together | **BLOCKED** | Backend runs cleanly (`6.6 s` boot, 38 HTTP + 1 WS routes). React frontend source missing across all local & remote Git branches (`frontend/.gitkeep` only). |
| 2 | Core demo workflows (1–10) execute correctly | **PARTIAL (Backend PASS, UI BLOCKED)** | All 10 workflows verified live via HTTP/WS/engine; browser UI execution pending React source. |
| 3 | Correct model & planner profiles selected | **PASS (Backend)** | `GET /api/v1/blackout/release-profiles` verified; `v2_candidate_gen_only` (`h=6`), `v2_marginal_expected` (`h=12`), default compat preserved (`predictive_uncertainty_aware`), `generalized_fast` rejected (`422`). |
| 4 | Forecast & resource visuals match backend | **PARTIAL (Parity PASS, UI BLOCKED)** | Live `/state` & `/forecast` match frozen CSV to `5e-5`; **flagged critical Y-axis flip (`row 0 = SOUTH` in BLACKOUT vs `NORTH` in Core)**. Visual overlay check pending UI. |
| 5 | Offline core functionality verified | **PARTIAL (Backend PASS, UI BLOCKED)** | Zero outbound HTTP dependencies in backend/AI runtime; frontend assets (tiles/fonts/icons/CDNs) not yet auditable. |
| 6 | No critical application defects remain | **CONDITIONAL** | Missing frontend source (**blocker**). Medium demo-reliability note: uncached `_run_checkpoint` in `fireline/blackout/api.py` (1× 60s timeout under sequential stress). |
| 7 | Frozen submission & model artifacts intact | **PASS** | `outputs/blackout/blackout_submission.csv` (`40,960` rows, `206` rock cells = `0.0`, SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`). All **15/15** hashes exact match. Zero models/weights/scientific files altered. |
| 8 | All 283 existing regression tests pass | **PASS** | `py -3.11 -m pytest -ra -q` → **`283 / 283 PASSED`** (`2m41s`, exit code `0`). |
| 9 | Git workflow hygiene | **PASS** | Dedicated branch `integration/phase-10.1-final-verification`; Conventional Commits; no push, merge, or competition submission executed. |

---

## Exact Outstanding Blockers to Upgrade to **`GO`**

1. **Provide teammates' actual React frontend source code** (push to a branch or place in `frontend/`).
2. **Verify and wire frontend against backend contracts**, specifically addressing the documented findings:
   - Flip vertical axis (`row 0 = SOUTH`) for BLACKOUT raster rendering.
   - Explicitly send Phase 2 planner policies (`v2_candidate_gen_only` / `v2_marginal_expected`) & display required Phase 10 badges.
   - Handle `GET /api/v1/scenarios` as a JSON array, `constraint_violations` as `list` (Core) vs `int` (BLACKOUT), `assignments` as `dict` (BLACKOUT), and `ignition_probability: null` (`501`).
   - Call `POST /api/v1/simulations/{sid}/start` before `/step`, `/pause`, `/resume`.
   - Avoid duplicate parallel requests to uncached BLACKOUT `/state` + `/forecast` + `/diagnostics` (or add bounded memoization post-approval).
3. **Run browser-based E2E tests (10 workflows), capture UI screenshots, and verify offline asset loading** with network disconnected.
