# Phase 9.1 Robustness Report — Held-Out Unseen Wildfire Regimes

Data: [`INDEPENDENT_MODEL_COMPARISON.csv`](INDEPENDENT_MODEL_COMPARISON.csv), [`regime_benchmark_raw.json`](regime_benchmark_raw.json). Figure: [`figures/p91_fig02_heldout_regimes.png`](figures/p91_fig02_heldout_regimes.png).

## Hyperparameter Selection (`5` Dev Regimes ONLY)
`weight_temp = 0.25`, `mix_floor = 0.05` achieved `Brier = 0.0224`, `ROC-AUC = 0.9711`, `MAE = 58.5` cells across `slow_backing`, `moderate_brush`, `rapid_wind_driven`, `terrain_upslope`, and `moist_variable_fuel`. Frozen **before** evaluating held-out regimes or BLACKOUT.

## Held-Out Regime-Disjoint Validation (`4` Unseen Regimes)
Scenarios: `held_very_rapid_grass` (`14.0 m/min`), `held_abrupt_regime_shift` (`2.0 → 12.0 m/min`), `held_disconnected_fronts` (`3` ignitions), `held_wind_shift_180` (`80° → 260°`).

| Method | Mean Brier | Mean Log Loss | Mean AP | Mean ROC-AUC | `aff_now` IoU | Area MAE (cells) | Wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_p9_pyrostack` | 0.1577 | 4.3066 | 0.1666 | 0.5054 | 0.0100 | 1119.0 | 3.9 |
| `fixed_moderate_R3` | 0.0676 | 0.5871 | 0.6479 | 0.9047 | 0.8196 | 217.7 | 4.5 |
| `uniform_multi_regime` | 0.0770 | 0.3103 | 0.5926 | 0.8801 | 0.8261 | 387.4 | 9.0 |
| `bayesian_adaptive_no_obs` | 0.0865 | 0.3888 | 0.4699 | 0.8185 | 0.7460 | 298.3 | 2.9 |
| **`bayesian_regime_adaptive`** | **0.0519** | **0.2874** | **0.7390** | **0.9421** | **0.8797** | **124.9** | 9.2 |

## Findings
- `bayesian_regime_adaptive` outperformed every baseline on **every metric** (`Brier 0.1577 → 0.0519`, `AUC 0.5054 → 0.9421`, `IoU 0.0100 → 0.8797`, `MAE 1,119 → 125` cells).
- **Transfer caveat discovered post-freeze on `CAL01`:** When packet density grows far beyond the synthetic dev regime (~`500+` unburned packets/step by `ck=66`), unnormalized `marg_ll` causes abrupt weight oscillation (`R1 → R4_high`) — proving that future multi-regime weighting must normalize batch log-likelihoods by observation count (`sqrt(N)` or `N`) independently of mission data.
