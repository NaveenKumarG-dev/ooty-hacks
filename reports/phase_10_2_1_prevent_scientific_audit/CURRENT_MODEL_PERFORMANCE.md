# Phase 10.2.1 — Current PREVENT Model Performance & Reproducibility

**Status:** `[VERIFIED]` — Re-computed directly from eligible historical datasets (`2014` & `2023` CONUS PyroStack; **ZERO locked 2024 holdout access**).  
**Critical Notice:** None of the metrics below evaluate India (Mudumalai/Nilgiris). All historical evaluations of `within_grid_rank_v1` in `d:\ooty-hacks` measure **within-incident relative ranking of post-issue burned cells inside CONUS PyroStack fire-event cubes**.

---

## 1. Frozen Release Integrity Check (`[VERIFIED]`)

| Release Archive | Expected SHA-256 Prefix | Verification |
|---|---|---|
| `releases/phase3_v1.zip` | `5ef7eb4b232168fa…` | **EXACT MATCH (`True`)** |
| `releases/phase52_v4.zip` | `5ac62ca1887bb03b…` | **EXACT MATCH (`True`)** |
| `releases/phase61_prevent_v1.zip` | `d34ed9740b7d7cd…` | **EXACT MATCH (`True`)** |
| `releases/fireline_phase6_integration.zip` | `50d53f0f25c70fc9…` | **EXACT MATCH (`True`)** |

---

## 2. Direct Raw-Cube Reproduction (`artifacts/prevent_p61/cubes_2014/`, `[VERIFIED]`)

We independently executed `fireline.predictive.prevent.environmental_vulnerability()` directly on all **399** eligible 2014 CONUS PyroStack cubes (strictly asserting `"2024" not in filename`):

- **Scorable cubes with `≥10` valid post-issue unburned cells and both classes:** **`244 / 399`**
- **Max absolute deviation vs stored `base_within_grid_rank_v1`:** **`0.000004`** (float32 rounding only — exact algorithmic reproduction!)
- **Mean within-incident metrics (`n=244`, all fire types):**

| Scorer | Mean ROC-AUC | Mean PR-AUC | Top-20% Burn Capture | Assessment |
|---|---:|---:|---:|---|
| **`within_grid_rank_v1`** | **`0.5458`** | **`0.1723`** | **`0.2078`** | Barely above random (`0.500` / `0.200`) |
| `slope_only` (single feature!) | **`0.5593`** | — | — | **Outperforms** 6-factor `within_grid_rank_v1` |
| `neg_dist_to_t0` *(geometry control)* | `0.8125` | — | — | Proximity to initial fire |
| **`neg_dist_to_center` *(leakage control)*** | **`0.9278`** | — | — | Severe outcome-box centering bias |

---

## 3. Summary of Verified Historical Benchmarks (CONUS PyroStack Only)

