# FIRELINE — Phase 8.1: Independent Temporal and Geographic Scientific Evaluation

> **Final Readiness Verdict:** **CONDITIONAL GO** (for research-prototype scientific credibility — **NOT** operational deployment or real-world firefighting effectiveness)  
> **Protocol ID:** `fireline_phase_8_1_v1` (preregistered & committed at `37ec7dc` BEFORE fresh 2014 evaluations)  
> **Mode:** Strict evaluation only — **zero retraining, zero threshold/parameter tuning, zero backend/frontend edits, zero 2024 holdout access.**  
> **Submission Configuration:** `releases/phase52_v4.zip` (`5ac62ca1…`) | PREVENT `within_grid_rank_v1` | REACT `phase3_v1` (`logistic+guided_net`) | Physics `aniso` (Phase 2.1) | CONTAIN `both` (Rolling MILP + AI) | Weather `issue_persistence`.

---

## 1. Executive Scientific Verdict

**CONDITIONAL GO.** Across **270 eligible dynamic CONUS 2014 incidents** (`275` tiles, `941` tile-horizon records) — anchored by a strictly independent **`D20` cohort** (`53` wildfires and `16` prescribed fires with zero Phase 2.1/3/5/5.2/BurnMD exposure and **≥ 20.49 km** verified edge-to-edge EPSG:5070 distance from *every* 2019 & 2023 PyroStack incident) — the frozen FIRELINE pipeline reproduces stably, passes **9 / 9 independent self-verification checks**, passes **3 / 3 fresh-scenario FastAPI backend consistency checks**, and preserves **218 / 218 passing automated regression tests**.

**What holds up scientifically (strengths):**
- **Probabilistic spatial ranking & calibration (`REACT` `gated`):** On `D20` wildfires (`n=53`), default `gated` (`logistic+guided_net`) achieves **+0.166 Pixel AP** (`[+0.134, +0.199]`, `0.494` vs `0.328`), **−0.049 Brier** (`[-0.067, -0.034]`, `0.123` vs `0.172`), **−0.326 false-growth rate** (`0.674` vs `1.000`), and **−6.8° direction error** (`69.9°` vs `76.7°`) relative to `aniso`.
- **Growth-event gate (`logistic`):** Strong generalization on `D20` wildfires (`AP = 0.968`, `ROC-AUC = 0.839`, `Brier = 0.114`), outperforming the 2023 dev benchmark partly due to higher Western-US wildfire growth prevalence (`0.854` vs `0.750`).
- **Physics default (`aniso` vs `roth`):** `aniso` significantly beats `roth` on `D20` wildfires (`ΔIoU = +0.053 [+0.022, +0.086]`, `ΔGrowth = +0.060 [+0.028, +0.089]`, `ΔPixel AP = +0.054 [+0.035, +0.074]`).
- **Issue-time persistence vs retrospective weather replay:** Holding issue-time weather constant loses only `0.008` IoU (`[-0.019, +0.001]`, not significant) and `0.003` growth IoU vs full hourly historical replay (`replay_aniso`), though replay cuts direction error by `8.3°`.
- **Geographic distance stability:** On Cohort A (`n=191`), incidents **≥ 50 km** from any 2019/2023 fire (`n=29`) show **no degradation** (`gated IoU = 0.587`, `aniso = 0.584`, `gated_ca = 0.627`).
- **Counterfactual intervention (`CONTAIN`):** Across `24` matched `D20` wildfire starts, `both` saves **0.093 km²** (`[-0.120, -0.070]`, **4.79% reduction**, `[2.94%, 6.95%]`) and **0.023 km²** asset exposure (`[-0.037, -0.010]`) vs `none`, with `100%` task completion, `0` aborts, `0` MILP fallbacks, and `0.489 s` mean planning time.

**Why CONDITIONAL GO (honest unresolved scientific limitations):**
1. **Binary mask sharpness vs probability quality:** `gated_ca` (`logistic+aniso`) beats `gated` on cumulative IoU (`0.579` vs `0.530`, `Δ = −0.049 [−0.074, −0.025]`) while `gated` crushes `gated_ca` on Pixel AP (`+0.171`) and Brier (`−0.043`). In calm/humid/timber Eastern US fires (`east_other`, `n=17`), `gated` trails `aniso` (`0.387` vs `0.519`).
2. **Prescribed-fire failure (`D20` RX, `n=16`):** Growth classifiers fail to discriminate (`logistic AUC = 0.363`), and `persistence` (`0.625` IoU) dominates all active predictors.
3. **PREVENT crop-centering bias & weak ranking:** Geometric negative control `ctrl_dist_to_center` scores **`0.926` AUC** on native 300 m (`ctrl_dist_to_init_fire = 0.883`), exposing PyroStack's outcome-derived bounding-box artifact. `within_grid_rank_v1` achieves modest ranking (`0.544` native 300 m, `0.569` 100 m window) — slightly *below* `slope_only` (`0.582`) on 300 m — confirming `ignition_probability = null` must remain enforced.
4. **CONTAIN counterfactual limits:** Strict confirmed containment is **`0 / 24` (`0.0%`, Wilson 95% CI `[0.0%, 13.8%]`)** under synthetic 5-unit resources over 12 h on multi-km² fires. Incremental AI dispatch gain (`both` vs `physics_only`: `−0.009 km² [−0.024, +0.004]`) is **statistically indistinguishable from zero**; fire-contact violations occur in `3 / 24` episodes (`0.125/fire`).
5. **Single historical year & domain clipping:** `D20` relies on 2014 Western-dominated wildfires (`CA/PNW/GB/NR` = 49/53), and large wildfires exceed a single `6.4×6.4 km` tile (`ID4599311683120140803`).

