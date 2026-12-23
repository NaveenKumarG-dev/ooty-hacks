# Phase 10.2.1 — Original PREVENT Stage 1 v2.2 Recovery Assessment (`D:\Pyro Gaurd`)

**Source Repository:** `D:\Pyro Gaurd` (inspected **strictly read-only**; branch `feature/multi-incident-validation`, HEAD `bcdca0c`, v2.2 release freeze `c8b6f84e3dff75086ff141d70e4a2e3d3f73612d` at `2026-12-17T14:25:04Z`).  
**Status:** **`RECOVERED & SHA-256 VERIFIED (18/18)`** `[VERIFIED]` — Zero missing release files.

---

## 1. Recovery Inventory Across Model Generations

All three historical PREVENT Stage 1 generations were located intact inside `D:\Pyro Gaurd`:

| Version | Bundle Paths (`D:\Pyro Gaurd\models\...`) | Total Size | Status | Recommendation |
|---|---|---:|---|---|
| **v2.0.0** (`prevent/`) | `stage1a_susceptibility_bundle.joblib`, `stage1b_ignition_bundle.joblib`, `stage1_risk_meta.joblib` | `41.86 MB` | Intact (legacy) | Do not use (`97%` NaN lookbacks in `test_weighted_2026`; Nilgiris collapse `AUC=0.6633`) |
| **v2.1.0** (`prevent_v2_1/`) | `stage1a_v21_bundle.joblib`, `stage1b_v21_bundle.joblib`, `stage1_risk_v21_meta.joblib` | `22.87 MB` | Intact (parent) | Do not use (5-feat Nilgiris adapter overfit `AUC=0.5178` on fresh; HT bug `top5=99.89%`) |
| **v2.2.0** (`prevent_v2_2/`) | `stage1a_v22_bundle.joblib` (`1.66 MB`), `stage1b_v22_bundle.joblib` (`2.28 MB`), `stage1_risk_v22_cal.joblib` (`1.04 KB`) | **`3.94 MB`** | **18/18 SHA-256 VERIFIED** | **Strongest previously verified version** |

### Exact v2.2 Release Manifest Check (`release_freeze_manifest.json`, `[VERIFIED]`)
- **Models (`3/3` exact SHA-256 match):**
  - `stage1a_v22_bundle.joblib`: `041aead5471fd2bd321185d56575e1e80855ef5540b870de647cd0f458234060` (`1,661,272 B`)
  - `stage1b_v22_bundle.joblib`: `1959b7181f86a9670069f3163d9bd08d946a94a56c733d429723b5b158aa97c3` (`2,277,695 B`)
  - `stage1_risk_v22_cal.joblib`: `069beb5cbe0fb74640ef77867be1a83e0063be5ddb0454cef44d5de75e7f79d8` (`1,041 B`)
