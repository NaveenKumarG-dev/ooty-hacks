# FIRELINE — Consolidated Scientific Results

**Release Candidate:** `release/phase-10.6.3-final-verification` (`23bf740`)

Every metric below lists its exact value, definition, dataset/scenario, evaluation split, model version, experiment conditions, source report, and limitations. Unrelated metrics (e.g., `20 m` active-fire detection IoU vs. `300 m` 48 h spread IoU vs. synthetic `CAL01` ROC-AUC) are **never** compared directly.

---

## 1. Dataset Quality Audit (Phase 1)

- **Source Report:** [`reports/phase_1/data_quality_report.md`](../phase_1/data_quality_report.md)
- **PyroStack (`1,184` incidents, `30,672` GeoTIFFs, `11.44 GB`):** `0` corrupt files; `1,184/1,184` decode as `EPSG:5070` after `configure_proj_env()`; `100% NaN` in RTMA high-res weather for all **`119` Alaska incidents** (flagged via `conus_weather_ready = 750`); ERA5-Land sentinel anomalies (e.g., `t2m = -6060.89`) and LANDFIRE `-10000` sentinels masked via physical range checks; `45.3%` (`536/1,184`) are Prescribed Fires (`63.8%` in 2024); `1` sub-box mismatch (`AZ3338011031820240727`).
- **BurnMD (`616` shapefiles, `243` unique incidents, `1.11 GB`):** `0` read failures; `125` missing `.prj` sidecars; `270` invalid geometries; `37` overlaps with PyroStack 2019 isolated strictly inside `train`.
- **Limitation:** Resolution gap vs. `100 m` / `10 min` solver (`FEDS` `300 m` / `12 h`, `RTMA` `600 m` / `1 h`, `ERA5` `9 km`).

---

## 2. Physics-Based Spread Benchmark & Hybrid Model Evaluation (`phase3_v1`, Dev Val)

- **Source Reports:** [`docs/model_card_react.md`](../../docs/model_card_react.md), [`reports/phase_5_2/PHASE_5_2_CONSOLIDATED_REPORT.md`](../phase_5_2/PHASE_5_2_CONSOLIDATED_REPORT.md)
- **Split & Conditions:** **Development validation** — PyroStack 2023 `wildfire_only` (`178` incidents, `634` window-leads, native `300 m` projection, `issue_persistence`, `h=12..48 h`). Trained/selected solely on 2019 3-fold spatial CV (`174` incidents).

| Model | Total IoU | Growth IoU | False Growth | MAE (km²) | Bias (km²) | Dir Err (°) | Pixel AP | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `persistence` *(baseline)* | `0.581` | `0.000` | `0.000` | `3.061` | `-3.061` | — | `0.126` | `0.098` |
| `iso` (physics) | `0.524` | `0.210` | `0.828` | `2.615` | `-0.881` | `83.1` | `0.266` | `0.117` |
| `aniso` (physics) | `0.496` | **`0.213`** | `0.938` | `2.773` | `-0.357` | `78.8` | `0.263` | `0.126` |
| `roth` (physics) | `0.501` | `0.161` | `0.712` | `3.322` | `-0.262` | `77.3` | `0.222` | `0.135` |
| **`gated`** (`logistic + guided_net`) | `0.485` | `0.180` | **`0.544`** | `2.977` | **`+0.093`** | `77.7` | **`0.418`** | **`0.080`** |
| `gated_ca` (`logistic + aniso`) | `0.528` | `0.186` | `0.517` | `2.694` | `-0.742` | `80.1` | `0.245` | `0.118` |

- **Metric definitions:** IoU = intersection/union; Growth IoU = free-domain IoU on growing rows (`n=145`); False Growth = any free pixel predicted on stationary rows (`n=64`); Brier = mean squared probability error on free support (`n=177`).
- **Key trade-off & limitation:** `gated` cuts false growth by **`-39.3 pp`** (`93.8% → 54.4%`, paired 95% CI `[-50.9, -27.3]`) and improves AP/Brier over `aniso`, at the cost of `-0.034` growth IoU (`0.213 → 0.180`). Note that 2023 was repeatedly inspected across development phases; treat as **development validation**, not blind test accuracy.

---

## 3. Independent 2014 Evaluation (`D20` Strict Holdout Cohort)

- **Source Report:** [`reports/phase_8_1/JUDGE_SUMMARY_1PAGE.md`](../phase_8_1/JUDGE_SUMMARY_1PAGE.md)
- **Split & Conditions:** **Strictly independent evaluation** — `releases/phase52_v4.zip` (zero retraining) on `2014` `D20` wildfires (**`53` wildfires, `≥ 20.49 km` verified edge-to-edge gap from every 2019 & 2023 incident**; native `300 m`).

