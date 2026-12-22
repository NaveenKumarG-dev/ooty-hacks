# Phase 8.3 Robustness & Parameter Sensitivity Report

## 1. Track C — Unannounced Weather Shift Stress Test (`n=10`: 6 synth + 4 named 2019)

At tick `24` (4 h), realized weather shifts unexpectedly by **`+30%` wind speed, `+30°` veer, and `−2%` 1-h dead fuel moisture**. No planner observes the future shift before tick 24.

| Policy | Mean Burned (km²) | Avoided (km²) | Mean Sc. Red % | Strict Contained | Fire Contacts |
|---|---:|---:|---:|---:|---:|
| `none` | 1.2210 | 0.0000 | 0.00% | 0 / 10 | 0.00 |
| `rolling` (default) | 0.7290 | 0.4920 | 49.32% | 0 / 10 | 0.10 |
| `predictive_robust_v1` | 0.7090 | 0.5120 | 50.79% | 1 / 10 | **0.00** |
| **`predictive_rollout_v1`** | **0.6800** | **0.5410** | **54.97%** | **3 / 10** | **0.00** |

**Paired comparisons (`B = 5,000`):**
- `predictive_robust_v1 − rolling`: `−0.0200 km²`, 95% CI `[−0.0640, +0.0230]` (6 wins / 4 losses).
- `predictive_robust_v1 − predictive_rollout_v1`: **`+0.0290 km²`**, 95% CI **`[+0.0030, +0.0590]`** (2 wins / 4 losses / 4 ties).

**Honest negative finding:** Our 3-scenario hand-designed ensemble (`nominal 0.50`, `severe_wind_dry 0.25`, `wind_veer_cw 0.25`) with worst-case weight `0.25` was **too conservative** on mean burned area relative to nominal `predictive_rollout_v1` (both on Track A: `+0.017 km²` historical, `+0.015 km²` synthetic; and on Track C: `+0.029 km²`). It *did* achieve `4/14` strict containments on Track A synthetic (vs `3/14` nominal), suggesting worst-case hedging helps narrow containment closures at the expense of larger mean fires. **No calibrated CVaR claim is made.**

## 2. Track D — Intervention Strength Sensitivity (`n=6`: 3 synth + 3 named 2019)

| Multiplier (water/ret strength; line work ticks) | `rolling` Avoided (km²) | `predictive_rollout_v1` Avoided (km²) | `rolling` Red % | `pred_rollout` Red % |
|---|---:|---:|---:|---:|
| `low_0.6x` (`+1` tick line work) | **0.2567** | 0.2550 | **37.31%** | 36.28% |
| `nom_1.0x` (baseline SPECS) | 0.3083 | **0.3217** | 43.98% | **49.43%** |
| `high_1.3x` (`−1` tick line work) | 0.3133 | **0.3350** | 44.55% | **49.30%** |

**Interpretation:** Better simulation-based optimization amplifies effective resources (`+0.013 km²` nominal, `+0.022 km²` high) but provides **zero magic** when underlying intervention effectiveness drops severely (`low_0.6x`: −0.002 km² difference, essentially tied).

## 3. Retrospective BurnMD 2019 Plausibility (R10, Gannon et al., 2020)

Across `10` qualifying 2019 BurnMD per-fire directories (`923.7 km` total line geometries; `397.5 km` indeterminate due to missing/post-perimeter dates):

| Spatial Tolerance | Held (km) | Breached (km) | Not Engaged (km) | Indeterminate (km) | Held / Engaged | Engaged / Assessable |
|---|---:|---:|---:|---:|---:|---:|
| `50 m` | 470.6 | 45.2 | 10.5 | 397.5 | **91.2%** | 98.0% |
| `100 m` (grid scale) | 493.6 | 26.3 | 6.4 | 397.5 | **94.9%** | 98.8% |
| `200 m` | 510.7 | 11.7 | 3.8 | 397.5 | **97.8%** | 99.3% |

Strictly descriptive: historical final perimeters already reflect operational suppression, so **no causal area-saved claim** is inferred.