---

## 2. Evaluated Model Versions and Frozen Checksums

| Artifact / Model | Version / Identifier | SHA-256 Digest |
|---|---|---|
| Primary release archive | `releases/phase52_v4.zip` | `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` |
| Parent Phase 5.1 archive | `releases/phase51_v3.zip` | `a3cd51df0bb249f09b41cfbd704add20911078d90c9b4de44b02315441ceea88` |
| Frozen REACT archive | `releases/phase3_v1.zip` | `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf` |
| Phase 6 integration bundle | `releases/fireline_phase6_integration.zip` | `50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8` |
| Quarantined Phase 6.1 PREVENT | `releases/phase61_prevent_v1.zip` | `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d` (**NOT enabled**) |
| Evaluation dataset | `artifacts/phase5/2014.zip` | `484cffd1d1a9585f4b9e3104bd758505ee90026e4b963c3e5a28ee7885826711` |
| PyroStack manifest | `datasets/PyroStack/manifest.csv` | `f981915521cf9f6114248fff2f2a855d113bad9b9ea43a86e35e9570a3c2a5d8` |

Frozen parameters (exact match between `artifacts/models/phase3_v1/config.json` and `releases/phase52_v4.zip`): `aniso (rate=0.005, wind=0.08)`, `iso (rate=0.004)`, `grouped (rate=0.2, waf=0.7, grass=0.25, woody=2.0)`, `logistic threshold=0.67`, `guided_net threshold=0.20`, `canopy_waf=True`, `burn_duration_min=120`.

---

## 3. Dataset Acquisition, Prior-Use Audit, Eligibility & Separation

- **Source:** Local `artifacts/phase5/2014.zip` (1.16 GB; no additional PyroStack years downloaded given 34.13 GB free disk on `D:` and Dec 24, 2026 submission deadline).
- **Manifest 2014 total:** `410` incidents (`403` CONUS, `7` Alaska excluded; `213` Wildfire, `177` Prescribed Fire, `20` Unknown).
- **Prior project exposure across all 410 incidents:** Phase 2.1 inputs = `0`; Phase 3 train/val = `0`; Phase 5.2 progression = `0`; BurnMD 2019 = `0`; ID overlap with 2019/2023 = `0`; Phase 5 REACT union (`expanded.csv=71`, `cubes=80`, `windows=71`) = **`80`**.
- **Phase 6.1 reconciliation:** On `178` evaluated 2014 wildfires, `62` were Phase 5-touched and `116` were Phase 5-untouched — of which `16` directly overlap 2019 footprints and `49` lie within 20 km of 2019 (exact match to `reports/phase_6_1_verification/CONSOLIDATED_REPORT.md`).
- **Build yield:** All **`270 / 270` (100.0%)** eligible CONUS dynamic incidents (`>=2` consecutive 12 h FEDS steps) extracted cleanly (`275` tiles, `941` tile-horizon rows, `0` build failures, `0` PREVENT skips).
- **Geographic separation (recomputed independently in EPSG:5070):** Minimum edge-to-edge bounding-box gap across all `74` `D20` dynamic incidents (`53` WF + `16` RX + `5` Unknown) against ALL `400` 2019 + `322` 2023 ok incidents is **`20.49 km`** (`>= 20 km`).
- **Locked 2024 Holdout:** Completely untouched (`0` IDs, `0` files, `0` accesses).

| Cohort | WF (All / Dyn ≥2 steps) | RX (All / Dyn ≥2 steps) | Unknown (Dyn) |
|---|---:|---:|---:|
| `A_temporal_all_ok` | 204 / 191 | 175 / 70 | 9 |
| `B_p5_untouched` | 125 / 120 | 175 / 70 | 9 |
| `C_geo20km_19_23` | 91 / 85 | 31 / 16 | 5 |
| `D10_strict_indep_10km` | 74 / 71 | 43 / 23 | 5 |
| **`D20_strict_indep_20km` (PRIMARY)** | **56 / 53 (42 @ 48 h)** | **31 / 16 (11 @ 48 h)** | **5** |

![CONUS Geographic Coverage](figures/fig01_geographic_coverage.png)

---

## 4. Frozen Evaluation Methodology & Protocol Amendments

Full preregistered protocol: [FROZEN_EVALUATION_PROTOCOL.md](FROZEN_EVALUATION_PROTOCOL.md) (`protocol.json`, commit `37ec7dc`).

- **Protocol Amendments:** **None** to cohorts, models, thresholds, metrics, or case selection rules. One **diagnostic clarification** was added during self-verification: the initial `physics_invariants.json` check flagged `cell_progress < 0` on `AnisotropicCAModel` because `-1.0` is its completed-edge sentinel (verified `non_sentinel_oob_count = 0`), and flagged `dx > 0.5` on `wd=270° -> 0°` because centroid shift hit exactly `0.5` cells east / `0.5` cells south (`exact_90deg_rotation = true`). The original `physics_invariants.json` is preserved unmodified alongside `self_verification.json`.

