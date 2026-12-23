# BLACKOUT Containment Verification

**Phase 10.5 · Milestone 3**

## 1. Authoritative Planners & Horizon Separation

| Tier | Policy | Planning Horizon | Multi-Period | Verified Runtime (`CAL01 ck42`) | Assigned | Violations |
|---|---|---:|---|---:|---:|---:|
| Tactical | `v2_candidate_gen_only` | `6` ticks (`60 min`) | `False` | **`48.5 ms`** | `6 / 6` | **`0`** |
| Strategic | `v2_marginal_expected` | `12` ticks (`120 min`) | `True` | **`3,582.9 ms`** | `6 / 6` | **`0`** |
| Compat default | `predictive_uncertainty_aware` | `6` ticks (`60 min`) | `False` | Preserved | `≤ 6` | `0` |

> The strategic **120-minute** planning horizon is explicitly distinguished in the UI from the official **+30-minute** and **+60-minute** wildfire forecast targets.

## 2. Official Mission Fleet Constraints (`U1–U6`)

- Exact fixed capacities preserved verbatim from `datasets/blackout/raw/core_reference/resources.csv`: `U1=8`, `U2=10`, `U3=12`, `U4=6`, `U5=14`, `U6=9` cells.
- **Zero replenishment**, **zero extra units**, **zero speed/capacity inflation**.
- Simulated counterfactual plans never alter official blind prediction outputs (`outputs/blackout/blackout_submission.csv`).
- UI table surfaces per-unit origin (`start_cell`), target, remaining/max capacity, travel distance (`m`), and `rejection_diagnostics` (`timely_feasible_cells` vs `rejected_late_cells`).
- Map renders dashed cyan route lines strictly from `baseUnits` starting positions to assigned targets, eliminating the prior zero-length collapsed-route display bug.
