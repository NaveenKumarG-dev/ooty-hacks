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