| Module | Metric | Result | Comparison vs. Baseline |
|---|---|---:|---|
| REACT (`gated`) | Pixel AP | **`0.494`** | `+0.166` `[+0.134, +0.199]` vs `aniso` (`0.328`) |
| REACT (`gated`) | Pixel Brier (↓ better) | **`0.123`** | `-0.049` `[-0.067, -0.034]` vs `aniso` (`0.172`) |
| REACT (`gated`) | False-growth / Dir err | `0.674` / `69.9°` | vs `aniso` (`1.000` / `76.7°`) |
| REACT (`gated_ca`) | Cumulative IoU | `0.579` | `+0.023` `[+0.007, +0.041]` vs `aniso` (`0.557`) |
| Growth Gate (`logistic`) | Event ROC-AUC / AP | **`0.839` / `0.968`** | Strong on Western WF (`prev=0.854`) |
| Physics (`aniso` vs `roth`) | Cumul. / Growth IoU | `0.557` / `0.243` | `+0.053` / `+0.060` (CIs exclude 0) |
| PREVENT (`within_grid_rank_v1`) | `300 m` / `100 m` AUC | `0.544` / `0.569` | Negative control `ctrl_dist_to_center` = **`0.926`** |
| CONTAIN (`both`, `n=24`, 12 h) | Area saved vs `none` | `0.093 km²` (`4.8%`) | 95% CI `[2.9%, 7.0%]`; strict containment `0/24` |

- **Limitations:** `logistic` fails on `D20` prescribed fires (`AUC = 0.363`); `gated` lags `aniso` on humid Eastern fires (`0.387` vs `0.519`).

---

## 4. SegFormer Extraction & Numerical-Equivalence Verification

- **Source Reports:** [`reports/phase_10_3_5/MODEL_EXTRACTION_VERIFICATION.md`](../phase_10_3_5/MODEL_EXTRACTION_VERIFICATION.md), [`DETECTION_MODEL_CARD.md`](../phase_10_3_5/DETECTION_MODEL_CARD.md)
- **Source-reported evaluation (unchanged from `D:\Pyro Gaurd`, Aug 2020 global scenes):**
  - Validation (`5` scenes, `2,305` patches): Fire IoU **`0.6774`**, F1 **`0.8077`**, Precision `0.8647`, Recall `0.7577`, PR-AUC `0.8518`.
  - Locked test (`5` scenes, `2,330` patches): Fire IoU **`0.7361`**, F1 **`0.8480`**, Precision `0.8129`, Recall `0.8862`, PR-AUC `0.9009`.
- **Extraction equivalence (`transformers 5.27.1 ↔ 5.5.4`, `208/208` keys, CPU, `weights_only=True`):**
  - `neg_clean` (`256×256`): `Δp = 0.0`, exact mask (`0/0 px`).
  - `fire_small` (`256×256`, 2 GT px): `max |Δp| = 1.36e-12`, exact mask (`0/0 px` — documents 1–2 px small-fire recall limit).
  - `fire_large` (`256×256`, 41 GT px): `max |Δp| = 1.19e-7`, exact mask (`46/46 px`, `3/3` regions).
  - `india_tiled_12km` (`600×600` tiled): `max |Δp| = 4.17e-7`, exact mask (`433/433 px`, `16/16` regions).
- **Disclosure:** Extraction equivalence confirms faithful porting only — **not** new out-of-sample accuracy.

---

## 5. Kelly Fire Demonstration Replay (Curated — NOT Independent Validation)

- **Source Reports:** [`reports/phase_10_3_7/SATELLITE_RGB_VISUALIZATION_REPORT.md`](../phase_10_3_7/SATELLITE_RGB_VISUALIZATION_REPORT.md), [`reports/phase_10_4/PHASE_10_4_CONSOLIDATED_REPORT.md`](../phase_10_4/PHASE_10_4_CONSOLIDATED_REPORT.md)
- **Scenario:** `S2B_10TDM_20230815_0_L2A`, BBOX `[-123.8840, 41.8290, -123.8070, 41.8870]`. Detection model unexposed; spread hybrid model classifies Kelly Fire as `val_2023_wildfire`.
- **Satellite Detection (authentic zero-baseline `rad=zbo1`, live CPU inference):**
  - `2023-08-15` (default): **`34 px (1.36 ha)`**, `3` regions, `0.0%` local SCL cloud, `100.0%` observable (`108 ms`).
  - `2023-08-18`: `100.0%` local SCL cloud → **`insufficient_usable_imagery`** (rejected cleanly).
  - `2023-08-23`: `141 px (5.64 ha)`, `14` regions, `12.53%` cloud.
  - `2023-08-25`: `no_fire_detected` (`56.40%` cloud obstruction warning).
  - `2023-08-28`: `insufficient_usable_imagery` (`92.15%` cloud).
  - `2023-08-30`: `613 px (24.52 ha)`, `46` regions, `0.86%` cloud.
- **48 h Spread Forecast (Day 0 seed `0.07 km²`, `issue_persistence`):**
  - `logistic+guided_net` (`phase3_v1`): **`0.07 → 2.24 (+12h) → 2.86 (+24h) → 3.60 (+36h) → 4.62 km² (+48h)`**.
  - Physics comparators (`+48h`): `anisotropic_ca` `3.22 km²`, `isotropic_ca` `1.93 km²`, `rothermel_travel_time` `1.63 km²`.
