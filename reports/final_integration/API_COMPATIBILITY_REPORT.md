# FIRELINE — Phase 10.1 API Compatibility Report

Verified live against `uvicorn backend.app:app` (`contract_version: "1.1.0"`, Python 3.11, **38 HTTP routes + 1 WebSocket route**).

---

## 1. Core Platform Endpoints (Verified Live)

| Method & Path | Status | Latency (ms) | Key Contract Notes for Frontend |
|---|---|---|---|
| `GET /api/v1/health` | `200` | `<5` | `{status: "ok", is_mock: false, models_loaded: true, contract_version: "1.1.0"}` |
| `GET /api/v1/capabilities` | `200` | `2.2` | 23 models; `grid: 64x64`, `resolution_m: 100`, `time_step_minutes: 10`, `canonical_crs: "EPSG:5070"`, `ignition_probability: "unavailable"` |
| `GET /api/v1/scenarios` | `200` | `<5` | **Returns a top-level JSON `list`**, NOT `{scenarios: [...]}`. IDs: `active_slow_fire`, `firefighting_intervention`, `high_susceptibility`, `model_ar35846_2019`, `rapid_propagation`. |
| `GET /api/v1/prevent/scenarios/{id}` | `200` | `83.0` | `ignition_probability` is **`null`** (must display as unavailable, never `0`). Returns `relative_percentile`, `risk_class`, `factor_percentiles`, `valid_mask`, `spatial`. |
| `POST /api/v1/prevent/ignition-probability` | `501` | `<5` | Intentional `UNAVAILABLE` envelope (`"Absolute cell ignition probability is unavailable."`). |
| `POST /api/v1/react/forecast` | `200` | `646.7` | `model_id: "logistic+guided_net"`, `4` horizons (`12/24/36/48 h`), `initial_fire_mask`, `spatial`, optional GeoJSON perimeters. |
| `POST /api/v1/simulations` | `201` | `470.1` | Initial state is `"initialized"`. **Must call `/start` before `/step`, `/pause`, or `/resume`** (otherwise `409 Conflict`). |
| `POST /api/v1/simulations/{sid}/start` | `200` | `3.2` | Transitions session to running. |
| `POST /api/v1/simulations/{sid}/step` | `200` | `47.7` | Verified `{steps: 3}` → `step_index: 3`. |
| `POST /api/v1/simulations/{sid}/pause` | `200` | `2.3` | Transitions running → paused. |
| `POST /api/v1/simulations/{sid}/resume` | `200` | `1.5` | Transitions paused → running. |
| `GET /api/v1/simulations/{sid}/resources` | `200` | `<5` | 5 heterogeneous agents (`config`, `agents`, `remaining_depot`, `task_ticks_left`, `withdrawal_ticks_left`). |
| `GET /api/v1/simulations/{sid}/layers` | `200` | `<5` | Keys: `agents`, `baseline`, `interventions`, `routes`, `treated`. |
| `GET /api/v1/simulations/{sid}/history` | `200` | `<5` | Verified `total_steps: 4` (initial + 3 steps). |
| `GET /api/v1/simulations/compare?session_id={sid}` | `200` | `2.3` | Matched counterfactual under `metrics` (`baseline_burned_cells`, `intervention_burned_cells`, `burned_area_avoided_km2`, resource utilization %). |
| `GET /api/v1/contain/plans/{id}?session_id={sid}` | `200` | `6.3` | **`constraint_violations` is a `list` (`[]`)** on Core FIRELINE (unlike BLACKOUT where it is an `int`!). |
| `GET /api/v1/contain/diagnostics/{id}?session_id={sid}` | `200` | `18.3` | Includes `feasibility`, `planner_mode`, `predicted_rollout_summary`, `observed_simulation_outcome`, `solver_status`. |
| `POST /api/v1/contain/optimize` | `200` / strict `422` | `1305.9` | Valid `{scenario_id: "firefighting_intervention", horizon_hours: 12}` → `0.35 km²` (`41.18%`) avoided, `constraint_violations: []`, `status: "resource_exhausted"`. Strict Pydantic (`extra="forbid"`) **rejects `max_steps` and `policy` (`422`)**. |
| `POST /api/v1/simulations/{sid}/reset` | `200` | `5.5` | Resets simulation session cleanly. |
| `DELETE /api/v1/simulations/{sid}` | `200` | `1.9` | Releases in-memory session. |
| `WS /api/v1/ws/simulations/{sid}` | `101` | — | Verified initial `fire.state_updated` (`seq: 1`) and `ping` → `heartbeat`. |

---

## 2. BLACKOUT Endpoints (Verified Live)

