# Probability Saturation & Extinction Diagnosis (Gate 1)

Read-only tick-by-tick audit of the frozen Phase 9 PyroStack model on `CAL01` (`scripts/p91_gate1_2_6_audit.py`). Full trace: [`STATE_TRANSITION_TRACE.csv`](STATE_TRANSITION_TRACE.csv).

## Critical Correction of Prior Wording
Phase 9's report line `E[aff] = 1.0` denoted **`1.001` expected affected cells total** (mean cell probability `1.001 / 3,890 = 0.000257`), **NOT** probability saturation toward `1.0` per cell (`100%` burned). There was **zero** upward probability saturation (`frac_aff_near_1 = 0.0000`, `frac_aff_near_0 > 0.9997`). The actual failure mode was **immediate spread extinction**.

## First Operation Responsible for Failure (`STATE_TRANSITION_TRACE.csv`)

| Tick | `sum_p_burn` | `sum_p_aff` | `mean_p_aff` | `max_p_ign` | Valid Obs | `n_llr_clipped` |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1.000 | 1.000 | 0.000257 | 0.00000 | 494 | 0 |
| 1 | 1.000 | 1.000 | 0.000257 | **0.00010** | 75 | 0 |
| 5 | 1.001 | 1.001 | 0.000257 | **0.00009** | 78 | 0 |
| **6** | **0.001** | 1.001 | 0.000257 | 0.00009 | 510 | 0 |
| 11 | 0.000 | 1.001 | 0.000257 | 0.00000 | 75 | 0 |
| 30 | 0.000 | 1.001 | 0.000257 | 0.00000 | 71 | 0 |

## Root Cause Isolated
- **Zero clipping, zero underflow, exact mass conservation:** `n_cells_llr_clipped == 0` at every tick; `mass_total_burnable == 3,890.0` at every tick; non-burnable rock cells stayed identically `0.0`.
- **Actual culprit — broken Phase 9 `GenericTransitionModel` coefficients:** Trained on only `70` positive transitions across `10` slow PyroStack `2019` fires (`0.875%` rate) with a **constant fuel-density proxy (`0.65`)**, `LogisticRegression` learned:
  - `intercept = +4.3501`, `fuel_density = 0.0`, **`moisture = -32.4570`** (collinear blow-up), `slope_deg = +0.00037`, **`wind_toward_target_ms = -0.1567` (physically inverted negative wind sign!)**, `distance_m = -0.0598`.
  - At `8 m/s` tailwind and `100 m` distance, the model predicted `p_edge = 0.000428` (after `rate_scale=0.45`: **`0.000192`**, implied speed **`0.0019 m/min`** — ~`500–7,500×` below real surface fire speeds `1–15 m/min`!).
  - Consequently `C2015` cooled out at tick `6` before igniting any neighbor (`sum_burn: 1.001 → 0.001`), extinguishing the simulation permanently.