- **Matched 12 h Containment (from `t0` proxy `0.07 km²`, `aniso`):**
  - `no_intervention`: `0.30` unc vs `0.30` ctrl (`+0.00 km²`, `0.0%`).
  - `limited`: `0.30` unc vs `0.22` ctrl (`+0.08 km²`, `34.8%`, `8` actions).
  - **`standard` (`rolling`)**: `0.30` unc vs **`0.17`** ctrl (**`+0.13 km²` avoided**, **`56.5%`** new-growth reduction, **`18/18`** interventions, **`0`** violations, `375 ms`).
  - `expanded`: `0.30` unc vs `0.15` ctrl (`+0.15 km²`, `65.2%`, `32` actions).
  - `standard` on `grouped` Rothermel: `0.22` unc vs `0.09` ctrl (`+0.13 km²`, `86.7%`, `18` actions).
  - Simulated `+12h` handover (`2.24 km²` start, honest weak-outcome check): `3.56` vs `3.52 km²` (`+0.04 km²`, `3.0%`, flagged `resource_constrained`).
- **Multi-agent constraint verification (`phase_10_4`):** `15/15` matrix scenarios passed mass-balance `conservation_ok = True` and `0` constraint violations; bit-for-bit match against direct `Simulation` execution.

---

## 6. BLACKOUT Calibration Results (`CAL01` Only)

- **Source Reports:** [`reports/blackout/CAL01_EVALUATION.md`](../blackout/CAL01_EVALUATION.md), [`reports/phase_9_2/FINAL_JUDGE_SUMMARY.md`](../phase_9_2/FINAL_JUDGE_SUMMARY.md)
- **Conditions:** `CAL01` (`19,450` burnable cell-checkpoints across `ck=[18, 30, 42, 54, 66]`, `LOCO` cross-checkpoint sensor fitting, `M=128`).

| Configuration | Mean Brier | Mean Log Loss | Mean AP | Mean ROC-AUC |
|---|---:|---:|---:|---:|
| `A_latest_thermal` (baseline) | `0.1708` | `1.4120` | `0.1936` | `0.5845` |
| `C_physics_only` | `0.1388` | `2.2077` | `0.1509` | `0.5007` |
| `D_transition_only` (no obs) | `0.0548` | `0.2473` | `0.4873` | `0.9015` |
| `Abl_no_reliability` | `0.0543` | `0.2197` | `0.4909` | `0.9071` |
| `Abl_no_delayed` | `0.0531` | `0.2247` | `0.5036` | `0.9098` |
| `Abl_no_robust_wx` | `0.0530` | `0.2180` | `0.5051` | `0.9127` |
| **`F_full_uncertainty` (selected)** | **`0.0512`** | **`0.2017`** | **`0.5227`** | **`0.9199`** |

- **Per-target `F_full_uncertainty` (`CAL01`):** `burning_now` (AUC `0.9205`, Brier `0.0503`), `affected_now` (AUC `0.9804`, Brier `0.0549`), `new_affected_3` (AUC `0.8849`, Brier `0.0382`), `new_affected_6` (AUC `0.8939`, Brier `0.0614`).
- **Phase 9.2 zero-BLACKOUT-fit `regime_adaptive` comparator:** On `5` untouched synthetic scenarios (`0` mission data), Brier `0.0410 → 0.0351` (`-14.4%`), LL `0.2481 → 0.1431` (`-42.3%`), AUC `0.9317 → 0.9455`. On `CAL01`, AUC `0.6869` / Brier `0.0907` (archived separately).
- **Limitation:** **`BLIND01` and `BLIND02` have hidden ground-truth labels; no blind accuracy is reported.**

---

## 7. Full Application Regression Verification (Phase 10.6.3)

- **Source Report:** [`reports/phase_10_6_3_final_verification/FINAL_REGRESSION_REPORT.md`](../phase_10_6_3_final_verification/FINAL_REGRESSION_REPORT.md)
- **`py -3.11 -m pytest -q`:** **`330 / 330` passed** (`2m 42s`, exit `0`, 2 benign SWIG warnings).
- **`npm --prefix frontend run build`:** **PASS** (`4.57 s`, `2,277` modules, `0` errors).
- **Playwright E2E (`5/5` passed):** `verify_wind_arrows`, `e2e_phase10_4`, `e2e_phase10_5`, `e2e_phase10_3_7`, `e2e_kelly_default`.
- **Offline Rehearsal:** **`OFFLINE_REHEARSAL_OK`** (`114` blocked external requests, `0` page errors).
- **Protected Manifests:** **`159 / 159`** accounted for (`90` exact, `68` CRLF/LF equivalent, `1` documented Phase 10.5 additive API extension `fireline/blackout/api.py`, `0` missing, `0` unexpected diffs).
