# Statistical Evaluation — Matched `CAL01` Containment Benchmarks

All experiments use strictly `CAL01` (`U1`–`U6` verbatim from `core_reference/resources.csv`, zero extra units, zero replenishment, `seed=2026`, shared CRN exogenous random streams). Machine-readable data: [`MATCHED_BENCHMARK_RESULTS.csv`](MATCHED_BENCHMARK_RESULTS.csv) and [`phase2_benchmark_raw.json`](phase2_benchmark_raw.json).

> [!NOTE]
> Bootstrap 95% confidence intervals below quantify Monte Carlo variance across the `M=64` paired posterior worlds **within the single `CAL01` wildfire scenario** — they do **not** represent independent wildfire incidents.

## Table A — Strict Matched 60-Min Single-Task-per-Checkpoint (`none = 1,254.84` cells, `CVaR_80 = 1,315.08`)

| Policy | Mean New Burned | Mean Avoided (cells / km²) | % Red | 95% CRN World CI | `CVaR_80` | Late-Arrival Fail Risk | Treated / 59 | Travel (km) | Viol | Latency (ms) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `none` | 1254.84 | +0.00 (0.000) | +0.00% | `[+0.00, +0.00]` | 1315.08 | 0.00 | 0 | 0.00 | 0 | 52.8 |
| `rolling_milp_fixed6` (P1) | 1254.42 | +0.42 (0.004) | +0.03% | `[+0.28, +0.56]` | 1314.70 | **0.86** | 17 | 44.30 | 0 | 5.5 |
| `predictive_single_state` (P1) | 1252.52 | +2.33 (0.023) | +0.19% | `[+1.89, +2.81]` | 1313.24 | 0.55 | 5 | 8.50 | 0 | 23.9 |
| `predictive_uncertainty_aware` (P1) | 1252.31 | +2.53 (0.025) | +0.20% | `[+2.11, +3.00]` | 1312.62 | 0.68 | 9 | 23.00 | 0 | 92.9 |
| `nearest_feasible` | 1247.00 | +7.84 (0.078) | +0.63% | `[+7.00, +8.75]` | 1307.14 | 0.39 | 26 | 39.00 | 0 | 60.9 |
| **`v2_candidate_gen_only`** | **1246.12** | **+8.72 (0.087)** | **+0.69%** | **`[+8.03, +9.41]`** | 1307.51 | 0.43 | 26 | 43.60 | 0 | **53.0** |
| `v2_multiperiod_only` (1-task) | 1249.00 | +5.84 (0.058) | +0.47% | `[+5.19, +6.48]` | 1310.09 | 0.32 | 21 | 32.60 | 0 | 1171.8 |
| `v2_marginal_expected` (`λ=β=γ=0`) | 1246.23 | +8.61 (0.086) | +0.69% | `[+7.67, +9.55]` | **1306.67** | 0.42 | 26 | 45.20 | 0 | 2118.0 |
| `blackout_predictive_contain_v2` | 1246.67 | +8.17 (0.082) | +0.65% | `[+7.34, +9.05]` | 1307.08 | 0.40 | 25 | 42.20 | 0 | 2148.5 |

*Note on timeout-starvation fix:* An initial pilot run with `time_limit_s=1.8s` and `per_unit_k=10` starved units 3–6 inside Stage 1 (`tr=19` Table A, `tr=10` Table B), yielding only `+5.22` (Table A) and `+16.47` (Table B). Adding `per_unit_k=6`, warm-started heuristic tie-breaking, always including `feas_threat_milp` in the portfolio, and `time_limit_s=6.0` eliminated starvation cleanly (`tr=25–26` Table A, `tr=35–40` Table B).

## Table B — Separately Labelled Continuous 120-Min Multi-Period Schedule (`none_12t = 2,134.72` cells, `CVaR_80 = 2,221.06`)

