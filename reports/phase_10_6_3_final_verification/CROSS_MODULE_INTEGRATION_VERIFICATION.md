# FIRELINE — Cross-Module Integration Verification (Phase 10.6.3)

## Handover Contracts Executed Live
| Source | Handover ID | State Semantics | Future GT Included | CONTAIN Import Ref | CRS |
|---|---|---|---|---|---|
| Historical REACT `KELLY` T0 | `ho-482ea2080ba44a42` | `observed_initial_state` | **`False`** | `cs-b722155df4024da3` | `EPSG:5070` |
| Historical REACT `KELLY` `+48h` | `ho-536c6d9d03da426b` | `simulated_predicted_state` | **`False`** | `cs-669d816410d241af` | `EPSG:5070` |
| Satellite REACT Kelly T0 | `sho-*` (live E2E) | `active_fire_lower_bound_proxy` | **`False`** | Imported cleanly | `EPSG:5070` |
| Satellite REACT Kelly `+12h` | `sho-*` (offline rehearsal) | `simulated_predicted_state` | **`False`** | Imported cleanly (`2.24 km² → +0.04 km², 3.0%`) | `EPSG:5070` |

## Negative & Isolation Tests
- **Invalid handover ID (`sho-nonexistent-0000`):** Rejected cleanly with **`HTTP 422`**.
- **Invalid BBOX (`[10, 20, 5, 25]`):** Rejected cleanly with **`HTTP 422`**.
- **Cloud-obscured scene (`2023-08-18`):** Returned **`insufficient_usable_imagery`** (`observable_pixel_fraction = 0.0`).
- **BLACKOUT blind isolation:** Neither `BLIND01` (`burnable_obs=2660/3890`) nor `BLIND02` (`burnable_obs=2633/3890`) exposes `accuracy`, `ground_truth`, or `true_mask`, and both execute strictly under `mission_calibrated_blackout` / `phase1_F_full_uncertainty`.
