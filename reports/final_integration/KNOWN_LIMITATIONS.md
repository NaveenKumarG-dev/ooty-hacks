# FIRELINE — Phase 10.1 Known Limitations & Findings

## 1. Release Blockers (Phase 10.1)

*None remaining.* The actual React frontend (`main` @ `5c742ea`, PR #4) is integrated with the FastAPI backend and verified live and offline in headless Chrome.

## 2. Verified Technical & Integration Notes

1. **Cross-Profile Y-Axis Orientation (MITIGATED IN UI):**
   - Core FIRELINE (`integration/phase7_1/FRONTEND_HANDOVER.md`): `64×64`, **`row 0 = NORTH`**.
   - THE BLACKOUT (`fireline/blackout/config.py`, `terrain.py`): `64×64`, **`row 0 = SOUTH`** (`y_m = row * 100`).
   - [`frontend/src/Blackout.jsx`](../../frontend/src/Blackout.jsx) flips display Y (`displayRow = 63 - row`) inside a locked `aspect-ratio: 1 / 1` stage; visually verified with corner units `U1–U4`.

2. **Memoized `_run_checkpoint` in `fireline/blackout/api.py` (MITIGATED IN PHASE 10.1):**
   - Previously uncached (1× 60 s ReadTimeout occurred under 15 back-to-back calls in initial stress pass).
   - Added `@lru_cache(maxsize=32)` (inputs are immutable frozen artifacts + static CSVs) and sequential warm-up fetching in `Blackout.jsx`. Zero timeouts occurred across all live Playwright workflows.

3. **Contract Shape Differences Across Profiles (HANDLED):**
   - `GET /api/v1/scenarios` returns a JSON array (`list`), not an object wrapper.
   - `constraint_violations` is `list` (`[]`) in Core CONTAIN vs `int` (`0`) in BLACKOUT CONTAIN.
   - `POST /api/v1/blackout/contain/plan` returns `assignments` as `dict[unit_id, cell_id]` (not a list).
   - `POST /api/v1/contain/optimize` uses strict Pydantic (`extra="forbid"`) and rejects `policy` or `max_steps` with `422`.

4. **Windows Path Separator in Frozen Config (LOW — Portability):**
   - `artifacts/blackout/frozen_inference_config.json` and `outputs/blackout/inference_config.json` store `"transition_model_path": "artifacts\\blackout\\transition_model.pkl"` (backslash). Works on Windows; deploying on Linux/macOS requires normalizing path separators at load time (do NOT mutate frozen files as their SHA-256 is locked).

5. **No HTTP Toggle for Complete Sensor Blackout (LOW — Demo UX):**
   - `/api/v1/blackout/*` always loads packets from `datasets/blackout/raw/`. Complete 0-packet blackout was verified directly against the engine (`assimilate_state` / `generate_paired_forecast`).

6. **BLACKOUT View Offline Mode:**
   - When the FastAPI backend is stopped, the core 5 views fall back cleanly to bundled Phase 6 recordings (`Recorded data`). The `Blackout` view explicitly shows an honest fallback notice requiring the local offline backend rather than substituting fake blind predictions.

## 3. Inherited Scientific & Operational Limitations (from Phase 10)

- Synthetic research benchmark only; **not** validated operational firefighting software.
- `CAL01` is a single calibration scenario; zero `BLIND01`/`BLIND02` ground-truth labels exist or are claimed.
- Strict containment remains physically infeasible (`0/1`) under fixed 6-unit corner-start constraints (`U1..U6`, zero replenishment).
- `POST /api/v1/prevent/ignition-probability` is intentionally `501 UNAVAILABLE` (`ignition_probability: null`).
- Backend sessions live in process memory; run a single uvicorn worker for session consistency.
- Strategic 12-tick (`120 min`) planning (`v2_marginal_expected`) is distinct from the official 30-min and 60-min forecast targets.
