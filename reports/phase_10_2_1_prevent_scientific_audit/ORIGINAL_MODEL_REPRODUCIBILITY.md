# Phase 10.2.1 — Original PREVENT v2.2 Reproducibility & Statistical Audit

**Status:** `[VERIFIED]` by direct execution of frozen `D:\Pyro Gaurd` Stage 1 v2.2 artifacts in read-only mode (no retraining, no writes to `D:\Pyro Gaurd`, zero `d:\ooty-hacks` 2024 holdout access).  
**Note on `2024` dates inside `prevent_v2_2`:** `D:\Pyro Gaurd`'s Indian FIRMS `validation.parquet` covers `2024-01-01`–`2024-12-20` (completely separate from `d:\ooty-hacks`'s locked CONUS PyroStack 2024 holdout). In our reproduction below, we evaluated **only** `test_*`, `cal_*`, and `nilgiris_*` splits (zero evaluation on `validation.parquet`).

---

## 1. Exact Metric Reproduction vs Published v2.2 Claims

### 1.1 Stage 1A v2.2 (Conditional Sustained-Fire Susceptibility)

| Split | `n` (pos) | Repro ROC-AUC | Reported | Repro PR-AUC | Repro Brier | Repro Log-Loss | Max \|Δ\| |
|---|---:|---:|---:|---:|---:|---:|---:|
| `test_temporal_v21` (2026) | `606` (`364`) | **`0.8900`** | `0.8900` | `0.9174` | `0.1298` | `0.4141` | **`0.0000`** |
| `test_geo` (unseen blocks) | `570` (`372`) | **`0.8801`** | `0.8801` | `0.9123` | `0.1295` | `0.4143` | **`0.0000`** |
| `test_spatiotemporal_locked` | `175` (`122`) | **`0.8531`** | `0.8531` | `0.9128` | `0.1380` | `0.4302` | **`0.0000`** |
| `nilgiris_eval_v21` | `80` (`20`) | **`0.7008`** | `0.7008` | `0.4791` | `0.1775` | `0.5424` | **`0.0000`** |
| `nilgiris_fresh_locked_v22` | `120` (`32`) | **`0.6594`** | `0.6594` | `0.3863` | `0.1944` | `0.5728` | **`0.0000`** |

### 1.2 Stage 1B v2.2 (96 h Observed Initiation Proxy)

| Cohort | `n` (pos) | Repro AUC | Repro PR-AUC | Repro Brier | Repro BSS | Reported BSS | Max \|Δ\| |
|---|---:|---:|---:|---:|---:|---:|---:|
| `cal_case_cohort_2025` (HT) | `2,126` (`849`) | **`0.9015`** | `0.28520` | `0.007277` | **`+0.14064`** | `+0.14064` | `3e-6` |
| `test_case_cohort_2026` (HT) | `2,049` (`804`) | **`0.8737`** | `0.27618` | `0.013029` | **`+0.12003`** | `+0.12003` | `3e-6` |
| `cal_uniform_2025` (unif.) | `1,288` (`11`) | `0.8239` | `0.04249` | `0.008403` | `+0.00765` | `+0.00765` | `1e-6` |
| `test_uniform_2026` (unif.) | `1,264` (`19`) | **`0.7783`** | `0.04176` | `0.014725` | **`+0.00544`** | `+0.00544` | **`0.0`** |
| `test_weighted_2026_v21` *(audit)* | `652` (`186`) | `0.8219` | `0.03761` | `0.010502` | `+0.00121` | `+0.00121` | `4e-6` |
| **`nilgiris_fresh_locked_v22`** | `280` (`120`) | **`0.6701`** | `0.58029` | `0.319528` | **`−0.30474`** | `−0.30474` | `1e-6` |

*(Tiny `1e-6`–`4e-6` diffs reflect `np.round(..., 6)` inside `predict_components()` before scoring in the original report.)*

### 1.3 Combined Stage 1 v2.2 (`P(S=1, I_det=1 | X)`)

