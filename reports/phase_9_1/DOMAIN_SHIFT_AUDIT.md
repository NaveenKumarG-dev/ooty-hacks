# Domain Shift Audit — PyroStack `2019` vs THE BLACKOUT (Read-Only)

Data: [`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json). Read-only inspection; zero BLACKOUT training or parameter derivation performed.

| Property | PyroStack `2019` Synthetic-Supervision Set | BLACKOUT `historical_transitions.csv` (Read-Only Audit) |
|---|---|---|
| Sample count | `8,000` | `12,120` |
| Positive ignitions | `70` (`0.875%`) | `2,386` (`19.69%`) |
| Directed stencil | 8-neighbor (`100.0 / 141.42 m`, `10 min`) | 8-neighbor (`100.0 / 141.42 m`, `10 min`) |
| Fuel density range | **Constant `0.65`** (zero variance!) | `[0.05, 1.00]` |
| Moisture range | Incident-level narrow proxy | `[0.05, 0.50]` |
| Wind-toward range | Issue-time calm/moderate PyroStack mean | `[-12.0, +12.0] m/s` |

## Why `22.5×` Label Prevalence Is NOT a `22.5×` Physical Velocity Multiplier
1. Raw transition prevalence depends jointly on covariate distributions (wind, fuel, moisture), sampling rules, and spread velocity — it cannot be divided directly to produce a physical ROS multiplier.
2. In fact, the actual Phase 9 model failed far worse than `22.5×` because constant fuel + rare `0.875%` positives caused **collinear inversion** (`wind_toward = -0.157`, `moisture = -32.46`), pushing predicted spread velocity down to **`0.0019 m/min`**!
3. Therefore, Phase 9.1 replaces that brittle empirical regression with **dimensionally consistent continuous-time hazard physics** (`p(Δt) = 1 - exp(-(v/d)·Δt)`) spanning documented literature surface-fire velocities (`1.0–15.0 m/min`), selected via causal Bayesian latent-regime weights (`w_{m,t}`).