### 3.1 Phase 8.1 — Strict Spatio-Temporal Independent 2014 Cohort (`D20_strict_indep_20km`, `n=48` Wildfires)
Source: [`reports/phase_8_1/prevent_summary.csv`](file:///d:/ooty-hacks/reports/phase_8_1/prevent_summary.csv) (`exposure_new_48h` native 300 m, `window100_new_48h` 64×64 @ 100 m; **≥ 20.49 km** EPSG:5070 gap from all 2019 & 2023 incidents; **zero Brier/ECE/ignition metrics because `ignition_probability = null`**):

| Ranker / Control | Native 300 m AUC | 300 m AP | 300 m Top-20% | 300 m Spearman ρ | 100 m Window AUC | 100 m Top-20% |
|---|---:|---:|---:|---:|---:|---:|
| `ctrl_dist_to_center` *(box artifact)* | **`0.9260`** | `0.5734` | `0.7997` | `0.3952` | `0.7761` | `0.5488` |
| `ctrl_dist_to_init_fire` *(spread)* | `0.8826` | `0.4593` | `0.7114` | `0.3234` | `0.7941` | `0.5784` |
| `slope_only` | **`0.5824`** | **`0.1393`** | **`0.2455`** | **`0.0588`** | `0.5472` | `0.2343` |
| **`within_grid_rank_v1`** | **`0.5443`** | **`0.1368`** | **`0.1946`** | **`0.0552`** | **`0.5685`** | **`0.2350`** |
| `dryness_only` | `0.5217` | `0.1267` | `0.1594` | `0.0261` | `0.5641` | `0.1870` |
| `rothermel_ir` | `0.5128` | `0.1239` | `0.1865` | `0.0170` | `0.5420` | `0.2019` |
| `fine_load_only` | `0.5071` | `0.1209` | `0.1635` | `0.0152` | `0.5226` | `0.1834` |
| `rothermel_ros_head` | `0.4965` | `0.1255` | `0.1689` | `0.0111` | `0.5247` | `0.1898` |
| `wind_waf_only` | `0.4921` | `0.1261` | `0.1814` | `0.0072` | `0.5029` | `0.1659` |
| `ctrl_random_perm` *(chance)* | `0.5177` | `0.1185` | `0.2230` | `0.0043` | `0.4986` | `0.1975` |

*Same pattern on full 2014 `A_temporal_all_ok` (`n=162` native 300 m WF; `n=159` 100 m WF):* `within_grid_rank_v1` `0.5456` vs `slope_only` `0.5679` (300 m), and `0.5495` vs `slope_only` `0.5581` (100 m).

### 3.2 Phase 6.1 — Comparison vs Quarantined Learned Models (CONUS Active-Fire Cubes Only)
*(Warning: NOT comparable to Pyro Guard Indian FIRMS metrics! Same-cohort comparisons ONLY.)*

| Cohort / Task | `within_grid_rank_v1` | `lgbm_core_sp_wf` | `dilated_net_core_sp` | `unet_core_sp` | `unet_ext_sp` |
|---|---:|---:|---:|---:|---:|
| **2023 Dev WF, 300 m (`n=166`)** | `0.5347` | `0.5731` | `0.5753` | `0.6198` | **`0.6350`** |
| **2014 Fresh WF, 300 m (`n=178`)** | `0.5484` | `0.5646` | `0.5858` | **`0.6418`** | `0.6278` |
| **2014 Untouched WF, 300 m (`n=116`)** | `0.5521` | — | `0.5959` | **`0.6487`** | `0.6315` |
| **2023 Canonical `64×64 @ 100 m` WF (`n=167`)** | `0.5238` | `0.5814` | **`0.5909`** | `0.5825` | *N/A* |
| **2023 Canonical `64×64 @ 100 m` RX (`n=81`)** | `0.4624` | `0.5138` | `0.5206` | **`0.5266`** | *N/A* |

*(Phase 6.1 verification confirmed `max |Δ| = 0.0` reproduction of saved 2023/2014/100 m evaluations, but flagged residual crop/padding sensitivity, geometry controls `0.915–0.916`, and non-independent geography in 2014/2023 vs 2019.)*

---

## 4. Investigation of Previously Identified Geographical Crop Bias (`[VERIFIED]`)

Two **distinct** crop biases affect current PREVENT and Phase 6.1:

### 4.1 Outcome-Derived Bounding-Box Centering Bias (PyroStack Evaluation Cubes)
From [`reports/phase_6_1/bias_centering_2019.csv`](file:///d:/ooty-hacks/reports/phase_6_1/bias_centering_2019.csv) (`2019` train pool):
- Post-issue burn rate collapses from **`70.01%`** near cube center (`dist_center_norm ∈ [0.0, 0.1]`, `n=4,411`) to **`14.85%`** at `[0.4, 0.5]`, **`0.16%`** at `[0.8, 0.9]`, and **`0.000%`** in corners (`[0.9, 1.0]`, `n=12,987`).
- From [`bias_exposure_decay_2019.csv`](file:///d:/ooty-hacks/reports/phase_6_1/bias_exposure_decay_2019.csv): post-issue burn rate decays from **`38.26%`** within `(0, 300] m` of `t0` to **`7.85%`** at `(3600, 4800] m` (rising slightly past `4.8 km` only because large long-duration megafires generate those distant bins!).
- **Caught triangulation leak:** Incident-centered trees (`incident_center=True`) jumped artificially from `AUC 0.5416` to **`0.6418–0.6602`** (`corr(pred, dist_center) = −0.349`) by splitting on IEEE-754 float32 residuals (`±1e-7`) of spatially constant 9 km features (`rh_pct`, `vpd_kpa`, `doy_cos`) and smooth RTMA zero-crossings.
- **Residual spatial CNN crop sensitivity:** Even after removing explicit coordinates and centering, Phase 6.1 verification measured `0.016–0.029` mean probability MAE on same-cell crops/offsets and `corr_dist_center = −0.20` to `−0.23` on U-Nets (`spatial GroupNorm` + pooling + padding transitions).

### 4.2 User-Selected BBOX Relativity Bias (Phase 10.2 Production India UI)
Because `within_grid_rank_v1` ranks exclusively inside the user-drawn BBOX, **every crop change re-normalizes every cell inside the polygon**, flipping up to **`74.44%`** of cells to different risk bands on the real Mudumalai raster (quantified in `PERCENTILE_CLASSIFICATION_DIAGNOSIS.md`).

---

## 5. `FireDayProxy` (UCI #547 Lagged Fire-Day Proxy) Audit
From [`reports/phase_3/prevent_scores.csv`](file:///d:/ooty-hacks/reports/phase_3/prevent_scores.csv) (`n=40` temporal, `n=40` transfer; Algeria 2012, NOT India):
- Raw ranking was decent (`logistic temporal AUC 0.888`, `lightgbm 0.892`, `xgboost 0.887`), **but** unconstrained Platt calibration on 30 rows (`73.3%` positive rate vs `37.5%` temporal test) degraded Brier on every model and learned a **negative slope (`a = -0.3315`)** on XGBoost, flipping temporal AUC from **`0.887 → 0.113`** and transfer AUC from **`0.668 → 0.332`**.
- **Verdict:** Strictly unusable as an Indian ignition probability model.

---

## 6. Reliability Assessment of Current Production `within_grid_rank_v1`

- **Internal algorithmic reproducibility:** **HIGH** (`max Δ = 4e-6`).
- **Predictive discrimination on CONUS wildfires:** **VERY WEAK** (`AUC = 0.524–0.548`, Top-20% capture `0.195–0.235`, beaten by raw `slope_only` on native 300 m).
- **Predictive validation on India:** **NONE (`0` Indian events evaluated)**.
- **Absolute danger reliability:** **ZERO** (forced ~20% quintiles regardless of weather).
- **Ignition probability reliability:** **UNAVAILABLE (`None`)**.