---

## 5. PREVENT Evaluation (`within_grid_rank_v1`)

Native `300 m` exposure-restricted target (`exposure_new_48h`: unburned burnable cells at `t=0` vs newly burned within `48 h`; `n=48` `D20` wildfires with growth; `ignition_probability = null`, **no Brier/ECE computed**):

| Ranker / Control | n (300m) | 300m AUC | 300m AP | Top-10% | Top-20% | Top-30% | Spearman ρ | 100m Win AUC |
|---|---|---|---|---|---|---|---|---|
| ctrl_dist_to_center | 48 | 0.926 | 0.573 | 0.594 | 0.800 | 0.889 | 0.395 | 0.776 |
| ctrl_dist_to_init_fire | 48 | 0.883 | 0.459 | 0.569 | 0.711 | 0.814 | 0.323 | 0.794 |
| slope_only | 48 | 0.582 | 0.139 | 0.117 | 0.245 | 0.406 | 0.059 | 0.547 |
| within_grid_rank_v1 | 48 | 0.544 | 0.137 | 0.087 | 0.195 | 0.329 | 0.055 | 0.569 |
| dryness_only | 48 | 0.522 | 0.127 | 0.080 | 0.159 | 0.245 | 0.026 | 0.564 |
| ctrl_random_perm | 48 | 0.518 | 0.119 | 0.127 | 0.223 | 0.329 | 0.004 | 0.499 |
| rothermel_ir | 48 | 0.513 | 0.124 | 0.075 | 0.187 | 0.309 | 0.017 | 0.542 |
| fine_load_only | 48 | 0.507 | 0.121 | 0.057 | 0.164 | 0.344 | 0.015 | 0.523 |
| rothermel_ros_head | 48 | 0.497 | 0.126 | 0.062 | 0.169 | 0.271 | 0.011 | 0.525 |
| wind_waf_only | 48 | 0.492 | 0.126 | 0.089 | 0.181 | 0.269 | 0.007 | 0.503 |

- **Key scientific finding:** Geometric negative control `ctrl_dist_to_center` scores **`0.926` AUC** on native 300 m (`ctrl_dist_to_init_fire = 0.883`), proving PyroStack incident bounding boxes are strongly centered on the final observed burn extent. On `100 m` issue-anchored windows (`window100_new_48h`), `ctrl_dist_to_center` drops to `0.776` while `within_grid_rank_v1` edges up to **`0.569`** (beating `ctrl_random_perm = 0.499` and `slope_only = 0.547`).
- **Prescribed Fire (`D20` RX, `n=10`):** `ctrl_dist_to_center = 0.966`, `ctrl_dist_to_init_fire = 0.896`, `slope_only = 0.591`, `within_grid_rank_v1 = 0.534`, `ctrl_random_perm = 0.480`.
- **Quarantined Research Comparator (Phase 6.1):** `releases/phase61_prevent_v1.zip` remains strictly quarantined (`reports/phase_6_1_verification/CONSOLIDATED_REPORT.md` documented outcome-conditioned crop bias and Phase 6 schema incompatibility) and is NOT enabled in the backend.

![PREVENT vs Baselines and Negative Controls](figures/fig06_prevent_controls.png)

---

## 6. REACT & Physics Evaluation (Native 300 m FEDS Scoring)

### 6.1 Primary Cohort: `D20_strict_indep_20km` Wildfires (`n=53` incidents; `*` = retrospective future-weather replay, NOT forecast)

| Model | n | IoU | Dice | Prec | Rec | Growth IoU (n) | False Growth (n) | MAE km² | Bias km² | Dir ° | Pixel AP | Brier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| persistence | 53 | 0.546 | 0.643 | 1.000 | 0.546 | 0.000 (48) | 0.000 (12) | 5.00 | -5.00 | — | 0.186 | 0.161 |
| iso | 53 | 0.571 | 0.698 | 0.809 | 0.702 | 0.223 (48) | 0.868 (12) | 3.64 | -2.28 | 83.6 | 0.320 | 0.166 |
| aniso | 53 | 0.557 | 0.692 | 0.761 | 0.732 | 0.243 (48) | 1.000 (12) | 3.64 | -1.57 | 76.7 | 0.328 | 0.172 |
| roth | 53 | 0.503 | 0.634 | 0.726 | 0.730 | 0.183 (48) | 0.583 (12) | 6.01 | 0.73 | 70.7 | 0.274 | 0.232 |
| replay_aniso * | 53 | 0.565 | 0.699 | 0.767 | 0.735 | 0.246 (48) | 0.979 (12) | 3.51 | -1.65 | 68.3 | 0.330 | 0.168 |
| replay_roth * | 53 | 0.531 | 0.657 | 0.747 | 0.741 | 0.206 (48) | 0.583 (12) | 5.54 | 0.38 | 67.6 | 0.294 | 0.216 |
| direct_tree | 53 | 0.520 | 0.658 | 0.657 | 0.794 | 0.235 (48) | 0.917 (12) | 4.08 | 0.53 | 73.0 | 0.482 | 0.119 |
| guided_tree | 53 | 0.481 | 0.621 | 0.592 | 0.823 | 0.229 (48) | 1.000 (12) | 5.35 | 2.33 | 77.6 | 0.483 | 0.121 |
| direct_net | 53 | 0.503 | 0.643 | 0.648 | 0.789 | 0.247 (48) | 1.000 (12) | 4.32 | 0.07 | 73.5 | 0.513 | 0.124 |
| guided_net | 53 | 0.487 | 0.632 | 0.638 | 0.767 | 0.237 (48) | 1.000 (12) | 4.27 | -0.23 | 70.2 | 0.494 | 0.123 |
| gated **[DEFAULT]** | 53 | 0.530 | 0.661 | 0.693 | 0.761 | 0.230 (48) | 0.674 (12) | 3.97 | -0.65 | 69.9 | 0.494 | 0.123 |
| gated_ca | 53 | 0.579 | 0.705 | 0.791 | 0.728 | 0.234 (48) | 0.674 (12) | 3.51 | -1.82 | 76.2 | 0.323 | 0.165 |

