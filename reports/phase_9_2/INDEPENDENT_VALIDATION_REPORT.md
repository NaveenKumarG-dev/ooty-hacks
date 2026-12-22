# Independent High-Density Stress & Untouched Validation Report — Phase 9.2

Executed strictly with **zero BLACKOUT data, zero PyroStack `2024`, and zero Phase 8.1 `D20`** via [`scripts/p92_stress_and_validation.py`](../../scripts/p92_stress_and_validation.py). Full per-scenario stress rows: [`HIGH_DENSITY_STRESS_TEST_RESULTS.csv`](HIGH_DENSITY_STRESS_TEST_RESULTS.csv). Raw JSON: [`validation_raw.json`](validation_raw.json).

## 1. Gate 5 — Dev High-Density Stress Suite (`8` scenarios, `1,468 → 63,810` pkts, `DEV_SEED = 8801`)

| Method | Mean Brier | Mean Log Loss | Mean AUC | `aff` IoU | `regAcc` | Switches | Latency | Finite | Wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `P91_legacy` | 0.0441 | 0.2588 | 0.9486 | 0.8582 | 0.25 | 4.25 | `None` | True | 10.8 |
| `A_incremental_raw` | 0.0439 | 0.2632 | 0.9492 | 0.8609 | 0.25 | 4.75 | `None` | True | 11.0 |
| `B_tempered_sqrt_n` | 0.0447 | 0.2038 | 0.9523 | 0.8542 | 0.38 | 3.50 | `None` | True | 11.8 |
| `C_mean_ll_over_n` | 0.0467 | **0.1638** | 0.9480 | **0.8617** | 0.38 | **2.25** | **0.0** | True | 11.2 |
| `D_reliability_grouped` | 0.0467 | 0.2636 | 0.9442 | 0.8429 | 0.38 | 4.12 | `None` | True | 11.1 |
| **`E_effective_n_weighted` (SELECTED)** | **0.0432** | 0.2165 | **0.9533** | 0.8590 | 0.38 | 3.50 | `None` | True | 11.4 |
| `F_bounded_huber_ll` | 0.0458 | 0.1914 | 0.9532 | 0.8465 | 0.38 | 4.62 | `None` | True | 11.3 |
| `F_mix_floor` | 0.0460 | 0.2243 | 0.9517 | 0.8491 | 0.38 | 4.00 | `None` | True | 11.2 |
| `F_fixed_identity` | 0.0678 | 0.5877 | 0.8892 | 0.7795 | **0.75** | 3.50 | 0.0 | True | 11.2 |
| `F_persistent_diag` | 0.0457 | 0.2090 | 0.9535 | 0.8468 | 0.38 | 4.12 | `None` | True | 13.8 |

**Selection rule (strictly on DEV before untouched/BLACKOUT):** Lowest `mean_brier` (`all_finite=True`), tie-break highest `mean_roc_auc` → selected **`E_effective_n_weighted`** (`kish_effective_grouped`, `tridiagonal_markov`, `weight_temp=0.25`, `p_stay=0.90`, `n_ref_cells=25.0`). *Tempered inference note:* `E` is a **tempered / Kish effective-sample-size power-posterior** method, not exact Bayes.

*Why `F_fixed_identity` failed despite high `regAcc`:* Static regime identity (`T = I`) held early true regimes (`regAcc = 0.75` on stationary scenarios) but catastrophically degraded under abrupt shifts (`Brier 0.0678`, `LL 0.5877`).

## 2. Gate 6A — Regression on Previous Phase 9.1 Held-Out `4` Regimes *(NOT newly untouched)*

| Method | Mean Brier | Mean Log Loss | Mean AUC | `aff` IoU | Switches |
|---|---:|---:|---:|---:|---:|
| `P91_legacy` | **0.0517** | 0.3189 | 0.9442 | 0.8132 | 4.00 |
| **`E_effective_n_weighted`** | 0.0520 | **0.2787** | **0.9459** | **0.8147** | **2.25** |
| `B_tempered_sqrt_n` | 0.0541 | 0.2881 | 0.9441 | 0.7908 | 2.17 |
| `C_mean_ll_over_n` | 0.0542 | **0.2331** | 0.9345 | 0.7798 | **1.67** |
| `F_bounded_huber_ll` | 0.0523 | 0.2970 | 0.9448 | 0.8101 | 2.75 |

## 3. Gate 6B — NEW Genuinely Untouched `5`-Scenario Suite (`EVAL_SEED = 992026`)
Scenarios: `U1_ultra_dense_fast` (`11.5 m/min`, `bg=0.20`), `U2_sparse_terrain_slow` (`1.6 m/min`, steep ridge), `U3_abrupt_decel_moist` (`11.0 → 1.8 m/min`), `U4_outage_conflict_shift` (`3.0 → 10.5 m/min`, outage + `20%` conflict + `3×` pseudo-rep), `U5_four_front_veer` (`4` fronts, `120°` wind veer, delay up to `7` steps).

| Method | Mean Brier | Mean Log Loss | Mean AUC | `aff` IoU | `regAcc` | Switches |
|---|---:|---:|---:|---:|---:|---:|
| `P91_legacy` | 0.0410 | 0.2481 | 0.9317 | 0.7326 | 0.47 | 3.27 |
| **`E_effective_n_weighted` (FROZEN)** | **0.0351** | **0.1431** | 0.9455 | **0.7335** | 0.47 | 3.80 |
| `B_tempered_sqrt_n` | 0.0367 | 0.1506 | **0.9468** | 0.7307 | **0.53** | 2.93 |
| `C_mean_ll_over_n` | 0.0409 | 0.1531 | 0.9241 | 0.7269 | 0.47 | **2.53** |
| `F_bounded_huber_ll` | 0.0367 | 0.1646 | 0.9420 | 0.7295 | **0.53** | 3.53 |

## 4. Honest Key Tradeoffs
- **`E_effective_n_weighted` delivers strong calibration gains on untouched scenarios:** Brier **`-14.4%`** (`0.0410 → 0.0351`), Log Loss **`-42.3%`** (`0.2481 → 0.1431`), AUC **`+0.0138`** (`0.9317 → 0.9455`).
- **Residual regime-switching noise:** On `U1–U5` (which include abrupt deceleration/acceleration and outages), `E` had slightly higher switch count (`3.80` vs `3.27` legacy) because `tridiagonal_markov` walks stepwise through intermediate regimes (`R4 → R3 → R2 → R1`, counting `3` legitimate transitions instead of `1` direct jump). By contrast, on stationary/moderate P9.1 held-out scenarios, `E` cut switches from **`4.00 → 2.25` (`-43.8%`)**.
- **Mean-field bias note:** `regAcc` stays `0.38–0.53` across *all* switching methods because deterministic mean-field propagation slightly out-spreads single stochastic trajectories; choosing the adjacent slower regime improves probabilistic forecast calibration even when the nominal label shifts by one bin.
