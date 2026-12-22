# Phase 8.3 Test & Regression Results

- **Python interpreter:** `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe` (Python `3.11.9`)
- **Pytest baseline (pre-Phase 8.3):** `225 passed, 0 failed` (`37 s`)
- **New Phase 8.3 tests added:** `13` (`12` in `tests/test_contain_phase83.py` + `1` live FastAPI/WebSocket/Schema test in `tests/test_phase83_api.py`)
- **First full suite run:** `236 passed, 2 failed` (`tests/test_backend_integration_real.py::test_full_simulation_checkpoint_contain_and_cleanup_workflow`, `tests/test_phase6.py::test_public_shapes`) — both caught an unapproved `feasibility` key added inside `Session.compare()`, which violates Phase 6 `Compare.json` (`additionalProperties: false`).
- **Fix applied:** Removed `feasibility` from `Session.compare()` (preserving 100% Phase 6/7.1 schema compatibility); kept `feasibility` exclusively on the new opt-in `GET /api/v1/contain/diagnostics/{scenario_id}` endpoint.
- **Final full suite run:** **`238 / 238 passed, 0 failed` (`66 s`, exit code `0`)**.

## Coverage of New Phase 8.3 Tests

- `test_capability_registry_and_legacy_preservation` — verifies verbatim legacy `SPECS` parity, provenance, uncertainty bounds, `water_tender` non-suppression, and `airtanker_base` exclusivity.
- `test_lifecycle_fsm_validates_transitions` — rejects illegal transitions and empty transition reasons.
- `test_facility_queues_and_outage` — verifies facility compatibility, FIFO bay queue, and outage handling.
- `test_logistics_conservation_with_water_tender_and_mobilization` — 36-tick `LogisticsSimulation` conservation invariant with `water_tender` and mobilization delays.
- `test_aerial_wind_limit_grounds_aircraft` — confirms extreme simulated wind grounds helicopter and airtanker.
- `test_feasibility_adversarial_states` — verifies `accessibility_constrained`, `resource_constrained`, certified vs search/timeout separation, and `insufficient_information`.
- `test_fast_clone_matches_deepcopy_and_rollout_is_immutable` — bit-for-bit clone parity & parent immutability.
- `test_predictive_modes_and_nonanticipativity` — tests `scheduler_v1`, `predictive_rollout_no_react`, `predictive_robust_v1`, and `predictive_mcts_v1` for identical first-stage decisions under altered future weather.
- `test_weather_ensemble_probabilities_sum_to_one` — validates scenario probability normalization.
- `test_predictive_timeout_falls_back_cleanly` — validates `time_limit_best_so_far` safe executable fallback with `is_certified_infeasible = False`.
- `test_predictive_logistics_end_to_end_and_checkpoint` — verifies checkpoint/restore exact replay & mass balance in `PredictiveLogisticsSimulation`.
- `test_degenerate_empty_fleet_and_exhausted_stock` — verifies zero-fleet and exhausted-stock adversarial safety.
- `test_experimental_predictive_session_diagnostics_and_ws` — live FastAPI + frozen `phase52_v4.zip` + `contain_v1_1` schema + `Compare` compatibility + additive diagnostics endpoint + WebSocket snapshot.