| Policy | Mean New Burned | Mean Avoided (cells / km²) | % Red | 95% CRN World CI | `CVaR_80` | Fail Risk | Treated / 59 | Travel (km) | Viol | Latency (ms) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `none_12t` | 2134.72 | +0.00 (0.000) | +0.00% | `[+0.00, +0.00]` | 2221.06 | 0.00 | 0 | 0.00 | 0 | 96.9 |
| `nearest_feasible_12t` | 2101.66 | +33.06 (0.331) | +1.55% | `[+30.47, +35.72]` | 2190.98 | 0.22 | 30 | 52.30 | 0 | 100.8 |
| `v2_candidate_gen_only_12t` | 2099.03 | +35.69 (0.357) | +1.67% | `[+34.03, +37.34]` | 2185.07 | 0.24 | 30 | 67.40 | 0 | 108.0 |
| `v2_multiperiod_only_12t_mp` | 2096.83 | +37.89 (0.379) | +1.77% | `[+35.36, +40.58]` | 2183.88 | 0.28 | 43 | 78.50 | 0 | 4151.9 |
| **`v2_marginal_expected_12t_mp`** | **2093.77** | **+40.95 (0.410)** | **+1.92%** | **`[+38.48, +43.59]`** | **2181.91** | 0.24 | 35 | 85.70 | 0 | 8682.6 |
| `blackout_predictive_contain_v2_12t_mp` | 2095.50 | +39.22 (0.392) | +1.84% | `[+36.52, +41.81]` | 2183.02 | 0.28 | 40 | 81.30 | 0 | 7570.8 |

*Strict containment:* `0` across all policies under the unchanged FIRELINE strict containment definition.

## Multi-Seed Reproducibility (`Table A`, `M=64`)

| Seed | `rolling_milp_fixed6` | `predictive_uncertainty_aware` | `v2_marginal_expected` | `blackout_predictive_contain_v2` |
|---:|---:|---:|---:|---:|
| 2026 | +0.42 | +2.53 | **+8.61** | +8.17 |
| 2027 | +0.58 | +0.50 | **+7.75** | +5.95 |
| 2028 | +0.38 | +2.28 | **+7.02** | +6.34 |

## Ensemble-Size Convergence (`blackout_predictive_contain_v2`, `Table A`, `seed=2026`)

| `M` | Mean Avoided (cells) | 95% CRN CI | `CVaR_80` | Mean Latency (ms) |
|---:|---:|---|---:|---:|
| 32 | +8.38 | `[+6.94, +9.91]` | 1311.35 | 2159.6 |
| 64 | +8.17 | `[+7.34, +9.05]` | 1307.08 | 2271.5 |
| 128 | +8.70 | `[+8.16, +9.27]` | 1324.57 | 1908.5 |
| 256 | +8.47 | `[+8.05, +8.91]` | 1322.61 | 2146.9 |

## Key Empirical Conclusions

1. **Temporal feasibility filtering drove the lion's share of Table A gains:** Adding `P(T_fire_arrival > T_completion) >= 0.50` lifted avoided area from `+0.42` (`rolling_milp_fixed6`) to **`+8.72` cells (`20.8×`)** at just **`53.0 ms`** latency while cutting late-arrival failure risk from `86%` to `43%`.
2. **Risk/CVaR penalties did NOT beat expected marginal value (`λ=β=γ=0`):** `v2_marginal_expected` beat `blackout_predictive_contain_v2` on **all 3 seeds** and on **Table B** (`+40.95` vs `+39.22`). Honest reporting: under extreme fleet scarcity, penalizing failure risk/travel drops slightly risky high-leverage targets.
3. **Counterfactual rollout shines in multi-period scheduling:** In Table A (1 task/ckpt), `v2_candidate_gen_only` (`+8.72`, `53 ms`) matched `v2_marginal_expected` (`+8.61`, `2118 ms`) at **`40×` lower latency**. In Table B (120-min multi-period), counterfactual marginal evaluation added **`+5.26` cells** (`+40.95` vs `+35.69`, `+14.7%` relative gain).
