# FIRELINE — Phase 10.1 Screenshots & Demo Manifest

- **Status:** UI Screenshots **PENDING** (actual React frontend source code is missing from repository — see [`FRONTEND_VERIFICATION.md`](FRONTEND_VERIFICATION.md)).
- No mocked HTML, placeholder screenshots, or synthetic UI captures were fabricated to substitute for real application screenshots.

## Verified Evidence Produced in Phase 10.1

| Artifact | Type | Description |
|---|---|---|
| [`INTEGRATION_ARCHITECTURE.md`](INTEGRATION_ARCHITECTURE.md) | Doc + Mermaid | Backend/AI dependency map, entry points, and `row 0` North/South orientation divergence |
| [`API_COMPATIBILITY_REPORT.md`](API_COMPATIBILITY_REPORT.md) | Doc | Live OpenAPI (38 HTTP + 1 WS routes), measured latencies, compatibility matrix, schema gotchas |
| [`END_TO_END_TEST_RESULTS.md`](END_TO_END_TEST_RESULTS.md) | Doc | Live HTTP/WS E2E results, submission parity (`max_abs_diff = 5e-5`), complete-blackout check, pytest results |
| [`OFFLINE_DEMO_REPORT.md`](OFFLINE_DEMO_REPORT.md) | Doc | Static network-dependency audit confirming offline backend operation |
| `outputs/blackout/blackout_submission.csv` | Frozen Artifact | Verified intact (`40,960` rows, SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`) |

## Pending Screenshots (Capture Immediately After Frontend Integration)

1. `01_prevent_risk_assessment.png` — PREVENT view with `ignition_probability: null` rendered as Unavailable.
2. `02_react_fire_progression.png` — REACT 12/24/36/48 h progression & playback controls.
3. `03_contain_heterogeneous_deployment.png` — Core CONTAIN agents, routes, and counterfactual `compare` panel.
4. `04_blackout_profile_badges.png` — `mission_calibrated_blackout` & `phase1_F_full_uncertainty` badges + release-profile selector.
5. `05_blackout_delayed_conflicting_obs.png` — Delayed packet count, `conflict_count` overlay, and `time_since_last_obs_steps`.
6. `06_blackout_wind_shift.png` — Detected wind-shift diagnostics (`CAL01` step 23/44, `BLIND01` step 26/50, `BLIND02` step 20/44).
7. `07_blackout_forecast_uncertainty.png` — `new_affected_3` (30 m), `new_affected_6` (60 m), uncertainty/entropy, distinct legend.
8. `08_blackout_fixed6_containment.png` — `v2_candidate_gen_only` (`horizon=6`) with `U1..U6` positions & `0` violations.
9. `09_blackout_strategic_12tick.png` — Optional `v2_marginal_expected` (`horizon=12`, clearly labeled 120-min experiment).
10. `10_offline_devtools_network.png` — DevTools Network tab showing zero failed external calls offline.