### 6.2 `D20_strict_indep_20km` Prescribed Fires (`n=16` incidents; `n=10` with growth — low power)

| Model | n | IoU | Growth IoU (n) | False Growth (n) | MAE km² | Dir ° | Pixel AP | Brier |
|---|---|---|---|---|---|---|---|---|
| persistence | 16 | 0.625 | 0.000 (10) | 0.000 (9) | 2.14 | — | 0.102 | 0.062 |
| iso | 16 | 0.457 | 0.148 (10) | 0.944 (9) | 2.60 | 135.8 | 0.186 | 0.103 |
| aniso | 16 | 0.439 | 0.156 (10) | 0.972 (9) | 2.63 | 104.5 | 0.188 | 0.110 |
| roth | 16 | 0.575 | 0.097 (10) | 0.556 (9) | 1.98 | 81.6 | 0.154 | 0.077 |
| replay_aniso * | 16 | 0.461 | 0.144 (10) | 0.944 (9) | 2.35 | 104.5 | 0.178 | 0.100 |
| direct_net | 16 | 0.424 | 0.223 (10) | 1.000 (9) | 2.65 | 84.0 | 0.439 | 0.056 |
| guided_net | 16 | 0.388 | 0.217 (10) | 1.000 (9) | 2.77 | 59.9 | 0.408 | 0.056 |
| gated **[DEFAULT]** | 16 | 0.381 | 0.159 (10) | 0.889 (9) | 3.11 | 54.2 | 0.408 | 0.056 |
| gated_ca | 16 | 0.441 | 0.136 (10) | 0.861 (9) | 2.77 | 87.1 | 0.179 | 0.108 |

### 6.3 Growth-Event Classifiers (`D20_strict_indep_20km`, pooled weighted `h=0`)

| Type | Model | n | Prevalence | AP | ROC-AUC | Brier | ECE | Prec | Rec | False Growth |
|---|---|---|---|---|---|---|---|---|---|---|
| Wildfire | logistic | 53 | 0.854 | 0.968 | 0.839 | 0.114 | 0.104 | 0.906 | 0.928 | 0.559 |
| Wildfire | lightgbm | 53 | 0.854 | 0.965 | 0.821 | 0.128 | 0.172 | 0.908 | 0.854 | 0.505 |
| Wildfire | xgboost | 53 | 0.854 | 0.958 | 0.815 | 0.132 | 0.165 | 0.947 | 0.859 | 0.280 |
| Prescribed Fire | logistic | 16 | 0.562 | 0.558 | 0.363 | 0.299 | 0.247 | 0.477 | 0.685 | 0.964 |
| Prescribed Fire | lightgbm | 16 | 0.562 | 0.606 | 0.452 | 0.270 | 0.146 | 0.520 | 0.602 | 0.714 |
| Prescribed Fire | xgboost | 16 | 0.562 | 0.651 | 0.486 | 0.268 | 0.138 | 0.531 | 0.630 | 0.714 |

> **Horizon caveat on `48 h` `D20` WF (`n=42`):** `41 / 42` (`97.6%`) grew — only **1** no-growth wildfire exists at 48 h, making `lightgbm` (`AUC = 0.451`) and `xgboost` (`AUC = 0.220`) 48 h AUCs noisy single-negative artifacts. Always consult `n` and prevalence.

![REACT Model Comparison on D20 Wildfires](figures/fig02_react_model_comparison.png)

![Forecast Horizon Curves on D20 Wildfires](figures/fig03_horizon_curves.png)

![Growth-Event PR and Reliability Curves](figures/fig05_growth_pr_calibration.png)

---

## 7. Statistical Comparisons, Distributions & Cross-Cohort Shift

### 7.1 Paired Incident-Clustered Bootstrap (`B = 5,000`, `seed = 2026`, `D20` Wildfire)