| Method & Path | Status | Latency (ms) | Key Contract Notes |
|---|---|---|---|
| `GET /api/v1/blackout/release-profiles` | `200` | `2.3` | Returns all 4 profiles, `selected_blackout_profile: "mission_calibrated_blackout"`, `generalized_research_profile: "generalized_observability"`, submission SHA-256. |
| `GET /api/v1/blackout/scenarios` | `200` | `<5` | `CAL01` (calibration), `BLIND01` / `BLIND02` (blind); checkpoints `[18, 30, 42, 54, 66]`; grid `64×64 @ 100 m, 10 min`. |
| `GET /api/v1/blackout/terrain` | `200` | `<5` | **Additive Phase 10.1 read-only route.** Exposes `64×64` `elevation_m`, `burnable`, `land_cover` with explicit `orientation: "row_0_south_col_0_west"`. |
| `GET /api/v1/blackout/resources` | `200` | `<5` | **Additive Phase 10.1 read-only route.** Exposes official fixed `U1–U6` fleet (`replenishment_allowed: false`, `extra_units_allowed: false`). |
| `GET /api/v1/blackout/checkpoints/{id}` | `200` | `<5` | Verified via route schema; checkpoints `{18, 30, 42, 54, 66}` with 3/6-step horizons (30/60 min). |
| `GET /api/v1/blackout/state/{id}/{ck}` | `200` | `1382–2186` | Returns `64×64` grids: `burning_now`, `affected_now`, `uncertainty_affected_std`, `entropy_affected`, `observation_coverage_count`, `time_since_last_obs_steps`, `conflict_count`, plus `execution_profile`, `model_id`, `layer_origin: "reconstructed_probabilistic_inference"`. |
| `GET /api/v1/blackout/forecast/{id}/{ck}` | `200` | `1051–2381` | Returns `64×64` grids: `new_affected_3` (30 min), `new_affected_6` (60 min), `uncertainty_new6_std`, `entropy_new6`, `sampled_trajectories_count: 256`, `execution_profile`, `model_id`. |
| `GET /api/v1/blackout/diagnostics/{id}/{ck}` | `200` | `942–2148` | Returns `weather_diagnostics`, `detected_wind_shifts`, `sensor_reliability`, `sensor_diagnostics`, `assimilation_diagnostics` (delayed/conflict counts), `forecast_diagnostics`. |
| `POST /api/v1/blackout/contain/plan` | `200` / `422` | See §3 | Preserves default `"predictive_uncertainty_aware"`. `assignments` is `dict[unit_id, cell_id]`, `schedule` is `dict`, `constraint_violations` is **`int` (`0`)**, `unit_states_after` is `list[6]`. |

---

## 3. Release Profile & Planner Compatibility Matrix

| Profile | Planner Policy | Request Flags | Backend Tier Badge | Live Result |
|---|---|---|---|---|
| `mission_calibrated_blackout` | `predictive_uncertainty_aware` *(default preserved)* | `{scenario_id, cutoff_step}` | `default_compat` | `200 OK` (`plan=121.2 ms`, `http=1148.3 ms`, `viol=0`) |
| `mission_calibrated_blackout` | `v2_candidate_gen_only` *(selected fast demo)* | `horizon_ticks: 6, allow_multiperiod: false` | `fast_containment` | `200 OK` (`plan=50.9–55.1 ms`, `http=1084.7–1557.2 ms`, `viol=0`) |
| `mission_calibrated_blackout` | `v2_marginal_expected` *(optional strategic 120-min)* | `horizon_ticks: 12, allow_multiperiod: true` | `strategic_planning` | `200 OK` (`plan=3820.1 ms`, `http=4873.5 ms`, `viol=0`) |
| `mission_calibrated_blackout` | `generalized_fast` *(cross-profile forbidden)* | any | — | **`422` rejected** (`1.4 ms`) |
| `generalized_observability` | `v2_candidate_gen_only` *(cross-profile forbidden)* | — | — | `ValueError` via `assert_compatible_profile_combination` |

---

## 4. Schema Gotchas for Frontend Integration

1. **`GET /api/v1/scenarios` returns a JSON array**, not an object wrapper.
2. **`constraint_violations` type mismatch:** `list` (`[]`) on Core CONTAIN vs `int` (`0`) on BLACKOUT CONTAIN.
3. **`assignments` shape on BLACKOUT CONTAIN:** `dict[str, str]` (e.g. `{"U1": "C1428", "U5": ..., "U6": ...}`), not an array.
4. **No HTTP endpoint for synthetic complete-blackout injection:** `/api/v1/blackout/*` reads fixed packets from `datasets/blackout/raw/`. Complete-blackout fallback was verified directly against `assimilate_state` / `generate_paired_forecast` (see `END_TO_END_TEST_RESULTS.md`).
5. **Memoized `_run_checkpoint` in `fireline/blackout/api.py` (fixed in Phase 10.1):** Added `@lru_cache(maxsize=32)` on immutable static checkpoint computation so repeated `/state`, `/forecast`, `/diagnostics`, and `/contain/plan` calls for the same `(scenario_id, cutoff_step)` reuse the computed result immediately instead of recomputing ~1–2.4 s each time.
6. **Strategic 12-tick (`120 min`) planning** must be labeled distinctly in the UI from the official **30-min and 60-min** forecast targets.
7. **Core `POST /api/v1/contain/optimize` strict validation:** Never send `policy` or `max_steps` (rejected `422 Extra inputs are not permitted`).
