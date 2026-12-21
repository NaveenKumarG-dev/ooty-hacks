# Model Card — Phase 5 Experimental Refinements (`phase5_v2`)

**Default Production Recommendation:** **Retain `phase3_v1` as the default REACT model.** `phase5_v2` is shipped as an additive, opt-in experimental bundle (`releases/phase5_v2.zip`) because it trades away growth IoU (`0.180 → 0.149`) in exchange for higher cumulative IoU and lower false growth.

---

## 1. REACT Spatial & Soft-Gate Variants (`artifacts/models/phase5_v2/`)

- **Selected v2 candidate (`spatial.json`):** **`expanded_fusion`** (`69,613` parameters, 28 channels with learned physics fusion offset, soft-gate exponent `power = 1.5`, threshold `0.24`, Platt cal `[1.1064, 0.0980]`, trained on RTX 4050 in `57.22 s`, peak GPU `541.9 MB`, peak RAM `2,271.6 MB`).
- **2023 Native-Grid Validation (`wildfire_only`, `178` incidents, `reports/phase_5/spatial_scores.csv` & `paired.csv`):**

| Model | Power | Thr | IoU | Growth IoU | False Growth | Pixel AP | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`gated` (`phase3_v1` default)** | binary | `0.20` | `0.485` | **`0.180`** | `0.544` | `0.418` | `0.080` |
| `current_bce` | `1.5` | `0.12` | `0.511` | `0.178` | `0.607` | `0.494` | `0.083` |
| `current_fusion` | `1.5` | `0.12` | `0.477` | **`0.188`** | `0.686` | `0.462` | `0.082` |
| `expanded_bce` | `1.5` | `0.16` | `0.521` | `0.168` | `0.611` | `0.489` | `0.081` |
| `expanded_dice` | `1.5` | `0.16` | `0.517` | `0.169` | `0.659` | `0.464` | `0.081` |
| `expanded_boundary` | `1.5` | `0.16` | `0.523` | `0.171` | `0.685` | `0.482` | `0.080` |
| `expanded_focal` | `1.5` | `0.20` | **`0.558`** | `0.131` | **`0.301`** | `0.470` | `0.081` |
| `expanded_fixed` | `1.5` | `0.16` | `0.502` | `0.183` | `0.753` | `0.443` | `0.080` |
| `expanded_hard` | `0.0` | `0.20` | `0.546` | `0.063` | `0.130` | `0.326` | `0.085` |
| **`expanded_fusion` (`phase5_v2`)** | `1.5` | `0.24` | `0.556` | `0.149` | `0.328` | `0.478` | **`0.080`** |
| `hazard` *(temporal study)* | `1.5` | `0.16` | `0.545` | `0.137` | `0.297` | `0.436` | `0.081` |

- **Paired Bootstrap Effect (`expanded_fusion − gated`, `B = 5,000`, seed `2026`):**
  - Cumulative IoU: **`+0.0713`** `[+0.0461, +0.0979]`
  - False growth: **`−0.2161`** `[-0.3229, -0.1094]` (`54.4% → 32.8%`)
  - Pixel AP: **`+0.0594`** `[+0.0331, +0.0873]`
  - Growth IoU: **`−0.0314`** `[-0.0502, -0.0135]` (`0.180 → 0.149`)
  - Brier: `+0.00004` `[-0.0040, +0.0037]` (null change)
- **Negative Finding — Temporal `hazard` Model:** Conditional 12 h hazard pooled via product of survival did **not** improve growth IoU (`0.137` vs `expanded_bce` `0.168`, `Δ = −0.0313`, CI `[−0.0454, −0.0179]`) or pixel AP (`0.436` vs `0.489`, `Δ = −0.0527`).

---

## 2. Oregon Recorded-Start Study Models (`odf.json`, `odf.txt`, `odf.ubj`)

- **Target:** `odf_recorded_estimated_start` (probability of ≥ 1 recorded estimated ODF start in a 40 km circle-day; **NOT** general `ignition_probability`).
- **Selected:** `lightgbm` (monotone Platt slope verified `a > 0`; raises `ValueError("Ranking reversal")` if violated).
- **Holdout Results (`reports/phase_5/odf_scores.csv`):**

| Split | Model | `n` | Prev | PR-AUC | ROC-AUC | Brier | ECE | Prec | Rec | False Alarms |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `temporal` | `season` | 11,688 | 0.072 | 0.161 | 0.764 | 0.063 | 0.005 | 0.169 | 0.553 | 2,279 |
| `temporal` | `logistic` | 11,688 | 0.072 | 0.211 | 0.809 | 0.061 | 0.005 | 0.220 | 0.540 | 1,608 |
| `temporal` | **`lightgbm`** | 11,688 | 0.072 | **`0.231`** | 0.817 | 0.060 | `0.003` | 0.214 | **`0.604`** | 1,870 |
| `temporal` | `xgboost` | 11,688 | 0.072 | 0.229 | **`0.817`** | **`0.060`** | **`0.002`** | **`0.241`** | 0.523 | **`1,389`** |
| `geographic` | `season` | 2,922 | 0.124 | 0.273 | 0.778 | 0.101 | 0.049 | 0.290 | 0.550 | 487 |
| `geographic` | `logistic` | 2,922 | 0.124 | **`0.434`** | 0.846 | 0.095 | **`0.051`** | 0.410 | 0.536 | 279 |
| `geographic` | **`lightgbm`** | 2,922 | 0.124 | `0.419` | **`0.849`** | **`0.095`** | `0.054` | 0.399 | **`0.616`** | 336 |
| `geographic` | `xgboost` | 2,922 | 0.124 | 0.429 | 0.848 | 0.095 | `0.055` | **`0.466`** | 0.470 | **`195`** |

- **Known Limitation:** Geographic transfer degraded LightGBM calibration error from **`0.0031` → `0.0539`** (`~17×` worse) due to regional prevalence shift (`medford = 23.2%` vs `pendleton = 1.6%` vs `train = 6.4%`). Sparse upper probability bins are unstable (`reports/phase_5/ignition.png`).

---

## 3. Physics Engine Recalibration Verdict

- `iso` and `grouped` Rothermel selected `scale = 1.0` (identical to frozen Phase 2.1).
- `aniso` selected `scale = 0.65`, raising cumulative IoU (`+0.0401`) and cutting false growth (`−19.3 pp`) while lowering growth IoU (`−0.0328`). **Frozen Phase 2.1 engines are retained unchanged.**