| Cohort | `n` valid (pos) | Chain Rule AUC / PR / BSS | Reg-Cal AUC / PR / BSS | Exact Match? |
|---|---:|---|---|---|
| `cal_case_cohort_2025` (HT) | `2,126` (`555`) | `0.9357 / 0.35114 / +0.14833` | `0.9357 / 0.35115 / +0.17831` | **EXACT (`0.0`)** |
| `test_case_cohort_2026` (HT) | `2,049` (`465`) | **`0.9254 / 0.32808 / +0.12106`** | **`0.9254 / 0.32808 / +0.14970`** | **EXACT (`0.0`)** |
| `cal_uniform_2025` (unif.) | `1,288` (`4`) | `0.9862 / 0.14922 / +0.03730` | `0.9862 / 0.14922 / +0.04365` | **EXACT (`0.0`)** |
| `test_uniform_2026` (unif.) | `1,264` (`6`) | **`0.8212 / 0.03337 / +0.00860`** | `0.8213 / 0.03337 / +0.00560` | **EXACT (`0.0`)** |
| `test_weighted_2026_v21` *(buggy HT)* | `652` (`95`) | `0.9041 / 0.15026 / −7.24492` | `0.9041 / 0.15026 / −15.62225` | **EXACT (`0.0`)** |
| **`nilgiris_fresh_locked_v22`** | `280` (`32`) | **`0.6794 / 0.22307 / −0.02589`** | **`0.6794 / 0.22307 / −0.02589`** | **EXACT (`0.0`)** |

---

## 2. Independent Resolution of the "Murphy Brier Decomposition Discrepancy" (`[VERIFIED]`)

`D:\Pyro Gaurd\FIRELINE_HACKATHON_QUALIFICATION_AUDIT.md` flagged an "18.5% mismatch" (`brier = 0.005876` vs `bs_reconstructed = 0.006962`) in `combined_stage1_v22_report.json` and hypothesized a weighted-vs-unweighted binning bug.

**Our independent mathematical verification proves that hypothesis was wrong — there is NO weight-dropping bug (`sum_bin_weights = 1.0`, `sum_bin_n = 2,126`).** Instead, `brier_decomposition()` omits the exact **within-bin variance/covariance term (`WBV`)** required when applying Murphy (1973) to **continuous** forecasts (Stephenson, Coelho & Jolliffe 2008; Siegert 2017):

$$\text{BS} = \text{REL} - \text{RES} + \text{UNC} + \underbrace{\sum_{k=1}^K \sum_{i \in B_k} w_i (p_i - \bar{p}_k)(p_i + \bar{p}_k - 2 y_i)}_{\text{WBV (omitted)}}$$