| Comparison | Metric | n | First | Second | Δ | 95% Boot CI | CI vs 0 |
|---|---|---|---|---|---|---|---|
| `gated − aniso` | iou | 53 | 0.530 | 0.557 | -0.027 | [-0.060, +0.007] | Includes 0 |
| `gated − aniso` | growth | 48 | 0.230 | 0.243 | -0.013 | [-0.036, +0.011] | Includes 0 |
| `gated − aniso` | pixel_ap | 48 | 0.494 | 0.328 | +0.166 | [+0.134, +0.199] | Excludes 0 |
| `gated − aniso` | brier | 53 | 0.123 | 0.172 | -0.049 | [-0.067, -0.034] | Excludes 0 |
| `gated − gated_ca` | iou | 53 | 0.530 | 0.579 | -0.049 | [-0.074, -0.025] | Excludes 0 |
| `gated − gated_ca` | pixel_ap | 48 | 0.494 | 0.323 | +0.171 | [+0.138, +0.206] | Excludes 0 |
| `gated − gated_ca` | brier | 53 | 0.123 | 0.165 | -0.043 | [-0.058, -0.028] | Excludes 0 |
| `gated_ca − aniso` | iou | 53 | 0.579 | 0.557 | +0.023 | [+0.007, +0.041] | Excludes 0 |
| `gated_ca − aniso` | growth | 48 | 0.234 | 0.243 | -0.009 | [-0.019, -0.001] | Excludes 0 |
| `direct_net − aniso` | iou | 53 | 0.503 | 0.557 | -0.054 | [-0.089, -0.020] | Excludes 0 |
| `direct_net − aniso` | pixel_ap | 48 | 0.513 | 0.328 | +0.185 | [+0.157, +0.214] | Excludes 0 |
| `gated − guided_net` | iou | 53 | 0.530 | 0.487 | +0.043 | [+0.016, +0.073] | Excludes 0 |
| `gated − persistence` | iou | 53 | 0.530 | 0.546 | -0.016 | [-0.081, +0.044] | Includes 0 |
| `aniso − iso` | iou | 53 | 0.557 | 0.571 | -0.014 | [-0.030, +0.001] | Includes 0 |
| `aniso − iso` | growth | 48 | 0.243 | 0.223 | +0.020 | [+0.002, +0.037] | Excludes 0 |
| `aniso − roth` | iou | 53 | 0.557 | 0.503 | +0.053 | [+0.022, +0.086] | Excludes 0 |
| `aniso − roth` | growth | 48 | 0.243 | 0.183 | +0.060 | [+0.028, +0.089] | Excludes 0 |
| `aniso − roth` | pixel_ap | 48 | 0.328 | 0.274 | +0.054 | [+0.035, +0.074] | Excludes 0 |
| `aniso − replay_aniso` | iou | 53 | 0.557 | 0.565 | -0.008 | [-0.019, +0.001] | Includes 0 |
| `aniso − replay_aniso` | growth | 48 | 0.243 | 0.246 | -0.003 | [-0.011, +0.005] | Includes 0 |
| `aniso − replay_aniso` | direction | 39 | 70.707 | 67.756 | +2.951 | [-2.765, +8.875] | Includes 0 |

### 7.2 Incident-Level Median and IQR (`D20` Wildfire, `n=53`)

| Model | IoU Median [IQR] | Growth IoU Median [IQR] |
|---|---|---|
| persistence | 0.478 [0.328, 0.756] | 0.000 [0.000, 0.000] |
| iso | 0.561 [0.464, 0.674] | 0.207 [0.111, 0.320] |
| aniso | 0.553 [0.438, 0.664] | 0.227 [0.137, 0.339] |
| roth | 0.515 [0.353, 0.615] | 0.154 [0.086, 0.263] |
| gated | 0.503 [0.380, 0.670] | 0.229 [0.122, 0.352] |
| gated_ca | 0.568 [0.449, 0.679] | 0.227 [0.120, 0.339] |

### 7.3 Cross-Cohort Comparison: 2023 Phase 3 Dev vs 2014 Cohorts

*(Cross-cohort comparison reflects substantial regional, temporal, and growth-prevalence differences — NOT architecture changes.)*

| Model | Cohort | n | IoU | Growth IoU | False Growth | Pixel AP | Brier |
|---|---|---|---|---|---|---|---|
| persistence | 2023_dev_val (Phase 3) | 178 | 0.581 | 0.000 | 0.000 | 0.126 | 0.098 |
| persistence | 2014_A_temporal_all_ok | 191 | 0.575 | 0.000 | 0.000 | 0.156 | 0.125 |
| persistence | 2014_B_p5_untouched | 120 | 0.551 | 0.000 | 0.000 | 0.153 | 0.126 |
| persistence | 2014_D20_strict_indep_20km | 53 | 0.546 | 0.000 | 0.000 | 0.186 | 0.161 |
| aniso | 2023_dev_val (Phase 3) | 178 | 0.496 | 0.213 | 0.938 | 0.263 | 0.126 |
| aniso | 2014_A_temporal_all_ok | 191 | 0.514 | 0.211 | 0.913 | 0.278 | 0.150 |
| aniso | 2014_B_p5_untouched | 120 | 0.509 | 0.241 | 0.914 | 0.301 | 0.146 |
| aniso | 2014_D20_strict_indep_20km | 53 | 0.557 | 0.243 | 1.000 | 0.328 | 0.172 |
| gated | 2023_dev_val (Phase 3) | 178 | 0.485 | 0.180 | 0.544 | 0.418 | 0.080 |
| gated | 2014_A_temporal_all_ok | 191 | 0.493 | 0.197 | 0.620 | 0.449 | 0.098 |
| gated | 2014_B_p5_untouched | 120 | 0.481 | 0.225 | 0.689 | 0.486 | 0.097 |
| gated | 2014_D20_strict_indep_20km | 53 | 0.530 | 0.230 | 0.674 | 0.494 | 0.123 |
| gated_ca | 2023_dev_val (Phase 3) | 178 | 0.528 | 0.186 | 0.517 | 0.245 | 0.118 |
| gated_ca | 2014_A_temporal_all_ok | 191 | 0.538 | 0.190 | 0.537 | 0.266 | 0.143 |
| gated_ca | 2014_B_p5_untouched | 120 | 0.532 | 0.224 | 0.603 | 0.292 | 0.140 |
| gated_ca | 2014_D20_strict_indep_20km | 53 | 0.579 | 0.234 | 0.674 | 0.323 | 0.165 |

