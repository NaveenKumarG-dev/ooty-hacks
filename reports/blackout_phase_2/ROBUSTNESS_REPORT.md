# Robustness Evaluation — `blackout_predictive_contain_v2` vs Phase 1 (`CAL01`)

Evaluated under controlled `CAL01` perturbations (`60-min`, `M=32`, `seed=2026`). Synthetic `U5+U6` unavailability is labelled strictly separate from the official fixed-6 benchmark. Raw data: [`phase2_benchmark_raw.json`](phase2_benchmark_raw.json).

| Perturbation Case | `v2` Avoided (cells) | Phase 1 `rolling_milp` Avoided | Delta (`v2 - P1`) | `v2` Fail Risk | Violations |
|---|---:|---:|---:|---:|---:|
| `nominal` | **+8.38** | +0.53 | **+7.84** | 0.41 | 0 |
| `sparse_75pct_drop` | **+6.22** | +0.44 | **+5.78** | 0.37 | 0 |
| `total_thermal_blackout` | **+7.06** | +0.38 | **+6.69** | 0.34 | 0 |
| `extra_delay_6steps` | **+6.25** | +0.38 | **+5.88** | 0.40 | 0 |
| `contradictory_20pct_flip` | **+8.16** | +0.22 | **+7.94** | 0.37 | 0 |
| `weather_80pct_missing` | **+7.50** | +0.72 | **+6.78** | 0.38 | 0 |
| `no_robust_weather` | **+8.25** | +0.72 | **+7.53** | 0.35 | 0 |
| `synthetic_u5_u6_offline` *(separate)* | **+2.31** | +0.44 | **+1.88** | 0.39 | 0 |

`blackout_predictive_contain_v2` outperformed Phase 1 `rolling_milp_fixed6` in **8 / 8** stress conditions (`+1.88` to `+7.94` cells) with **zero constraint violations** in every run.
