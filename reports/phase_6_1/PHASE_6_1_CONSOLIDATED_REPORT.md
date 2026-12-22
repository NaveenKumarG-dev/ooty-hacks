# FIRELINE — Phase 6.1 Consolidated Research & Engineering Report

**Title:** Data-Driven Wildfire Susceptibility Prediction (`phase61_prevent_v1`)  
**Date:** `2026-12-22`  
**Branch:** `phase-6.1-data-driven-prevent`  
**Hardware:** NVIDIA GeForce RTX 4050 Laptop GPU (`6 GB VRAM`, `torch 2.5.1+cu121`) + CPU offline verification (`Python 3.11.9`)  
**Regression Suite:** **`204 / 204` passed** (`195` frozen Phase 6 + `9` new Phase 6.1 tests)  
**Locked 2024 Holdout:** **STRICTLY UNOPENED / ZERO ACCESS**  
**Final Verdict:** **`CONDITIONAL GO`** — Recommend packaging as an **optional, versioned learned PREVENT implementation (`phase61_prevent_v1.zip`)**, keeping **`within_grid_rank_v1`** as the frozen Phase 6 default.

---

## 1. Executive Summary

Phase 6.1 investigated whether supervised, data-driven models trained strictly on issue-time (`t0`) environmental, terrain, vegetation, canopy, fuel moisture, meteorological, and physics-guided features from **PyroStack** can outperform FIRELINE's deterministic Phase 3–6 PREVENT baseline (`within_grid_rank_v1`) on **identical eligible pixels**, without fire-spread proximity leakage or outcome-derived bounding-box biases.

### Headline Verified Results (Paired Δ Within-Incident ROC-AUC vs `within_grid_rank_v1`, 95% Bootstrap CI, `B = 5,000`)

| Cohort / Slice | `within_grid_rank_v1` | `lgbm_core_sp_wf` *(Tabular, SHAP)* | `dilated_net_core_sp` *(Shift-Invariant CNN)* | `unet_core_sp` *(Core 100 m U-Net)* | `unet_ext_sp` *(Native 300 m U-Net)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **2019 Spatial CV (WF, 5-fold)** | `0.5252` | `0.5580` (`+0.0328`) | `0.5918` (`+0.0666`) | `0.6144` (`+0.0892`) | **`0.6397` (`+0.1145`)** |
| **2023 Dev WF (`n=166`, 300 m)** | `0.5348` | `0.5731` (`+0.0383`) | `0.5753` (`+0.0406`) | `0.6198` (`+0.0851`) | **`0.6350` (`+0.1002`)** |
| **2023 Dev WF `exp<=1.2km` (`n=149`)** | `0.5221` | `0.5759` (`+0.0539`) | `—` | `—` | **`0.5913` (`+0.0692`)** |
| **2023 Dev WF `annulus` (`n=159`)** | `0.5139` | `0.5480` (`+0.0341`) | `0.5453` (`+0.0314`) | `—` | **`0.5596` (`+0.0457`)** |
| **2023 Dev WF `unseen>=20km` (`n=91`)** | `0.5191` | `0.5659` (`+0.0468`) | `0.5843` (`+0.0652`) | **`0.6259` (`+0.1068`)** | `0.6179` (`+0.0988`) |
| **2023 Dev Prescribed (`n=82`, 300 m)** | `0.4847` | `—` | `0.5417` (`+0.0570`) | **`0.6184` (`+0.1337`)** | `0.5948` (`+0.1101`) |
| **2014 Fresh WF (`n=178`, 300 m)** | `0.5484` | `—` | `0.5858` (`+0.0373`) | **`0.6418` (`+0.0934`)** | `0.6278` (`+0.0793`) |
| **2014 Fresh WF `exp<=1.2km` (`n=160`)** | `0.5660` | `—` | `—` | **`0.6415` (`+0.0755`)** | `0.6233` (`+0.0573`) |
| **2014 Fresh WF `unseen>=20km` (`n=95`)** | `0.5471` | `—` | `0.6026` (`+0.0555`) | **`0.6346` (`+0.0875`)** | `0.6220` (`+0.0749`) |
| **2014 Fresh Prescribed (`n=58`, 300 m)** | `0.5421` | `—` | `0.6112` (`+0.0692`) | `0.6390` (`+0.0969`) | **`0.6575` (`+0.1154`)** |
| **2023 `64x64 @ 100 m` WF (`n=167`)** | `0.5238` | `0.5814` (`+0.0576`) | **`0.5909` (`+0.0671`)** | `0.5825` (`+0.0587`) | *N/A (300 m only)* |
| **2023 `64x64 @ 100 m` RX (`n=81`)** | `0.4624` | `0.5138` (`+0.0514`) | `0.5206` (`+0.0582`) | **`0.5266` (`+0.0642`)** | *N/A (300 m only)* |
| **CPU Latency (`64x64 @ 100 m`, median)** | `5.36 ms` | `26.13 ms` | **`26.88 ms`** | `29.00 ms` | *N/A* |

### Major Scientific Discoveries
1. **Caught & eliminated a subtle bounding-box triangulation leak:** Incident-centered non-linear trees (`incident_center=True`) jumped artificially to `AUC = 0.6418–0.6602` (`corr(pred, dist_center) = −0.349`) by exploiting IEEE-754 float32 rounding residuals (`±1e-7`) of constant 9 km features (`doy_cos`, `rh_pct`, `surface_pressure_hpa`) and smooth 600 m RTMA zero-crossings to locate the outcome-cropped cube center. All such models were immediately rejected and deleted (`incident_center_leakage_audit.json`).
2. **Quantified severe PyroStack biases:** Post-issue burn rate falls from **`70.0%`** near cube center (`[0.0, 0.1]`) to **`0.000%`** in corners (`[0.9, 1.0]`); exposure decays from **`38.3%`** (`(0, 300] m` from `t0`) to **`7.9%`** (`(3600, 4800] m`); and 30 m sub-grid fuel continuity drives a **20×** burn-rate jump (**`0.68%` → `13.75%`**).
3. **Multi-scale spatial context dominates:** Both feature ablations (`DROP context: −0.0075`, `DROP subgrid_fuel: −0.0062`) and TreeSHAP (`canopy_nb_r1`, `fine_load_nb_r2`, `slope_nb_r1`) prove **spatial landscape continuity** drives environmental susceptibility — explaining why compact spatial CNNs/U-Nets decisively beat single-pixel tabular models.
4. **Cross-resolution transfer winner:** At native `300 m`, `unet_core_sp` and `unet_ext_sp` lead; at canonical **`64 × 64 @ 100 m`**, **`dilated_net_core_sp`** leads (`AUC = 0.5909`, `+0.0671 [+0.0377, +0.0987]`, `crop_vs_full_interior_corr = 0.958`), because it lacks resolution-sensitive pooling layers.
5. **Honest calibration & regional limits:** `ignition_probability` remains strictly `None`. `plains_south` dropped **`−0.0616`** under leave-macro-region-out transfer (flat, homogeneous grass/cropland).

---

## 2. Literature Review, Target Definition & Methodology

# Phase 6.1 — Scientific Methodology, Literature Review & Target Definition

## 1. Research Question

FIRELINE's frozen Phase 3–6 `PREVENT` module (`within_grid_rank_v1`) computes a deterministic, unsupervised, equal-weight within-grid midrank percentile over six factors (`temperature_c`, `-precipitation_24h_mm`, `wind_speed_ms * waf`, `slope_deg`, `-dead_fm_1h_pct / mx_dead_pct`, and `fine_load_tac`).

**Central hypothesis:** Can a supervised, data-driven model trained strictly on issue-time environmental, terrain, vegetation, canopy, fuel moisture, meteorological, and physics-guided covariates from PyroStack learn **spatial wildfire burn susceptibility** that significantly and reproducibly outperforms `within_grid_rank_v1` (and an uncalibrated textbook Rothermel ROS baseline) on **identical eligible pixels**, across **unseen future years (2023 dev)**, **unseen prior years (2014 fresh temporal cohort)**, and **unseen geographic macro-regions**, without relying on fire-spread proximity leakage or outcome-derived bounding-box biases?

---

## 2. Literature Review & Methodological Foundations