![Paired Bootstrap Forest Plot](figures/fig04_paired_forest_ci.png)

![Cross-Cohort Shift 2023 vs 2014](figures/fig10_cohort_shift_2023_vs_2014.png)

---

## 8. Physics Engine Invariants & Retrospective Replay

- **Synthetic controls (`iso`, `aniso`, `grouped`):** `0` burn reversals, `0` non-burnable (`98`/`99`) cells burned, `0` control-line barrier breaches, valid arrival times, bit-for-bit deterministic replay (`passed = true` for `iso` and `grouped`; `aniso` passed after clarifying the `-1.0` completed-edge sentinel — `non_sentinel_oob_count = 0`).
- **Perturbation monotonicity:** Both `aniso` and `grouped` respond monotonically to wind speed (`4/8/16 m/s`: `[4, 6, 10]` and `[1, 3, 9]` cells), slope (`0°/15°/35°`: `[1, 2, 7]` and `[1, 1, 2]`), dead 1 h moisture (`3%/8%/20%`: `[6, 4, 1]` and `[3, 3, 1]`), and rotate spread centroid exactly `90°` when `wd` shifts `270° -> 0°`.
- **Real `D20` starts (`10/10`):** `0` burn reversals, `10/10` valid arrival times, `10/10` bit-for-bit deterministic replay.
- **Persistence vs Replay (`D20` WF):** `aniso − replay_aniso` = `−0.008 IoU [−0.019, +0.001]` (n.s.), `−0.003 growth IoU [−0.011, +0.005]` (n.s.), `+8.3°` direction error penalty for persistence.

---

## 9. CONTAIN Counterfactual Evaluation (`n=24` `D20` Wildfires)

> **Important:** Historical starts supply realistic terrain/weather/fuel inputs ONLY — **NOT** historical firefighting ground truth. All results below are simulation counterfactuals under explicit synthetic assumptions (5 units, 1 per type; depot: `line=12, water=8,000 L, retardant=4,000 L`; `72` ticks = `12 h`).

| Policy | Burned km² | Avoided km² | Red % | Contained | Escape | Asset km² | Water L | Retard L | Line m | Travel km | Violations | Plan s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 5.158 | 0.000 | 0.00 | 0.00 | 0.125 | 0.403 | 0 | 0 | 0 | 0.0 | 0.000 | 0.000 |
| static | 5.076 | 0.082 | 4.10 | 0.00 | 0.125 | 0.382 | 6042 | 7500 | 675 | 37.0 | 0.250 | 0.413 |
| greedy | 5.070 | 0.089 | 4.67 | 0.00 | 0.125 | 0.381 | 6425 | 7750 | 646 | 36.6 | 0.125 | 0.482 |
| hungarian | 5.067 | 0.091 | 4.71 | 0.00 | 0.125 | 0.380 | 6508 | 7750 | 671 | 36.6 | 0.083 | 0.477 |
| milp | 5.067 | 0.091 | 4.69 | 0.00 | 0.125 | 0.380 | 6583 | 7750 | 667 | 37.1 | 0.125 | 0.507 |
| rolling_no_ai | 5.067 | 0.091 | 5.09 | 0.00 | 0.125 | 0.380 | 6183 | 7583 | 642 | 37.0 | 0.125 | 0.497 |
| physics_only | 5.074 | 0.084 | 4.91 | 0.00 | 0.125 | 0.379 | 6575 | 7750 | 600 | 35.7 | 0.125 | 0.478 |
| both **[DEFAULT]** | 5.065 | 0.093 | 4.79 | 0.00 | 0.125 | 0.380 | 6467 | 7583 | 675 | 38.2 | 0.125 | 0.489 |

### 9.1 Paired Counterfactual Bootstrap (`B = 5,000`, `seed = 2026`, `n=24`)

| Comparison | Metric | n | Δ | 95% Boot CI | CI vs 0 |
|---|---|---|---|---|---|
| `both − none` | burned_km2 | 24 | -0.093 | [-0.120, -0.070] | Excludes 0 |
| `both − none` | reduction_pct | 24 | +4.792 | [+2.940, +6.953] | Excludes 0 |
| `both − none` | asset_km2 | 24 | -0.022 | [-0.037, -0.010] | Excludes 0 |
| `both − static` | burned_km2 | 24 | -0.011 | [-0.027, +0.003] | Includes 0 |
| `both − greedy` | burned_km2 | 24 | -0.005 | [-0.010, +0.001] | Includes 0 |
| `both − milp` | burned_km2 | 24 | -0.003 | [-0.009, +0.005] | Includes 0 |
| `both − rolling_no_ai` | burned_km2 | 24 | -0.003 | [-0.017, +0.010] | Includes 0 |
| `both − physics_only` | burned_km2 | 24 | -0.009 | [-0.024, +0.004] | Includes 0 |
| `physics_only − none` | burned_km2 | 24 | -0.084 | [-0.111, -0.061] | Excludes 0 |

