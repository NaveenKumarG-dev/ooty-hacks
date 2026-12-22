# Phase 8.3 Resource Logistics & Conservation Verification

## 1. Architecture Implemented (`fireline/contain/capabilities.py`, `fireline/contain/logistics.py`)

Legacy `Simulation` remains **bit-for-bit untouched** for exact Phase 4/8.1/8.2 reproduction. Extended heterogeneous logistics are implemented in `LogisticsSimulation(Simulation)` with:

- **Explicit 9-state validated LifecycleState FSM:** `AVAILABLE`, `DISPATCHED`, `TRAVELLING`, `INTERVENING`, `WAITING`, `REPLENISHING`, `RETURNING`, `WITHDRAWING`, `UNAVAILABLE`. Illegal transitions (e.g., `UNAVAILABLE -> AVAILABLE`, `AVAILABLE -> INTERVENING`) and empty transition reasons raise `ValueError`.
- **Facility compatibility & finite parallel service queues:** Fixed-wing `air_tanker` reloads exclusively at `airtanker_base-1` (cannot dip at `water_source-1`). `helicopter` uses `helispot-1` / `water_source-1`. Finite bay limits (`max_parallel_service`) enqueue excess arrivals FIFO into `WAITING` (`queue_wait_ticks`).
- **Separate payload $Q_{i,t}$ and endurance $E_{i,t}$:** Travelling and working expend endurance; reaching zero triggers mandatory recovery (`WAITING`, `endurance_rest_ticks`).
- **Mobilization delays:** Non-zero `mobilization_ticks` (`1`–`2` ticks) prevent instantaneous launch at `t=0`.
- **Aerial wind limits:** Grounding above simulated thresholds (`22 m/s` helicopter, `25 m/s` airtanker).
- **Mobile `water_tender` support agent:** Non-suppressing nurse unit (`can_directly_suppress = False`) carrying `12,000 L` on slope ≤ `18°`, executing conserved `transfer_water` tasks to depleted engines. Fixed a double-return bug caught during implementation when a transfer recipient became unavailable.

## 2. Conservation Results Across 122 Track B Episodes

| Cohort | Fleet Config | Policy | Episodes | `conservation_ok` | Transfers Completed | Water Transferred (L) | Endurance Rest Ticks | Queue Wait Ticks | Wind Hold Ticks |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Historical 2019/2023 | `L1_ext_constraints_5unit` | `rolling` | 8 | **8/8 (100%)** | 0.00 | 0 | 10.50 | 0.00 | 0.00 |
| Historical 2019/2023 | `L1_ext_constraints_5unit` | `predictive_rollout_v1` | 8 | **8/8 (100%)** | 0.00 | 0 | 8.63 | 0.00 | 0.00 |
| Historical 2019/2023 | `L2_ext_tender_budget_neutral` | `rolling` | 8 | **8/8 (100%)** | 0.75 | 2,125 | 8.25 | 0.00 | 0.00 |
| Historical 2019/2023 | `L2_ext_tender_budget_neutral` | `predictive_rollout_v1` | 8 | **8/8 (100%)** | 0.50 | 1,250 | 7.75 | 0.00 | 0.00 |
| Historical 2019/2023 | `L3_ext_tender_plus_12kL` | `rolling` | 8 | **8/8 (100%)** | 0.50 | 1,000 | 11.50 | 0.00 | 0.00 |
| Historical 2019/2023 | `L3_ext_tender_plus_12kL` | `predictive_rollout_v1` | 8 | **8/8 (100%)** | 0.25 | 500 | 8.88 | 0.00 | 0.00 |
| Synthetic | `L1_ext_constraints_5unit` | `rolling` | 14 | **14/14 (100%)** | 0.00 | 0 | 8.07 | 0.00 | 0.00 |
| Synthetic | `L1_ext_constraints_5unit` | `predictive_rollout_v1` | 14 | **14/14 (100%)** | 0.00 | 0 | 4.71 | 0.00 | 0.00 |
| Synthetic | `L2_ext_tender_budget_neutral` | `rolling` | 11 | **11/11 (100%)** | 1.91 | 5,000 | 8.73 | 0.00 | 0.00 |
| Synthetic | `L2_ext_tender_budget_neutral` | `predictive_rollout_v1` | 11 | **11/11 (100%)** | 0.82 | 1,909 | 3.82 | 0.00 | 0.00 |
| Synthetic | `L3_ext_tender_plus_12kL` | `rolling` | 12 | **12/12 (100%)** | 0.75 | 1,667 | 10.92 | 0.00 | 0.00 |
| Synthetic | `L3_ext_tender_plus_12kL` | `predictive_rollout_v1` | 12 | **12/12 (100%)** | 0.50 | 1,000 | 4.25 | 0.00 | 0.00 |

- **Total Track B mass-balance verification:** **`122 / 122 (100.0%)`** passed exact integer inventory conservation across every single tick (`0` negative stocks, `0` unrecorded creations).
- **Note on `queue_wait_ticks = 0` and `wind_hold_ticks = 0`:** In the benchmark suite's moderate wind regimes (`<= 22 m/s`) and 1-unit-per-category fleets, aerial units did not hit the `22/25 m/s` cutoff and ground/air units naturally staggered arrivals at separate compatible facilities. Both mechanisms are explicitly unit-tested in `tests/test_contain_phase83.py` (`test_facility_queues_and_outage`, `test_aerial_wind_limit_grounds_aircraft`).
- **Predictive rollout advantage under realistic constraints (`L1`–`L3`):** `predictive_rollout_v1 − rolling` remained consistently negative across ALL three logistics configs: `L1: −0.0227 km²` (95% CI `[−0.0445, ~0.0000]`), `L2: −0.0205 km²`, `L3: −0.0185 km²`.
- **Budget-neutral note:** Notice `L2` (drawing tender tank from the same depot pool) did *not* outperform `L1` (`1.911` vs `1.888 km²` historical) because putting depot water on a slow mobile tender temporarily reduced central refill availability for helicopters! Separating `L2` (budget-neutral) from `L3` (+12,000 L extra reserve) prevented erroneously crediting extra water to the algorithm.