| Topic | Key References | Implication for Phase 6.1 |
| :--- | :--- | :--- |
| **PyroStack & FEDS data structure** | Kondur et al. (2026), *PyroStack* ([arXiv:2609.36315](https://arxiv.org/abs/2609.36315)); Chen et al. (2022), *FEDS*; Chen et al. (2026), *MTBS* | Native `farea` is **300 m / 12-hour** derived from VIIRS 375 m detections; LANDFIRE is **30 m** (exact 10×10 sub-grid inside each 300 m cell!); RTMA is **600 m**; ERA5-Land is **9 km**. Training at native 300 m eliminates upsampling label inflation and unlocks exact 30 m sub-grid fuel/terrain fractions. |
| **Spatial wildfire spread benchmarks** | Huot et al. (2022), *Next Day Wildfire Spread*; Gerard et al. (2023), *WildfireSpreadTS* (NeurIPS) | Demonstrates multimodal raster modeling for active fire propagation, **but** explicitly distinguishes next-day spread tasks (conditioned on `t0` fire mask) from environmental susceptibility. Direct cross-dataset metric comparison across incompatible resolutions/labels is invalid. |
| **Surface fire behavior physics** | Rothermel (1972), INT-115; Albini (1976), INT-30; Scott & Burgan (2005), RMRS-GTR-153 | Motivates exact physical fuel-model parameters (`load_1h/lh/lw`, `SAV`, `depth`, `mx_dead_pct`, dynamic herbaceous curing), midflame WAF, upslope-wind vector alignment, and using textbook Rothermel ROS both as a strong physics comparator and as a physics-guided hybrid feature. |
| **Spatial autocorrelation & validation** | Roberts et al. (2017), *Ecography* 40(8):913–929; Ploton et al. (2020), *Nature Communications* | Random pixel-level k-fold CV severely leaks adjacent correlated pixels and inflates AUC (>0.90) while hiding geographic failure. Mandatory: **incident-level**, **spatially buffered / connected-component block CV**, **temporal separation**, and **macro-region holdouts**. |
| **Presence-only / PU bias & exposure** | Elkan & Noto (2008), *KDD*; Phillips et al. (2009), *Ecol. Appl.* (target-group background); Finney et al. (2011), *FSIM* conditional burn probability | Event-based fire cubes are **NOT** unbiased samples of all locations/days. Unburned cells fall into two confounded populations: (a) exposed cells that resisted burning, and (b) unexposed cells the fire never reached. We test exposure-ring conditioning, `dist_to_t0`-matched controls, PU-aware exposure weighting, and within-incident ranking (`LambdaRank`) instead of naive binary classification. |
| **Class imbalance & ranking objectives** | Saito & Rehmsmeier (2015), *PLOS ONE* (PR-AUC); Burges et al. (2005) / LightGBM `lambdarank`; Berman et al. (2018), *Lovász-Softmax* | Global pixel accuracy is misleading under 10–15% positive rates. Primary evaluation emphasizes **within-incident PR-AUC, ROC-AUC, Top-k burned-area capture, Brier score, and ECE** on properly specified populations, paired at the incident level with 95% bootstrap CIs. |
| **Fire weather & atmospheric drying** | Allen et al. (1998), *FAO-56* saturation vapor pressure; Luo et al. (2024), *Nature* (overnight burning & drought) | Motivates physically derived `RH` and `VPD` from validated `t2m`/`d2m` Celsius fields and extinction-moisture ratio `m1 / mx_dead_pct`. |
| **Tabular GBDTs vs Spatial CNNs & XAI** | Shwartz-Ziv & Armon (2022), *Inf. Fusion*; Lundberg & Lee (2017), *SHAP* (TreeSHAP) | GBDTs (LightGBM, XGBoost) excel on structured physical/tabular interactions with strong missing-value robustness and exact TreeSHAP attribution; lightweight U-Net/ConvNet models capture continuous spatial topology but risk overfitting PyroStack cube boundaries/padding. Both must be tested fairly with explicit center-bias diagnostics. |
| **Probability calibration** | Guo et al. (2017), *ICML*; Gneiting & Raftery (2007), *JASA* (strict proper scoring rules) | Phase 3 demonstrated unconstrained Platt calibration on small non-stationary samples can **invert** XGBoost rankings (`a = -0.3315`). Enforce monotone slope constraints (`a > 0`), evaluate on out-of-fold validation data only, and report Brier + 10-bin ECE. |

---

## 3. Critical Scientific Analysis of PyroStack Target Definitions

Because PyroStack cubes are cropped around **final observed fire perimeters plus padding**, a naive target introduces **three severe biases**:
1. **Bounding-box centering bias:** Pixels near the center of a cube have dramatically higher burn frequency purely due to outcome-derived cropping.
2. **Tautological `t0` inclusion:** Including cells already burning at discovery (`farea[0] == 1`) inflates apparent predictability.
3. **Unexposed pseudo-negatives:** Distant unburned corners may be highly flammable fuel that fire simply never reached before suppression, rain, or censoring.

### Comparison of Candidate Prediction Targets

| Target Definition | Formula (valid burnable cells) | Pros | Cons / Bias | Role in Phase 6.1 |
| :--- | :--- | :--- | :--- | :--- |
| **A. Naive Final Burn** | `farea_any_final == 1` | Simple | **Severe** centering bias + includes `t0` already-burned pixels | **Audit only** (quantifies bias; rejected as target) |
| **B. Post-Issue Future Burn (All Valid Unburned)** | `farea_after_t0 == 1 & farea[0] == 0` | Evaluates full scene matching PREVENT map domain | Includes unexposed distant pixels; still affected by incident duration censoring | **Primary full-grid evaluation target** (for fair comparison to `within_grid_rank_v1` across whole scene!) |
| **C. Exposure-Conditioned Future Burn (`R <= R_exp`)** | Same as B, restricted to cells with `0 < dist_to_t0 <= R_exp` | Controls fire accessibility/exposure & reduces cube-padding bias | Restricts domain to active-fire neighborhood | **Co-primary exposure-controlled target** (quantifies true environmental susceptibility given exposure!) |
| **D. Fixed-Horizon Post-Issue Burn (`t0 -> t0+48h`)** | `(farea[1:5].any) & farea[0] == 0` | Removes variable-duration censoring | Excludes single-step & `<48h` incidents (biases toward longer fires) | **Secondary fixed-horizon robustness check** |
| **E. Unconditional Ignition Probability** | `P(ignite at cell, day)` | Desired long-term risk metric | **UNSUPPORTED by PyroStack** (no non-fire background days/locations) | **EXPLICITLY REJECTED / UNAVAILABLE** (`ignition_probability = None`) |

### Key Fairness Principle vs `within_grid_rank_v1`
`within_grid_rank_v1` takes **NO `initial_fire_mask`**, **NO `dist_to_t0`**, and **NO spatial coordinates**. Therefore:
- **Primary learned PREVENT models MUST be strictly environmental** (zero `dist_to_t0`, zero `farea`, zero `(x, y)` or cube-edge coordinates).
- Proximity to `t0` (`dist_to_t0_m`) is used **solely** during training sample selection/weighting (exposure-ring conditioning / distance-matched control sampling) and during evaluation stratification (auditing whether a model beats baseline *within fixed distance rings from `t0`*).
- **Interpretation boundary:** Model probabilities (where calibrated) represent **conditional burn susceptibility inside active-fire event cubes**, **NOT** unconditional ignition probability for arbitrary locations or fire-free days.

---

## 4. Rejected Approaches (Informed by Prior Phases & Literature)

- **Re-running UCI #547 lagged fire-day proxy (`FireDayProxy`):** Incompatible target, tiny sample (121 days/region), already proven non-stationary and vulnerable to Platt sign reversal in Phase 3.
- **Unconditional cell-level ignition probability from PyroStack or ODF:** Scientifically invalid — Phase 5.1/5.2 confirmed ODF circle-day incidence (40 km radius, agency protection bias) cannot be dis-aggregated to 100 m cell ignition probability.
- **Feeding `dist_to_t0` into PREVENT:** Conflates *fire spread geometry* (`REACT`) with *environmental susceptibility* (`PREVENT`), creating an unfair comparison against `within_grid_rank_v1`.
- **Pixel-level random splitting:** Rejected due to severe spatial autocorrelation leakage (Roberts et al., 2017).
- **Upsampled 100 m label training:** Rejected — training on 3× upsampled 300 m FEDS labels creates 9× duplicated correlated pseudo-observations without adding ground-truth information.
- **Heavy pretrained vision backbones (e.g., large SegFormer/ResNet50):** Unjustified given 30×30 native grids, ~400 training cubes, risk of overfitting cube padding, and CPU-only offline Phase 6 latency requirements. We test a **compact, padding-invariant spatial neural network** on the RTX 4050 instead.
- **Touching locked 2024 holdout:** Strictly forbidden without explicit authorization.

---

## 5. Experimental Cohort & Evaluation Protocol

| Cohort | Year | Source | Role | Note |
| :--- | :---: | :--- | :--- | :--- |
| **Train & Spatial Block CV** | 2019 | `datasets/PyroStack/fires_2019` (CONUS) | Training, 5-fold spatially-blocked incident CV, ablations, hyperparameter selection, calibration | All 37 BurnMD-2019 overlaps strictly inside train |
| **Dev Evaluation** | 2023 | `datasets/PyroStack/fires_2023` (CONUS) | Paired comparison vs `within_grid_rank_v1` & Rothermel ROS | Previously inspected in Phases 2–5.2; **zero tuning** |
| **Fresh Temporal Evaluation** | 2014 | `artifacts/phase5/2014.zip` (CONUS) | Independent out-of-time evaluation after model freezing | Reported both **all** and **strictly untouched** (excluding 71 Phase 5 REACT IDs) |
| **Geographic Transfer (Dev)** | 2019→2019 | 2019 macro-region holdouts | Leave-macro-region-out (spatial transferability) | Evaluates true OOD region generalization |
| **Locked Holdout** | 2024 | `datasets/PyroStack/fires_2024` | **UNOPENED / STRICTLY LOCKED** | Refused programmatically in all scripts |

All cohorts are evaluated **separately** for **Wildfire** (primary) and **Prescribed Fire** (transfer), plus **macro-region**, **fuel group**, **season**, and **distance-to-`t0` exposure ring** breakdowns.


---

## 3. Dataset Inventory, Provenance & Quantified Selection Biases

```json
{
  "2019": {
    "total_ok": 400,
    "by_type": {
      "Wildfire": 200,
      "Prescribed Fire": 199,
      "Unknown": 1
    },
    "by_region": {
      "east_other": 150,
      "southwest": 82,
      "plains_south": 49,
      "northern_rockies": 31,
      "great_basin": 28,
      "california": 27,
      "pacific_nw": 24,
      "rockies_sw": 9
    },
    "with_ge2_steps": 280,
    "with_48h_step": 199,
    "with_tp24_valid": 400,
    "with_base_rank_valid": 400,
    "touched_phase5_react": 0,
    "burnmd_2019_overlaps": 37,
    "total_unburned_final_valid_cells": 344909,
    "total_y_final_burnable": 47284,
    "total_y_48h_burnable": 14236
  },
  "2023": {
    "total_ok": 322,
    "by_type": {
      "Wildfire": 207,
      "Prescribed Fire": 115
    },
    "by_region": {
      "southwest": 108,
      "plains_south": 66,
      "east_other": 35,
      "northern_rockies": 32,
      "pacific_nw": 32,
      "california": 29,
      "rockies_sw": 14,
      "great_basin": 6
    },
    "with_ge2_steps": 261,
    "with_48h_step": 192,
    "with_tp24_valid": 321,
    "with_base_rank_valid": 321,
    "touched_phase5_react": 0,
    "burnmd_2019_overlaps": 0,
    "total_unburned_final_valid_cells": 341961,
    "total_y_final_burnable": 56174,
    "total_y_48h_burnable": 16824
  },
  "2014": {
    "total_ok": 399,
    "by_type": {
      "Wildfire": 204,
      "Prescribed Fire": 175,
      "Unknown": 20
    },
    "by_region": {
      "east_other": 172,
      "pacific_nw": 66,
      "plains_south": 54,
      "southwest": 34,
      "california": 31,
      "northern_rockies": 29,
      "great_basin": 13
    },
    "with_ge2_steps": 270,
    "with_48h_step": 196,
    "with_tp24_valid": 399,
    "with_base_rank_valid": 399,
    "touched_phase5_react": 79,
    "burnmd_2019_overlaps": 0,
    "total_unburned_final_valid_cells": 475107,
    "total_y_final_burnable": 95498,
    "total_y_48h_burnable": 27942
  }
}
```

### Spatial Overlap Across Years
```json
{
  "train_2019_fold_sizes": {
    "0": 80,
    "1": 80,
    "2": 80,
    "3": 80,
    "4": 80
  },
  "train_2019_vs_dev_2023_10km": {
    "n_eval": 322,
    "n_direct_overlap": 79,
    "n_within_buffer": 128,
    "buffer_m": 10000.0,
    "min_edge_gap_m": -16619.03175976551,
    "median_edge_gap_m": 21281.42107242967
  },
  "train_2019_vs_dev_2023_20km": {
    "n_eval": 322,
    "n_direct_overlap": 79,
    "n_within_buffer": 157,
    "buffer_m": 20000.0,
    "min_edge_gap_m": -16619.03175976551,
    "median_edge_gap_m": 21281.42107242967
  },
  "train_2019_vs_fresh_2014_10km": {
    "n_eval": 399,
    "n_direct_overlap": 142,
    "n_within_buffer": 200,
    "buffer_m": 10000.0,
    "min_edge_gap_m": -27142.83064185772,
    "median_edge_gap_m": 9811.534187694131
  },
  "train_2019_vs_fresh_2014_20km": {
    "n_eval": 399,
    "n_direct_overlap": 142,
    "n_within_buffer": 247,
    "buffer_m": 20000.0,
    "min_edge_gap_m": -27142.83064185772,
    "median_edge_gap_m": 9811.534187694131
  },
  "dev_2023_vs_fresh_2014_10km": {
    "n_eval": 399,
    "n_direct_overlap": 53,
    "n_within_buffer": 83,
    "buffer_m": 10000.0,
    "min_edge_gap_m": -21449.26625555798,
    "median_edge_gap_m": 54221.599590743324
  }
}
```

### 3.1 Outcome-Derived Bounding-Box Centering Bias (2019 Train Pool)
| bin | dist_center_range | n_all | p_any_final | n_unburn_post | p_post_issue_burn |
| --- | --- | --- | --- | --- | --- |
| 0 | [0.0, 0.1] | 6900 | 0.7933 | 4411 | 0.7001 |
| 1 | [0.1, 0.2] | 22355 | 0.6527 | 14806 | 0.6053 |
| 2 | [0.2, 0.3] | 36927 | 0.4386 | 26335 | 0.4474 |
| 3 | [0.3, 0.4] | 48522 | 0.2777 | 36662 | 0.3019 |
| 4 | [0.4, 0.5] | 64864 | 0.1398 | 49445 | 0.1485 |
| 5 | [0.5, 0.6] | 69434 | 0.0673 | 53482 | 0.0708 |
| 6 | [0.6, 0.7] | 83579 | 0.0168 | 63330 | 0.0171 |
| 7 | [0.7, 0.8] | 71056 | 0.0035 | 54044 | 0.0022 |
| 8 | [0.8, 0.9] | 36987 | 0.0014 | 29407 | 0.0016 |
| 9 | [0.9, 1.0] | 16535 | 0.0000 | 12987 | 0.0000 |

### 3.2 Exposure Decay from `t0` Fire Perimeter (2019 Train Pool)
| dist_to_t0_m | n_unburn | y_final | p_post_burn | share_of_all_future_burn | cum_share_future_burn | n_48h | y_48h | p_48h_burn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (0, 300] | 6033 | 2308 | 0.3826 | 0.0488 | 0.0488 | 3730 | 1359 | 0.3643 |
| (300, 600] | 7131 | 2265 | 0.3176 | 0.0479 | 0.0967 | 4524 | 1218 | 0.2692 |
| (600, 900] | 10053 | 2687 | 0.2673 | 0.0568 | 0.1535 | 6490 | 1269 | 0.1955 |
| (900, 1200] | 10215 | 2344 | 0.2295 | 0.0496 | 0.2031 | 6769 | 1017 | 0.1502 |
| (1200, 1800] | 27160 | 4972 | 0.1831 | 0.1052 | 0.3083 | 18332 | 2038 | 0.1112 |
| (1800, 2400] | 30467 | 4229 | 0.1388 | 0.0894 | 0.3977 | 20878 | 1568 | 0.0751 |
| (2400, 3600] | 67863 | 6776 | 0.0998 | 0.1433 | 0.5410 | 47971 | 2152 | 0.0449 |
| (3600, 4800] | 57755 | 4535 | 0.0785 | 0.0959 | 0.6369 | 44217 | 1006 | 0.0228 |
| (4800, 7200] | 51255 | 5323 | 0.1039 | 0.1126 | 0.7495 | 43151 | 1254 | 0.0291 |
| >7200 | 76977 | 11845 | 0.1539 | 0.2505 | 1.0000 | 55161 | 1355 | 0.0246 |

### 3.3 Mixed-Pixel 30 m Sub-grid Burnable Fraction (2019 Train Pool)
| frac_burnable_bin | n_unburn | y_final | p_post_burn |
| --- | --- | --- | --- |
| 0% | 5007 | 34 | 0.0068 |
| (0,25%] | 6465 | 316 | 0.0489 |
| (25,50%] | 5740 | 521 | 0.0908 |
| (50,75%] | 10231 | 1294 | 0.1265 |
| (75,99%) | 63275 | 8710 | 0.1377 |
| 100% | 275057 | 37815 | 0.1375 |

![Bias, exposure decay, and sub-grid fuel continuity](figures/fig1_bias_and_exposure.png)

---

## 4. Caught Leakage Case Study: `incident_center` Triangulation Audit

```json
{
  "discovery": "Implicit bounding-box center triangulation via incident-centered non-linear trees",
  "mechanism": [
    "1. Subtracting cube mean from spatially constant 9 km ERA5 / day-of-year features produces IEEE-754 float32 rounding residuals (+/-1e-7) unique to cube size.",
    "2. Subtracting cube mean from smooth 600 m RTMA gradients (m1, m10, m100, ws, wd) turns them into signed coordinates whose zero-crossing lies at the outcome-cropped cube center (70.0% post-issue burn rate vs 0.0% at corners).",
    "3. Non-linear trees exploit |f - mean(f)| < eps to infer proximity to cube center, inflating apparent within-incident ROC-AUC by +0.10 to +0.12 while shifting corr(pred, dist_center) from -0.08 to -0.35."
  ],
  "observed_2019_spatial_cv_evidence": [
    {
      "model": "lgbm_core_exp (uncentered)",
      "wf_inc_auc": 0.5416,
      "corr_dist_center": -0.1559,
      "corr_dist_t0": -0.0411,
      "note": "honest baseline tree"
    },
    {
      "model": "lgbm_core_inc (incident_center=True)",
      "wf_inc_auc": 0.6418,
      "corr_dist_center": -0.3447,
      "corr_dist_t0": -0.1567,
      "top_gain_artifacts": [
        "rh_pct:183275",
        "vpd_kpa:94782",
        "dewpoint_c:71707",
        "surface_pressure_hpa:69083",
        "doy_cos:59731"
      ]
    },
    {
      "model": "lgbm_core_rank (incident_center=True)",
      "wf_inc_auc": 0.6602,
      "corr_dist_center": -0.3485,
      "corr_dist_t0": -0.2218,
      "top_gain_artifacts": [
        "dead_fm_1h_pct:2839",
        "wind_speed_ms:1771",
        "dead_fm_100h_pct:1374",
        "elevation_m:996"
      ]
    },
    {
      "model": "logistic_core_exp (uncentered, linear)",
      "wf_inc_auc": 0.5683,
      "corr_dist_center": -0.077,
      "corr_dist_t0": -0.0773,
      "note": "linear model cannot split |x| < eps"
    },
    {
      "model": "logistic_core_inc (centered, linear)",
      "wf_inc_auc": 0.5762,
      "corr_dist_center": -0.0826,
      "corr_dist_t0": -0.0278,
      "note": "modest +0.008 linear delta without center triangulation"
    }
  ],
  "mitigation": "Completely rejected incident_center=True models. Rebuilt clean training suite (scripts/p61_train_clean.py) WITHOUT incident centering, explicitly separating STATIC_LOCAL, CORE_SPATIAL, CORE_FULL, EXT_SPATIAL, and EXT_FULL feature tiers and reporting corr(pred, dist_center) + fixed center-annulus AUC for every model."
}
```

---

## 5. 2019 Five-Fold Spatially-Buffered CV Results (Clean, Zero `incident_center`)

| model | train_s | wf_inc_auc | wf_d_auc | wf_d_auc_lo | wf_d_auc_hi | wf_cap20 | wf_pool_brier | wf_pool_ece10 | wf_exp1200_auc | wf_annulus_auc | corr_dist_center | rx_inc_auc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| within_grid_rank_v1 | 0.0000 | 0.5252 | — | — | — | 0.1898 | — | — | 0.5171 | 0.4870 | -0.0584 | 0.4859 |
| rothermel_ros_head | 0.0000 | 0.4853 | -0.0399 | -0.0662 | -0.0146 | 0.1711 | — | — | 0.4941 | 0.4864 | -0.0001 | 0.4796 |
| rothermel_ir | 0.0000 | 0.5376 | 0.0124 | -0.0120 | 0.0361 | 0.1955 | — | — | 0.5073 | 0.5010 | -0.0540 | 0.4783 |
| fine_load_only | 0.0000 | 0.5296 | 0.0044 | -0.0219 | 0.0299 | 0.2162 | — | — | 0.5198 | 0.5063 | -0.0540 | 0.5026 |
| slope_only | 0.0000 | 0.5354 | 0.0102 | -0.0123 | 0.0327 | 0.2075 | — | — | 0.5393 | 0.5072 | -0.0335 | 0.4979 |
| logistic_static | 14.7100 | 0.5620 | 0.0368 | 0.0125 | 0.0600 | 0.2298 | 0.1269 | 0.0296 | 0.5654 | 0.5227 | -0.0814 | 0.5102 |
| logistic_core_sp | 19.4100 | 0.5704 | 0.0453 | 0.0198 | 0.0693 | 0.2331 | 0.1277 | 0.0213 | 0.5548 | 0.5280 | -0.0881 | 0.5150 |
| logistic_core_exp | 22.1700 | 0.5689 | 0.0437 | 0.0199 | 0.0665 | 0.2342 | 0.1275 | 0.0135 | 0.5580 | 0.5206 | -0.0797 | 0.5216 |
| logistic_core_incbal | 27.8900 | 0.5680 | 0.0428 | 0.0181 | 0.0673 | 0.2295 | 0.1272 | 0.0153 | 0.5602 | 0.5272 | -0.0813 | 0.5211 |
| logistic_ext_sp | 19.1900 | 0.5687 | 0.0435 | 0.0194 | 0.0681 | 0.2313 | 0.1271 | 0.0222 | 0.5555 | 0.5265 | -0.0888 | 0.5374 |
| logistic_ext_incbal | 30.4700 | 0.5665 | 0.0413 | 0.0170 | 0.0652 | 0.2330 | 0.1265 | 0.0173 | 0.5587 | 0.5294 | -0.0821 | 0.5426 |
| rf_core_sp | 45.8600 | 0.5599 | 0.0347 | 0.0064 | 0.0622 | 0.2248 | 0.1251 | 0.0216 | 0.5669 | 0.5178 | -0.0847 | 0.4940 |
| lgbm_static | 13.2000 | 0.5569 | 0.0317 | 0.0021 | 0.0587 | 0.2292 | 0.1241 | 0.0177 | 0.5523 | 0.5314 | -0.0782 | 0.5211 |
| lgbm_core_sp | 11.8800 | 0.5443 | 0.0191 | -0.0102 | 0.0481 | 0.2098 | 0.1274 | 0.0211 | 0.5520 | 0.5110 | -0.0615 | 0.5239 |
| lgbm_core_exp | 18.7800 | 0.5454 | 0.0202 | -0.0087 | 0.0488 | 0.2048 | 0.1245 | 0.0205 | 0.5546 | 0.5089 | -0.0666 | 0.5285 |
| lgbm_core_incbal | 27.4700 | 0.5453 | 0.0202 | -0.0079 | 0.0474 | 0.2108 | 0.1239 | 0.0176 | 0.5578 | 0.5042 | -0.0598 | 0.5147 |
| lgbm_core_rank_sp | 39.7500 | 0.5301 | 0.0049 | -0.0235 | 0.0326 | 0.2172 | 0.1292 | 0.0263 | 0.5245 | 0.5181 | -0.0402 | 0.5376 |
| lgbm_core_sp_wf | 17.2400 | 0.5580 | 0.0328 | 0.0038 | 0.0614 | 0.2186 | 0.1274 | 0.0169 | 0.5676 | 0.5334 | -0.0690 | 0.5184 |
| xgb_core_sp | 33.7600 | 0.5483 | 0.0231 | -0.0068 | 0.0519 | 0.2120 | 0.1271 | 0.0241 | 0.5490 | 0.5220 | -0.0688 | 0.5273 |
| xgb_core_rank_sp | 63.8800 | 0.5208 | -0.0044 | -0.0345 | 0.0258 | 0.2214 | 0.1306 | 0.0207 | 0.5154 | 0.5190 | -0.0248 | 0.5236 |
| lgbm_ext_sp | 27.2400 | 0.5495 | 0.0244 | -0.0061 | 0.0533 | 0.2190 | 0.1271 | 0.0202 | 0.5619 | 0.5325 | -0.0560 | 0.5149 |
| lgbm_ext_incbal | 41.7200 | 0.5542 | 0.0290 | 0.0015 | 0.0551 | 0.2223 | 0.1244 | 0.0217 | 0.5619 | 0.5202 | -0.0687 | 0.5257 |
| lgbm_ext_rank_sp | 42.9900 | 0.5347 | 0.0095 | -0.0200 | 0.0387 | 0.2181 | 0.1297 | 0.0225 | 0.5337 | 0.5210 | -0.0389 | 0.5349 |
| xgb_ext_sp | 26.1600 | 0.5572 | 0.0320 | 0.0021 | 0.0612 | 0.2239 | 0.1268 | 0.0206 | 0.5697 | 0.5369 | -0.0651 | 0.5223 |
| lgbm_ext_pu | 15.4900 | 0.5587 | 0.0335 | 0.0046 | 0.0623 | 0.2129 | 0.1268 | 0.0182 | 0.5555 | 0.5375 | -0.0529 | 0.5192 |
| dilated_net_core_sp | 176.9900 | 0.5918 | 0.0666 | 0.0294 | 0.1042 | 0.2698 | 0.1255 | 0.0222 | 0.6075 | 0.5404 | -0.1270 | 0.5553 |
| unet_core_sp | 270.7300 | 0.6144 | 0.0892 | 0.0551 | 0.1225 | 0.2737 | 0.1243 | 0.0243 | 0.6156 | 0.5474 | -0.2005 | 0.5777 |
| dilated_net_ext_sp | 219.1100 | 0.5931 | 0.0679 | 0.0315 | 0.1034 | 0.2544 | 0.1244 | 0.0193 | 0.5798 | 0.5459 | -0.1266 | 0.5978 |
| unet_ext_sp | 381.6500 | 0.6397 | 0.1145 | 0.0820 | 0.1467 | 0.3240 | 0.1233 | 0.0187 | 0.6386 | 0.5774 | -0.2217 | 0.5895 |
| ens_core_sp_lr_lgb_xgb | 0.0000 | 0.5610 | 0.0359 | 0.0087 | 0.0616 | 0.2239 | 0.1269 | 0.0228 | 0.5624 | 0.5199 | -0.0822 | 0.5196 |
| ens_ext_sp_lr_lgb_xgb | 0.0000 | 0.5681 | 0.0429 | 0.0160 | 0.0692 | 0.2287 | 0.1265 | 0.0226 | 0.5779 | 0.5330 | -0.0814 | 0.5315 |
| ens_ext_sp_lgb_xgb_cnn | 0.0000 | 0.5835 | 0.0583 | 0.0262 | 0.0898 | 0.2448 | 0.1254 | 0.0203 | 0.5841 | 0.5437 | -0.1074 | 0.5687 |

---

## 6. Independent Evaluation — 2023 Dev Cohort (`dev_2023`, Native 300 m)

### 6.1 Wildfire — All Eligible Unburned Burnable Cells (`n=166`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_ext_sp | 166 | 0.6350 | 0.2432 | 0.2993 | 0.1002 | 0.0701 | 0.1308 | 0.1490 | 0.0291 | -0.2172 | 0.0669 |
| unet_core_sp | 166 | 0.6198 | 0.2469 | 0.2810 | 0.0851 | 0.0564 | 0.1127 | 0.1487 | 0.0258 | -0.2339 | 0.1655 |
| ens_ext_lr_xgb_dnet | 166 | 0.5886 | 0.2166 | 0.2418 | 0.0539 | 0.0292 | 0.0802 | 0.1500 | 0.0318 | -0.1246 | — |
| ens_core_lr_lgb_dnet | 166 | 0.5860 | 0.2165 | 0.2496 | 0.0512 | 0.0278 | 0.0756 | 0.1506 | 0.0332 | -0.1137 | — |
| dilated_net_ext_sp | 166 | 0.5827 | 0.2248 | 0.2522 | 0.0480 | 0.0153 | 0.0801 | 0.1502 | 0.0320 | -0.1329 | 0.0669 |
| dilated_net_core_sp | 166 | 0.5753 | 0.2155 | 0.2371 | 0.0406 | 0.0090 | 0.0723 | 0.1510 | 0.0361 | -0.1114 | 0.1655 |
| lgbm_core_sp_wf | 166 | 0.5731 | 0.2017 | 0.2353 | 0.0383 | 0.0136 | 0.0625 | 0.1514 | 0.0130 | -0.0786 | 0.3477 |
| xgb_core_sp | 166 | 0.5686 | 0.2014 | 0.2276 | 0.0339 | 0.0114 | 0.0577 | 0.1514 | 0.0287 | -0.0803 | 0.1655 |
| lgbm_ext_sp | 166 | 0.5669 | 0.1997 | 0.2335 | 0.0322 | 0.0085 | 0.0562 | 0.1514 | 0.0313 | -0.0837 | 0.0669 |
| lgbm_core_exp | 166 | 0.5649 | 0.2008 | 0.2254 | 0.0302 | 0.0063 | 0.0538 | 0.1512 | 0.0227 | -0.0891 | 0.0762 |
| xgb_ext_sp | 166 | 0.5626 | 0.1951 | 0.2224 | 0.0278 | 0.0039 | 0.0521 | 0.1517 | 0.0306 | -0.0750 | 0.0669 |
| lgbm_core_sp | 166 | 0.5614 | 0.1971 | 0.2234 | 0.0267 | 0.0034 | 0.0510 | 0.1513 | 0.0281 | -0.0781 | 0.1655 |
| logistic_ext_incbal | 166 | 0.5609 | 0.1966 | 0.2246 | 0.0262 | 0.0044 | 0.0483 | 0.1510 | 0.0308 | -0.0570 | 0.0093 |
| lgbm_ext_incbal | 166 | 0.5598 | 0.1986 | 0.2295 | 0.0251 | 0.0003 | 0.0499 | 0.1512 | 0.0240 | -0.0867 | 0.0093 |
| lgbm_ext_pu | 166 | 0.5588 | 0.1974 | 0.2188 | 0.0241 | 0.0004 | 0.0486 | 0.1513 | 0.0254 | -0.0718 | 0.0669 |
| logistic_ext_sp | 166 | 0.5588 | 0.1949 | 0.2257 | 0.0240 | 0.0019 | 0.0466 | 0.1516 | 0.0352 | -0.0598 | 0.0669 |
| lgbm_ext_rank_sp | 166 | 0.5570 | 0.1962 | 0.2387 | 0.0223 | -0.0009 | 0.0463 | 0.1535 | 0.0471 | -0.0459 | 0.0669 |
| logistic_static | 166 | 0.5563 | 0.2005 | 0.2245 | 0.0216 | -0.0018 | 0.0449 | 0.1526 | 0.0474 | -0.0592 | 0.7903 |
| logistic_core_incbal | 166 | 0.5560 | 0.1980 | 0.2206 | 0.0212 | -0.0011 | 0.0435 | 0.1512 | 0.0345 | -0.0571 | 0.0762 |
| lgbm_core_incbal | 166 | 0.5549 | 0.1995 | 0.2185 | 0.0202 | -0.0043 | 0.0445 | 0.1511 | 0.0250 | -0.0791 | 0.0762 |
| lgbm_static | 166 | 0.5544 | 0.1962 | 0.2302 | 0.0196 | -0.0040 | 0.0436 | 0.1516 | 0.0360 | -0.0665 | 0.7903 |
| logistic_core_exp | 166 | 0.5532 | 0.1956 | 0.2187 | 0.0184 | -0.0035 | 0.0406 | 0.1515 | 0.0310 | -0.0554 | 0.0762 |
| logistic_core_sp | 166 | 0.5531 | 0.1959 | 0.2190 | 0.0183 | -0.0040 | 0.0408 | 0.1525 | 0.0417 | -0.0573 | 0.1655 |
| lgbm_core_rank_sp | 166 | 0.5436 | 0.1809 | 0.2270 | 0.0089 | -0.0120 | 0.0302 | 0.1539 | 0.0450 | -0.0340 | 0.1655 |
| within_grid_rank_v1 | 166 | 0.5347 | 0.1885 | 0.2057 | — | — | — | — | — | -0.0508 | — |
| rothermel_ir | 166 | 0.5284 | 0.1819 | 0.2015 | -0.0063 | -0.0288 | 0.0156 | — | — | -0.0355 | — |

### 6.2 Wildfire — Exposure-Conditioned (`dist_to_t0 <= 1.2 km`, `n=149`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_ext_sp | 149 | 0.5913 | 0.5713 | 0.2531 | 0.0692 | 0.0215 | 0.1167 | 0.2904 | 0.2538 | — | 0.0888 |
| lgbm_core_sp_wf | 149 | 0.5759 | 0.5426 | 0.2336 | 0.0539 | 0.0191 | 0.0888 | 0.2876 | 0.2398 | — | 0.7348 |
| ens_ext_lr_xgb_dnet | 149 | 0.5737 | 0.5459 | 0.2294 | 0.0517 | 0.0114 | 0.0909 | 0.2955 | 0.2601 | — | — |
| ens_core_lr_lgb_dnet | 149 | 0.5668 | 0.5468 | 0.2279 | 0.0447 | 0.0040 | 0.0845 | 0.2974 | 0.2617 | — | — |
| lgbm_ext_sp | 149 | 0.5654 | 0.5310 | 0.2153 | 0.0433 | 0.0082 | 0.0789 | 0.2966 | 0.2594 | — | 0.0888 |
| dilated_net_ext_sp | 149 | 0.5610 | 0.5475 | 0.2201 | 0.0389 | -0.0112 | 0.0864 | 0.2964 | 0.2583 | — | 0.0888 |
| lgbm_static | 149 | 0.5580 | 0.5283 | 0.2143 | 0.0359 | 0.0014 | 0.0719 | 0.2984 | 0.2695 | — | 1.0553 |
| xgb_ext_sp | 149 | 0.5577 | 0.5239 | 0.2089 | 0.0357 | 0.0014 | 0.0697 | 0.2958 | 0.2592 | — | 0.0888 |
| lgbm_ext_rank_sp | 149 | 0.5574 | 0.5304 | 0.2316 | 0.0354 | -0.0039 | 0.0728 | 0.3080 | 0.2697 | — | 0.0888 |
| lgbm_ext_incbal | 149 | 0.5543 | 0.5249 | 0.2128 | 0.0323 | -0.0021 | 0.0667 | 0.2883 | 0.2501 | — | 0.0049 |
| logistic_static | 149 | 0.5542 | 0.5335 | 0.2290 | 0.0322 | 0.0013 | 0.0631 | 0.3036 | 0.2730 | — | 1.0553 |
| logistic_ext_incbal | 149 | 0.5531 | 0.5205 | 0.2178 | 0.0310 | -0.0009 | 0.0624 | 0.2915 | 0.2581 | — | 0.0049 |
| lgbm_core_sp | 149 | 0.5504 | 0.5226 | 0.2121 | 0.0283 | -0.0057 | 0.0635 | 0.2946 | 0.2563 | — | 0.3255 |
| logistic_core_sp | 149 | 0.5503 | 0.5275 | 0.2252 | 0.0282 | -0.0025 | 0.0583 | 0.3027 | 0.2674 | — | 0.3255 |
| logistic_ext_sp | 149 | 0.5502 | 0.5182 | 0.2261 | 0.0281 | -0.0030 | 0.0591 | 0.2976 | 0.2643 | — | 0.0888 |

### 6.3 Wildfire — Unseen Landscapes (`edge_gap >= 20 km` from 2019 train, `n=91`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_core_sp | 91 | 0.6259 | 0.2340 | 0.2788 | 0.1068 | 0.0698 | 0.1430 | 0.1506 | 0.0238 | — | 0.2800 |
| unet_ext_sp | 91 | 0.6179 | 0.2311 | 0.2734 | 0.0988 | 0.0579 | 0.1396 | 0.1512 | 0.0279 | — | 0.1148 |
| ens_core_lr_lgb_dnet | 91 | 0.5855 | 0.1987 | 0.2347 | 0.0664 | 0.0357 | 0.0974 | 0.1522 | 0.0301 | — | — |
| dilated_net_core_sp | 91 | 0.5843 | 0.2054 | 0.2320 | 0.0652 | 0.0243 | 0.1067 | 0.1526 | 0.0339 | — | 0.2800 |
| ens_ext_lr_xgb_dnet | 91 | 0.5785 | 0.1966 | 0.2232 | 0.0594 | 0.0264 | 0.0925 | 0.1515 | 0.0276 | — | — |
| dilated_net_ext_sp | 91 | 0.5710 | 0.2062 | 0.2359 | 0.0519 | 0.0078 | 0.0946 | 0.1522 | 0.0299 | — | 0.1148 |
| lgbm_core_sp_wf | 91 | 0.5659 | 0.1912 | 0.2274 | 0.0468 | 0.0149 | 0.0790 | 0.1534 | 0.0088 | — | 0.5181 |
| lgbm_core_exp | 91 | 0.5620 | 0.1933 | 0.2181 | 0.0429 | 0.0091 | 0.0749 | 0.1514 | 0.0161 | — | 0.1265 |
| xgb_core_sp | 91 | 0.5566 | 0.1870 | 0.2160 | 0.0375 | 0.0066 | 0.0685 | 0.1531 | 0.0251 | — | 0.2800 |
| lgbm_ext_sp | 91 | 0.5548 | 0.1884 | 0.2245 | 0.0356 | 0.0041 | 0.0665 | 0.1535 | 0.0281 | — | 0.1148 |
| lgbm_ext_pu | 91 | 0.5544 | 0.1869 | 0.2098 | 0.0353 | 0.0031 | 0.0659 | 0.1532 | 0.0212 | — | 0.1148 |
| logistic_ext_sp | 91 | 0.5525 | 0.1801 | 0.2112 | 0.0334 | 0.0066 | 0.0599 | 0.1523 | 0.0276 | — | 0.1148 |
| logistic_ext_incbal | 91 | 0.5509 | 0.1803 | 0.1998 | 0.0318 | 0.0058 | 0.0579 | 0.1502 | 0.0187 | — | 0.0155 |
| lgbm_core_sp | 91 | 0.5498 | 0.1866 | 0.2136 | 0.0307 | -0.0018 | 0.0627 | 0.1533 | 0.0248 | — | 0.2800 |
| xgb_ext_sp | 91 | 0.5469 | 0.1844 | 0.2102 | 0.0278 | -0.0049 | 0.0596 | 0.1538 | 0.0282 | — | 0.1148 |

### 6.4 Prescribed Fire Transfer (`n=82`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_core_sp | 82 | 0.6184 | 0.1274 | 0.3219 | 0.1337 | 0.0876 | 0.1794 | 0.0805 | 0.1035 | — | 0.0150 |
| unet_ext_sp | 82 | 0.5948 | 0.1387 | 0.2895 | 0.1101 | 0.0598 | 0.1604 | 0.0786 | 0.0927 | — | 0.0109 |
| dilated_net_ext_sp | 82 | 0.5665 | 0.1206 | 0.2354 | 0.0818 | 0.0277 | 0.1361 | 0.0764 | 0.0814 | — | 0.0109 |
| lgbm_ext_rank_sp | 82 | 0.5461 | 0.0928 | 0.2251 | 0.0614 | 0.0163 | 0.1080 | 0.0733 | 0.0737 | — | 0.0109 |
| dilated_net_core_sp | 82 | 0.5417 | 0.1089 | 0.2334 | 0.0570 | -0.0024 | 0.1163 | 0.0768 | 0.0787 | — | 0.0150 |
| ens_ext_lr_xgb_dnet | 82 | 0.5400 | 0.0996 | 0.2261 | 0.0553 | 0.0074 | 0.1048 | 0.0754 | 0.0813 | — | — |
| rothermel_ir | 82 | 0.5376 | 0.0928 | 0.2028 | 0.0529 | 0.0211 | 0.0866 | — | — | — | — |
| rothermel_ros_head | 82 | 0.5325 | 0.0872 | 0.2025 | 0.0478 | 0.0080 | 0.0902 | — | — | — | — |
| lgbm_core_exp | 82 | 0.5211 | 0.0959 | 0.1946 | 0.0364 | -0.0030 | 0.0776 | 0.0759 | 0.0728 | — | 0.0014 |
| lgbm_static | 82 | 0.5172 | 0.0879 | 0.1860 | 0.0325 | -0.0079 | 0.0726 | 0.0785 | 0.0862 | — | 0.0816 |
| xgb_core_rank_sp | 82 | 0.5118 | 0.0869 | 0.1993 | 0.0271 | -0.0128 | 0.0679 | 0.0725 | 0.0688 | — | 0.0150 |
| ens_core_lr_lgb_dnet | 82 | 0.5100 | 0.0884 | 0.1920 | 0.0253 | -0.0250 | 0.0776 | 0.0755 | 0.0806 | — | — |
| lgbm_core_sp_wf | 82 | 0.5098 | 0.0861 | 0.1743 | 0.0251 | -0.0148 | 0.0660 | 0.0842 | 0.1192 | — | 0.0054 |
| lgbm_core_incbal | 82 | 0.5095 | 0.0864 | 0.1713 | 0.0248 | -0.0153 | 0.0674 | 0.0763 | 0.0768 | — | 0.0014 |
| xgb_ext_sp | 82 | 0.5094 | 0.0821 | 0.1983 | 0.0247 | -0.0154 | 0.0656 | 0.0765 | 0.0843 | — | 0.0109 |

---

## 7. Independent Temporal Evaluation — 2014 Fresh Cohort (`fresh_2014`, Native 300 m)

### 7.1 Wildfire — All Eligible (`n=178`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_core_sp | 178 | 0.6418 | 0.2515 | 0.2975 | 0.0934 | 0.0685 | 0.1168 | 0.1740 | 0.0765 | -0.2278 | 0.1388 |
| unet_ext_sp | 178 | 0.6278 | 0.2422 | 0.2811 | 0.0793 | 0.0532 | 0.1043 | 0.1743 | 0.0756 | -0.2044 | 0.0598 |
| ens_core_lr_lgb_dnet | 178 | 0.5941 | 0.2285 | 0.2469 | 0.0456 | 0.0222 | 0.0685 | 0.1746 | 0.0762 | -0.1069 | — |
| ens_ext_lr_xgb_dnet | 178 | 0.5911 | 0.2289 | 0.2457 | 0.0426 | 0.0202 | 0.0639 | 0.1741 | 0.0725 | -0.1063 | — |
| dilated_net_ext_sp | 178 | 0.5888 | 0.2257 | 0.2351 | 0.0403 | 0.0146 | 0.0654 | 0.1764 | 0.0808 | -0.1195 | 0.0598 |
| dilated_net_core_sp | 178 | 0.5858 | 0.2258 | 0.2346 | 0.0373 | 0.0109 | 0.0628 | 0.1750 | 0.0796 | -0.1124 | 0.1388 |
| logistic_static | 178 | 0.5787 | 0.2183 | 0.2399 | 0.0303 | 0.0124 | 0.0481 | 0.1777 | 0.0861 | -0.0768 | 0.5433 |
| logistic_ext_sp | 178 | 0.5776 | 0.2177 | 0.2486 | 0.0291 | 0.0095 | 0.0481 | 0.1727 | 0.0628 | -0.0649 | 0.0598 |
| logistic_ext_incbal | 178 | 0.5765 | 0.2176 | 0.2431 | 0.0281 | 0.0095 | 0.0460 | 0.1710 | 0.0478 | -0.0652 | 0.0223 |
| logistic_core_incbal | 178 | 0.5762 | 0.2181 | 0.2341 | 0.0278 | 0.0091 | 0.0467 | 0.1729 | 0.0657 | -0.0683 | 0.1747 |
| logistic_core_exp | 178 | 0.5755 | 0.2180 | 0.2467 | 0.0271 | 0.0079 | 0.0464 | 0.1730 | 0.0576 | -0.0684 | 0.1747 |
| logistic_core_sp | 178 | 0.5749 | 0.2161 | 0.2387 | 0.0265 | 0.0064 | 0.0463 | 0.1753 | 0.0764 | -0.0638 | 0.1388 |
| lgbm_ext_pu | 178 | 0.5726 | 0.2138 | 0.2430 | 0.0241 | 0.0047 | 0.0438 | 0.1760 | 0.0726 | -0.0746 | 0.0598 |
| lgbm_core_exp | 178 | 0.5653 | 0.2178 | 0.2398 | 0.0169 | -0.0052 | 0.0384 | 0.1770 | 0.0773 | -0.0751 | 0.1747 |
| lgbm_core_sp_wf | 178 | 0.5646 | 0.2069 | 0.2242 | 0.0161 | -0.0055 | 0.0373 | 0.1748 | 0.0619 | -0.0755 | 0.7097 |
| lgbm_ext_sp | 178 | 0.5617 | 0.2081 | 0.2285 | 0.0133 | -0.0082 | 0.0339 | 0.1768 | 0.0756 | -0.0740 | 0.0598 |
| lgbm_core_sp | 178 | 0.5612 | 0.2073 | 0.2230 | 0.0128 | -0.0091 | 0.0338 | 0.1762 | 0.0739 | -0.0708 | 0.1388 |
| xgb_core_sp | 178 | 0.5605 | 0.2066 | 0.2215 | 0.0121 | -0.0092 | 0.0329 | 0.1767 | 0.0759 | -0.0657 | 0.1388 |
| lgbm_static | 178 | 0.5601 | 0.2097 | 0.2264 | 0.0117 | -0.0106 | 0.0330 | 0.1772 | 0.0804 | -0.0544 | 0.5433 |
| lgbm_ext_incbal | 178 | 0.5597 | 0.2092 | 0.2290 | 0.0113 | -0.0098 | 0.0319 | 0.1752 | 0.0725 | -0.0742 | 0.0223 |

### 7.2 Wildfire — Strictly Untouched (`excl. 71 Phase 5 REACT IDs`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_core_sp | 116 | 0.6487 | 0.2890 | 0.2975 | 0.0966 | 0.0687 | 0.1247 | 0.1933 | 0.0812 | — | 0.2210 |
| unet_ext_sp | 116 | 0.6315 | 0.2790 | 0.2870 | 0.0794 | 0.0489 | 0.1098 | 0.1926 | 0.0768 | — | 0.0926 |
| ens_ext_lr_xgb_dnet | 116 | 0.6064 | 0.2664 | 0.2743 | 0.0543 | 0.0277 | 0.0802 | 0.1929 | 0.0796 | — | — |
| dilated_net_ext_sp | 116 | 0.6026 | 0.2624 | 0.2608 | 0.0505 | 0.0197 | 0.0800 | 0.1950 | 0.0886 | — | 0.0926 |
| ens_core_lr_lgb_dnet | 116 | 0.6023 | 0.2662 | 0.2589 | 0.0502 | 0.0208 | 0.0786 | 0.1945 | 0.0876 | — | — |
| dilated_net_core_sp | 116 | 0.5959 | 0.2627 | 0.2412 | 0.0438 | 0.0107 | 0.0759 | 0.1945 | 0.0897 | — | 0.2210 |
| logistic_core_exp | 116 | 0.5890 | 0.2521 | 0.2732 | 0.0369 | 0.0139 | 0.0602 | 0.1920 | 0.0699 | — | 0.2488 |
| logistic_core_incbal | 116 | 0.5872 | 0.2520 | 0.2511 | 0.0351 | 0.0121 | 0.0580 | 0.1931 | 0.0814 | — | 0.2488 |
| logistic_ext_incbal | 116 | 0.5868 | 0.2506 | 0.2623 | 0.0347 | 0.0123 | 0.0572 | 0.1894 | 0.0532 | — | 0.0358 |
| logistic_ext_sp | 116 | 0.5855 | 0.2504 | 0.2678 | 0.0334 | 0.0089 | 0.0583 | 0.1913 | 0.0683 | — | 0.0926 |
| logistic_core_sp | 116 | 0.5850 | 0.2489 | 0.2564 | 0.0329 | 0.0089 | 0.0580 | 0.1957 | 0.0906 | — | 0.2210 |
| logistic_static | 116 | 0.5840 | 0.2521 | 0.2517 | 0.0319 | 0.0096 | 0.0538 | 0.1978 | 0.0965 | — | 0.7803 |

### 7.3 Wildfire — Unseen Landscapes (`edge_gap >= 20 km` from 2019 train, `n=95`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_core_sp | 95 | 0.6346 | 0.2598 | 0.2718 | 0.0875 | 0.0553 | 0.1182 | 0.1689 | 0.0706 | — | 0.1377 |
| unet_ext_sp | 95 | 0.6220 | 0.2547 | 0.2782 | 0.0749 | 0.0386 | 0.1098 | 0.1711 | 0.0731 | — | 0.0811 |
| ens_core_lr_lgb_dnet | 95 | 0.6080 | 0.2448 | 0.2663 | 0.0608 | 0.0293 | 0.0920 | 0.1710 | 0.0762 | — | — |
| dilated_net_core_sp | 95 | 0.6026 | 0.2380 | 0.2490 | 0.0555 | 0.0198 | 0.0901 | 0.1712 | 0.0755 | — | 0.1377 |
| dilated_net_ext_sp | 95 | 0.5887 | 0.2366 | 0.2288 | 0.0416 | 0.0085 | 0.0738 | 0.1734 | 0.0780 | — | 0.0811 |
| ens_ext_lr_xgb_dnet | 95 | 0.5876 | 0.2382 | 0.2347 | 0.0405 | 0.0111 | 0.0690 | 0.1714 | 0.0672 | — | — |
| lgbm_ext_pu | 95 | 0.5815 | 0.2313 | 0.2533 | 0.0344 | 0.0080 | 0.0605 | 0.1727 | 0.0691 | — | 0.0811 |
| lgbm_core_exp | 95 | 0.5768 | 0.2337 | 0.2534 | 0.0297 | -0.0015 | 0.0601 | 0.1737 | 0.0694 | — | 0.1652 |
| logistic_static | 95 | 0.5766 | 0.2311 | 0.2320 | 0.0295 | 0.0051 | 0.0542 | 0.1733 | 0.0778 | — | 0.6490 |
| logistic_ext_sp | 95 | 0.5754 | 0.2294 | 0.2397 | 0.0283 | 0.0005 | 0.0563 | 0.1707 | 0.0629 | — | 0.0811 |
| logistic_core_sp | 95 | 0.5747 | 0.2294 | 0.2326 | 0.0275 | -0.0013 | 0.0563 | 0.1719 | 0.0797 | — | 0.1377 |
| logistic_core_exp | 95 | 0.5740 | 0.2292 | 0.2368 | 0.0269 | -0.0009 | 0.0548 | 0.1699 | 0.0471 | — | 0.1652 |

### 7.4 Prescribed Fire Transfer (`n=58`)
| model | n_incidents | inc_auc | inc_ap | inc_cap20 | d_auc | d_auc_lo | d_auc_hi | pooled_brier | pooled_ece10 | corr_dist_center | ood_ge15_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unet_ext_sp | 58 | 0.6575 | 0.1592 | 0.3325 | 0.1154 | 0.0615 | 0.1701 | 0.0625 | 0.0427 | — | 0.0049 |
| unet_core_sp | 58 | 0.6390 | 0.1509 | 0.3295 | 0.0969 | 0.0400 | 0.1523 | 0.0617 | 0.0468 | — | 0.0032 |
| ens_core_lr_lgb_dnet | 58 | 0.6129 | 0.1475 | 0.2921 | 0.0708 | 0.0226 | 0.1193 | 0.0608 | 0.0500 | — | — |
| dilated_net_core_sp | 58 | 0.6112 | 0.1442 | 0.2901 | 0.0692 | 0.0129 | 0.1248 | 0.0608 | 0.0425 | — | 0.0032 |
| ens_ext_lr_xgb_dnet | 58 | 0.6047 | 0.1385 | 0.2783 | 0.0626 | 0.0095 | 0.1151 | 0.0616 | 0.0481 | — | — |
| xgb_core_sp | 58 | 0.5972 | 0.1342 | 0.3223 | 0.0551 | 0.0103 | 0.1005 | 0.0616 | 0.0522 | — | 0.0032 |
| lgbm_ext_sp | 58 | 0.5972 | 0.1380 | 0.2982 | 0.0551 | 0.0087 | 0.1022 | 0.0617 | 0.0528 | — | 0.0049 |
| dilated_net_ext_sp | 58 | 0.5963 | 0.1292 | 0.2564 | 0.0542 | -0.0041 | 0.1120 | 0.0627 | 0.0428 | — | 0.0049 |
| lgbm_core_sp | 58 | 0.5948 | 0.1278 | 0.3120 | 0.0527 | 0.0078 | 0.0967 | 0.0617 | 0.0543 | — | 0.0032 |
| xgb_ext_sp | 58 | 0.5875 | 0.1277 | 0.3012 | 0.0454 | -0.0015 | 0.0918 | 0.0615 | 0.0499 | — | 0.0049 |
| lgbm_static | 58 | 0.5753 | 0.1354 | 0.2864 | 0.0332 | -0.0150 | 0.0816 | 0.0606 | 0.0357 | — | 0.0357 |
| lgbm_ext_incbal | 58 | 0.5737 | 0.1182 | 0.2496 | 0.0317 | -0.0124 | 0.0770 | 0.0598 | 0.0367 | — | 0.0049 |

![Model comparison forest plot across 2019 CV, 2023 dev, and 2014 fresh](figures/fig2_model_comparison_forest.png)

---

## 8. Cross-Resolution Evaluation — Canonical `64 × 64 @ 100 m` Phase 3/5.2 Windows (2023 Dev)

| cohort | model | n_tiles | inc_auc | inc_ap | inc_cap20 | pooled_brier | pooled_ece10 | d_auc | d_auc_lo | d_auc_hi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wildfire_only | within_grid_rank_v1 | 167 | 0.5238 | 0.3159 | 0.2025 | — | — | — | — | — |
| wildfire_only | rothermel_ros_head | 167 | 0.4962 | 0.3023 | 0.1903 | — | — | -0.0276 | -0.0498 | -0.0049 |
| wildfire_only | logistic_core_sp | 167 | 0.5477 | 0.3266 | 0.2101 | 0.2208 | 0.1435 | 0.0240 | 0.0026 | 0.0451 |
| wildfire_only | lgbm_core_sp_wf | 167 | 0.5814 | 0.3480 | 0.2490 | 0.2114 | 0.1106 | 0.0576 | 0.0308 | 0.0856 |
| wildfire_only | xgb_core_sp | 167 | 0.5670 | 0.3376 | 0.2330 | 0.2156 | 0.1285 | 0.0433 | 0.0179 | 0.0707 |
| wildfire_only | dilated_net_core_sp | 167 | 0.5909 | 0.3590 | 0.2417 | 0.2147 | 0.1324 | 0.0671 | 0.0377 | 0.0987 |
| wildfire_only | unet_core_sp | 167 | 0.5825 | 0.3455 | 0.2413 | 0.2157 | 0.1364 | 0.0587 | 0.0338 | 0.0857 |
| prescribed_only | within_grid_rank_v1 | 81 | 0.4624 | 0.1297 | 0.1558 | — | — | — | — | — |
| prescribed_only | rothermel_ros_head | 81 | 0.5104 | 0.1403 | 0.1969 | — | — | 0.0480 | 0.0128 | 0.0844 |
| prescribed_only | logistic_core_sp | 81 | 0.5028 | 0.1452 | 0.1929 | 0.1137 | 0.0290 | 0.0404 | -0.0009 | 0.0820 |
| prescribed_only | lgbm_core_sp_wf | 81 | 0.5138 | 0.1494 | 0.1858 | 0.1184 | 0.0726 | 0.0514 | 0.0105 | 0.0919 |
| prescribed_only | xgb_core_sp | 81 | 0.5004 | 0.1468 | 0.1904 | 0.1145 | 0.0435 | 0.0380 | -0.0059 | 0.0841 |
| prescribed_only | dilated_net_core_sp | 81 | 0.5206 | 0.1576 | 0.2016 | 0.1125 | 0.0368 | 0.0582 | 0.0044 | 0.1113 |
| prescribed_only | unet_core_sp | 81 | 0.5266 | 0.1603 | 0.2140 | 0.1161 | 0.0478 | 0.0642 | 0.0226 | 0.1057 |

---

## 9. Equal-Exposure Rings, Geographic Transfer, Subgroups & CNN Boundary Audit

### 9.1 Leave-Macro-Region-Out (LMRO) Transfer (2019 CONUS)
| macro_region | n_wf_incidents | base_rank_auc | rothermel_auc | lgbm_core_sp_auc | lgbm_core_sp_d_auc | lgbm_core_sp_d_lo | lgbm_core_sp_d_hi | lgbm_ext_pu_auc | lgbm_ext_pu_d_auc | lgbm_ext_pu_d_lo | lgbm_ext_pu_d_hi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| california | 20 | 0.5411 | 0.5343 | 0.5445 | 0.0034 | -0.0841 | 0.0921 | 0.5447 | 0.0036 | -0.0803 | 0.0921 |
| east_other | 10 | 0.4532 | 0.5357 | 0.4754 | 0.0222 | -0.1214 | 0.1588 | 0.5310 | 0.0778 | -0.0556 | 0.1943 |
| great_basin | 17 | 0.5012 | 0.4289 | 0.5781 | 0.0769 | 0.0129 | 0.1537 | 0.5872 | 0.0860 | 0.0240 | 0.1619 |
| northern_rockies | 20 | 0.6121 | 0.4746 | 0.6273 | 0.0152 | -0.0675 | 0.0997 | 0.6357 | 0.0236 | -0.0566 | 0.0974 |
| pacific_nw | 12 | 0.4839 | 0.3940 | 0.5822 | 0.0983 | -0.0029 | 0.1978 | 0.5661 | 0.0822 | -0.0224 | 0.1831 |
| plains_south | 19 | 0.5285 | 0.4886 | 0.4681 | -0.0604 | -0.1371 | 0.0058 | 0.4669 | -0.0616 | -0.1328 | 0.0024 |
| rockies_sw | 5 | 0.4644 | 0.4065 | 0.5698 | 0.1054 | -0.0410 | 0.2184 | 0.5753 | 0.1109 | 0.0006 | 0.2212 |
| southwest | 54 | 0.5216 | 0.5059 | 0.5684 | 0.0468 | 0.0035 | 0.0874 | 0.5641 | 0.0425 | 0.0054 | 0.0793 |

### 9.2 Spatial CNN Crop/Shift-Invariance & Boundary Audit (2023 Cubes)
```json
{
  "dilated_net_core_sp": {
    "crop_vs_full_interior_corr": 0.9583025167420409,
    "crop_vs_full_interior_mae": 0.2554878563930591,
    "corr_dist_center_full": -0.15946520427855526,
    "corr_dist_center_interior_ge6px": -0.12034238943169225
  },
  "dilated_net_ext_sp": {
    "crop_vs_full_interior_corr": 0.9568817016916447,
    "crop_vs_full_interior_mae": 0.2686250393589338,
    "corr_dist_center_full": -0.14928910494105835,
    "corr_dist_center_interior_ge6px": -0.13090361991582827
  },
  "unet_core_sp": {
    "crop_vs_full_interior_corr": 0.8691901807677156,
    "crop_vs_full_interior_mae": 0.1666902412349979,
    "corr_dist_center_full": -0.2561512557817979,
    "corr_dist_center_interior_ge6px": -0.21459379221907957
  },
  "unet_ext_sp": {
    "crop_vs_full_interior_corr": 0.9514377320280596,
    "crop_vs_full_interior_mae": 0.1386103395993511,
    "corr_dist_center_full": -0.20993664008499602,
    "corr_dist_center_interior_ge6px": -0.21549346584905546
  }
}
```

![Equal-exposure rings and leave-macro-region-out geographic transfer](figures/fig3_exposure_rings_and_geo.png)

### 9.3 Subgroup Breakdown — 2023 Dev WF (`unet_core_sp` vs `within_grid_rank_v1`)
| cohort | dimension | group | model | n_incidents | prev | inc_auc | inc_ap | inc_cap20 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dev_2023 | macro_region | california | within_grid_rank_v1 | 22 | 0.2461 | 0.5753 | 0.2713 | 0.2662 |
| dev_2023 | macro_region | california | unet_core_sp | 22 | 0.2461 | 0.6684 | 0.3400 | 0.3318 |
| dev_2023 | macro_region | east_other | within_grid_rank_v1 | 8 | 0.1978 | 0.5127 | 0.1864 | 0.1472 |
| dev_2023 | macro_region | east_other | unet_core_sp | 8 | 0.1978 | 0.6032 | 0.2262 | 0.2544 |
| dev_2023 | macro_region | great_basin | within_grid_rank_v1 | 2 | 0.1817 | 0.6152 | 0.2790 | 0.2967 |
| dev_2023 | macro_region | great_basin | unet_core_sp | 2 | 0.1817 | 0.7553 | 0.3190 | 0.3869 |
| dev_2023 | macro_region | northern_rockies | within_grid_rank_v1 | 20 | 0.2371 | 0.5305 | 0.2476 | 0.2350 |
| dev_2023 | macro_region | northern_rockies | unet_core_sp | 20 | 0.2371 | 0.6519 | 0.3294 | 0.3077 |
| dev_2023 | macro_region | pacific_nw | within_grid_rank_v1 | 26 | 0.1916 | 0.5058 | 0.1744 | 0.1836 |
| dev_2023 | macro_region | pacific_nw | unet_core_sp | 26 | 0.1916 | 0.5588 | 0.1984 | 0.1966 |
| dev_2023 | macro_region | plains_south | within_grid_rank_v1 | 33 | 0.1165 | 0.5413 | 0.1383 | 0.2069 |
| dev_2023 | macro_region | plains_south | unet_core_sp | 33 | 0.1165 | 0.5642 | 0.1414 | 0.2201 |
| dev_2023 | macro_region | rockies_sw | within_grid_rank_v1 | 10 | 0.0760 | 0.5256 | 0.1133 | 0.1620 |
| dev_2023 | macro_region | rockies_sw | unet_core_sp | 10 | 0.0760 | 0.7075 | 0.1870 | 0.3465 |
| dev_2023 | macro_region | southwest | within_grid_rank_v1 | 45 | 0.1860 | 0.5311 | 0.1797 | 0.1911 |
| dev_2023 | macro_region | southwest | unet_core_sp | 45 | 0.1860 | 0.6354 | 0.2840 | 0.3231 |
| dev_2023 | fuel_group | GR | within_grid_rank_v1 | 57 | 0.1767 | 0.5367 | 0.1763 | 0.2087 |
| dev_2023 | fuel_group | GR | unet_core_sp | 57 | 0.1767 | 0.5879 | 0.2054 | 0.2487 |
| dev_2023 | fuel_group | GS | within_grid_rank_v1 | 29 | 0.1424 | 0.5248 | 0.1353 | 0.1801 |
| dev_2023 | fuel_group | GS | unet_core_sp | 29 | 0.1424 | 0.6394 | 0.2380 | 0.3219 |
| dev_2023 | fuel_group | SH | within_grid_rank_v1 | 7 | 0.1041 | 0.6435 | 0.1736 | 0.2758 |
| dev_2023 | fuel_group | SH | unet_core_sp | 7 | 0.1041 | 0.6239 | 0.1902 | 0.2687 |
| dev_2023 | fuel_group | TL | within_grid_rank_v1 | 26 | 0.1890 | 0.4980 | 0.1801 | 0.1602 |
| dev_2023 | fuel_group | TL | unet_core_sp | 26 | 0.1890 | 0.6246 | 0.2543 | 0.2676 |
| dev_2023 | fuel_group | TU | within_grid_rank_v1 | 47 | 0.2332 | 0.5426 | 0.2429 | 0.2326 |
| dev_2023 | fuel_group | TU | unet_core_sp | 47 | 0.2332 | 0.6433 | 0.3072 | 0.3041 |
| dev_2023 | season | Fall | within_grid_rank_v1 | 17 | 0.1574 | 0.5278 | 0.2011 | 0.1870 |
| dev_2023 | season | Fall | unet_core_sp | 17 | 0.1574 | 0.6439 | 0.2609 | 0.2926 |
| dev_2023 | season | Spring | within_grid_rank_v1 | 27 | 0.1755 | 0.5251 | 0.1471 | 0.1976 |
| dev_2023 | season | Spring | unet_core_sp | 27 | 0.1755 | 0.6037 | 0.1691 | 0.2420 |
| dev_2023 | season | Summer | within_grid_rank_v1 | 121 | 0.1969 | 0.5350 | 0.1938 | 0.2053 |
| dev_2023 | season | Summer | unet_core_sp | 121 | 0.1969 | 0.6184 | 0.2614 | 0.2855 |
| dev_2023 | season | Winter | within_grid_rank_v1 | 1 | 0.0224 | 0.8752 | 0.4560 | 0.7941 |
| dev_2023 | season | Winter | unet_core_sp | 1 | 0.0224 | 0.8256 | 0.3601 | 0.5882 |

### 9.4 Subgroup Breakdown — 2014 Fresh WF (`unet_core_sp` vs `within_grid_rank_v1`)
| cohort | dimension | group | model | n_incidents | prev | inc_auc | inc_ap | inc_cap20 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fresh_2014 | macro_region | california | within_grid_rank_v1 | 29 | 0.3113 | 0.5315 | 0.2582 | 0.2102 |
| fresh_2014 | macro_region | california | unet_core_sp | 29 | 0.3113 | 0.6405 | 0.3026 | 0.2474 |
| fresh_2014 | macro_region | east_other | within_grid_rank_v1 | 15 | 0.0659 | 0.5359 | 0.1107 | 0.2013 |
| fresh_2014 | macro_region | east_other | unet_core_sp | 15 | 0.0659 | 0.6268 | 0.1191 | 0.3362 |
| fresh_2014 | macro_region | great_basin | within_grid_rank_v1 | 11 | 0.1371 | 0.5835 | 0.1447 | 0.2122 |
| fresh_2014 | macro_region | great_basin | unet_core_sp | 11 | 0.1371 | 0.7094 | 0.2230 | 0.3704 |
| fresh_2014 | macro_region | northern_rockies | within_grid_rank_v1 | 18 | 0.1999 | 0.5582 | 0.2150 | 0.2562 |
| fresh_2014 | macro_region | northern_rockies | unet_core_sp | 18 | 0.1999 | 0.5904 | 0.2293 | 0.2843 |
| fresh_2014 | macro_region | pacific_nw | within_grid_rank_v1 | 54 | 0.2482 | 0.5480 | 0.2376 | 0.2095 |
| fresh_2014 | macro_region | pacific_nw | unet_core_sp | 54 | 0.2482 | 0.6289 | 0.2716 | 0.2851 |
| fresh_2014 | macro_region | plains_south | within_grid_rank_v1 | 23 | 0.0834 | 0.5641 | 0.1162 | 0.2053 |
| fresh_2014 | macro_region | plains_south | unet_core_sp | 23 | 0.0834 | 0.6419 | 0.1662 | 0.3016 |
| fresh_2014 | macro_region | southwest | within_grid_rank_v1 | 28 | 0.2097 | 0.5407 | 0.2078 | 0.1950 |
| fresh_2014 | macro_region | southwest | unet_core_sp | 28 | 0.2097 | 0.6826 | 0.3263 | 0.3288 |
| fresh_2014 | fuel_group | GR | within_grid_rank_v1 | 58 | 0.1944 | 0.5371 | 0.1538 | 0.1876 |
| fresh_2014 | fuel_group | GR | unet_core_sp | 58 | 0.1944 | 0.6236 | 0.2085 | 0.3115 |
| fresh_2014 | fuel_group | GS | within_grid_rank_v1 | 45 | 0.2250 | 0.5479 | 0.1921 | 0.2142 |
| fresh_2014 | fuel_group | GS | unet_core_sp | 45 | 0.2250 | 0.6392 | 0.2200 | 0.2810 |
| fresh_2014 | fuel_group | SH | within_grid_rank_v1 | 8 | 0.1500 | 0.6703 | 0.1926 | 0.3125 |
| fresh_2014 | fuel_group | SH | unet_core_sp | 8 | 0.1500 | 0.7180 | 0.2467 | 0.3679 |
| fresh_2014 | fuel_group | TL | within_grid_rank_v1 | 40 | 0.2343 | 0.5374 | 0.2292 | 0.2134 |
| fresh_2014 | fuel_group | TL | unet_core_sp | 40 | 0.2343 | 0.6506 | 0.3126 | 0.2928 |
| fresh_2014 | fuel_group | TU | within_grid_rank_v1 | 27 | 0.2907 | 0.5539 | 0.2836 | 0.2221 |
| fresh_2014 | fuel_group | TU | unet_core_sp | 27 | 0.2907 | 0.6497 | 0.3073 | 0.2806 |
| fresh_2014 | season | Fall | within_grid_rank_v1 | 10 | 0.2522 | 0.4934 | 0.1856 | 0.1418 |
| fresh_2014 | season | Fall | unet_core_sp | 10 | 0.2522 | 0.6334 | 0.2353 | 0.2152 |
| fresh_2014 | season | Spring | within_grid_rank_v1 | 40 | 0.1413 | 0.5301 | 0.1226 | 0.1746 |
| fresh_2014 | season | Spring | unet_core_sp | 40 | 0.1413 | 0.6332 | 0.1789 | 0.3016 |
| fresh_2014 | season | Summer | within_grid_rank_v1 | 126 | 0.2410 | 0.5616 | 0.2308 | 0.2308 |
| fresh_2014 | season | Summer | unet_core_sp | 126 | 0.2410 | 0.6449 | 0.2776 | 0.3001 |
| fresh_2014 | season | Winter | within_grid_rank_v1 | 2 | 0.0429 | 0.3627 | 0.0476 | 0.0390 |
| fresh_2014 | season | Winter | unet_core_sp | 2 | 0.0429 | 0.6653 | 0.1420 | 0.4558 |

---

## 10. Feature-Group Ablations

| experiment | kind | n_features | wf_inc_auc | wf_inc_ap | wf_cap20 | wf_exp1200_auc | delta_auc_vs_full |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EXT_SPATIAL_FULL | full | 66 | 0.5585 | 0.1715 | 0.2130 | 0.5529 | 0.0000 |
| drop_topo | logo | 60 | 0.5617 | 0.1751 | 0.2157 | 0.5459 | 0.0032 |
| drop_fuel | logo | 49 | 0.5609 | 0.1711 | 0.2115 | 0.5552 | 0.0023 |
| drop_canopy | logo | 64 | 0.5582 | 0.1726 | 0.2161 | 0.5504 | -0.0004 |
| drop_moisture | logo | 59 | 0.5582 | 0.1673 | 0.2202 | 0.5534 | -0.0003 |
| drop_weather | logo | 62 | 0.5616 | 0.1736 | 0.2316 | 0.5554 | 0.0030 |
| drop_physics | logo | 61 | 0.5610 | 0.1747 | 0.2166 | 0.5534 | 0.0025 |
| drop_context | logo | 59 | 0.5510 | 0.1683 | 0.2266 | 0.5650 | -0.0075 |
| drop_subgrid_fuel | logo | 54 | 0.5524 | 0.1717 | 0.2143 | 0.5459 | -0.0062 |
| drop_subgrid_structure | logo | 60 | 0.5582 | 0.1722 | 0.2108 | 0.5553 | -0.0003 |
| add_topo | forward | 6 | 0.5320 | 0.1514 | 0.2079 | 0.5472 | -0.0266 |
| add_fuel | forward | 23 | 0.5386 | 0.1603 | 0.2210 | 0.5353 | -0.0199 |
| add_canopy | forward | 25 | 0.5449 | 0.1572 | 0.2098 | 0.5434 | -0.0137 |
| add_moisture | forward | 32 | 0.5419 | 0.1646 | 0.2165 | 0.5514 | -0.0166 |
| add_weather | forward | 36 | 0.5384 | 0.1647 | 0.2117 | 0.5521 | -0.0201 |
| add_physics | forward | 41 | 0.5454 | 0.1660 | 0.2161 | 0.5547 | -0.0131 |
| add_context | forward | 48 | 0.5528 | 0.1708 | 0.2105 | 0.5463 | -0.0058 |
| add_subgrid_fuel | forward | 60 | 0.5582 | 0.1722 | 0.2108 | 0.5553 | -0.0003 |
| add_subgrid_structure | forward | 66 | 0.5585 | 0.1715 | 0.2130 | 0.5529 | 0.0000 |

![Feature-group ablations](figures/fig4_ablations.png)

---

## 11. Probability Calibration, Explainability (TreeSHAP) & Unbiased Case Studies

![Reliability diagrams](figures/fig5_calibration_reliability.png)

### Top 16 TreeSHAP Drivers (`lgbm_core_sp_wf`, 2023 Dev WF, `n=4,000` sampled cells)
| feature | mean_abs_shap |
| --- | --- |
| canopy_nb_r1 | 0.3120 |
| fine_load_nb_r2 | 0.2199 |
| slope_nb_r1 | 0.1353 |
| wind_u_east | 0.0970 |
| elevation_m | 0.0865 |
| canopy_cover_pct | 0.0750 |
| wind_v_north | 0.0718 |
| dead_fm_1h_pct | 0.0710 |
| dead_fm_10h_pct | 0.0676 |
| dead_fm_100h_pct | 0.0675 |
| live_to_dead_ratio | 0.0565 |
| m1_over_mx | 0.0554 |
| mx_dead_nb_r1 | 0.0516 |
| fine_load_nb_r1 | 0.0497 |
| wind_midflame_ms | 0.0413 |
| wind_speed_ms | 0.0370 |

![SHAP explainability](figures/fig6_shap_explainability.png)

### Unbiased Percentile-Selected Case Studies (`p90 win / p50 median / p10 failure`)
```json
[
  {
    "label": "p90_win",
    "event_id": "AZ3384911150820230722",
    "n_pos": 132,
    "base_auc": 0.589975458813487,
    "model_auc": 0.902838241570636,
    "delta_auc": 0.31286278275714896
  },
  {
    "label": "p50_median",
    "event_id": "CA4177812304120230815",
    "n_pos": 251,
    "base_auc": 0.434775986596872,
    "model_auc": 0.5238121958844701,
    "delta_auc": 0.08903620928759814
  },
  {
    "label": "p10_failure",
    "event_id": "TX3391609926420230811",
    "n_pos": 14,
    "base_auc": 0.5857905439755974,
    "model_auc": 0.4500508388408744,
    "delta_auc": -0.135739705134723
  }
]
```

![Unbiased case study maps](figures/fig7_case_studies.png)

---

## 12. Release Packaging, CPU Benchmarks & Integration Compatibility

- **Frozen Phase 6 integration preserved untouched:** `releases/fireline_phase6_integration.zip` SHA-256 = `50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8`
- **Frozen Phase 5.2 model archive preserved untouched:** `releases/phase52_v4.zip` SHA-256 = `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`
- **Experimental Phase 6.1 release:** `releases/phase61_prevent_v1.zip` (`2,432,906` bytes, SHA-256 `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d`)
- **Default PREVENT unchanged:** `within_grid_rank_v1` (`ignition_probability = None`).
- **JSON integration example:** `integration/mocks/phase61/prevent_unet_core_sp_example.json`.
- **CONTAIN assessment:** Improved susceptibility rankings could serve as a tie-breaker/prior for preventive pre-positioning or value-weighted containment buffers in a future phase; **CONTAIN was intentionally NOT modified in Phase 6.1.**

### CPU Offline Latency & Memory Verification (Extracted Release, `64 × 64 @ 100 m`)
```json
{
  "within_grid_rank_v1": {
    "latency_ms_median": 5.36
  },
  "unet_core_sp": {
    "load_ms": 1599.65,
    "latency_ms_median": 29.0,
    "latency_ms_p95": 30.31,
    "peak_py_kb": 8625.1,
    "deterministic": true,
    "valid_cells": 4051,
    "ood_flagged_cells": 0,
    "mean_conditional_score": 0.1618
  },
  "dilated_net_core_sp": {
    "load_ms": 3.32,
    "latency_ms_median": 26.88,
    "latency_ms_p95": 27.52,
    "peak_py_kb": 8623.0,
    "deterministic": true,
    "valid_cells": 4051,
    "ood_flagged_cells": 0,
    "mean_conditional_score": 0.1192
  },
  "lgbm_core_sp_wf": {
    "load_ms": 196.64,
    "latency_ms_median": 26.13,
    "latency_ms_p95": 26.35,
    "peak_py_kb": 4795.1,
    "deterministic": true,
    "valid_cells": 4051,
    "ood_flagged_cells": 0,
    "mean_conditional_score": 0.1942
  },
  "logistic_core_sp": {
    "load_ms": 0.41,
    "latency_ms_median": 21.22,
    "latency_ms_p95": 29.89,
    "peak_py_kb": 8612.6,
    "deterministic": true,
    "valid_cells": 4051,
    "ood_flagged_cells": 0,
    "mean_conditional_score": 0.1338
  }
}
```

---

## 13. Regression Suite & Git History

- **`pytest -q`:** **`204 passed in 35s`** (`195` existing Phase 6 + `9` new Phase 6.1 tests; 0 failed, 0 skipped).

```text
9dce9fa feat(prevent): add Phase 6.1 methodology, features, eval and pipeline scripts
3602c6a docs(phase6): publish offline readiness verdict and complete developer handover evidence
99af996 docs(qa): assemble independently reviewable contracts, timings and verification records
e3f8ae4 build(release): ship standalone integration kit and verify installed replay without dataset caches
1a8a9f3 docs(integration): map FastAPI and React contracts and verify the worker startup example
587d332 test(integration): cover concurrency, optional heads, replay and geographic alignment across 195 tests
2994bf5 feat(contracts): publish verified v1 payloads, offline scenarios and paired CPU benchmarks
4710896 feat(simulation): coordinate matched episodes with replay, agent control and map layers
5bec6cf feat(integration): verify frozen CPU release and expose validated issue-time model interfaces
4aad08d docs(phase52): publish final research findings and frozen integration verdict
afbb6be docs(research): assemble self-contained evidence with regression and archive checks
bb9ee46 test(research): replay archived forecasts and policy comparisons and document inference
```

---

## 14. Remaining Limitations, Final Verdict & Future Recommendations

### Final Verdict: **`CONDITIONAL GO`**
Suitable for **controlled, opt-in integration** as an experimental learned PREVENT option (`phase61_prevent_v1`), **NOT** as an unconditional replacement for `within_grid_rank_v1` and **NOT** as an unconditional ignition-probability estimator.

### Conditions & Future Work
1. Preserve `ignition_probability = None` until a complete presence/absence ignition-registry dataset covering non-fire days/locations is acquired and validated.
2. Add **multi-year PyroStack development training** (2015–2018, 2020–2022 once storage allows) to expand rare-region and `plains_south` representation.
3. Investigate **dynamic issue-time atmospheric + multi-scale physics-informed spatial losses** (keeping strict crop-invariance checks) and **regional recalibration** to reduce base-rate drift across years and exposure rings.
4. Only consider a single locked **2024 evaluation** after explicit owner authorization and frozen selection protocol update.