- **Datasets (`15/15` exact SHA-256 match)** in `D:\Pyro Gaurd\dataset\processed\prevent_v2_2\` (`train.parquet` `12,295` rows through `nilgiris_fresh_locked_v22.parquet` `280` rows, total `30.98 MB`).
- **Source modules recovered intact:**
  - `src/fireline_prevent/v2_2/{stage1a_v22,stage1b_v22,combined_v22,forecast_integrity,representative_benchmark,plots_v22}.py`
  - `src/fireline_prevent/v2_1/{stage1a_v21,stage1b_v21,combined_v21,dataset_v21}.py`
  - `src/fireline_prevent/features/{environmental,fire_weather,ignition_features}.py`
  - `src/fireline_prevent/stage1_susceptibility/train.py` (`CalibratedWrapper`, `compute_physical_extinction_gate`)
  - `src/fireline_dataset/processing/fire_weather.py` (hemisphere-aware Van Wagner 1987 CFFDRS + 48-day test table)
  - `dataset/intermediate/wildfire_events.parquet` (`396,864` Indian fire clusters, `2021-01-01` → `2026-12-14`, `14.17 MB`) and `classified_observations.parquet` (`156.37 MB`).
- **Documentation & reports recovered:** `docs/prevent_v2_2/FINAL_STAGE1_V2_2_TECHNICAL_REPORT.md`, `STAGE1_V2_2_DATASET_AND_MODEL_CARDS.md`, `reports/prevent_v2_2/*.json` (`8` JSON reports + `6` PNG visualizations).
- **Missing / empty external stores (reported as blockers):** `dataset/raw/fuel/` is empty (`0` files); `dataset/cache/prevent/osm` is empty (no national road/settlement/population/lightning grids — GEE `429` quota errors documented).

---

## 2. Recovered Architecture & Exact Model Parameters (`[VERIFIED]` via `joblib.load`)

```mermaid
flowchart TD
    IN["Point / Grid Cell Features<br/>India 2021-2026 (MODIS IGBP + GFS + ERA5 + S2 + FIRMS)"] --> DQ["assess_row_data_quality()<br/>VALID / DEGRADED / INSUFFICIENT_DATA"]
    IN --> S1A["Stage 1A v2.2 (99 features)<br/>0.25 LR + 0.30 LGBM + 0.30 XGB + 0.15 HGB<br/>+ sigmoid Platt + harmonic seasonal (C=0.5)<br/>+ C1 Tukey Nilgiris Platt (C=0.1)"]
    IN --> S1B["Stage 1B v2.2 (58 features)<br/>0.40 LGBM + 0.35 XGB + 0.15 HGB + 0.10 LR<br/>+ sampled Platt + temp-shrunk cal (α=0.55, b=-3.4021)"]
    S1A --> GATE["compute_physical_extinction_gate()<br/>comb * sigmoid(dfmc/mx) * exp(-rain)"]
    GATE --> SCORE["S1A Score (0-100)<br/>for display & triage"]
    S1A --> CHAIN["Exact Chain Rule<br/>P(S=1, I_det=1 | X) = P_1B_op * P_1A_cond"]
    S1B --> CHAIN
    CHAIN --> RCAL["Regularized Logit Cal<br/>α=1.0, b=+0.39665"]
    S1B --> PRES["Ignition Pressure Subscore (32 non-wx feats)"]
    SCORE & PRES & RCAL & DQ --> CAT["Absolute RiskCategory (LOW..EXTREME / UNKNOWN)<br/>+ 2x2 Regime Classification"]
```

### 2.1 Stage 1A v2.2 — `prevent-stage1a-v2.2`
- **Target:** Conditional sustained fire given satellite-detected ignition: $P(S=1 \mid I_{\text{det},96\text{h}}=1, X)$, where `sustained_burn_obs` = `mcd64a1_burned==1 or (unique_grid_cells>=2 and total_detection_count>=3)`.
- **Input contract:** **`99` features** (`97` numeric + `land_cover` [MODIS MCD12Q1 IGBP `1..17`] + `ecoregion_group`):
  - 39 meteorological forecast & trend features (`24h/48h/72h/96h` GFS `T`, `RH`, `wind`, `precip`, `VPD`, `Td` dep, lapse-adjusted 96 h, 7-day slope/jump)
  - 27 CFFDRS & antecedent drought features (60-day ERA5 spin-up → `ffmc/dmc/dc/isi/bui/fwi` issue/72h/96h, `rainfall_7d/30d`, `consecutive_dry_days`, `era5_precip_60d`, anomalies)
  - 14 vegetation/fuel moisture features (`ndvi`, `ndmi`, `s2_evi`, seasonal anomalies, `dfmc_emc_pct`, `dfmc_ffmc_1h_pct`, `10h/100h`, `lfmc_proxy_pct`, `fuel_dryness_margin_pct`)
  - 6 fuelbed features (mapped from **MODIS IGBP** to `V12_FUEL_CATALOG`: `load`, `depth`, `sav`, `mx_dead`, `is_combustible`, `land_cover`)
  - 12 terrain/orographic features (`elevation`, `slope`, `aspect_sin/cos`, `elev_minus_gfs_m`, `upslope_wind_exposure`, `solar_aspect_exposure`, lapse-adjusted EMC/FFMC/VPD, `slope_x_vpd_lapse`, `elev_diff_km`)
  - 1 categorical `ecoregion_group`.
- **Ensemble:** `0.25 LogisticRegression L2 + 0.30 LightGBM + 0.30 XGBoost + 0.15 HistGradientBoosting` (`CalibratedWrapper`, `method="sigmoid"`).
- **Harmonic Seasonal Calibrator (`C=0.5`):** `logit_p_seas = 0.03137 + 0.89933·logit(p_nat) + 0.41621·sin(2πm/12) + 0.35959·cos(2πm/12)`.
- **Hierarchical Nilgiris Platt Shift (`C=0.1`):** `logit_p_nil = -1.3064 + 0.32949·logit_p_seas`, blended via $C^1$-smooth Tukey radial cosine taper centered at `(11.40°N, 76.75°E)` (`scale_lat=0.85, scale_lon=1.00, r_inner=0.45, r_outer=1.25`). **Both Mudumalai (`11.58, 76.57`) and Ooty (`11.41, 76.7125`) receive `w_nil = 1.0000`!**
- **Physical Extinction Gate (display score `0–100` only):** `comb * sigmoid(-(dfmc/mx - 0.72)/0.10) * exp(-max(pr96 - 15, 0)/30)`.

### 2.2 Stage 1B v2.2 — `prevent-stage1b-v2.2`
- **Target:** Marginal **satellite-detected** active-fire initiation within 96 h: $P(I_{\text{det},96\text{h}}=1 \mid X)$ (NOT unobserved ignitions below VIIRS 375 m / under cloud).
- **Input contract:** **`58` features** (`56` numeric + `land_cover` [IGBP] + `forest_macro_region`), of which **`32`** (`core_cols`) feed the unconfounded `ignition_pressure_submodel` and **`21`** require **causal `≥14d` lagged NASA FIRMS history** (`ag/ind/pwf` counts within 25 km, nearest distances, recency decays, `pers90×FFMC`, `ag×FFMC`).
- **NOTE on report-vs-artifact discrepancy caught in audit:** The v2.2 Model Card text (`STAGE1_V2_2_DATASET_AND_MODEL_CARDS.md`) writes `"0.40 LightGBM + 0.40 XGBoost + 0.20 HistGradientBoosting"`, **but the actual frozen `stage1b_v22_bundle.joblib` AND `stage1b_v22.py` contain 4 members:** **`0.40 LightGBM + 0.35 XGBoost + 0.15 HistGradientBoosting + 0.10 LogisticRegression`!**
- **Calibration:** Sampled Platt (`coef=1.273422, intercept=0.079827`) followed by **temperature-shrunk prevalence-matched operational calibration** (`alpha=0.55, intercept=-3.402101`, anchored to `cal_case_cohort_2025` weighted prevalence `0.8540%`).
- **Multi-horizon scaling:** Constant Poisson hazard $P(H) = 1 - (1 - P_{96})^{H/96}$ for $H \in \{24, 48, 72, 96\}$ h.

### 2.3 Combined Stage 1 v2.2 — `prevent-combined-v2.2`
- **Chain rule:** $P_{\text{chain}}(S=1, I_{\text{det}}=1 \mid X) = P_{\text{1B,op}}(I_{\text{det}} \mid X) \cdot P_{\text{1A,cond}}(S \mid I_{\text{det}}=1, X)$ (ungated!).
- **Regularized logit calibration:** `alpha=1.0, intercept=+0.396654` (anchored to `cal_case_cohort_2025` sustained prevalence `0.7203%`). Sampled meta-model coefs `[0.045917, 0.147082, 0.813097]`, intercept `-0.24224`.
- **Absolute operational `RiskCategory` thresholds** ([`combined_v21.py:46-66`](file:///D:/Pyro%20Gaurd/src/fireline_prevent/v2_1/combined_v21.py#L46-L66)) — **NON-PERCENTILE, fixed across all regions & dates**:
  - `EXTREME`: $P_{\text{sust}} \ge 0.035$ or ($S_{1A} \ge 75 \land P_{1B} \ge 0.045$)
  - `VERY_HIGH`: $P_{\text{sust}} \ge 0.020$ or ($S_{1A} \ge 65 \land P_{1B} \ge 0.028$)
  - `HIGH`: $P_{\text{sust}} \ge 0.010$ or ($S_{1A} \ge 60 \land P_{1B} \ge 0.015$)
  - `MODERATE`: $P_{\text{sust}} \ge 0.004$ or $S_{1A} \ge 55$ or $P_{1B} \ge 0.012$
  - `LOW`: otherwise; `UNKNOWN`: missing core weather or `is_observable_for_ignition == 0`.

---

## 3. Feature Compatibility Gap vs Phase 10.2 BBOX Pipeline (`[VERIFIED]`)

| Bucket | Stage 1A v2.2 (`99`) | Stage 1B v2.2 (`58`) | Gap / Engineering Effort |
|---|---:|---:|---|
| **A. Already present in Phase 10.2** | `5` (`elev, slope, aspect_sin/cos, ndvi*`) | `11` (`elev, slope, time/lat/lon`) | Zero |
| **B. Derivable from free zero-auth APIs** | **`85`** (60d Open-Meteo ERA5 + 96h GFS + CFFDRS + S2 B11/B02 + DEM-wx) | **`18`** (60d ERA5 + GFS + CFFDRS) | **Medium** (add archive/previous-runs/forecast + S2 B11/B02 + CFFDRS spin-up) |
| **C. Schema shift / external static layers** | **`9`** (`IGBP↔WC`, 5 fuelbed, 2 S2 seasonal anoms, `ecoregion_group`) | **`8`** (`IGBP↔WC`, 3 flags, 2 S2 anoms, `forest_macro_region`) | **Medium-High** (MODIS MCD12Q1 vs WorldCover mismatch; multi-year S2 climatology; India boundary GeoJSON) |
| **D. Requires causal FIRMS fire archive** | **`0`** | **`21`** (`ag/ind/pwf` 25 km counts, distances, recency decays, interactions) | **High** (requires bundled/updated India `wildfire_events` + `classified_observations`, `~170 MB`) |

### Coverage Inside Exact Mudumalai BBOX `[76.5407, 11.5512, 76.5993, 11.6088]`
- `train` (2021–2023): `0` rows in Mudumalai BBOX (`10` in broader Nilgiris)
- `nilgiris_dev` (2021–2024): **`6` rows** (`954` in Nilgiris)
- `nilgiris_eval_v21` (2025–2026): **`3` rows** (`509` in Nilgiris)
- `nilgiris_fresh_locked_v22` (2025–2026): `0` rows (`280` in Nilgiris)
- **Important spatial-resolution mismatch:** Stage 1A/1B v2.2 were trained on **`~1 km` (`0.009°`) point-grid samples** (coarse `~9–25 km` GFS/ERA5 weather + `500 m` MODIS land cover + `25 km` FIRMS anomaly counts). Running them directly at `100 m` BBOX cell spacing yields valid coarse terrain/NDVI modulation, **NOT** independently validated `100 m` ignition probabilities!

---

## 4. Hackathon Rules & Pre-Existing Work Compliance (`[UNVERIFIED — BLOCKER]`)

- **Observed commit timelines:**
  - `D:\Pyro Gaurd`: **`2026-12-14` → `2026-12-19`** (prior personal/team repository).
  - `d:\ooty-hacks`: **`2026-12-21` → `2026-12-23`** (hackathon repository).
- **Rules gap:** `d:\ooty-hacks/hackathon_details/` contains **only** the 12th-hour bonus mission PDF (`PS1_THE_BLACKOUT_Participant_Release.pdf`), which does **not** state the main hackathon's rules on pre-existing code, pre-trained models, or prior datasets.
- **Compliance verdict:** **Must be explicitly verified against the official Ooty Hacks 2026 main rules by the team before copying any `D:\Pyro Gaurd` trained weights, datasets, or code.** Public scientific algorithms (Van Wagner 1987 CFFDRS, Simard 1968 EMC, KBDI) and public live datasets (Open-Meteo, Copernicus DEM, ESA WorldCover, NASA FIRMS) are generally permissible with attribution; pre-trained proprietary weights from `2026-12-14–18` require organizer confirmation and full disclosure.
