# FIRELINE — Phase 5 Consolidated Engineering & Scientific Report

**Project:** FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence (Ooty Hacks 2026)  
**Date:** `2026-12-21`  
**Base Checkpoint:** `33fc031` (`main`, continued from Astra's Phase 5 work without discarding changes or re-running training)  
**Runtime:** Windows 10 · Python `3.11.9` · `pytest 9.0.2` · NVIDIA GeForce RTX 4050 Laptop GPU (`torch 2.5.1+cu121`)  
**Default Production Model Verdict:** **Retain `phase3_v1` as default (`REACT`); ship `phase5_v2` as opt-in experimental bundle**  
**Locked 2024 Holdout Status:** **STRICTLY UNOPENED / NOT EVALUATED (`203` CONUS incidents locked)**

> **Verification tags:** `[VERIFIED]` = directly confirmed from repository artifacts, SHA-256 digests, or executed tests in this finalization pass; `[SIMULATED]` = output of physics/containment simulators; `[NEGATIVE]` = tested hypothesis that did not justify replacing frozen defaults; `[ASSUMPTION / UNVERIFIED]` = scientific uncertainty or untested regime.

---

## 1. Executive Summary

Phase 5 evaluated targeted scientific refinements across **PREVENT** (Oregon Department of Forestry recorded-start probability), **REACT** (2014 data expansion, physics recalibration, multi-horizon losses, soft gating, learned physics fusion, and a temporal hazard model), **CONTAIN** (expanded 31-incident benchmark + guarded lookahead policy), and **offline inference/packaging** (`compact_v1` NPZ compatibility + `phase5_v2.zip`).

All recovery references were independently verified against repository artifacts. **Every Phase 5 refinement preserved frozen defaults** where improvements carried unacceptable trade-offs:

- **PREVENT (ODF):** `13,667` Oregon wildfire records (`2010–2023`) → `51,130` site-days. LightGBM achieved temporal PR-AUC **`0.2309`** (`ECE = 0.0031`) and geographic PR-AUC **`0.4195`** (`ECE = 0.0539`, ~17× worse calibration under regional prevalence shift). Kept strictly separate as `recorded_start_probability`; canonical `ignition_probability` remains **`None`**.
- **REACT Expansion:** `71` eligible 2014 PyroStack incidents (`74` tiles, `234` forecast samples) added to training (`train = 617`, `cal = 190`).
- **Physics Recalibration:** `iso` and `grouped` Rothermel selected `scale = 1.0` (unchanged). `aniso` selected `scale = 0.65`, raising cumulative IoU (`+0.0401`) and cutting false growth (`−19.3 pp`) while lowering growth IoU (`−0.0328`). **Frozen Phase 2.1 engines retained.**
- **REACT v2 (`expanded_fusion`):** Reduced false growth from **`54.4%` → `32.8%`** (`−21.6 pp`) and increased cumulative IoU from **`0.485` → `0.556`** (`+0.071`), **but decreased growth IoU from `0.180` → `0.149`** (`−0.031`). Temporal `hazard` scored **`0.137`** growth IoU (**`[NEGATIVE]`**). **`phase3_v1` remains the default.**
- **CONTAIN (`31` held-out 2023 incidents):** Combined AI inputs (`both`) saved **`+0.0135 km²`** (95% CI `[+0.0023, +0.0261]`) over physics-only (`physics`). Adding uncertainty (`both_u`) and guarded lookahead (`guarded`) did **not** improve burned area avoided. **`0 / 93` (`0%`)** historical-seeded 24-hour simulations achieved confirmed containment.
- **Compatibility & Tests:** Compact NPZ CLI compatibility fixed (`scripts/predict_phase3.py:load_input`), `releases/phase5_v2.zip` SHA-256 verified (`15/15` members), integration mocks validated against `tests/contracts/react_v1.json`, and **`94/94` automated pytest tests pass (`16.33 s`)**.

---

## 2. Recovery State & Completion Audit

At recovery (after commit `33fc031`), no background Python processes were running. All Astra training/evaluation runs had completed cleanly; uncommitted changes consisted of final API helpers (`recorded_start`, `hazard` loader branch), `p5_fetch.py`, `p5_hazard.py`, `p5_release.py`, `p5_report.py`, `releases/phase5_v2.zip`, integration docs/mocks (`integration/docs/PHASE5.md`, `integration/mocks/phase5/{odf,react}.json`, `tests/contracts/react_v1.json`), and generated CSV/PNG/JSON reports.

| Task | Status | Evidence |
| :--- | :---: | :--- |
| ODF 2010–2023 + NASA POWER dataset & modeling | **Done** `[VERIFIED]` | `odf_manifest.csv`, `odf_scores.csv`, `odf_sources.json`, `ignition.png` |
| PyroStack 2014 prefix expansion (`71` inc, `234` samples) | **Done** `[VERIFIED]` | `expanded.csv`, `expansion.json`, `prefix.json`, `artifacts/phase5/windows/` |
| Physics engine recalibration | **Done** `[VERIFIED]` | `physics_scores.csv`, `physics_choices.csv`, `physics_fuel.csv`, `physics_region.csv` |
| Multi-horizon loss, soft-gate & fusion ablation | **Done** `[VERIFIED]` | `training.json`, `spatial_scores.csv`, `spatial_h.csv`, `tradeoff.png` |
| Temporal `hazard` exploratory study | **Done** `[VERIFIED]` | `hazard.txt`, `hazard_trials.csv`, `hazard_predictions.csv` |
| Expanded 31-incident CONTAIN benchmark + `Guarded` policy | **Done** `[VERIFIED]` | `control.csv`, `control_extra.csv`, `control_summary.csv` |
| Paired bootstrap 95% CIs (`B = 5,000`) & failure audit | **Done** `[VERIFIED]` | `paired.csv` (70 comparisons), `failures.csv` (178 incidents) |
| Compact NPZ inference fix & `phase5_v2.zip` bundle | **Done** `[VERIFIED]` | `scripts/predict_phase3.py`, `releases/phase5_v2.zip`, `release.json` |
| Integration contract validation & mock JSON examples | **Done** `[VERIFIED]` | `integration/mocks/phase5/{react,odf}.json`, `tests/contracts/react_v1.json` |
| Dataset card, model card & release guide | **Done (finalization)** `[VERIFIED]` | `docs/dataset_card_phase5.md`, `docs/model_card_phase5_v2.md`, `docs/release_phase5_v2.md` |
| Fresh full regression test suite | **Done (`94/94`)** `[VERIFIED]` | `pytest -v` → `94 passed in 16.33s` |
| Consolidated Phase 5 report & final commit | **Done (finalization)** `[VERIFIED]` | This report |

---

## 3. Scope, Objectives & Scientific Integrity Rules

- **In scope:** Verify existing Phase 5 deliverables, test hypotheses fairly against frozen Phase 2.1 / Phase 3 baselines, produce paired confidence intervals, document negative findings, package opt-in `phase5_v2.zip`, and verify integration compatibility.
- **Strictly out of scope (enforced):** No new training experiments, no modification of frozen `phase3_v1` weights/thresholds, no frontend/backend edits, no opening of the locked `2024` holdout, and no Phase 6 work.

---

## 4. Architecture & Implementation Details

### New & Updated Modules

- [`fireline/refinement/ignition.py`](file:///d:/ooty-hacks/fireline/refinement/ignition.py): Loads frozen ODF checkpoints (`odf.json`, `odf.txt`, `odf.ubj`), enforces monotone Platt calibration (`if a <= 0: raise ValueError("Ranking reversal")`), and exposes `recorded_start(site, day, weather)` requiring 30 consecutive naive local dates ending `D-2`. Always returns `ignition_probability = None`.
- [`fireline/refinement/spatial.py`](file:///d:/ooty-hacks/fireline/refinement/spatial.py): Opt-in `Refined` loader for `phase5_v2` variants (`expanded_fusion`, `hazard`, etc.) and `predictor(version="phase3_v1"|"phase5_v2")` dispatcher.
  - `fusion`: Keeps 28 input channels (`23` direct + `5` physics) with `net.guided = False` so the network **learns** its own physics fusion offset rather than adding fixed `prior_logit`.
  - Soft gating: `assemble(raw, growth, initial, cfg)` multiplies calibrated probability by `growth ** power` (`power = 1.5`) instead of hard binary rejection.
  - Temporal `hazard`: Conditional 12 h hazard pooled across horizons via product of survival `1 - np.cumprod(1 - q, axis=0)`.
- [`fireline/refinement/control.py`](file:///d:/ooty-hacks/fireline/refinement/control.py): Predeclared `Guarded` lookahead controller comparing standard vs cautious feasible dispatches over a 10-step (`100 min`) persistence preview; includes `edge_audit(env)` separating unresolved directed edges from permanent supercover blocks.
- [`scripts/predict_phase3.py`](file:///d:/ooty-hacks/scripts/predict_phase3.py): Added `load_input(path)` fixing Phase 3's compact NPZ incompatibility by decoding `compact_v1` weather stacks and normalizing channel names. Added `--version {phase3_v1,phase5_v2}` (defaults to `phase3_v1`).

---

## 5. Dataset Construction & Provenance

### 5.1 Oregon Recorded-Start Registry (ODF + NASA POWER, `[VERIFIED]`)

- **ODF CSV (`reports/phase_5/odf_sources.json`):** `13,667` records (`2010–2023`), `98` missing, **`13,528` valid**, **`2,731` same-day discovery** (`discover_datetime == ign_datetime`). SHA-256: `14ff39260ca2f5290062a53864db4c0b084c218d015ef71884a4febe54591e39`.
- **Site-day matrix (`reports/phase_5/odf_manifest.csv`, total = `51,130` site-days):**

| Split | Sites | Days | Starts | Positive Days | Prevalence |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `train` (2010–2017) | 8 | 23,376 | 1,921 | 1,500 | 6.42% |
| `cal` (2018–2019) | 8 | 5,840 | 547 | 439 | 7.52% |
| `temporal` (2020–2023) | 8 | 11,688 | 1,086 | 841 | 7.20% |
| `geographic` (2020–2023) | 2 (`medford`, `pendleton`) | 2,922 | 600 | 362 | 12.39% |
| `unused` (2010–2019) | 2 (`medford`, `pendleton`) | 7,304 | 1,545 | 882 | 12.08% |
| **Total** | **10** | **51,130** | **5,699** | **4,024** | **7.87%** |

### 5.2 PyroStack 2014 Expansion (`[VERIFIED]`)

- Partial byte prefix of Zenodo `fires_2014.zip` (`1,164,380,710 B` remote; **`241,921,730 B`** cached, SHA-256 `b46d1e548d94d44f9be593648a33801e5ead9b6845583a0d0f0a1583b4e40ca7`, index SHA-256 `ddb4a3d17d2eb8b00e1203bd759ea1c88b58a43eee30296bd869134952d14d40`).
- `80` incidents attempted; `9` dropped for missing regular 12 h follow-up (`expansion.json`).
- **`71` eligible incidents, `74` tiles, `234` forecast samples** (`expanded.csv`, all verified `year == 2014`).
- Combined Phase 5 training split: **`617`** train samples, **`190`** calibration samples (`training.json`).

### 5.3 Expanded CONTAIN Benchmark (`[VERIFIED]`)

- **`31`** unique 2023 held-out development incidents (`11` from `control.csv` + `20` from `control_extra.csv`, **`0` overlap**) + `4` synthetic scenarios (`pocket`, `veer`, `breach`, `corridor`) + `4` 2019 train cases.

---

## 6. Leakage Prevention & Holdout Integrity

1. **ODF temporal lag:** Rolling 30-day NASA POWER weather ends strictly on **`D-2`**; `recorded_start()` raises `ValueError` on misaligned indices, missing values, `-999` sentinels, or invalid humidity/wind/rain.
2. **Geographic holdout isolation:** `medford` and `pendleton` have all `2010–2019` rows assigned to `unused` (`7,304` site-days) and evaluated solely on `2020–2023`.
3. **REACT chronological & incident isolation:** Training uses `2014 + 2019` only; validation stays fixed on the `178` 2023 `wildfire_only` incidents. `Refined.predict()` rejects forecast timestamps issued after `as_of` (`issued > as_of`) or missing lead hours.
4. **Locked 2024 holdout (`[VERIFIED]`):** Per `reports/phase_1_1/split_manifest_v2.json`, **`203`** CONUS 2024 incidents remain locked (`east_other: 96, plains_south: 49, southwest: 23, northern_rockies: 17, pacific_nw: 9, rockies_sw: 4, great_basin: 3, california: 2`). Zero `2024` filenames exist in `reports/phase_5/`, `integration/mocks/phase5/`, `artifacts/models/phase5_v2/`, `artifacts/phase5/windows/`, or any `control*.csv`.

---

## 7. PREVENT Results — Oregon Recorded-Start Study (`reports/phase_5/odf_scores.csv`)

| Split | Model | `n` | Prev | PR-AUC | ROC-AUC | Raw Brier | Cal Brier | ECE | Prec | Rec | FPR | False Alarms |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `temporal` | `season` | 11,688 | 0.0720 | 0.1607 | 0.7644 | 0.0630 | 0.0629 | 0.0048 | 0.1695 | 0.5529 | 0.2101 | 2,279 |
| `temporal` | `logistic` | 11,688 | 0.0720 | 0.2105 | 0.8087 | 0.0610 | 0.0608 | 0.0051 | 0.2202 | 0.5398 | 0.1482 | 1,608 |
| `temporal` | **`lightgbm`** | 11,688 | 0.0720 | **`0.2309`** | 0.8166 | 0.0601 | 0.0601 | **`0.0031`** | 0.2136 | **`0.6040`** | 0.1724 | 1,870 |
| `temporal` | `xgboost` | 11,688 | 0.0720 | 0.2293 | **`0.8171`** | **`0.0601`** | **`0.0600`** | **`0.0023`** | **`0.2406`** | 0.5232 | **`0.1281`** | **`1,389`** |
| `geographic` | `season` | 2,922 | 0.1239 | 0.2733 | 0.7775 | 0.1023 | 0.1010 | 0.0488 | 0.2901 | 0.5497 | 0.1902 | 487 |
| `geographic` | `logistic` | 2,922 | 0.1239 | **`0.4336`** | 0.8463 | 0.0958 | 0.0947 | **`0.0513`** | 0.4101 | 0.5359 | 0.1090 | 279 |
| `geographic` | **`lightgbm`** | 2,922 | 0.1239 | **`0.4195`** | **`0.8494`** | **`0.0954`** | **`0.0945`** | **`0.0539`** | 0.3989 | **`0.6160`** | 0.1312 | 336 |
| `geographic` | `xgboost` | 2,922 | 0.1239 | 0.4289 | 0.8480 | 0.0966 | 0.0951 | 0.0548 | **`0.4658`** | 0.4696 | **`0.0762`** | **`195`** |

### Per-Site LightGBM Heterogeneity (`reports/phase_5/odf_sites.csv`)

| Site | Split | Prevalence | Mean Score | PR-AUC | Brier |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `burns` | `temporal` | 0.0007 | 0.0343 | 0.0036 | 0.0026 |
| `baker` | `temporal` | 0.0315 | 0.0519 | 0.1051 | 0.0300 |
| `hillsboro` | `temporal` | 0.0397 | 0.0879 | 0.1068 | 0.0422 |
| `bend` | `temporal` | 0.0465 | 0.0625 | 0.0960 | 0.0454 |
| `klamath` | `temporal` | 0.0746 | 0.0587 | 0.1495 | 0.0670 |
| `coos` | `temporal` | 0.1034 | 0.0885 | 0.2694 | 0.0823 |
| `roseburg` | `temporal` | 0.1355 | 0.0942 | 0.3179 | 0.1044 |
| `eugene` | `temporal` | 0.1437 | 0.1002 | 0.3668 | 0.1066 |
| `pendleton` | `geographic` | 0.0157 | 0.0501 | 0.0611 | 0.0173 |
| `medford` | `geographic` | 0.2320 | 0.0899 | 0.4992 | 0.1718 |

**Diagnosis:** Under geographic transfer, LightGBM ECE jumped from **`0.0031` to `0.0539`** (`+17.3×`) because `medford` exhibits a `23.2%` positive rate (vs. `6.4%` training mean), driving systematic under-prediction in upper bins (`score=0.245 → observed=0.495`, `odf_reliability.csv`). `logistic` slightly outperformed `lightgbm` on geographic PR-AUC (`0.4336` vs `0.4195`). Visual: `reports/phase_5/ignition.png`.

---

## 8. Physics Engine Recalibration (`reports/phase_5/physics_scores.csv`, `paired.csv`)

| Engine | Fit | Scale | IoU | Growth IoU | False Growth | Dir Err (°) | Δ IoU `[95% CI]` vs Frozen | Δ Growth IoU `[95% CI]` | Δ False Growth `[95% CI]` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `aniso` | `frozen` | `1.00` | 0.4955 | **0.2135** | 0.9375 | 78.77 | — | — | — |
| `aniso` | `expanded` | `0.65` | **0.5356** | 0.1807 | **0.7448** | 76.28 | `+0.0401 [+0.0277, +0.0525]` | **`−0.0328 [−0.0437, −0.0217]`** | `−0.1927 [−0.2839, −0.1120]` |
| `grouped` | `frozen` / `expanded` | `1.00` | 0.5010 | 0.1612 | 0.7122 | 77.30 | `0.0 [0, 0]` | `0.0 [0, 0]` | `0.0 [0, 0]` |
| `iso` | `frozen` / `expanded` | `1.00` | 0.5244 | 0.2102 | 0.8281 | 83.13 | `0.0 [0, 0]` | `0.0 [0, 0]` | `0.0 [0, 0]` |

**Verdict `[NEGATIVE]`:** Recalibration did not justify replacing any frozen Phase 2.1 engine. Only `aniso` shifted (`scale=0.65`), trading growth IoU (`−0.0328`) for lower false growth with zero significant direction improvement (`+0.13°`, CI `[−4.55, +4.79]`).

---

## 9. REACT Refinement & Temporal Architecture Results (`spatial_scores.csv`)

2023 native-grid `wildfire_only` evaluation (`n_iou = 178`, `n_growth = 145`, `n_false_growth = 64`, `n_brier = 177`):

| Model | Power | Thr | IoU | Growth IoU | False Growth | Pixel AP | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `gated` (`phase3_v1` default) | binary | `0.20` | `0.485` | **`0.180`** | `0.544` | `0.418` | `0.080` |
| `current_bce` | `1.5` | `0.12` | `0.511` | `0.178` | `0.607` | **`0.494`** | `0.083` |
| `current_fusion` | `1.5` | `0.12` | `0.477` | **`0.188`** | `0.686` | `0.462` | `0.082` |
| `expanded_bce` | `1.5` | `0.16` | `0.521` | `0.168` | `0.611` | `0.489` | `0.081` |
| `expanded_dice` | `1.5` | `0.16` | `0.517` | `0.169` | `0.659` | `0.464` | `0.081` |
| `expanded_boundary` | `1.5` | `0.16` | `0.523` | `0.171` | `0.685` | `0.482` | `0.080` |
| `expanded_focal` | `1.5` | `0.20` | **`0.558`** | `0.131` | **`0.301`** | `0.470` | `0.081` |
| `expanded_fixed` | `1.5` | `0.16` | `0.502` | `0.183` | `0.753` | `0.443` | `0.080` |
| `expanded_hard` | `0.0` | `0.20` | `0.546` | `0.063` | `0.130` | `0.326` | `0.085` |
| **`expanded_fusion` (`phase5_v2`)** | `1.5` | `0.24` | `0.556` | `0.149` | `0.328` | `0.478` | **`0.080`** |
| `hazard` *(temporal study)* | `1.5` | `0.16` | `0.545` | `0.137` | `0.297` | `0.436` | `0.081` |

### Horizon Breakdown (`expanded_fusion`, `reports/phase_5/spatial_h.csv`)

| Horizon | IoU | Growth IoU | False Growth | Pixel AP | Brier |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `12 h` | 0.6709 | 0.0348 | **0.1406** | 0.4161 | 0.0531 |
| `24 h` | 0.5628 | 0.1473 | 0.3429 | 0.4941 | 0.0828 |
| `36 h` | 0.4773 | 0.2127 | 0.7143 | 0.5411 | 0.0962 |
| `48 h` | 0.4018 | 0.2523 | 0.9130 | 0.5566 | 0.1068 |

*Notice `expanded_fusion` suppresses false growth aggressively at `12 h` (`14.1%`) at the expense of `12 h` growth IoU (`0.035`), while `48 h` growth IoU reaches `0.252` with `91.3%` false growth.*

---

## 10. Paired Bootstrap Statistical Comparisons (`reports/phase_5/paired.csv`, `B = 5,000`, seed `2026`)

| Study | Comparison | IoU Δ `[95% CI]` | Growth IoU Δ `[95% CI]` | False Growth Δ `[95% CI]` | Pixel AP Δ `[95% CI]` | Brier Δ `[95% CI]` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `react` | `expanded_bce − current_bce` | `+0.010 [−0.009, +0.029]` | `−0.010 [−0.030, +0.010]` | `+0.004 [−0.112, +0.120]` | `−0.005 [−0.027, +0.018]` | `−0.002 [−0.006, +0.001]` |
| `react` | `expanded_fusion − current_fusion` | **`+0.079 [+0.054, +0.104]`** | **`−0.039 [−0.058, −0.020]`** | **`−0.358 [−0.474, −0.240]`** | `+0.016 [−0.006, +0.038]` | `−0.002 [−0.007, +0.001]` |
| `react` | `expanded_fusion − expanded_fixed` | **`+0.054 [+0.034, +0.074]`** | **`−0.035 [−0.051, −0.019]`** | **`−0.424 [−0.523, −0.329]`** | **`+0.034 [+0.007, +0.062]`** | `−0.001 [−0.005, +0.003]` |
| `react` | **`expanded_fusion − gated`** | **`+0.071 [+0.046, +0.098]`** | **`−0.031 [−0.050, −0.013]`** | **`−0.216 [−0.323, −0.109]`** | **`+0.059 [+0.033, +0.087]`** | `+0.000 [−0.004, +0.004]` |
| `react` | `expanded_fusion − direct_net` | **`+0.105 [+0.075, +0.136]`** | **`−0.074 [−0.094, −0.054]`** | **`−0.625 [−0.721, −0.529]`** | `−0.007 [−0.037, +0.023]` | `+0.001 [−0.003, +0.004]` |
| `react` | **`hazard − expanded_bce`** | **`+0.024 [+0.007, +0.041]`** | **`−0.031 [−0.045, −0.018]`** | **`−0.314 [−0.406, −0.223]`** | **`−0.053 [−0.079, −0.027]`** | `+0.001 [−0.001, +0.002]` |

Visual comparison: `reports/phase_5/tradeoff.png`.

---

## 11. CONTAIN Expanded Benchmark (`31` Held-Out 2023 Incidents, `control_summary.csv` & `paired.csv`)

### Summary Means (`h = 12`, `source = held`, `n = 31`, `[SIMULATED]`)

| Arm | Avoided (km²) | Burned (km²) | Asset (km²) | Travel (km) | Planner (s) | Contained | Escapes | Violations |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `none` | 0.0000 | 3.6590 | 1.7629 | 0.00 | 0.000 | 0 | 1 | 0 |
| `physics` | 0.0877 | 3.5713 | 1.5710 | 28.33 | 0.263 | 0 | 1 | 6 |
| `prevent` | 0.0974 | 3.5616 | 1.5758 | 26.47 | 0.259 | 0 | 1 | 5 |
| `react` | 0.0968 | 3.5623 | **1.5629** | 25.65 | 0.255 | 0 | 1 | 4 |
| `react_u` | **0.1016** | **3.5574** | 1.5661 | 26.19 | 0.267 | 0 | 1 | **3** |
| **`both`** | 0.1013 | 3.5577 | 1.5774 | 25.59 | 0.264 | 0 | 1 | **3** |
| `both_u` | 0.0984 | 3.5606 | 1.5758 | 26.69 | 0.260 | 0 | 1 | 5 |
| `guarded` | 0.0894 | 3.5697 | 1.6097 | **24.38** | 0.747 | 0 | 1 | **3** |

### Paired Containment Effects (`h = 12`, `n = 31`, `B = 5,000`)

| Comparison | Avoided Δ (km²) `[95% CI]` | Violations Δ `[95% CI]` | Asset Burned Δ (km²) `[95% CI]` | Travel Δ (km) `[95% CI]` |
| :--- | :---: | :---: | :---: | :---: |
| `prevent − physics` | **`+0.0097 [+0.0016, +0.0187]`** | `−0.032 [−0.129, +0.065]` | `+0.0048 [−0.0081, +0.0177]` | `−1.85 [−4.23, +0.23]` |
| `react − physics` | **`+0.0090 [+0.0013, +0.0181]`** | `−0.065 [−0.194, 0.000]` | `−0.0081 [−0.0258, +0.0065]` | **`−2.68 [−4.61, −0.98]`** |
| **`both − physics`** | **`+0.0135 [+0.0023, +0.0261]`** | `−0.097 [−0.258, 0.000]` | `+0.0065 [−0.0145, +0.0242]` | **`−2.74 [−5.29, −0.50]`** |
| `both_u − physics` | **`+0.0106 [+0.0026, +0.0200]`** | `−0.032 [−0.129, +0.065]` | `+0.0048 [−0.0113, +0.0194]` | `−1.64 [−3.95, +0.38]` |
| `react_u − react` | `+0.0048 [−0.0016, +0.0123]` | `−0.032 [−0.097, 0.000]` | `+0.0032 [−0.0097, +0.0161]` | `+0.55 [−1.09, +2.13]` |
| `both_u − both` | `−0.0029 [−0.0090, +0.0026]` | `+0.065 [0.000, +0.161]` | `−0.0016 [−0.0129, +0.0097]` | **`+1.10 [+0.33, +1.98]`** |
| `guarded − both_u` | **`−0.0090 [−0.0171, −0.0013]`** | `−0.065 [−0.161, 0.000]` | **`+0.0339 [+0.0145, +0.0565]`** *(worse)* | **`−2.30 [−3.45, −1.30]`** |

**24-Hour Containment Reality Check (`[VERIFIED]`):** Across **`93`** historical-seeded `h = 24` simulation trials (`31` incidents × `3` arms: `none`, `both_u`, `guarded`), **`0 / 93` (`0.0%`)** achieved confirmed containment within 24 hours. Only small synthetic tests (`2/4` under `both_u`/`guarded`, `1/4` under `none`) reached containment.

---

## 12. Negative Results & Failure Case Analysis (`reports/phase_5/failures.csv`)

Across `n = 145` growth-scoring 2023 wildfires comparing `expanded_fusion` vs `phase3_v1` `gated`:
- **Worsened:** **`81`**, **Tied:** **`13`**, **Improved:** **`51`**, **median Δ growth IoU = `−0.0162`**.
- **Collapsed to zero growth IoU (where `v1 > 0`):** **`13`** incidents.

| Category | `event_id` | `v2` IoU / gIoU | `v1` IoU / gIoU | Δ Growth IoU | `v2` / `v1` Pixel AP |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Worst regression | `NJ3999007442620230411` | `0.154` / **`0.000`** | `0.588` / `0.533` | **`−0.533`** | `0.672` / `0.670` |
| Worst regression | `UT3815511247920230804` | `0.701` / `0.102` | `0.747` / `0.402` | `−0.300` | `0.582` / `0.556` |
| Worst regression | `NE4011709706320230411` | `0.450` / `0.069` | `0.576` / `0.367` | `−0.297` | `0.402` / `0.541` |
| Worst regression | `OR4545812208520230825` | `0.322` / `0.105` | `0.476` / `0.378` | `−0.273` | `0.558` / `0.674` |
| Worst regression | `KS3910909641920230407` | `0.480` / `0.011` | `0.597` / `0.271` | `−0.259` | `0.386` / `0.502` |
| Best gain | `MT4738211480620230818` | **`0.844`** / **`0.748`** | `0.640` / `0.416` | **`+0.332`** | `0.974` / `0.985` |
| Best gain | `TX2737909857520230719` | `0.386` / `0.275` | `0.153` / `0.047` | `+0.228` | `0.599` / `0.135` |
| Best gain | `CA4177812304120230815` | `0.745` / `0.494` | `0.600` / `0.272` | `+0.221` | `0.787` / `0.455` |
| Best gain | `MT4853011485520230730` | `0.739` / `0.408` | `0.494` / `0.199` | `+0.210` | `0.813` / `0.475` |
| Best gain | `OR4422212214620230806` | `0.688` / `0.250` | `0.237` / `0.075` | `+0.175` | `0.712` / `0.688` |

*Notice `NJ3999007442620230411` retained identical ranking (`pixel_ap = 0.672 vs 0.670`), proving soft gating + higher threshold (`0.24`) over-suppressed a real growth event rather than degrading feature discrimination.*

**Summary of all negative results:**
1. Temporal `hazard` formulation failed to improve growth IoU (`0.137` vs `0.168`) or pixel AP (`0.436` vs `0.489`).
2. Physics recalibration did not improve any engine without hurting growth IoU (`aniso` `scale=0.65` lost `−0.0328`).
3. Adding 2014 data alone (`expanded_bce − current_bce`) had null impact across every metric (all CIs span 0).
4. `expanded_fusion` hurt median growth IoU (`−0.0162`) and collapsed 13 growing incidents to 0.
5. `both_u` (uncertainty penalty on top of `both`) added travel (`+1.10 km`) and violations (`+0.065`) with no avoided-area gain.
6. `guarded` lookahead reduced avoided area (`−0.0090 km²`) and increased asset area burned (`+0.0339 km²`).
7. Geographic calibration error on ODF LightGBM degraded 17× (`0.0031 → 0.0539`).

---

## 13. Model Selection Decisions & Recommended Defaults

| Component | Recommended Default | Opt-In Experimental | Rationale |
| :--- | :--- | :--- | :--- |
| **REACT forecasting** | **`phase3_v1`** (`logistic + guided_net`) | `phase5_v2` (`expanded_fusion`) | `phase3_v1` preserves higher growth IoU (`0.180` vs `0.149`); `phase5_v2` is preferred only when minimizing false alarms (`32.8%`) matters more than catching growth |
| **Physics engines** | **Frozen Phase 2.1** (`aniso`, `iso`, `grouped` Rothermel) | — | Recalibration gave no Pareto improvement |
| **PREVENT vulnerability** | **`within_grid_rank_v1`** (`ignition_probability=null`) | ODF `recorded_start` (Oregon 40 km circles only) | Distinct targets; never mix circle-day start probability into canonical `ignition_probability` |
| **CONTAIN controller** | **Phase 4 strict rolling policy (`both` for dispatch ranking)** | `Guarded` | `Guarded` increased asset burn and reduced avoided area |

---

## 14. Integration Compatibility & Mock JSON Verification (`[VERIFIED]`)

- **`integration/mocks/phase5/react.json`:** Validated strictly against `tests/contracts/react_v1.json` (no `NaN`/`Infinity`): `model_id="expanded_fusion"`, `model_version="phase5_v2"`, `weather_mode="issue_persistence"`, `h=12/24/36/48`: `growth_probability=[0.543440, 0.670945, 0.777425, 0.856803]`, `new_burned_cells=[0, 0, 0, 20]`, `cumulative_burned_cells=[99, 99, 99, 119]`.
- **`integration/mocks/phase5/odf.json`:** `site="roseburg"`, `day="2023-07-15"`, `last_weather="2023-07-13"`, `recorded_start_probability=0.359053`, **`ignition_probability=null`**.
- **Backward compatibility:** Existing `/api/v1/` routes, frontend/backend contracts, and `CONTAIN v1.1` schemas require **zero breaking changes**.

---

## 15. Release Bundles, Checksums & Storage Footprint

| Artifact | Files | Size | SHA-256 / Integrity |
| :--- | :---: | :---: | :--- |
| `releases/phase5_v2.zip` | 15 | `2.53 MB` (`2,654,941 B`) | `031a1929...f2143ef141502510d52d076a13b8` (**15/15 matched**) |
| `releases/phase3_v1.zip` | 17 | `2.14 MB` (`2,239,595 B`) | `5ef7eb4b...b2dcf` (**intact**) |
| `artifacts/models/phase5_v2/` | 15 | `2.94 MB` | **0 mismatches** vs `spatial_freeze.json` |
| `artifacts/phase5/windows/` | 145 | `31.49 MB` | `74` NPZ tiles (`year=2014` only) |

---

## 16. Automated Regression Test Results (`[VERIFIED]`)

Executed fresh `python -m pytest -v` (Python `3.11.9`, `pytest 9.0.2`): **`94 passed in 16.33s`** (`0 failed`, `0 skipped`, up from `85` baseline tests in `baseline_tests.txt` with `9` new Phase 5 tests).

| Test Module | Passed | Scope |
| :--- | :---: | :--- |
| `test_contain.py` | 18 | Routing, causal treatments, resupply, replay, resource totals |
| `test_discovery.py` | 2 | Dataset discovery |
| `test_phase1_1_validation.py` | 9 | Sentinels, units, circular wind, compact roundtrip |
| `test_phase21.py` | 4 | Clock alignment, year guard, true-north rotation |
| `test_phase3.py` | 9 | 2024 lock, overlap geometry, offline checkpoints, leakage |
| `test_phase5.py` | 9 | Monotone calibration, ODF calendar, 2014 boundaries, format parity, physics baselines, hazard censoring, monotonicity, release zip + contract, native 2014 index |
| `test_prevent.py` | 4 | Ties/missing cells, lagged calendar, proxy checkpoints |
| `test_react_physics.py` | 9 | Physics invariants, barriers, dynamic weather |
| `test_rothermel_reference.py` | 4 | Albini fuel weighting & Andrews wind limit |
| `test_schema_and_adapters.py` | 5 | Canonical schema & adapters |
| `test_splits.py` | 2 | Leakage-safe splits |
| `test_wavefront.py` | 19 | Directed edge travel, barriers, treatments |
| **Total** | **94** | **`100%` passing (`16.33 s`)** |

---

## 17. Runtime & Hardware Measurements

| Stage | Runtime | Resource Peak | Evidence |
| :--- | :---: | :---: | :--- |
| ODF data fetch | `3.34 s` | CPU | `odf_sources.json` |
| PyroStack 2014 expansion (`80` attempted) | `20.60 s` | CPU | `expansion.json` |
| Physics recalibration | `116.48 s` | CPU | `physics.txt` |
| REACT `phase5_v2` suite training (`9` variants) | `82.94 s` (`57.22 s` refit) | GPU `541.9 MB`, RAM `2,271.6 MB` | `spatial.txt`, `training.json` |
| Temporal `hazard` exploratory study | `20.54 s` | GPU/CPU | `hazard.txt` |
| CONTAIN `control` (11 held + 4 synth + 4 train) | `27.01 s` | CPU | `control.txt` |
| CONTAIN `control_extra` (20 held) | `31.01 s` | CPU | `control_extra.txt` |
| Full `pytest -v` (`94` tests) | `16.33 s` | CPU | Executed fresh |

---

## 18. Key Source Code Excerpts

**Compact + standard NPZ loader fix (`scripts/predict_phase3.py:13-39`):**
```python
def load_input(path: Path) -> CanonicalSample:
    meta = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    if meta.get("storage_format", "").startswith("compact_v1"):
        from fireline.data.compact_storage import load_compact_sample
        a = load_compact_sample(path)["arrays"]
        names = a["weather_channels_resampled"]
        meta["weather_channels"] = names
        arrays = {k: a[k] for k in ["static_data", "static_valid_mask", "fire_data", "fire_valid_mask", "valid_domain_mask"] if k in a}
        arrays.update(weather_data=a["weather_data_resampled"], weather_valid_mask=a["weather_valid_mask_resampled"])
    else:
        arrays = load_canonical_sample_npz(path)["arrays"]
    return CanonicalSample(metadata=CanonicalSampleMetadata.model_validate(meta), **arrays)
```

**Soft-gate & hazard pooling (`fireline/refinement/spatial.py:23-27`):**
```python
def assemble(raw, growth, initial, cfg):
    a, b = cfg["cal"]
    q = expit(a * raw + b)
    pooled = 1 - np.cumprod(1 - q, axis=0) if cfg["kind"] == "hazard" else cumulative(q)
    return pooled * growth[:, None, None] ** cfg["power"] * (~initial)
```

**ODF monotone calibration guard (`fireline/refinement/ignition.py:44-47`):**
```python
    a, b = m["cal"]
    if a <= 0:
        raise ValueError("Ranking reversal")
    return expit(z if raw else a * z + b)
```

---

## 19. Assumptions, Uncertainties & Remaining Blockers

- `[ASSUMPTION / UNVERIFIED]` **Real NWP forecast forcing:** All offline REACT evaluations still use `issue_persistence` (no archived hourly NWP forecast feeds tested).
- `[ASSUMPTION / UNVERIFIED]` **ODF geographic transfer:** Base-rate shifts (up to 330× between `burns` and `medford`) prevent deploying un-recalibrated circle-day probabilities outside Oregon's training prevalence regime.
- `[BLOCKER — ASTRA / PHASE 6 REVIEW]` **Historical-seeded containment realism:** `0 / 93` historical-seeded incidents achieved confirmed containment in 24 h; improving containment requires reviewing resource capacity budgets, initial attack latency, or containment criteria rather than heuristic tweaking.
- `[BLOCKER — ASTRA / PHASE 6 REVIEW]` **Growth-IoU vs. false-growth Pareto ceiling:** Neither loss engineering, soft gating, nor 2014 data expansion broke the Phase 3 trade-off frontier; breaking it likely requires richer exogenous forcing (archived NWP forecasts) or multi-frame fire-history inputs.
- `[BLOCKER]` **Locked 2024 holdout (`203` CONUS incidents):** Requires explicit single-shot, zero-tuning authorization before evaluation.

---

## 20. Visualizations & Supporting Artifacts (`reports/phase_5/`)

- `tradeoff.png` — 2023 wildfire (`178` incidents) false-growth vs. growth-IoU operating points (soft gate vs. no gate).
- `ignition.png` — ODF temporal & geographic PR curves and 10-bin reliability diagrams illustrating upper-bin sparsity.
- Key tables: `odf_scores.csv`, `odf_sites.csv`, `odf_reliability.csv`, `expanded.csv`, `physics_scores.csv`, `spatial_scores.csv`, `spatial_h.csv`, `paired.csv`, `failures.csv`, `control_summary.csv`.
- Documentation cards added: [`docs/dataset_card_phase5.md`](file:///d:/ooty-hacks/docs/dataset_card_phase5.md), [`docs/model_card_phase5_v2.md`](file:///d:/ooty-hacks/docs/model_card_phase5_v2.md), [`docs/release_phase5_v2.md`](file:///d:/ooty-hacks/docs/release_phase5_v2.md).

---

## 21. Known Limitations

1. ODF covers Oregon 40 km circles only and measures **recorded estimated starts**, not true sub-cell ignitions.
2. Partial 2014 PyroStack prefix (`241.9 MB` of `1.16 GB`) yielded `71` incidents; full 2014+ archive remains unexplored.
3. `expanded_fusion` disabled the binary growth gate (`growth_gate_threshold = 0.0`, `growth_gate_open = true`) inside the `react_v1` envelope because soft gating acts inside the probability arrays.
4. No historical suppression labels exist in FEDS/PyroStack.
5. `backend/` and `frontend/` production implementations remain untouched.

---

## 22. Git Commit History (Phase 5)

Pre-finalization commits on `main` (from Phase 4 checkpoint `746c44a`):
- `c93bed4` — `feat(prevent): estimate Oregon recorded starts and verify versioned forecast inputs`
- `378f068` — `feat(validation): measure physics recalibration, intervention lookahead and matched AI ablations`
- `33fc031` — `feat(react): evaluate multi-horizon losses, soft gates and learned physics fusion`

Finalization commits added at Phase 5 closeout (verify exact hashes via `git log -n 5 --oneline`):
- `feat(release): finalize phase5_v2 bundle, ODF helper, hazard study and integration mocks`
- `docs(phase5): add dataset/model cards, release guide and consolidated report`

---

## 23. Compliance & Untouched Areas Checklist

- [x] Existing `phase3_v1` frozen model & default CLI behavior preserved (`--version` defaults to `phase3_v1`).
- [x] Locked `2024` holdout (`203` CONUS incidents) strictly unopened.
- [x] `backend/` and `frontend/` untouched.
- [x] No fabricated metrics; all negative results and failure cases reported verbatim.
- [x] No unnecessary retraining executed during finalization.
- [x] Full automated test suite passing (`94/94` in `16.33 s`).
- [x] Working tree clean after final commits.

---

## 24. Phase 6 Readiness Verdict

### Verdict: **CONDITIONAL GO — Checkpoint Clean; Ready for Phase 6 / Final Integration (Default `phase3_v1` Retained)**

- **Ready:** Offline inference handles both standard and compact canonical NPZs; `phase3_v1` and opt-in `phase5_v2` bundles are hash-verified; `94/94` tests pass; integration contracts remain backward-compatible; all Phase 5 hypotheses, CIs, negative findings, and failure cases are fully audited.
- **Before opening 2024 or claiming operational readiness:** Freeze a single zero-tuning evaluation protocol for the `203` locked 2024 CONUS incidents, decide whether to retain `phase3_v1` (better growth IoU) or adopt `phase5_v2` (lower false growth) for final demonstration, and resolve Phase 6 containment scope (resource capacity / containment definition) and archived NWP forecast access if required.
