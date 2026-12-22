# FIRELINE — Phase 10.1 Known Limitations & Findings

## 1. Release Blockers (Phase 10.1)

1. **Missing React Frontend Source Code (CRITICAL BLOCKER):** `frontend/` contains only `.gitkeep` across `main`, `origin/main`, `origin/frontend`, `origin/feat/phase6-backend`, `origin/revert-2-main`, and entire git history. Full-stack UI integration, browser E2E testing, UI screenshots, and frontend offline asset checks cannot be completed until teammates provide the React source code.

## 2. Verified Technical & Integration Findings

2. **Cross-Profile Y-Axis Inversion Risk (HIGH):**
   - Core FIRELINE (`integration/phase7_1/FRONTEND_HANDOVER.md`): `64×64`, **`row 0 = NORTH`**.
   - THE BLACKOUT (`fireline/blackout/config.py`, `terrain.py`): `64×64`, **`row 0 = SOUTH`** (`y_m = row * 100`).
   - Frontend must flip the vertical axis when rendering BLACKOUT arrays to prevent North↔South inversion.

3. **Uncached `_run_checkpoint` in `fireline/blackout/api.py` (MEDIUM — Demo Latency & Timeout Risk):**
   - Every request to `/state`, `/forecast`, `/diagnostics`, or `/contain/plan` recomputes assimilation + `M=256` ensemble forecasting (`~0.94–2.38 s` per call).
   - During our first live HTTP stress pass (`task-73`), hitting `GET /api/v1/blackout/state/BLIND01/18` immediately after 15 back-to-back `/diagnostics` requests hit a **60 s client ReadTimeout**. In isolated sequential execution (`task-92`), the exact same request succeeded in `1,855.3 ms`.
   - **Recommended fix (post-freeze, additive):** memoize `_run_checkpoint(scenario_id, cutoff_step)` with bounded `lru_cache` (inputs are immutable on disk) so repeated/parallel UI calls for the same checkpoint return in `<10 ms`.

4. **Contract Shape Differences Across Profiles (MEDIUM):**
   - `GET /api/v1/scenarios` returns a JSON array (`list`), not an object wrapper.
   - `constraint_violations` is `list` (`[]`) in Core CONTAIN vs `int` (`0`) in BLACKOUT CONTAIN.
   - `POST /api/v1/blackout/contain/plan` returns `assignments` as `dict[unit_id, cell_id]` (not a list).
   - `POST /api/v1/contain/optimize` uses strict Pydantic (`extra="forbid"`) and rejects `policy` or `max_steps` with `422`.

5. **Windows Path Separator in Frozen Config (LOW — Portability):**
   - `artifacts/blackout/frozen_inference_config.json` and `outputs/blackout/inference_config.json` store `"transition_model_path": "artifacts\\blackout\\transition_model.pkl"` (backslash). Works on Windows; deploying on Linux/macOS requires normalizing path separators at load time (do NOT mutate frozen files as their SHA-256 is locked).

6. **No HTTP Toggle for Complete Sensor Blackout (LOW — Demo UX):**
   - `/api/v1/blackout/*` always loads packets from `datasets/blackout/raw/`. Demonstrating a 0-packet complete blackout via the UI requires an additive optional endpoint or precomputed fixture if judges want it interactive.

## 3. Inherited Scientific & Operational Limitations (from Phase 10)

- Synthetic research benchmark only; **not** validated operational firefighting software.
- `CAL01` is a single calibration scenario; zero `BLIND01`/`BLIND02` ground-truth labels exist or are claimed.
- Strict containment remains physically infeasible (`0/1`) under fixed 6-unit corner-start constraints (`U1..U6`, zero replenishment).
- `POST /api/v1/prevent/ignition-probability` is intentionally `501 UNAVAILABLE` (`ignition_probability: null`).
- Backend sessions live in process memory; run a single uvicorn worker for session consistency.
- Strategic 12-tick (`120 min`) planning (`v2_marginal_expected`) is distinct from the official 30-min and 60-min forecast targets.