| Case | `BS_actual` | `REL` | `RES` | `UNC` | `REL − RES + UNC` | **`WBV`** | Check (`sum`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `cal_cc25` Comb RegCal | `0.005876` | `0.000037` | `0.000227` | `0.007151` | `0.006962` | **`−0.001086`** | **`0.005876` ✓** |
| `cal_cc25` Stage 1B | `0.007277` | `0.000043` | `0.000258` | `0.008467` | `0.008253` | **`−0.000976`** | **`0.007277` ✓** |
| `test_cc26` Comb RegCal | `0.010266` | `0.000226` | `0.000621` | `0.012073` | `0.011678` | **`−0.001412`** | **`0.010266` ✓** |
| `test_cc26` Stage 1B | `0.013029` | `0.000189` | `0.000563` | `0.014806` | `0.014431` | **`−0.001402`** | **`0.013029` ✓** |

*Why is `WBV` so large (`~18%` of BS)?* Because in `cal_cc25`, HT-weighting concentrates **`775` of `2,126` rows** (`36.5%` of all rows, almost ALL positives!) into **one single top weight-quantile bin (`bin 7`, `w_sum = 0.1255`)**, collapsing continuous tail probabilities together and severely **underestimating true Resolution (`RES`)**. The reported `brier` and `brier_skill_score` values themselves are **100% correct**!

---

## 3. Data Leakage & Calibration Caveats Verified (`[VERIFIED]`)

1. **Zero ID/event overlap** verified across all `10` checked split pairs (`sample_id_ov = 0`, `event_id_ov = 0`).
2. **Spatial independence:** `train × test_geo` = **`0`** overlapping `spatial_block_id`; `train × test_spatiotemporal_locked` = **`0`**. By contrast, `test_temporal_v21` (`601`), `test_case_cohort_2026` (`538`), and `test_uniform_2026` (`420`) are **temporal** holdouts sharing spatial blocks with `train`!
3. **Schema defect in `nilgiris_fresh_locked_v22.parquet`:** `151` columns (missing `spatial_block_id`) vs `192`/`221` elsewhere.
4. **Whole-archive thermal-anomaly classification caveat:** `classified_observations.parquet` agricultural/industrial tags come from a frozen whole-archive classifier lacking first-publication timestamps; true point-in-time historical label availability cannot be proven retrospectively.
5. **Under-confidence in operational tails:** `test_case_cohort_2026` exhibits `calibration_slope = 1.44–2.35` across regional Stage 1B and `1.26–3.31` on Combined (e.g., Central India `top_decile_mean_pred = 0.371` vs observed `1.000`!).
6. **Severe Nilgiris weakness (`Mudumalai/Ooty` region!):**
   - Stage 1A v2.2 recovered from v2.1's `0.5178 → 0.6594` (`ECE = 0.0920`), **but** national seasonal harmonics *reduced* ranking vs uncalibrated raw national GBDT (`0.7227`).
   - **Stage 1B v2.2 FAILED calibration on fresh Nilgiris (`BSS = -0.3047`, `AUC = 0.6701`), losing decisively to a single physical index (`FWI-72h` baseline `AUC = 0.8272`)!** That is a critical finding because **Mudumalai and Ooty lie directly inside the Nilgiris region!**

---

## 4. Cross-Environment Compatibility Check (`py -3.11` vs `Pyro Gaurd .venv`)

| Library | `d:\ooty-hacks` (`py -3.11`) | `D:\Pyro Gaurd\.venv` (`py 3.12`) | Impact |
|---|---|---|---|
| Python | `3.11.9` | `3.12.10` | Pickle protocol compatible |
| NumPy / Pandas / SciPy | `2.4.4 / 3.0.1 / 1.17.0` | `2.5.5 / 3.1.2 / 1.18.1` | Minor skew |
| **`scikit-learn`** | **`1.8.0`** | **`1.10.0`** | **Emits dozens of `InconsistentVersionWarning` on unpickle!** |
| LightGBM | `4.7.0` | `4.7.0` | Exact match |
| **`xgboost`** | **`3.2.0`** | **`3.4.1`** | Minor skew (prefer `.ubj` native export!) |
| `joblib` | `1.5.3` | `1.6.0` | Works with warnings |
| PyTorch / Rasterio | `2.5.1+cu121 / 1.4.4` | `2.14.1+cu126 / 1.5.2` | Not needed for Stage 1 v2.2 GBDTs |

- **Empirical inference check (first 3 rows of `nilgiris_fresh_locked_v22.parquet`):**
  - `py -3.11`: `[0.405834, 0.01114, 0.006708, MODERATE]`, `[0.375408, 0.007445, 0.00415, LOW]`, `[0.275112, 0.009068, 0.003705, LOW]`
  - `pg_venv`: `[0.405834, 0.01114, 0.006708, MODERATE]`, `[0.375408, 0.007445, 0.00415, LOW]`, `[0.275112, 0.009068, 0.003705, LOW]`
  - **Exact 6-decimal match**, **but** relying on cross-version `sklearn 1.10 → 1.8` pickles in production is fragile and **must** be replaced by native booster exports (`.txt`/`.ubj` + JSON calibrators) or environment pinning if integrated.

---

## 5. CFFDRS Reference Verification (`[VERIFIED]`)
Executed `fireline_dataset.processing.fire_weather.validate_fwi_reference()` directly against Van Wagner & Pickett (1985) 48-day sequential benchmark (`lat=40°N`, init `85/6/15`):
- **`passed_reference: True`**
- `max_abs_error`: `FFMC 0.1058`, `DMC 0.0489`, `DC 0.0489`, `ISI 0.2067`, `BUI 0.0494`, `FWI 0.2395` (all within 0.1-input rounding tolerance).
- `missing_propagation_verified: True` (missing precip stops forward stepping with NaNs instead of carrying stale state).
