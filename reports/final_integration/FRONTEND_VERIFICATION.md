# FIRELINE — Phase 10.1 Frontend Verification Report

- **Overall Frontend Integration Status:** **BLOCKED — Actual React Frontend Source Code Not Present**

---

## 1. Repository & Branch Search Evidence

Per mandatory instructions (*"Do not treat mock responses, placeholder directories, or API documentation as completed frontend integration"*), we audited the entire local workspace and all remote Git references of `https://github.com/NaveenKumarG-dev/ooty-hacks.git`:

| Branch / Location | Commit | `frontend/` Contents | `package.json` / `.tsx` / `.jsx` Found? |
|---|---|---|---|
| `main` (local) | `29c9b4f` | `.gitkeep` only | **No (0 files)** |
| `origin/main` (fetched) | `2480a75` | `.gitkeep` only | **No (0 files)** |
| `origin/frontend` | `5ddf82a` | `.gitkeep` only | **No (0 files)** |
| `origin/feat/phase6-backend` | `94dc6cf` | `.gitkeep` only | **No (0 files)** |
| `origin/revert-2-main` | `c5db5ae` | `.gitkeep` only | **No (0 files)** |
| `release/phase-10-final-integration` | `29c9b4f` | `.gitkeep` only | **No (0 files)** |
| Entire Git commit history (`git log --all -- frontend/* *.tsx *.jsx package.json`) | — | Only directory init (`c644faa`, `572f6e4`) | **No** |

*(Note: `origin/frontend` contained only the backend/Phase 6.1/8.3 PR merge #2, which was subsequently merged into `origin/main` via PR #3 with zero frontend source files.)*

---

## 2. Checks Not Executed (Pending Actual React Source)

Because no actual React frontend exists in the repository yet, the following items **cannot** be marked verified:
- Application entry point (`src/main.tsx` / `App.tsx`), build (`npm run build`), dev server startup.
- Browser-based E2E click-through / responsive layout / console error checks.
- Screenshot capture of live React UI workflows.
- Visual inspection of probability legends, uncertainty overlays, resource badges, and playback controls.
- Frontend offline asset audit (external map tiles, Google Fonts, CDN scripts/icons).

---

## 3. Ready-to-Run Checklist When Teammates' React Frontend Arrives

Once the teammates push or provide their React frontend source code, immediately verify:
1. **Discovery wiring:** Reads `GET /api/v1/blackout/release-profiles` on startup and displays required badges from [`integration/docs/phase10_frontend_handover.json`](../../integration/docs/phase10_frontend_handover.json): `execution_profile`, `model_id`, `planner_tier`, `resource_semantics`.
2. **Explicit Phase 2 planner requests:** Sends `{"policy": "v2_candidate_gen_only", "horizon_ticks": 6, "allow_multiperiod": false}` for fast demo and `{"policy": "v2_marginal_expected", "horizon_ticks": 12, "allow_multiperiod": true}` for optional offline strategic planning. Does not rely on the backend default (`predictive_uncertainty_aware`).
3. **Horizon labeling:** Clearly distinguishes the **strategic 120-min** planning experiment from official **30-min and 60-min** forecast targets.
4. **Coordinate orientation fix (CRITICAL):** Core FIRELINE maps use **`row 0 = NORTH`**; THE BLACKOUT maps use **`row 0 = SOUTH`** (`y_m = row * 100`). Verify the React raster renderer flips Y vertically for BLACKOUT so ignition `C2015`, terrain, and units `U1..U6` align correctly.
5. **Layer distinction:** Visually distinguish observed coverage (`observation_coverage_count`), reconstructed state (`burning_now`, `affected_now`), future forecast (`new_affected_3`, `new_affected_6`), uncertainty (`uncertainty_*_std`, `entropy_*`), and simulated interventions (`unit_states_after`). Never label inferred/forecast layers as observed truth.
6. **`null` & `501` handling:** Render `ignition_probability: null` and `POST /api/v1/prevent/ignition-probability` (`501`) as *Unavailable* (never `0%`).
7. **Schema mismatches:** Handle `GET /api/v1/scenarios` as a JSON array; handle `constraint_violations` as `list` (Core) vs `int` (BLACKOUT); handle `assignments` as `dict[unit_id, cell_id]` (BLACKOUT).
8. **Session lifecycle:** Call `POST /api/v1/simulations/{sid}/start` before `/step`, `/pause`, or `/resume`.
9. **Request pacing / caching:** Avoid firing duplicate parallel requests for the same BLACKOUT `(scenario_id, cutoff_step)` while `_run_checkpoint` is uncached.
10. **Offline assets:** Confirm zero external tile servers, CDNs, or Google Fonts are required for core demo execution.
