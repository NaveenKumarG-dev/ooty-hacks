# Generalized CONTAIN Safety & Performance Verification — Phase 9.1 (Gate 8)

Targeted two-part fix in [`fireline/contain/generalized.py`](../../fireline/contain/generalized.py), re-evaluated strictly on `synthetic_14` (14 synthetic scenarios) and `pyrostack_2023_val` (10 spatially disjoint real fires) via [`scripts/p91_contain_recheck.py`](../../scripts/p91_contain_recheck.py). Raw output: [`contain_safety_recheck.json`](contain_safety_recheck.json).

## Targeted Changes
1. **Compact active-front core preservation (`core_top = 18`):** `_adaptive_candidate_pool(..., pool_size=64, core_top=18)` now keeps the top `18` active-front closure cells before applying `6×6` sector diversity, preventing sector spreading from starving compact point ignitions.
2. **Extra flank-contact safety margin (`safe_m = cfg.margin + 1`):** Enforced specifically for `generalized_marginal` and `generalized_strategic` so rollout-committed units cannot be overtaken by a propagating flank during task duration.

## Before (Phase 9) vs After (Phase 9.1)

### `synthetic_14` (`14` synthetic scenarios; `none` = `0.4321 km²`)

| Policy | Phase 9 `burned_km²` | **Phase 9.1 `burned_km²`** | Δ | Contained | Contact Events (P9 → **P9.1**) | Replan (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `none` | 0.4321 | 0.4321 | 0.0000 | 0/14 | 0 → 0 | 0.0 |
| `rolling` (ref) | 0.2314 | 0.2314 | 0.0000 | 0/14 | 1 → 1 | 9.3 |
| `predictive_rollout_v1` (P9 ref) | 0.2093 | *(unchanged)* | — | 4/14 | 0 | 94.6 |
| `generalized_fast` | 0.3157 | **0.2543** | **-0.0614 (-19.4%)** | 0/14 | **0 → 0** | 13.1 |
| `generalized_marginal` | 0.3350 | **0.2536** | **-0.0814 (-24.3%)** | 0/14 | **0 → 0** | 28.3 |
| `generalized_strategic` | 0.3307 | **0.2521** | **-0.0786 (-23.8%)** | 0/14 | **0 → 0** | 30.4 |

### `pyrostack_2023_val` (`10` spatially disjoint 2023 fires; `none` = `3.1480 km²`)

| Policy | Phase 9 `burned_km²` | **Phase 9.1 `burned_km²`** | Δ | Contained | Contact Events (P9 → **P9.1**) | Replan (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `none` | 3.1480 | 3.1480 | 0.0000 | 0/10 | 0 → 0 | 0.0 |
| `rolling` (ref) | 3.0100 | 3.0100 | 0.0000 | 0/10 | 0 → 0 | 20.1 |
| `predictive_rollout_v1` (P9 ref) | 3.0530 | *(unchanged)* | — | 0/10 | 0 | 180.0 |
| `generalized_fast` | 2.9850 | **2.9840** | **-0.0010** | 0/10 | **0 → 0** | 20.7 |
| `generalized_marginal` | 3.0680 | **3.0430** | **-0.0250** | 0/10 | **4 → 0** | 38.7 |
| `generalized_strategic` | 3.0660 | **3.0430** | **-0.0230** | 0/10 | **4 → 0** | 41.7 |

## Safety Distinction & Honest Interpretation
- **Simulated fire contacts ≠ official hard resource violations:** The `4` Phase 9 events in `pyrostack_2023_val` (`AZ33618`, `CA41372`, `MO36821`, `MT48367`) were simulated unit-fire flank contacts during service, **not** capacity, cooldown, or assignment-exclusivity violations. The `safe_m = cfg.margin + 1` guard reduced them from **`4 → 0`** in both `generalized_marginal` and `generalized_strategic` while simultaneously *improving* mean burned area (`3.068 → 3.043 km²`).
- **Remaining tradeoff:** `generalized_fast` leads `pyrostack_2023_val` (`2.9840 km²`, `0` contacts, `20.7 ms`), whereas Phase 8.3 `predictive_rollout_v1` still achieves lower burned area on `synthetic_14` (`0.2093 km²`, `4/14` contained, `94.6 ms`) and `rolling` scores `0.2314 km²` with `1` contact. Production defaults remain unchanged; all generalized modes are opt-in.
- **Note on BLACKOUT fleet:** No unauthorized resources, speed changes, or replenishment were added. The `4` `generalized_marginal`/`strategic` contacts occurred strictly on PyroStack `2023`, never in BLACKOUT.
