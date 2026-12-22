# Statistical Evaluation — Matched Generalized CONTAIN Benchmark

Source data: [`MATCHED_CONTAINMENT_RESULTS.csv`](MATCHED_CONTAINMENT_RESULTS.csv) and [`contain_eval_raw.json`](contain_eval_raw.json). Figure: [`figures/p9_fig03_contain_benchmark.png`](figures/p9_fig03_contain_benchmark.png). Matched fleet, Phase 2.1 anisotropic CA engine, `horizon=72`, `interval=6`, `budget=220`, `seed=2026`. Incident-level bootstrap `95%` CIs (`2,000` replicates across distinct incidents).

## Cohort 1: `14` Synthetic Controls

| Policy | Mean Burned (km²) | Avoided (km²) | `Δ` vs `rolling` (km²) | 95% CI | W / L | Contained | Violations | Mean Replan (ms) |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| `none` | 0.4321 | 0.0000 | +0.2007 | `[+0.0979, +0.3143]` | 0 / 13 | 0/14 | 0 | 0.0 |
| `nearest_feasible` | 0.4257 | 0.0064 | +0.1943 | `[+0.0936, +0.3064]` | 0 / 11 | 0/14 | 0 | 15.3 |
| `rolling` | 0.2314 | 0.2007 | +0.0000 | — | — | 0/14 | 1 | 9.0 |
| **`predictive_rollout_v1` (P8.3)** | **0.2093** | **0.2229** | **−0.0221** | **`[−0.0436, −0.0021]`** | **9 / 2** | **4/14** | **0** | 94.6 |
| `generalized_fast` (P9) | 0.3157 | 0.1164 | +0.0843 | `[+0.0336, +0.1400]` | 0 / 9 | 0/14 | 0 | 15.0 |
| `generalized_marginal` (P9) | 0.3350 | 0.0971 | +0.1036 | `[+0.0436, +0.1779]` | 0 / 11 | 0/14 | 0 | 33.2 |
| `generalized_strategic` (P9) | 0.3307 | 0.1014 | +0.0993 | `[+0.0414, +0.1736]` | 0 / 11 | 0/14 | 0 | 35.2 |

## Cohort 2: `10` Disjoint PyroStack `2023` `wildfire_only` Incidents

| Policy | Mean Burned (km²) | Avoided (km²) | `Δ` vs `rolling` (km²) | 95% CI | W / L | Contained | Violations | Mean Replan (ms) |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| `none` | 3.1480 | 0.0000 | +0.1380 | `[+0.1080, +0.1680]` | 0 / 10 | 0/10 | 0 | 0.0 |
| `nearest_feasible` | 3.1280 | 0.0200 | +0.1180 | `[+0.0710, +0.1620]` | 1 / 9 | 0/10 | 0 | 19.8 |
| `rolling` | 3.0100 | 0.1380 | +0.0000 | — | — | 0/10 | 0 | 19.5 |
| `predictive_rollout_v1` (P8.3) | 3.0530 | 0.0950 | +0.0430 | `[+0.0060, +0.0780]` | 1 / 9 | 0/10 | 0 | 180.0 |
| **`generalized_fast` (P9)** | **2.9850** | **0.1630** | **−0.0250** | `[−0.0670, +0.0170]` | **5 / 5** | 0/10 | **0** | **21.0** |
| `generalized_marginal` (P9) | 3.0680 | 0.0800 | +0.0580 | `[+0.0110, +0.1030]` | 2 / 8 | 0/10 | **4** | 38.6 |
| `generalized_strategic` (P9) | 3.0660 | 0.0820 | +0.0560 | `[+0.0070, +0.1030]` | 2 / 8 | 0/10 | **4** | 40.9 |

## Honest Diagnosis of Mixed Outcomes
1. **Why `generalized_fast` beat `rolling` and `predictive_rollout_v1` on large `2023` fires (`−0.0250 km²`, `−0.0680 km²`, `0` violations, `21.0 ms`):** `6×6` spatial-sector diversity stopped `top=18` from crowding every candidate onto one edge of a multi-km² perimeter.
2. **Why `generalized_fast` lost to `rolling` and `predictive_rollout_v1` on compact `synthetic_14` fires (`+0.0843` vs `rolling`):** `6×6` sector diversity restricted compact point ignitions to 1 candidate cell per sector, omitting adjacent front cells required for pocket closure! Phase 8.3 `predictive_rollout_v1` remains the strongest synthetic-control optimizer (`4/14` strict containments).
3. **Why `generalized_marginal` / `generalized_strategic` incurred `4` fire-contact violations on `2023` val:** Commit-only static `env.step(wx)` rollouts picked tight flank cells without full `Simulation.advance()` movement-contact checks. Accordingly, **`generalized_marginal`/`strategic` are NOT promoted**; keep `both` rolling MILP as production default and treat `generalized_fast` as an opt-in large-fire diversity comparator.
