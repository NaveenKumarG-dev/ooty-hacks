# FIRELINE — Phase 3 Consolidated Engineering Report

**Project:** FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence (Ooty Hacks 2026)  
**Date:** 2026-12-21  
**Branch / Base Checkpoint:** `main` (continued from `b5b84f9`, finalized without retraining or modifying frozen artifacts)  
**Runtime:** Windows 10 · Python `3.11.9` · NVIDIA GeForce RTX 4050 Laptop GPU (`6,439 MB` VRAM, `torch 2.5.1+cu121`) · 16 CPU cores · `16.87 GB` RAM  
**Locked 2024 Holdout Status:** **STRICTLY UNOPENED / NOT EVALUATED**

> **Verification tag legend:** `[VERIFIED]` = directly measured from executed code, tests, SHA-256 hashes, or saved artifacts in this repository; `[SIMULATED]` = output of physics/predictive simulation models; `[ASSUMPTION / UNVERIFIED]` = scientific uncertainty, external dependency, or untested regime.

---

## 1. Phase Objectives and Completion Status

Phase 3 built offline, issue-time predictive intelligence for **REACT** (growth gating + physics-guided spatial progression forecasting) and **PREVENT** (relative environmental susceptibility fallback + lagged fire-day proxy audit) while preserving the Phase 2.1 intervention simulator untouched and keeping the 2024 chronological holdout locked. This finalization pass completed pending audits, paired statistical synthesis, archive/CLI verification, test rerun, model/dataset cards, trade-off visualization, and consolidated reporting without retraining models, altering frozen thresholds, or modifying scientific methodology.

| Objective | Status | Evidence |
| :--- | :---: | :--- |
| Issue-time multi-cluster dataset (`phase3_v1`, 437 dev incidents) | **Done** `[VERIFIED]` | `artifacts/processed/phase3_v1/`, `reports/phase_3/samples.csv` (`1,492` rows, `443` tiles) |
| 3-fold incident cross-fitting of growth & spatial predictors (2019 only) | **Done** `[VERIFIED]` | `reports/phase_3/training.json`, `thresholds.csv`, `react_freeze.json` |
| Frozen 2023 native-grid validation (`178` WF, `85` RX) & paired CIs | **Done** `[VERIFIED]` | `reports/phase_3/scores.csv`, `growth_scores.csv`, `scores_h.csv`, `scores_region.csv`, `pairs.csv` |
| Explicit false-growth vs. growth-IoU trade-off documentation | **Done** `[VERIFIED]` | Section 6, `reports/phase_3/tradeoff_and_paired.png`, `docs/model_card_react.md` |
| Native-grid integrity audit (`grid_audit.csv`) & CPU latency (`runtime.json`) | **Done** `[VERIFIED]` | `scripts/audit_phase3.py`, `grid_audit.csv` (`443` tiles), `runtime.json` |
| PREVENT susceptibility fallback & ignition-probability blocker | **Done** `[VERIFIED]` | `fireline/predictive/prevent.py`, Alberta HTTP 403 documented, `ignition_probability=None` |
| UCI #547 lagged fire-day proxy audit (raw vs. calibrated) | **Done** `[VERIFIED]` | `reports/phase_3/prevent_scores.csv`, `prevent_curves.png`, `docs/model_card_prevent.md` |
| Locked 2024 evaluation policy verification | **Done (Remains Locked)** `[VERIFIED]` | No frozen 2024 script exists; zero 2024 files opened |
| Offline release bundle SHA-256 & extract-and-infer verification | **Done** `[VERIFIED]` | `releases/phase3_v1.zip` (`2,239,595 B`), 17/17 hashes + bit-exact CLI match |
| Full automated test suite | **Done (67/67 passed)** `[VERIFIED]` | `pytest -v` in `9.79 s` |
| Dataset cards, model cards, release guide & README update | **Done** `[VERIFIED]` | `docs/dataset_card_phase3.md`, `docs/model_card_{react,prevent}.md`, `docs/release_phase3_v1.md` |
| Phase 4 containment / FastAPI / frontend | **Not started (out of scope)** | `backend/`, `frontend/`, `fireline/contain/` untouched |

---

## 2. Implementation Details and Architectural Decisions

### Module Layout (`fireline/predictive/`)

