# FIRELINE — Phase 8.1 Independent Scientific Evaluation (1-Page Judge Summary)

**Verdict:** **CONDITIONAL GO** (Verified Research Prototype — Not Operational Firefighting Software)

## What We Tested (Zero Retraining, Zero 2024 Holdout Access)
We evaluated FIRELINE's frozen production release (`releases/phase52_v4.zip`) on **270 dynamic CONUS 2014 wildfires & prescribed fires**, focusing on a strictly independent **`D20` cohort** (**53 wildfires, 16 prescribed fires**) with **zero prior Phase 2.1 / 3 / 5 / 5.2 / BurnMD exposure** and **≥ 20.49 km** verified edge-to-edge separation from every 2019 & 2023 incident.

## Headline Numbers (`D20` Strict Independent Wildfires, Native 300 m)
| Module | Metric | Result | Comparison vs Baseline |
|---|---|---:|---|
| **REACT (`gated`)** | Pixel AP (probabilistic growth ranking) | **0.494** | **+0.166** `[+0.134, +0.199]` vs `aniso` (`0.328`) |
| **REACT (`gated`)** | Pixel Brier Score (↓ better) | **0.123** | **−0.049** `[−0.067, −0.034]` vs `aniso` (`0.172`) |
| **REACT (`gated`)** | False-growth rate / Direction error | **0.674 / 69.9°** | Better than `aniso` (`1.000 / 76.7°`) |
| **REACT (`gated_ca`)** | Cumulative IoU (binary mask) | **0.579** | **+0.023** `[+0.007, +0.041]` vs `aniso` (`0.557`) |
| **Growth Gate (`logistic`)** | Event ROC-AUC / AP | **0.839 / 0.968** | Generalizes strongly on Western WF (`prev=0.854`) |
| **Physics (`aniso`)** | Cumulative / Growth IoU vs `roth` | **0.557 / 0.243** | **+0.053 / +0.060** (both CIs exclude 0) |
| **Weather Persistence** | `aniso` vs future-weather replay | **−0.008 IoU** | Not significant (`[-0.019, +0.001]`) |
| **PREVENT (`within_grid_rank_v1`)** | 300 m / 100 m AUC | **0.544 / 0.569** | Modest; geometric crop control = **0.926**! |
| **CONTAIN (`both`, `n=24`)** | Burned area saved vs `none` | **0.093 km² (4.8%)** | 95% CI `[2.9%, 7.0%]`; asset −0.023 km² |

## Honest Scientific Limitations (Why We Say CONDITIONAL GO)
1. **No fake ignition probabilities:** Negative control `ctrl_dist_to_center` hits `0.926` AUC due to PyroStack's outcome-derived cropping, so `ignition_probability` remains explicitly **`null`**.
2. **Prescribed burns & humid Eastern fires:** `logistic` fails on `D20` prescribed fires (`AUC = 0.363`), and `gated` lags `aniso` on calm/moist/timber Eastern fires (`0.387` vs `0.519`).
3. **CONTAIN is counterfactual:** With 5 synthetic units over 12 h, strict confirmed containment is `0 / 24` (`0%`, 95% CI `[0%, 13.8%]`), and AI dispatch (`both`) is statistically indistinguishable from `physics_only` (`Δ = −0.009 km² [−0.024, +0.004]`).

## Verification Confidence
- **9 / 9** independent self-verification checks passed (hashes, zero overlap, box gaps, metric recomputation to `1.1e-16`, CI recomputation to `8.3e-17`, `0.0 s` issue-weather lag).
- **3 / 3** fresh 2014 `D20` scenarios match direct Python `Pipeline` through the live Phase 7.1 FastAPI backend (`max |Δ| <= 1e-6`).
- **218 / 218** automated regression tests passing.
- **2024 holdout remains strictly locked and untouched.**
