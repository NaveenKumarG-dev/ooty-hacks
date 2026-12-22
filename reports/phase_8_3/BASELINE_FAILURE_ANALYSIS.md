# Phase 8.3 Baseline Failure Diagnosis (Gate 1)

Diagnosis executed on untouched Phase 8.2 pilot artifacts (`reports/phase_8_2/pilot/`) and Phase 4 rolling benchmark records (`reports/phase_4/runs.csv`) **before** changing any planner or resource code. Reproduction verified via `scripts/p82_verify.py` (`status: pass`; frozen archives verified; 98 matched episodes; 11,961 trace events; exact action replay). Baseline pytest suite verified: **225 / 225 passed** (37 s).

## 1. Phase 8.2 RL Policy Action-Distribution Audit

| Condition | Policy | Burned (km²) | Avoided (km²) | Contained | Escape | Contacts | Action Counts (84 decisions across 7 scenarios) |
|---|---|---:|---:|---:|---:|---:|---|
| `no_react` | `rolling_milp` | 0.3586 | 0.1629 | 0/7 | 1/7 | 0 | `{'rolling': 84}` |
| `no_react` | `rl_assisted` | **0.3586** | **0.1629** | 0/7 | 1/7 | 0 | **`{'rolling': 84}` (100% mode collapse)** |
| `with_react` | `rolling_milp` | 0.3643 | 0.1571 | 0/7 | 1/7 | 1 | `{'rolling': 84}` |
| `with_react` | `rl_assisted` | **0.3643** | **0.1571** | 0/7 | 1/7 | 1 | **`{'rolling': 84}` (100% mode collapse)** |

**Finding:** The learned Maskable PPO policies did **not** discover distinct adaptive switching sequences that coincidentally matched rolling MILP. Both policies deterministically collapsed to selecting action index `2` (`rolling`) on **168 / 168 decisions (100.0%)**.

## 2. Phase 8.2 Trace Export Bug Discovered

In `scripts/p82_rl_pilot.py`, `trace_rows.append({"condition": label, "scenario": case.name, "policy": name, **event})` caused `event["policy"]` (`"rolling"`) to overwrite `"policy": "rolling_milp"` on `planning_cycle` trace rows, making `planning_cycle` counts appear as `0` when filtered by `policy == "rolling_milp"`. Recorded intact for auditability; Phase 8.2 artifacts were **not** modified.

## 3. Incident-by-Incident Failure Attribution (Phase 8.2 + Phase 4 `rolling`, `aniso`)

| Case | Source | Base (km²) | Rolling (km²) | Avoided (km²) | Red % | Unreach | Aborts | Contacts | Escape | Util | Budget Used | Dominant Failure Mode |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `infeasible` | P8.2/P4 | 0.21 | 0.21 | 0.00 | 0.0% | 12 | 0 | 0 | 0 | 0.000 | 0/220 | **Accessibility impossibility** (single blocked staging cell) |
| `exhaustion` | P4 | 0.21 | 0.19 | 0.02 | 9.5% | 0 | 0 | 0 | 0 | 0.167 | 11/220 | **Resource insufficiency** (1 engine, 3 doses, 0 depot) |
| `pocket` | P8.2/P4 | 0.03 | 0.02 | 0.01 | 33.3% | 36 | 0 | 0 | 0 | 0.081 | 37/220 | **Simulator/horizon artifact** (tiny 3-cell burnable patch, 36 empty searches) |
| `inaccessible` | P8.2/P4 | 2.30 | 1.99 | 0.31 | 13.5% | 32 | 0 | 0 | 0 | 0.156 | 71/220 | **Terrain accessibility + `top=18` shortlist waste** (steep band + water blocks ground units) |
| `boundary` (with REACT) | P8.2/P4 | 0.19 | 0.09 | 0.10 | 52.6% | 0 | 1 | **1** | **1** | 0.422 | 198/220 | **Forecast error + myopic planner** (`hand_crew` aborted on `fire_arrival_margin`, then hit fire; `no_react` got `0.05` & 0 contacts!) |
| `breach` | P8.2/P4 | 0.65 | 0.12 | 0.53 | 81.5% | 1 | 0 | 0 | 0 | 0.422 | 190/220 | **Planner objective** (`physics_only` achieved `0.09 km²` vs `rolling` `0.12 km²`) |
| `outage` | P8.2/P4 | 0.21 | 0.09 | 0.12 | 57.1% | 1 | 0 | 0 | 0 | 0.283 | 135/220 | **Degraded fleet** (dozer out at launch + engine removed tick 14) |
| `corridor` | P8.2/P4 | 0.06 | 0.03 | 0.03 | 50.0% | 1 | 0 | 0 | 0 | 0.408 | 193/220 | **Horizon censoring** (120 min burn duration vs 720 min horizon) |
| `wind` | P4 | 0.76 | 0.10 | 0.66 | 86.8% | 2 | 0 | 0 | 0 | 0.408 | 184/220 | **Planner myopia** (linear score ignores downstream plume cutoff) |
| `veer` | P4 | 0.52 | 0.12 | 0.40 | 76.9% | 1 | 0 | 0 | 0 | 0.436 | 191/220 | **Planner myopia + half-life mismatch** (temporary water dropped off-corridor) |
| `clusters` | P4 | 0.42 | 0.13 | 0.29 | 69.0% | 1 | 0 | 0 | 0 | 0.431 | 188/220 | **Multi-front coordination gap** |
| `NM3361010740620190713` | P4 (2019) | 1.88 | 1.80 | 0.08 | 4.3% | 28 | 0 | 0 | 0 | 0.275 | 111/220 | **Resource insufficiency + `top=18` shortlist starvation** (half of budget unused!) |
| `CA4186612267020190905` | P4 (2019) | 1.68 | 1.59 | 0.09 | 5.4% | 27 | 0 | 0 | 0 | 0.250 | 103/220 | **Resource insufficiency + `top=18` shortlist starvation** |
| `AZ3525811164320190721` | P4 (2019) | 1.64 | 1.49 | 0.15 | 9.1% | 20 | 0 | 0 | 0 | 0.292 | 120/220 | **Resource insufficiency + terrain access** |
| `AZ3326110999720190625` | P4 (2019) | 1.57 | 1.31 | 0.26 | 16.6% | 13 | 0 | 0 | 0 | 0.436 | 184/220 | **Resource insufficiency** (90-cell initial perimeter vs 5-unit fleet) |

## 4. Separation of Root Causes

1. **Planner failure:** Narrow `top=18` shortlist; static distance-biased `threat()` score blind to downstream cutoff and barrier anchoring; zero alignment with `water` (90 min) vs `retardant` (240 min) decay half-lives; zero forward simulation evaluation of candidate plans.
2. **Resource insufficiency:** Multi-km² historical fires (`90+` initial cells, `5.158 km²` mean 12 h no-intervention area in Phase 8.1) vastly exceed 5 single-cell-per-task synthetic units. Zero strict containment (`0/24` Phase 8.1) reflects real capacity mismatch, not merely planner weakness.
3. **Logistics modelling gaps:** No mobilization delay, endurance/recovery budget, facility compatibility (`airtanker_base` vs `water_source`), parallel service bay queues, aerial wind limits, or mobile `water_tender` support.
4. **Forecast errors & evaluation artefacts:** Uncontrolled REACT probabilities are blended additively into `threat()` without accounting for post-intervention shift (hurting `boundary` in Phase 8.2); `burn_duration_min = 120` prevents `settled()` confirmation for any fire still igniting after tick 57 inside a 72-tick horizon.