### 9.2 Rare-Event Wilson 95% CIs & Sensitivity Subset (`n=6`)

- **Strict confirmed containment (`3` settled ticks, no boundary contact):** `0 / 24 = 0.0%` (Wilson 95% CI **`[0.0%, 13.8%]`**) across all 8 policies.
- **Domain boundary escape:** `3 / 24 = 12.5%` (Wilson 95% CI **`[4.3%, 31.0%]`**) across all 8 policies.
- **Safety contact violations:** `0.125 / fire` (`3` episodes) for `both` and `physics_only` (`0.083` for `hungarian`, `0.250` for `static`).

| Variant (n=6) | none Burned km² | physics_only Red % | both Red % |
|---|---|---|---|
| depot_half | 2.843 | 7.63 | 7.65 |
| baseline | 2.843 | 7.85 | 8.07 |
| depot_double | 2.843 | 8.16 | 8.08 |
| wind_plus_50pct | 2.910 | 8.24 | 8.01 |
| engine_grouped | 3.443 | 11.86 | 11.20 |

*Observation:* Doubling depot volume (`depot_double`: `8.08%`) barely changes reduction vs `baseline` (`8.07%`), indicating unit **travel/time budgets**, not depot capacity, are the binding constraint. On `grouped` (slower growth), units save `11.2%–11.9%`.

![CONTAIN Matched Counterfactuals and Sensitivity](figures/fig08_contain_matched.png)

---

## 10. Subgroup Analysis & Predetermined Failure Cases

- **Key subgroup findings (Cohort A WF, `n=191`):**
  - `gated` beats `aniso` in **dry** (`m1_tertile=low`: `0.537` vs `0.506`) and **high-wind** (`0.524` vs `0.496`) regimes, and trails in **moist** (`0.411` vs `0.494`), **calm** (`0.460` vs `0.541`), **timber** (`0.430` vs `0.496`), and **`east_other`** (`n=17`: `0.387` vs `0.519`).
  - `roth` overpredicts badly in `great_basin` (`n=12`: `0.418` vs `gated_ca = 0.621`).
  - **No distance decay:** `gap_bin >= 50 km` (`n=29`) yields `gated = 0.587`, `aniso = 0.584`, `gated_ca = 0.627`.
  - Low-power subgroups (`n < 10`: `shrub n=6`, `winter n=3`) are marked with `*` and excluded from general claims.

![Subgroup Performance Heatmap](figures/fig09_subgroups_heatmap.png)

### Predetermined `D20` Wildfire Case Studies (Zero Cherry-Picking)

| Role | Event ID | Region | Gap km | Init px | Max Growth px | aniso IoU | gated IoU | Δ IoU |
|---|---|---|---|---|---|---|---|---|
| p90_success | WY4433410679520141108 | northern_rockies | 88.2 | 26 | 0 | 0.867 | 1.000 | +0.133 |
| p50_median | CA3780511961320140717 | california | 24.7 | 8 | 0 | 0.433 | 0.400 | -0.033 |
| p10_poor | OR4455812160720140714 | pacific_nw | 40.6 | 8 | 58 | 0.679 | 0.498 | -0.181 |
| min_worst | OR4262512225320140731 | pacific_nw | 28.4 | 8 | 17 | 0.628 | 0.380 | -0.249 |
| max_observed_growth | ID4599311683120140803 | northern_rockies | 44.6 | 76 | 308 | 0.428 | 0.372 | -0.056 |
| max_gap_novel | NV3827811551720140715 | great_basin | 117.4 | 21 | 1 | 0.423 | 0.234 | -0.189 |
| worst_no_growth_fp | NV3827811551720140715 | great_basin | 117.4 | 21 | 1 | 0.423 | 0.234 | -0.189 |

![Predetermined Case Study Fire Footprints](figures/fig07_case_studies_footprints.png)

---

## 11. Backend-to-Pipeline Consistency & Regression Suite

Zero modifications were made to `backend/` or `frontend/`. Three fresh `D20` 2014 Wildfire scenarios (small, median, large initial fire) were registered into `backend.app.create_app()` via a temporary `inputs_dir`:
- `/api/v1/health`: `ok`, `is_mock=false`, `models_loaded=true`
- `/api/v1/capabilities`: exact match to frozen `phase52_v4` defaults
- `/api/v1/prevent/ignition-probability`: `501 UNAVAILABLE`

| Event ID | PREVENT max |Δ| | ignition=null | REACT max |Δp| | Masks Equal | Sim none km² | Sim both km² | All Passed |
|---|---|---|---|---|---|---|---|
| WA4750312068220140803 | 0.00e+00 | True | 0.00e+00 | True | 0.360 | 0.360 | True |
| CA3572611847920140818 | 0.00e+00 | True | 0.00e+00 | True | 2.880 | 2.880 | True |
| OK3598009917020140403 | 0.00e+00 | True | 0.00e+00 | True | 20.310 | 20.310 | True |

- **Full regression suite:** **`218 / 218 passed`** (`pytest -q`, `1m 16s`, Python `3.11.9`).

---

## 12. Independent Self-Verification Audit