- [`inputs.py`](file:///d:/ooty-hacks/fireline/predictive/inputs.py): Shared issue-only feature builder (`28` spatial channels = `23` `DIRECT` + `5` physics guidance; `23` regional `summaries`), `simulate()` wrapper over the 3 calibrated Phase 2.1 engines (`IsotropicCAModel`, `AnisotropicCAModel`, `RothermelTravelTimeModel`), bounded physics offset `prior_logit()`, and exact area-overlap projection operators `overlap()` / `project()`.
- [`network.py`](file:///d:/ooty-hacks/fireline/predictive/network.py): Compact two-level U-Net `ProgressionNet(guided)` using `Conv2d(3x3, bias=False) -> GroupNorm(4) -> SiLU`, nearest-neighbor upsampling, and max pooling.
  - `direct_net` (`guided=False`): **69,073** parameters (`23` input channels).
  - `guided_net` (`guided=True`): **69,613** parameters (`28` input channels) outputting residual logit added to `prior_logit(x)`.
- [`forecast.py`](file:///d:/ooty-hacks/fireline/predictive/forecast.py): Offline `Predictor` class, strict `from_canonical()` adapter enforcing unique monotonic timestamps, north-up `64 × 64` `100 m` grid, issue-time weather freshness (`< 1 h`), finite-input checks, grid-north wind rotation, monotonic probability accumulation (`cumulative()`), and history-safe cumulative masking (`history_safe()`). Returns an immutable `Prediction` dataclass with `weather_mode="issue_persistence"` and binary entropy `uncertainty`. **Does not modify `WildfireSimEnv` or intervention interfaces.**
- [`prevent.py`](file:///d:/ooty-hacks/fireline/predictive/prevent.py):
  - `environmental_vulnerability()`: Deterministic within-grid midrank percentile composite (`within_grid_rank_v1`) over valid burnable cells; always sets `ignition_probability=None`.
  - `FireDayProxy`: Loads frozen UCI #547 lagged fire-day checkpoints (`logistic`, `prevent_lightgbm`, `prevent_xgboost`, `logistic_weather`) with explicit `calibrated=True|False` toggle.

### CLI & Scripts (`scripts/`)

- `build_phase3.py`: Rebuilds multi-cluster windows for the 6 legacy missed-component incidents, enforces `validate()` against non-development years, computes exact 300 m overlap weights, runs issue-persistence physics rollouts (and diagnostic hourly `replay` on 2023 val only).
- `train_phase3.py`: 3-fold incident cross-fitting on 2019 `wildfire_only` (`174` incidents) only; fits `logistic`, `lightgbm`, `xgboost` growth gates and `direct_tree`, `guided_tree`, `direct_net`, `guided_net` spatial models; performs Platt calibration and threshold selection strictly on 2019 OOF; writes frozen config & checkpoints.
- `evaluate_phase3.py`: Verifies `react_freeze.json` SHA-256 digests before loading any 2023 tile; projects predictions to native 300 m FEDS grids; computes incident-equal metrics and paired bootstrap 95% CIs (`B = 5,000`, seed `2026`).
- `train_prevent.py`: Reproduces UCI #547 lagged dataset with SHA-256 verification, fits 4 models in `0.97 s`, plots raw/calibrated PR & reliability curves.
- `audit_phase3.py` *(finalized in this pass)*: Verifies zero seed disagreement / invalid cells / temporal reversals across all `443` tiles, checks exact `1e-6` consistency between `Predictor.predict()` and `full_train` feature rebuilds (plus `fold == 1` cached tensors), and benchmarks CPU latency (`reports/phase_3/runtime.json`). Two bugs in the untracked draft script were fixed during finalization (see Section 11).
- `plot_phase3_tradeoff.py` *(added in this pass)*: Generates `reports/phase_3/tradeoff_and_paired.png` from immutable `scores.csv` and `pairs.csv`.
- `package_phase3.py` / `predict_phase3.py`: Creates SHA-256-pinned `releases/phase3_v1.zip` and provides offline CLI inference on standard canonical NPZ files.

---

## 3. Algorithms, Mathematical Formulations and Configurations

### 3.1 Exact Native 300 m Overlap Projection

For each 100 m simulation axis spanning `[origin, origin + 6400]` with cell edges `e_j = origin + 100j` (`j = 0..64`) and native 300 m intervals `[s_i, s_i + 300]`:

$$w_{ij} = \frac{\max(0, \min(s_i + 300, e_{j+1}) - \max(s_i, e_j))}{300}$$

Only native rows/columns fully covered by the `64 × 64` simulation tile ($\sum_j w_{ij} = 1$) are retained. A 100 m binary forecast mask $M \in \{0,1\}^{64 \times 64}$ projects to native burned fraction $F = W_y M W_x^\top$, and the scored binary native prediction is $(F \ge 0.5) \lor \text{truth}_0$.

### 3.2 Physics Residual Offset (`prior_logit`) & Spatial Calibration

Residual models (`guided_net`, `guided_tree`) add learned logits $f_\theta(x)$ to a fixed bounded vote over the 3 physics masks:

$$\ell_{\text{prior}}(x) = -3.5 + 1.1 \cdot \mathbb{1}_{\text{iso}}(x) + 1.3 \cdot \mathbb{1}_{\text{aniso}}(x) + 1.1 \cdot \mathbb{1}_{\text{roth}}(x)$$

Raw logits $z$ are calibrated via 2-parameter Platt scaling $p = \sigma(a z + b)$ on 2019 OOF predictions, clipped to $[0,1]$, and made monotonically non-decreasing over horizons $h \in \{12, 24, 36, 48\}\text{ h}$ via cumulative maximum. Uncertainty is per-cell binary entropy:

$$H(q) = -\left[q \log_2 q + (1 - q)\log_2(1 - q)\right], \quad q = \mathrm{clip}(p, 10^{-9}, 1 - 10^{-9})$$

### 3.3 Selection Criteria & Frozen Hyperparameters (`artifacts/models/phase3_v1/config.json`)

- **Seed:** `2026`, `torch.use_deterministic_algorithms(True)`, mixed precision (`float16` autocast) on CUDA with `float32` loss output, AdamW (`lr=0.002`, `weight_decay=0.001`), batch size `16`, early-stopping patience `4` (max `24` epochs; full-train refit uses median chosen fold epoch: `6` for `direct_net`, `2` for `guided_net`).
- **Tree models:** Growth LightGBM (`n_estimators=70, lr=0.05, num_leaves=6, max_depth=3, min_child_samples=30, reg_lambda=2`), Growth XGBoost (`n_estimators=70, lr=0.05, max_depth=3, reg_lambda=3, min_child_weight=6`), Spatial LightGBM (`num_boost_round=75, num_leaves=15, min_data_in_leaf=250, lr=0.065, lambda_l2=5`, uniform sample up to `180,000` eligible pixels/fold without positive oversampling).
- **Growth gate selection:** Minimum incident-weighted 2019 OOF log-loss; threshold maximizes weighted Youden's $J = \text{TPR} - \text{FPR}$ on `[0.25, 0.95]`.
- **Spatial selection:** Maximum native-grid 2019 OOF composite $J = 0.7 \cdot \overline{\text{IoU}}_{\text{growth}} + 0.3 \cdot \overline{\text{IoU}}_{\text{total}}$; threshold swept on `[0.08, 0.50]` step `0.03`.
- **Phase 2.1 `full_train` physics parameters embedded in `config.json`:**
  - `aniso`: `rate=0.005, wind=0.08` (2019 score `0.3340`)
  - `iso`: `rate=0.004` (`0.3287`)
  - `global` Rothermel: `rate=0.2, waf=0.35` (`0.3209`)
  - `grouped` Rothermel: `rate=0.2, waf=0.7, grass=0.25, woody=2.0` (`0.3203`)

### 3.4 PREVENT Within-Grid Rank Formula (`within_grid_rank_v1`)

Over valid mapped burnable cells $i \in \Omega$ ($|\Omega| \ge 2$), each of the six factors $v_k$ (`heat = T`, `dry_day = -P_24h`, `wind = WS * waf`, `slope = slope_deg`, `dryness = -m1 / max(mx_dead, 1)`, `fine_load = w_1h + w_lh + w_lw`) is mapped to midrank percentile $r_k(i) = 100 (\mathrm{rankdata}(v_k[i]) - 0.5) / |\Omega|$. Composite score is $S = \mathrm{pct}\left(\sum_{k=1}^6 r_k\right)$, and leave-one-factor-out sensitivity is $\max_k |\mathrm{pct}(\sum_j r_j - r_k) - S|$.

---

## 4. Dataset Statistics, Quality Findings and Preprocessing Methodologies

### 4.1 Phase 3 REACT Dataset (`artifacts/processed/phase3_v1/`, `[VERIFIED]`)

- Built from SHA-256-verified Phase 2.1 compact CONUS inputs in `111.91 s` (4 workers).
- **6** development incidents received an extra `_1` window to recover separated eight-connected initial fire clusters missed by the legacy centroid crop: `AZ3337311029920190723`, `ID4277711552420190806`, `UT3800311315120190905` (train), and `CA4185912384020230815`, `WA4888111947720230729`, `WA4900011988020230818` (val).

| Split | Cohort | Year | Incidents | Tiles | 12 h (pos) | 24 h (pos) | 36 h (pos) | 48 h (pos) | Total Rows |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `train` | `wildfire_only` | 2019 | 174 | 177 | 177 (100) | 150 (113) | 128 (104) | 118 (98) | **573** |
| `val` | `wildfire_only` | 2023 | 178 | 181 | 181 (117) | 164 (129) | 150 (122) | 139 (116) | **634** |
| `val` | `prescribed_only` | 2023 | 85 | 85 | 85 (29) | 84 (62) | 58 (40) | 58 (48) | **285** |
| **Total** | | | **437** | **443** | **443 (246)** | **398 (304)** | **336 (266)** | **315 (262)** | **1,492** |

### 4.2 Native-Grid Audit (`reports/phase_3/grid_audit.csv`, `443` unique tiles, `[VERIFIED]`)

- `seed_disagree`: **0** (every projected `area[0]` matches native `truth[0]` identically)
- `invalid`: **0** (zero masked native cells within covered interior)
- `reversals`: **0** (zero burned → unburned observation reversals)
- `no_space`: **4** rows, all from a single saturated tile **`WA4583112045920230721_0`** (`pacific_nw`, `wildfire_only`, `native = 20 × 20 = 400` cells all burning at `t = 0`, `growth = 0` at 12/24/36/48 h; `initial100 = 4080`, `growth100 = 10`). Consequently, incident-averaged pixel Brier score has `n = 177` instead of `178` on `wildfire_only`.

### 4.3 PREVENT Data Blocker & UCI #547 Lagged Proxy (`[VERIFIED]`)

- **Ignition blocker:** Alberta's historical wildfire registry returned **HTTP 403**. PyroStack and BurnMD record discovery/observation dates rather than true new-ignition dates with negative weather days. Therefore, true ignition probability modeling remains **blocked and unavailable**.
- **UCI #547 (`Algerian Forest Fires`, CC BY 4.0, SHA-256 `9a8b3489...71b7b8`):** Verified continuous calendar `2012-06-01` to `2012-09-30` with strict 1-day feature lag (`target - issue_day = 1 day`). One malformed row (`Sidi Bel Abbes`, `2012-07-14`) has merged `DC`/`ISI` columns; neither enters the 6-feature prefix (`temp_c`, `rh_pct`, `wind_kmh`, `rain_mm`, `ffmc`, `dmc`) or label. Splits: Bejaia `train = 49 (20 pos)`, `calibrate = 30 (22 pos, 73.3%)`, `temporal = 40 (15 pos, 37.5%)`, `unused = 2`; Sidi Bel Abbes `transfer = 40 (25 pos, 62.5%)`, `unused = 81`.

---

## 5. Methodologies for Preventing Temporal, Spatial and Incident-Level Data Leakage

1. **Locked 2024 holdout enforcement:** `build_phase3.py:validate()` hard-rejects any year outside `{2019, 2023}` or any ID not matching `[A-Z]{2}\d+(2019|2023)\d{4}`; `evaluate_phase3.py` rejects any non-2023 validation row; `test_no_incident_leakage` confirms `set(df.year) == {2019, 2023}`. No frozen 2024 evaluation script exists in the repo, and zero 2024 files were accessed.
2. **Incident-grouped splits & folds:** `event_id` uniquely maps to one `split` and one deterministic SHA-256 fold (`max nunique == 1`). Every extra `_1` cluster tile inherits its parent incident's split and fold.
3. **Physics cross-fitting integrity:** During 2019 training, each fold `f ∈ {0, 1, 2}` used `CAL["fold_choices"][f]` from Phase 2.1 (never `full_train`). Verified directly: fold 0 differed from `full_train` on all 4 engines (max probability delta `0.0321`), fold 2 differed on `grouped` Rothermel (`waf=1.0` vs `0.7`, max delta `0.0063`), and fold 1 matched `full_train` identically (`max delta < 1e-6`).
4. **No future weather/perimeter leakage:** Training and primary validation hold issue-hour weather constant (`issue == weather`, `target - issue == h`). Historical hourly weather replay (`replay_aniso`, `replay_roth`) is evaluated strictly as an oracle diagnostic. `test_future_corruption_and_missing_inputs` corrupts future fire/weather steps (`t=1`) and asserts bit-exact equality of issue-time features (`t=0`). `test_prior_right_censoring` confirms arrival times beyond horizon `h` cannot alter horizon-`h` features.
5. **PREVENT calendar gap:** 1-day buffer rows between `train`/`calibrate` and `calibrate`/`temporal` prevent lag overlap; `transfer` uses a completely disjoint region (`Sidi Bel Abbes`).
6. **Checkpoint freeze before scoring:** `evaluate_phase3.py` validates all 8 SHA-256 hashes in `react_freeze.json` prior to loading 2023 data.

---

## 6. Complete Experimental Results and Evaluation Metrics

### 6.1 2019 Cross-Fitted Model Selection (`reports/phase_3/training.json`, `[VERIFIED]`)

| Role | Model | Size | Platt `[a, b]` | Frozen Thr | 2019 OOF Metric | Selected |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Growth | **`logistic`** | 24 params | `[0.4223, 0.5780]` | **`0.67`** | log-loss **`0.5841`** | **Yes** |
| Growth | `lightgbm` | 397 leaves | `[0.3330, 0.4923]` | `0.68` | log-loss `0.6042` | No |
| Growth | `xgboost` | 446 leaves | `[0.2627, 0.5587]` | `0.68` | log-loss `0.6089` | No |
| Spatial | **`guided_net`** | 69,613 params | `[0.8454, -0.1756]` | **`0.20`** | `J =` **`0.2921`** | **Yes** |
| Spatial | `guided_tree` | 1,125 leaves | `[0.7468, -0.3445]` | `0.17` | `J = 0.2912` | No |
| Spatial | `direct_tree` | 1,125 leaves | `[0.8334, -0.1907]` | `0.20` | `J = 0.2902` | No |
| Spatial | `direct_net` | 69,073 params | `[0.8790, -0.2780]` | `0.20` | `J = 0.2844` | No |

### 6.2 2023 REACT Growth Classifiers (`reports/phase_3/growth_scores.csv`, `h = 0` pooled weighted, `[VERIFIED]`)

| Cohort | Model | `n` | Prev | AP | AUC | Brier | ECE | Prec | Rec | False Growth |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `wildfire_only` | `logistic` | 178 | 0.750 | 0.845 | 0.649 | **0.179** | **0.051** | 0.810 | **0.791** | 0.558 |
| `wildfire_only` | `lightgbm` | 178 | 0.750 | **0.848** | 0.656 | 0.182 | 0.068 | 0.814 | 0.611 | **0.418** |
| `wildfire_only` | `xgboost` | 178 | 0.750 | 0.847 | **0.664** | 0.182 | 0.065 | **0.821** | 0.665 | 0.435 |
| `prescribed_only` | `logistic` | 85 | 0.626 | 0.728 | 0.621 | 0.232 | **0.080** | 0.695 | **0.770** | 0.567 |
| `prescribed_only` | `lightgbm` | 85 | 0.626 | 0.792 | 0.690 | **0.226** | 0.114 | 0.709 | 0.685 | 0.472 |
| `prescribed_only` | `xgboost` | 85 | 0.626 | **0.814** | **0.720** | 0.226 | 0.100 | **0.743** | 0.746 | **0.433** |

### 6.3 2023 REACT Native-Grid Spatial Scores — `wildfire_only` (`reports/phase_3/scores.csv`, `[SIMULATED]` vs. native FEDS)

`n_iou = 178`, `n_growth = 145`, `n_false_growth = 64`, `n_brier = 177` (1 saturated tile).

| Model | IoU | Dice | Prec | Rec | Growth IoU | Growth F1 | False Growth | MAE (km²) | Bias (km²) | Dir (°) | `n_dir` | Pixel AP | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `persistence` | **0.581** | **0.670** | 1.000 | 0.581 | 0.000 | 0.000 | 0.000 | 3.061 | -3.061 | — | 0 | 0.126 | 0.098 |
| `iso` | 0.524 | 0.650 | 0.729 | 0.727 | 0.210 | 0.316 | 0.828 | **2.615** | -0.881 | 83.1 | 87 | 0.266 | 0.117 |
| `aniso` | 0.496 | 0.630 | 0.679 | 0.739 | **0.213** | 0.325 | **0.938** | 2.773 | -0.357 | 78.8 | 133 | 0.263 | 0.126 |
| `roth` | 0.501 | 0.629 | 0.729 | 0.706 | 0.161 | 0.253 | 0.712 | 3.322 | -0.262 | 77.3 | 127 | 0.222 | 0.135 |
| `replay_aniso` *(oracle)* | 0.510 | 0.642 | 0.696 | 0.739 | **0.222** | 0.336 | 0.898 | 2.621 | -0.559 | 76.8 | 123 | 0.271 | 0.120 |
| `replay_roth` *(oracle)* | 0.527 | 0.650 | 0.768 | 0.699 | 0.169 | 0.265 | 0.673 | 3.000 | -0.760 | 74.2 | 133 | 0.229 | 0.121 |
| `direct_tree` | 0.470 | 0.600 | 0.616 | 0.779 | 0.195 | 0.299 | 0.897 | 3.684 | 1.068 | 80.2 | 122 | 0.443 | 0.080 |
| `guided_tree` | 0.458 | 0.589 | 0.592 | **0.790** | 0.205 | 0.315 | 0.941 | 3.826 | 1.479 | 74.3 | 128 | 0.457 | 0.080 |
| `direct_net` | 0.452 | 0.590 | 0.587 | 0.778 | **0.222** | **0.341** | 0.953 | 3.078 | 0.455 | **72.4** | 138 | **0.485** | **0.079** |
| `guided_net` *(ungated)* | 0.423 | 0.564 | 0.541 | 0.772 | 0.205 | 0.319 | 0.969 | 3.144 | 0.754 | 80.1 | 140 | 0.418 | 0.080 |
| **`gated`** (`logistic+guided_net`) | 0.485 | 0.607 | 0.657 | 0.750 | **0.180** | 0.278 | **0.544** | 2.977 | **0.093** | 77.7 | 129 | 0.418 | 0.080 |
| **`gated_ca`** (`logistic+aniso`) | **0.528** | 0.648 | 0.743 | 0.724 | 0.186 | 0.282 | **0.517** | 2.694 | -0.742 | 80.1 | 126 | 0.245 | 0.118 |

> **Key Trade-Off (explicitly highlighted):** Relative to the Phase 2.1 `aniso` baseline, **`gated`** cuts false growth on no-growth steps from **`93.8%` to `54.4%`** (**`−39.3 pp`**, paired 95% CI `[-50.9, -27.3] pp`), boosts pixel AP (`0.263 → 0.418`, `+0.156`), cuts Brier (`0.126 → 0.080`, `−0.047`), and near-eliminates mean area bias (`-0.357 → +0.093 km²`), **while reducing growth IoU from `0.213` to `0.180`** (**`−0.034`**, paired 95% CI `[-0.051, -0.015]`) and slightly raising MAE (`2.773 → 2.977 km²`, `+0.204`). `gated_ca` achieves an even stronger false-growth drop (`51.7%`, `−42.1 pp`) with higher total IoU (`0.528`) and a slightly smaller growth-IoU decrease (`0.186`, `−0.027`).

### 6.4 2023 REACT Native-Grid Scores — `prescribed_only` Transfer (`n_iou = 85, n_growth = 72, n_false_growth = 56`, zero refitting)

| Model | IoU | Growth IoU | False Growth | MAE (km²) | Bias (km²) | Pixel AP | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `persistence` | **0.706** | 0.000 | 0.000 | **1.981** | -1.981 | 0.096 | 0.062 |
| `replay_roth` *(oracle)* | 0.616 | 0.085 | 0.481 | 2.177 | -0.289 | 0.140 | 0.097 |
| `roth` | 0.581 | 0.084 | 0.604 | 2.476 | 0.453 | 0.132 | 0.119 |
| `gated_ca` | 0.578 | 0.121 | **0.442** | 2.555 | 0.829 | 0.149 | 0.122 |
| `iso` | 0.565 | **0.155** | 0.869 | 2.257 | 0.748 | 0.173 | 0.117 |
| **`gated`** | 0.547 | 0.131 | 0.469 | 2.695 | 1.249 | 0.263 | 0.059 |
| `aniso` | 0.521 | 0.147 | 0.955 | 2.638 | 1.385 | 0.163 | 0.134 |
| `direct_net` | 0.521 | 0.121 | 0.964 | 2.172 | 0.200 | **0.284** | **0.058** |
| `guided_net` | 0.456 | 0.152 | 1.000 | 2.908 | 2.004 | 0.263 | 0.059 |

### 6.5 Stratification by Horizon & Macro-Region (`wildfire_only`, selected rows)

**By horizon (`reports/phase_3/scores_h.csv`):**

| `h` | `n_iou` / `n_g` / `n_fg` | `gated` IoU / gIoU / FG | `aniso` IoU / gIoU / FG | `gated_ca` IoU / gIoU / FG | `persistence` IoU / MAE |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 12 h | 178 / 115 / 64 | 0.590 / 0.086 / **0.391** | 0.612 / 0.125 / 0.891 | 0.664 / 0.076 / **0.328** | 0.694 / 1.820 |
| 24 h | 161 / 126 / 35 | 0.443 / 0.182 / **0.743** | 0.472 / 0.243 / 0.971 | 0.497 / 0.200 / **0.743** | 0.569 / 3.077 |
| 36 h | 147 / 119 / 28 | 0.398 / 0.230 / **0.821** | 0.420 / 0.267 / 0.964 | 0.438 / 0.255 / **0.821** | 0.506 / 3.870 |
| 48 h | 136 / 113 / 23 | 0.367 / 0.259 / **0.913** | 0.385 / 0.278 / 0.957 | 0.388 / 0.274 / **0.913** | 0.455 / 4.528 |

*Notice the gate's selectivity is strongest at 12 h (`FG: 89.1% → 39.1%`) and weakens at 48 h (`95.7% → 91.3%`) as cumulative growth prevalence climbs from `64.3%` to `83.1%`.*

**By macro-region (`reports/phase_3/scores_region.csv`, `wildfire_only`):**

| Region | `n_iou` / `n_g` / `n_fg` | `gated` IoU / gIoU / FG | `aniso` IoU / gIoU / FG | `gated_ca` IoU / gIoU / FG | `roth` IoU / gIoU / FG |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `southwest` | 46 / 40 / 14 | 0.458 / 0.153 / 0.452 | 0.449 / 0.203 / 0.982 | 0.488 / 0.162 / 0.435 | 0.458 / 0.126 / 0.601 |
| `plains_south` | 38 / 25 / 16 | 0.522 / 0.109 / 0.500 | 0.497 / 0.159 / 0.891 | 0.570 / 0.108 / 0.406 | 0.519 / 0.097 / 0.703 |
| `pacific_nw` | 27 / 19 / 12 | 0.549 / 0.220 / 0.542 | 0.590 / 0.252 / 0.917 | 0.608 / 0.236 / 0.542 | 0.606 / 0.188 / 0.688 |
| `california` | 24 / 23 / 5 | 0.428 / 0.210 / 0.800 | 0.488 / 0.245 / 1.000 | 0.490 / 0.231 / 0.800 | 0.474 / 0.222 / 0.600 |
| `northern_rockies` | 20 / 19 / 6 | 0.453 / 0.216 / 0.444 | 0.478 / 0.228 / 0.833 | 0.476 / 0.217 / 0.444 | 0.476 / 0.192 / 0.611 |
| `rockies_sw` | 11 / 10 / 7 | 0.504 / 0.181 / 0.476 | 0.492 / 0.195 / 1.000 | 0.552 / 0.179 / 0.476 | 0.469 / 0.168 / 1.000 |
| `east_other` | 10 / 8 / 3 | 0.483 / 0.241 / 1.000 | 0.509 / 0.221 / 1.000 | 0.507 / 0.219 / 1.000 | 0.512 / 0.194 / 1.000 |
| `great_basin` | 2 / 1 / 1 | 0.468 / 0.402 / 1.000 | 0.492 / 0.393 / 1.000 | 0.492 / 0.393 / 1.000 | 0.438 / 0.329 / 1.000 |

### 6.6 PREVENT UCI #547 Lagged Fire-Day Proxy (`reports/phase_3/prevent_scores.csv`, `[VERIFIED]`)

| Split | Model | `n` (pos) | AP raw → cal | AUC raw → cal | Brier raw → cal | ECE5 | Platt `[a, b]` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `temporal` | `logistic` | 40 (15) | 0.755 → 0.755 | 0.888 → 0.888 | **0.149 → 0.219** | 0.229 | `[+0.635, +0.862]` |
| `temporal` | `lightgbm` | 40 (15) | 0.740 → 0.740 | **0.892 → 0.892** | 0.139 → 0.301 | 0.311 | `[+0.190, +0.948]` |
| `temporal` | `xgboost` | 40 (15) | 0.719 → **0.261** | 0.887 → **0.113** | 0.136 → **0.449** | 0.417 | **`[-0.331, +1.124]`** |
| `temporal` | `logistic_weather` | 40 (15) | 0.643 → 0.643 | 0.800 → 0.800 | 0.178 → 0.292 | 0.299 | `[+0.336, +0.966]` |
| `temporal` | `climatology` | 40 (15) | 0.375 → 0.375 | 0.500 → 0.500 | 0.363 → 0.363 | 0.358 | — |
| `transfer` | `logistic` | 40 (25) | 0.853 → 0.853 | **0.760 → 0.760** | 0.192 → 0.198 | 0.144 | `[+0.635, +0.862]` |
| `transfer` | `lightgbm` | 40 (25) | 0.726 → 0.726 | 0.659 → 0.659 | 0.224 → 0.231 | **0.089** | `[+0.190, +0.948]` |
| `transfer` | `xgboost` | 40 (25) | 0.700 → **0.541** | 0.668 → **0.332** | 0.228 → **0.271** | 0.136 | **`[-0.331, +1.124]`** |
| `transfer` | `logistic_weather` | 40 (25) | **0.862 → 0.862** | 0.755 → 0.755 | 0.204 → 0.224 | 0.127 | `[+0.336, +0.966]` |
| `transfer` | `climatology` | 40 (25) | 0.625 → 0.625 | 0.500 → 0.500 | 0.246 → 0.246 | 0.108 | — |

**Diagnosis:** Calibration positive rate (`22/30 = 73.3%`) shifted sharply downward in temporal testing (`15/40 = 37.5%`), degrading Brier score across every model. Unconstrained Platt scaling on 30 rows further fit a **negative slope (`a = -0.3315`)** on `prevent_xgboost`, reversing its ranking on both `temporal` (`AUC 0.887 → 0.113`) and `transfer` (`AUC 0.668 → 0.332`).

---

## 7. Baseline Comparisons and Paired Bootstrap Ablations (`reports/phase_3/pairs.csv`, `B = 5,000`, seed `2026`)

Key `wildfire_only` paired incident differences (`model − control`):

| Comparison | IoU Δ `[95% CI]` (`n=178`) | Growth IoU Δ `[95% CI]` (`n=145`) | False Growth Δ `[95% CI]` (`n=64`) | MAE Δ (km²) `[95% CI]` | Pixel AP Δ `[95% CI]` | Brier Δ `[95% CI]` (`n=177`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `gated − aniso` | −0.011 `[-0.031, +0.011]` | **−0.034** `[-0.051, -0.015]` | **−0.393** `[-0.509, -0.273]` | **+0.204** `[+0.014, +0.400]` | **+0.156** `[+0.130, +0.183]` | **−0.047** `[-0.054, -0.040]` |
| `gated_ca − aniso` | **+0.032** `[+0.018, +0.047]` | **−0.027** `[-0.038, -0.018]` | **−0.421** `[-0.527, -0.314]` | −0.078 `[-0.211, +0.040]` | **−0.018** `[-0.027, -0.010]` | **−0.008** `[-0.013, -0.004]` |
| `gated − guided_net` | **+0.062** `[+0.042, +0.083]` | **−0.025** `[-0.034, -0.017]` | **−0.424** `[-0.530, -0.318]` | **−0.167** `[-0.315, -0.024]` | 0.000 `[0, 0]` | 0.000 `[0, 0]` |
| `guided_net − direct_net` | **−0.029** `[-0.045, -0.014]` | −0.017 `[-0.034, +0.000]` | +0.016 `[-0.031, +0.078]` | +0.066 `[-0.186, +0.324]` | **−0.067** `[-0.093, -0.041]` | +0.001 `[-0.001, +0.002]` |
| `guided_tree − direct_tree` | **−0.012** `[-0.023, -0.002]` | +0.009 `[-0.000, +0.019]` | +0.044 `[-0.020, +0.112]` | +0.141 `[-0.071, +0.338]` | +0.014 `[-0.002, +0.032]` | −0.001 `[-0.002, +0.001]` |
| `aniso − replay_aniso` | **−0.015** `[-0.021, -0.008]` | −0.009 `[-0.020, +0.000]` | +0.039 `[-0.020, +0.102]` | **+0.152** `[+0.062, +0.244]` | **−0.008** `[-0.017, -0.001]` | **+0.006** `[+0.003, +0.009]` |
| `roth − replay_roth` | **−0.026** `[-0.038, -0.014]` | −0.008 `[-0.018, +0.003]` | +0.039 `[-0.020, +0.102]` | **+0.322** `[+0.127, +0.522]` | −0.008 `[-0.016, +0.001]` | **+0.014** `[+0.008, +0.020]` |

**Key ablation findings:**
- Adding the growth gate (`gated − guided_net`, `gated_ca − aniso`) reliably cuts false growth by `~40–42 pp` and raises total IoU (`+0.062`, `+0.032`), while consistently trading off `~0.025–0.027` growth IoU.
- **Physics residual guidance helped trees slightly** (`guided_tree − direct_tree` `+0.009` gIoU, `+0.014` pixel AP) **but underperformed `direct_net` for U-Nets on 2023** (`−0.067` pixel AP, `−0.029` IoU). Because selection was frozen to 2019 OOF (`J = 0.2921` vs `0.2844`), `guided_net` remains the shipped Phase 3 model; revisiting this without overfitting requires fresh post-freeze authorization.
- **Weather persistence cost is modest but statistically significant:** Holding issue-hour weather constant reduces total IoU by `−0.015` (`aniso`) and `−0.026` (`roth`) and raises MAE by `+0.152` and `+0.322 km²` vs. hourly weather replay.

### Visualizations (`reports/phase_3/`)

- `tradeoff_and_paired.png` *(created in this finalization pass)* — False-growth vs. growth-IoU Pareto trade-off + paired incident bootstrap 95% CIs.
- `growth_curves.png` — 2023 wildfire PR and reliability curves for `logistic`, `lightgbm`, `xgboost`.
- `native_maps.png` — Native 300 m comparisons (`NM3350110864020230713_0`, `WA4900011988020230818_1`, `CA4185912384020230815_1`, `CO3939110807420230624_0`).
- `prevent_curves.png` — UCI #547 temporal & transfer PR and 5-bin reliability curves showing XGBoost Platt reversal.

---

## 8. Test Coverage, Test Results and Failure Cases

Executed `python -m pytest -v` on Python `3.11.9` / `pytest 9.0.2`: **`67 passed in 9.79s`** (`0 failed`, `0 skipped`, `[VERIFIED]`).

| Test Module | Passed | Scope |
| :--- | :---: | :--- |
| `test_discovery.py` | 2 | Dataset discovery & manifest parsing |
| `test_phase1_1_validation.py` | 9 | Sentinels, mask-aware resampling, units, circular wind |
| `test_phase21.py` | 4 | Clock alignment, projection, integration intervals |
| `test_phase3.py` | 9 | Locked 2024 guard, subpixel overlap, components, right-censoring, temporal gate, offline checkpoint reload, incident leakage, future corruption, packaged zip verification |
| `test_prevent.py` | 4 | Ties/missing cells, `ignition_probability=None`, lagged calendar gap, proxy reload, UCI source check |
| `test_react_physics.py` | 9 | Physics invariants, barriers, wind/slope consistency |
| `test_rothermel_reference.py` | 4 | Albini fuel weighting, curing, extinction roundoff |
| `test_schema_and_adapters.py` | 5 | Canonical schema & adapter contracts |
| `test_splits.py` | 2 | Split leakage checks |
| `test_wavefront.py` | 19 | Directed edge travel, barriers, treatment causality |
| **Total** | **67** | **`100%` passing (`9.79 s`)** |

---

## 9. Computational Performance, GPU, CPU, RAM and Storage Usage

| Stage / Artifact | Measurement | Evidence |
| :--- | :--- | :--- |
| Dataset build (`437` inc, `443` tiles, 4 workers) | `111.91 s` | `reports/phase_3/build.txt` |
| REACT training (3 folds + refit, RTX 4050 CUDA AMP) | `46.86 s`, peak RAM **`1,848.1 MB`**, peak GPU **`378.5 MB`** | `reports/phase_3/training.json` |
| 2023 native-grid evaluation (`266` tiles, CPU) | `31.54 s` | `reports/phase_3/evaluation.txt` |
| PREVENT UCI #547 fit (4 models, CPU) | `0.97 s` | `reports/phase_3/prevent_training.txt` |
| Offline CPU inference `Predictor.predict()` (48 h, 3 engines + `logistic` + `guided_net`) | Warmup `428.09 ms`, **median `229.28 ms`**, **p95 `285.37 ms`** | `reports/phase_3/runtime.json` |
| `artifacts/processed/phase3_v1/` | `457` files, **`244.48 MB`** | Measured on disk |
| `artifacts/models/phase3_v1/` | `11` files, **`1.04 MB`** | Measured on disk |
| `artifacts/benchmarks/phase3_v1/` | `281` files, **`69.82 MB`** | Measured on disk |
| `releases/phase3_v1.zip` | `1` file, **`2.24 MB`** (`2,239,595 B`), SHA-256 `5ef7eb4b...b2dcf` | `reports/phase_3/release.json` |

### Archive & Offline CLI Reproducibility Check (`[VERIFIED]`)

- Archive SHA-256 matched `release.json` (`5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf`, `2,239,595 B`).
- **17/17** zip member SHA-256 hashes matched `release.json`; **8/8** REACT hashes matched `react_freeze.json`; **11/11** disk checkpoint hashes matched `release.json`.
- Extracted to a temp directory and executed `scripts/predict_phase3.py` on standard canonical sample `pyrostack_AR3584609352320190422_g64x64_100m.npz` (`--issue 2019-04-22T19:00:00+00:00`):
  - Extracted-archive CLI matched disk CLI **bit-for-bit (`atol = 0`)**.
  - `growth_probability`: `[0.666937, 0.714720, 0.756619, 0.794268]`; `new_burn_mask` pixel counts: `[0, 315, 407, 516]` (`12 h` gated off since `0.666937 < 0.67`).
  - Horizon prefix consistency: `max |p48[:1] − p12| = 1.19e-7`, `max |p48[:2] − p24| = 0.0`.

---

## 10. Important Source Code Excerpts

**Locked development cohort guard (`scripts/build_phase3.py:21-33`):**
```python
def validate(row):
    eid = row["event_id"]
    if (
        not re.fullmatch(r"[A-Z]{2}\d+(2019|2023)\d{4}", eid)
        or str(row["year"]) != eid[-8:-4]
        or (row["year"], row["split"], row["cohort"])
        not in [
            (2019, "train", "wildfire_only"),
            (2023, "val", "wildfire_only"),
            (2023, "val", "prescribed_only"),
        ]
    ):
        raise ValueError("Development cohort required")
```

**History-safe cumulative gating (`fireline/predictive/forecast.py:19-22`):**
```python
def history_safe(initial, probability, threshold, gate):
    added = (cumulative(probability) >= threshold) & np.asarray(gate)[:, None, None]
    added = np.logical_or.accumulate(added, axis=0) & ~initial
    return added, added | initial
```

**Exact native 300 m area-overlap projection (`fireline/predictive/inputs.py:177-191`):**
```python
def overlap(starts, step, origin):
    edges = origin + 100 * np.arange(65)
    lo = np.maximum(starts[:, None], edges[:-1])
    hi = np.minimum(starts[:, None] + step, edges[1:])
    a = np.maximum(0, hi - lo) / step
    keep = np.flatnonzero(np.isclose(a.sum(1), 1))
    if not len(keep):
        raise ValueError("Empty native interior")
    return keep, a[keep]
```

**PREVENT explicit non-ignition guard (`fireline/predictive/prevent.py:15-22`):**
```python
@dataclass(frozen=True)
class Vulnerability:
    relative_percentile: np.ndarray
    valid: np.ndarray
    factor_percentiles: dict[str, np.ndarray]
    sensitivity_points: np.ndarray
    ignition_probability: None = None
    model: str = "within_grid_rank_v1"
```

---

## 11. Identified Issues, Fixes and Remaining Limitations

### Issues Found & Resolved in This Finalization Pass

1. **`scripts/audit_phase3.py` pandas `"None"` parsing bug (Fixed):** The untracked draft filtered `df.anchor == "None"`, which returned 0 rows because pandas reads CSV `"None"` as `NaN`. Changed to `df.anchor.isna()` (`117` matching 2019 rows).
2. **`scripts/audit_phase3.py` fold vs. `full_train` assertion mismatch (Fixed):** The draft asserted `Predictor.predict()` (`full_train` physics params) matched cached 2019 fold tensors within `1e-6`, failing on fold 0 (max delta `0.0321`) and fold 2 (max delta `0.0063`) because cross-fitting legitimately used `CAL["fold_choices"][fold]`. Fixed to assert `1e-6` against cached `.npz` on `fold == 1` (identical params) AND against `full_train` feature rebuilds on all 21 tiles.

### Unresolved Issues & Known Limitations (Documented Without Unauthorized Changes)

1. **`scripts/predict_phase3.py` incompatibility with compact canonical NPZs:** Passing `artifacts/processed/compact_conus/historical/*.npz` directly to `scripts/predict_phase3.py` raises `TypeError: CanonicalSample.__init__() got an unexpected keyword argument 'operational_domain_mask'` because compact archives store `hr_weather_data`/`lr_weather_data` instead of `weather_data`. Documented in `docs/release_phase3_v1.md` with working Python API path (`_load_incident_for_sim` + `Predictor.predict`). Fixing `predict_phase3.py` to support compact archives directly was deferred to avoid modifying shipped inference code during finalization.
2. **PREVENT ignition probability blocker:** Alberta registry HTTP 403 prevents calibrated ignition probability modeling; `FireDayProxy` tracks fire-day presence only and must not be misrepresented as ignition probability.
3. **PREVENT Platt scaling reversal:** Unconstrained Platt scaling on 30 rows reversed `prevent_xgboost` (`a = -0.3315`); raw scores (`calibrated=False`) must be inspected alongside calibrated scores.
4. **REACT false-growth vs. growth-IoU trade-off:** Gating cuts false growth sharply (`93.8% → 54.4%`) but reduces growth IoU (`0.213 → 0.180`).
5. **Observation & forcing ceilings:** 12-hour FEDS data cannot validate 10-minute tactical progression; issue-hour weather persistence misses diurnal/frontal evolution; single saturated tile `WA4583112045920230721_0` leaves 0 scorable growth cells.
6. **Non-selected `direct_net` outperformed `guided_net` on 2023** (`0.485` vs `0.418` pixel AP, `0.222` vs `0.205` growth IoU), highlighting possible instability of 2019 `J` selection on small sample counts.
7. **Locked 2024 holdout not yet evaluated** (104 wildfire incidents remain sealed).

---

## 12. Assumptions, Scientific Uncertainties and Unverified Claims

- `[ASSUMPTION / UNVERIFIED]` **Real forecast NWP error:** Issue-hour weather persistence is an idealized zero-skill forecast proxy; actual numerical weather prediction (NWP) forecast skill may differ in either direction depending on lead time and frontal passages.
- `[ASSUMPTION / UNVERIFIED]` **Generalization to unseen organizer dataset and 2024 CONUS fires:** Neither the locked 2024 PyroStack holdout nor the unseen organizer dataset has been scored by `phase3_v1`.
- `[ASSUMPTION / UNVERIFIED]` **Suppression/intervention realism:** Predictive probabilities describe unmitigated historical fire observations (which implicitly contain unknown historical firefighting efforts), not counterfactual suppression outcomes.
- `[ASSUMPTION / UNVERIFIED]` **Organizer compute budget & hidden schema:** CPU latency (`229 ms` median) was measured on a 16-core laptop with `torch.set_num_threads(2)`; latency under organizer hardware constraints is unverified.

---

## 13. Repository Structure and Files Created/Modified in Phase 3

- **Core code (Astra commits `a21e5c9`–`b5b84f9`):** `fireline/predictive/{__init__,forecast,inputs,network,prevent}.py`, `fireline/data/adapters/pyrostack.py`, `pyproject.toml`.
- **Scripts (Astra):** `scripts/{build_phase3,train_phase3,evaluate_phase3,plot_phase3,predict_phase3,train_prevent,package_phase3}.py`.
- **Tests (Astra):** `tests/{test_phase3,test_prevent}.py`.
- **Release & artifacts (Astra):** `releases/phase3_v1.zip`, `artifacts/models/phase3_v1/*` (gitignored), `artifacts/processed/phase3_v1/*` (gitignored), `reports/phase_3/{build.txt,samples.csv,thresholds.csv,training.json,training.txt,react_freeze.json,evaluation.txt,growth.csv,growth_scores.csv,incidents.csv,pairs.csv,progression.csv,reliability.csv,scores.csv,scores_h.csv,scores_region.csv,growth_curves.png,native_maps.png,prevent_manifest.csv,prevent_predictions.csv,prevent_scores.csv,prevent_training.txt,prevent_curves.png,release.json}`.
- **Added / finalized in this completion pass:**
  - `scripts/audit_phase3.py` *(fixed & committed)*
  - `reports/phase_3/grid_audit.csv` *(committed)*
  - `reports/phase_3/runtime.json` *(generated & committed)*
  - `scripts/plot_phase3_tradeoff.py` & `reports/phase_3/tradeoff_and_paired.png` *(created & committed)*
  - `docs/dataset_card_phase3.md`, `docs/model_card_react.md`, `docs/model_card_prevent.md`, `docs/release_phase3_v1.md` *(created & committed)*
  - `README.md` *(status + Phase 3 links updated)*
  - `reports/phase_3/PHASE_3_CONSOLIDATED_REPORT.md` *(this report)*
- **Untouched:** `datasets/` (read-only, gitignored), `backend/`, `frontend/`, `fireline/contain/`, and all Phase 1/1.1/2/2.1 reports & checkpoints.

---

## 14. Git Commit History (Phase 3)

Pre-finalization Astra commits on `main` (since Phase 2.1 checkpoint `6519661`):
- `a21e5c9` (`2026-12-21`) — `feat(data): build issue-time cluster windows and native FEDS overlap weights`
- `e2fc3ea` (`2026-12-21`) — `feat(react): cross-fit growth classifiers and direct and residual spatial predictors`
- `d09f762` (`2026-12-21`) — `feat(react): validate frozen forecasts on native grids and ship offline inference`
- `456a681` (`2026-12-21`) — `feat(prevent): rank environmental susceptibility and audit lagged fire-day proxies`
- `b5b84f9` (`2026-12-21`) — `build(ml): bundle verified offline checkpoints and harden prediction inputs`

Finalization commits added immediately after generating this report:
- `fix(eval): finalize Phase 3 grid audit, runtime benchmark and trade-off plot` (`scripts/audit_phase3.py`, `reports/phase_3/grid_audit.csv`, `reports/phase_3/runtime.json`, `scripts/plot_phase3_tradeoff.py`, `reports/phase_3/tradeoff_and_paired.png`)
- `docs: add Phase 3 dataset/model cards, release guide and consolidated report` (`docs/dataset_card_phase3.md`, `docs/model_card_react.md`, `docs/model_card_prevent.md`, `docs/release_phase3_v1.md`, `README.md`, `reports/phase_3/PHASE_3_CONSOLIDATED_REPORT.md`)

*(Verify exact final commit hashes with `git log -n 7 --oneline`.)*

---

## 15. Official Problem Statement Requirement Compliance

| Requirement | Phase 3 Status | Notes |
| :--- | :---: | :--- |
| `64 × 64` grid, `100 m` resolution, `10 min` step (`40.96 km²`) | **Compliant** `[VERIFIED]` | Physics rollouts & `Predictor.predict()` enforce exact grid/tick/resolution |
| Offline-capable core functionality | **Compliant** `[VERIFIED]` | `releases/phase3_v1.zip` verified offline (`229 ms` median CPU) |
| **PREVENT** susceptibility / ignition / vulnerability | **Partial (blocker disclosed)** `[VERIFIED]` | Relative within-grid susceptibility complete; calibrated ignition probability blocked (HTTP 403 / data limits) |
| **REACT** physics + predictive AI | **Compliant** `[VERIFIED]` | Frozen `logistic` + `guided_net` suite evaluated on native 300 m grids vs. physics baselines |
| **CONTAIN** multi-agent coordination | **Deferred to Phase 4** | Intervention interface preserved untouched |
| Unseen organizer dataset compatibility | **Compliant (architecture)** `[VERIFIED]` | `from_canonical()` enforces required fields & raises explicit errors on missing data |
| No fabrication of unavailable science / metrics | **Compliant** `[VERIFIED]` | `ignition_probability=None`, 12 h FEDS native scoring, failed Platt calibration reported verbatim |

---

## 16. Recommended Next Steps and Phase 4 Readiness Verdict

### Phase 4 Readiness Verdict: **CONDITIONAL GO (Research & Containment Simulation Ready; Locked 2024 Holdout Unopened)**

- **Ready for Phase 4 (`CONTAIN`):** The deterministic `WildfireSimEnv` physics engine, stable intervention interface, offline `REACT` forecast bundle (`releases/phase3_v1.zip`, `229 ms` median CPU), and `PREVENT` relative susceptibility map are verified (`67/67` tests passing) and ready to serve as inputs to multi-agent firefighting coordination without modifying Phase 3 frozen checkpoints.
- **Not yet ready for operational deployment or final benchmark claims:**
  1. **Locked 2024 evaluation:** Define and authorize a single, zero-tuning frozen evaluation protocol on the 104 locked 2024 wildfire incidents (including explicit handling of any compact-vs-standard loader adapter and cluster-window recovery) once ready for final grading.
  2. **Compact NPZ CLI wrapper:** Add compact-archive loading support to `scripts/predict_phase3.py` so CLI inference works seamlessly on `artifacts/processed/compact_conus/` samples.
  3. **PREVENT ignition data:** If an authoritative discovery-independent ignition dataset with negative weather days becomes accessible (or is provided by organizers), build a true ignition probability model; otherwise retain `ignition_probability = None`.
  4. **Phase 4 (`CONTAIN`):** Implement constrained multi-agent firefighting policies (crews/engines/air support, travel/cooldowns/water/line-construction budgets) on top of `WildfireSimEnv` + `InterventionBuffer`, evaluating containment effectiveness against unmitigated baselines and forecast-uncertainty-aware dispatch using `gated`/`gated_ca` vs. `direct_net` probabilities.

---

## Additional Verification Evidence Required

An independent technical reviewer verifying Phase 3 without opening every sub-report may inspect:
1. `reports/phase_3/release.json` and `reports/phase_3/react_freeze.json` alongside `releases/phase3_v1.zip` SHA-256 (`5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf`).
2. `reports/phase_3/tradeoff_and_paired.png`, `growth_curves.png`, `native_maps.png`, and `prevent_curves.png`.
3. `reports/phase_3/pairs.csv`, `scores.csv`, `scores_h.csv`, `scores_region.csv`, `growth_scores.csv`, `prevent_scores.csv`, `grid_audit.csv`, and `runtime.json`.
4. `docs/dataset_card_phase3.md`, `docs/model_card_react.md`, `docs/model_card_prevent.md`, and `docs/release_phase3_v1.md`.
5. `pytest -v` output confirming `67 passed in 9.79s`.
