# Resource Utilization Audit — `CAL01` Phase 1 Baseline

Reproduced verbatim (`diff = 0.00e+00`) from `reports/blackout/containment_results.json` via [`scripts/blackout_p2_gate1_audit.py`](../../scripts/blackout_p2_gate1_audit.py). Full data: [`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json).

## Exact Phase 1 Reproduction Check (`U1`–`U6`, 5 Checkpoints, `M=24` Eval Worlds)

| Policy | Reproduced New Cells | Phase 1 New Cells | Abs Diff | Avoided (cells) | Treated / 59 Cap | Travel (km) | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `none` | 1285.5833 | 1285.5833 | `0.00e+00` | +0.0000 | 0 | 0.00 | 0 |
| `rolling_milp_fixed6` | 1285.4167 | 1285.4167 | `0.00e+00` | +0.1667 | 14 (23.7%) | 38.50 | 0 |
| `predictive_single_state` | 1284.6667 | 1284.6667 | `0.00e+00` | +0.9167 | 7 (11.9%) | 15.50 | 0 |
| `predictive_uncertainty_aware` | 1284.7917 | 1284.7917 | `0.00e+00` | +0.7917 | 13 (22.0%) | 32.50 | 0 |

## Aggregate Unit-Checkpoint Lifecycle Statistics (`30` Unit-Checkpoint Slots = `6 Units × 5 Checkpoints`)

| Policy | Assigned | Idle | Mean Travel (ticks) | Mean `P(already burning at arrival)` | Mean `P(never burns in 60m)` | Zero-Effect Tasks | Sum Solo Saved | Idle: Unreachable | Idle: Top-36 / Cooldown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rolling_milp_fixed6` | 14 / 30 | 16 | 3.64 | **0.908** | 0.080 | **12 / 14** | 0.167 | 6 | 10 |
| `predictive_single_state` | 7 / 30 | 23 | 3.14 | **0.768** | 0.119 | 2 / 7 | 0.917 | 5 | 18 |
| `predictive_uncertainty_aware` | 13 / 30 | 17 | 3.38 | **0.821** | 0.122 | 5 / 13 | 0.792 | 6 | 11 |

## Per-Task Audit (`rolling_milp_fixed6`, All 14 Tasks)

| ck | Unit | From → To | Dist (m) | Travel | Comp Tick | `cd` Bug / True `cd@6` / True `cd@12` | `P(burn before)` | `P(placed)` | `P(never burns)` | Solo Saved |
|---:|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| 18 | U1 | `C0000→C1620` | 4500 | 5 | 6 | `3 / 3 / 0` | 0.96 | 0.04 | 0.04 | 0.000 |
| 18 | U5 | `C0032→C1443` | 2500 | 5 | 6 | `5 / 5 / 0` | 0.75 | 0.25 | 0.25 | 0.000 |
| 18 | U6 | `C2048→C1556` | 2800 | 4 | 5 | `4 / 3 / 0` | 0.92 | 0.08 | 0.08 | 0.000 |
| 30 | U4 | `C4095→C2789` | 4600 | 5 | 6 | `3 / 3 / 0` | **1.00** | 0.00 | 0.00 | 0.000 |
| 42 | U1 | `C1620→C3608` | 3500 | 4 | 5 | `3 / 2 / 0` | 0.62 | 0.38 | 0.29 | +0.083 |
| 42 | U3 | `C4032→C3214` | 2700 | 4 | 5 | `5 / 4 / 0` | 0.96 | 0.04 | 0.04 | 0.000 |
| 42 | U4 | `C2789→C3432` | 1300 | 2 | 6 | `3 / 3 / 0` | 0.92 | 0.08 | 0.08 | 0.000 |
| 42 | U6 | `C1556→C3279` | 3200 | 4 | 5 | `4 / 3 / 0` | **1.00** | 0.00 | 0.00 | 0.000 |
| 54 | U1 | `C3608→C3722` | 1600 | 2 | 6 | `3 / 3 / 0` | 0.88 | 0.12 | 0.12 | 0.000 |
| 54 | U2 | `C0063→C0751` | 2700 | 4 | 5 | `4 / 3 / 0` | 0.92 | 0.08 | 0.08 | 0.000 |
| 54 | U4 | `C3432→C3121` | 1400 | 2 | 6 | `3 / 3 / 0` | 0.96 | 0.04 | 0.04 | 0.000 |
| 54 | U5 | `C1443→C0417` | 1800 | 3 | 4 | `5 / 3 / 0` | 0.92 | 0.08 | 0.00 | +0.083 |
| 66 | U4 | `C3121→C2425` | 1900 | 2 | 6 | `3 / 3 / 0` | 0.92 | 0.08 | 0.08 | 0.000 |
| 66 | U6 | `C3279→C3697` | 4000 | 5 | 6 | `4 / 4 / 0` | **1.00** | 0.00 | 0.00 | 0.000 |

**State persistence verified:** Unit positions and remaining capacities **did** carry over properly across checkpoints (`U1: C0000→C1620→C3608→C3722`). They were **not** reset. However, cooldown tracking contained a real carryover bug (`cd` reset to full `ceil(cooldown_min/10)` instead of `max(0, arr_tick + cd_ticks - elapsed)`).