*(Self-verification by the sole coding agent — NOT external peer review.)*

| Audit Check | Passed | Key Evidence |
|---|---|---|
| Frozen hashes | True | 7/7 archive/manifest SHA-256 exact match |
| Zero 2024 & ID overlap | True | eval=270, D20=74, 2024=0, overlaps=0 |
| D20 box gap >=20 km | True | n=74, min=20.49 km |
| Metrics recomputed | True | rows=2823, max IoU err=1.11e-16 |
| Bootstrap CIs recomputed | True | 4/4 exact match (<1e-16) |
| Issue-time causality | True | rows=941, lag=0.0 s |
| Physics sentinel/rotation | True | sentinel -1.0 confirmed; non-sentinel OOB=0; 90° rotation exact |
| PREVENT semantics | True | No Brier/ECE/ignition probability cols |
| Figures & figure_data | True | 10/10 PNGs + 11 CSVs |

---

## 13. Computational Footprint

| Step | Wall Time | Notes |
|---|---:|---|
| 2014 prior-use & separation audit | `<10 s` | CPU only, manifest + metadata |
| Build 270 canonical windows + native 300 m | `256.5 s` | 4 worker processes, temp extraction |
| REACT + Physics + PREVENT + Invariants | `144 s` | 275 tiles, 941 tile-horizons, CPU (`2` threads) |
| CONTAIN 24×8 primary + 6×15 sensitivity | `151.6 s` | 282 episodes, CPU only |
| Stats, subgroups & 10 figures | `46 s` | `B=5,000` bootstrap |
| Self-verification audit | `20 s` | 9/9 checks |
| Full pytest regression (218 tests) | `76 s` | CPU only |

---

## 14. Recommended Final Submission Configuration & Future Work

- **Keep frozen defaults UNCHANGED:** `releases/phase52_v4.zip`, PREVENT `within_grid_rank_v1` (`ignition_probability = null`), REACT `phase3_v1` (`logistic+guided_net` — keep `gated_ca` available as optional high-IoU binary-mask comparator!), Physics `aniso`, CONTAIN `both` (Rolling MILP + AI), Weather `issue_persistence`.
- **Keep Phase 6.1 learned PREVENT quarantined** (research-only; never enabled in production backend).
- **Future research priorities (post-hackathon):**
  1. Multi-year (2015–2022) stratified evaluation including Eastern/Southern wildfires & larger prescribed-fire cohorts.
  2. Adaptive/regime-aware gating or threshold tuning (calibrated strictly on dev splits!) to close the calm/moist/timber Eastern US gap between `gated` and `gated_ca`.
  3. Safety-buffered CONTAIN dispatch (zero-violation constraints) and multi-tile megafire domain stitching.
  4. Separate authorized final evaluation on the **locked 2024 holdout** only when approved.

---

## 15. Git Commit History & Deliverables

```text
a4620b7 feat(evaluation): evaluate frozen PREVENT, REACT, physics, and CONTAIN on 2014
436d72d feat(data): build 2014 canonical evaluation windows and native grids
37ec7dc docs(evaluation): audit 2014 prior usage and freeze Phase 8.1 protocol
df6af31 feat(backend): complete Phase 7.1 FastAPI integration, WS fixes, tests and handover
3285cf3 merge: integrate Phase 6.1 data-driven PREVENT research
599c4e2 docs(phase61): record incomplete CV reproduction
3245e7c docs(phase61): add independent verification evidence
012ad58 fix(phase61): resolve canonical 100m evaluation inputs
f980a2b docs(prevent): publish Phase 6.1 evaluation, figures, cards and experimental release
4a40737 feat(prevent): add clean spatial CNN/UNet and tabular susceptibility suite
2677eee Merge pull request #1 from NaveenKumarG-dev/feat/phase6-backend
94dc6cf Implement Phase 6 FastAPI backend
```

**Generated deliverables under `reports/phase_8_1/`:**
- `FROZEN_EVALUATION_PROTOCOL.md`, `protocol.json`
- `prior_use_audit_2014.csv`, `prior_use_summary.json`, `build_summary_2014.csv`, `samples_2014.csv`
- `react_progression_2014.csv`, `react_growth_events_2014.csv`, `react_scores_by_cohort.csv`, `react_growth_scores_by_cohort.csv`, `react_pairs_2014.csv`, `react_distributions_2014.csv`, `react_scores_by_horizon_2014.csv`
- `prevent_incidents_native300.csv`, `prevent_incidents_100m.csv`, `prevent_summary.csv`
- `physics_invariants.json`, `contain_panel_2014.csv`, `contain_runs_2014.csv`, `contain_summary_2014.csv`, `contain_paired_2014.csv`, `contain_sensitivity_2014.csv`
- `wilson_binary_cis.csv`, `subgroups_2014.csv`, `selected_cases_2014.csv`, `cross_cohort_2023_vs_2014.csv`
- `backend_consistency.json`, `self_verification.json`, `benchmark_summary.json`
- `figures/fig01_*.png` … `figures/fig10_*.png` + `figure_data/*.csv`
- `PHASE_8_1_CONSOLIDATED_REPORT.md`, `PHASE_8_1_CONSOLIDATED_REPORT.html`, `JUDGE_SUMMARY_1PAGE.md`, `REPRODUCIBILITY.md`
