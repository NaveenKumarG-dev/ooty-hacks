# Model Card — REACT Issue-Time Predictive Suite (`phase3_v1`)

## Summary

`phase3_v1` pairs an **incident-level growth gate** with a **physics-guided residual spatial U-Net** to issue cumulative and new-burn probability forecasts at `12, 24, 36, 48 h` on a `64 × 64` (100 m) grid using only issue-time fire state, static terrain/fuels, and single-hour issue weather (`weather_mode="issue_persistence"`). It **never** modifies `WildfireSimEnv` or the intervention solver.

- **Selected pair (chosen on 2019 3-fold OOF only):**
  - Growth gate: **`logistic`** (24 parameters; OOF log-loss `0.5841`, Platt cal `[0.4223, 0.5780]`, frozen threshold **`0.67`**)
  - Spatial model: **`guided_net`** (`ProgressionNet(guided=True)`, **69,613** parameters; OOF `J = 0.2921`, Platt cal `[0.8454, -0.1756]`, frozen threshold **`0.20`**)
- **Frozen hashes:** Pinned in `reports/phase_3/react_freeze.json` and `reports/phase_3/release.json`.
- **Training compute:** NVIDIA GeForce RTX 4050 Laptop GPU (`46.86 s`, peak RAM `1,848.1 MB`, peak GPU `378.5 MB`, seed `2026`, `torch.use_deterministic_algorithms(True)`).
- **CPU inference latency:** **229.28 ms median**, **285.37 ms p95** for full 48 h rollout (all 3 physics engines + features + `logistic` + `guided_net`; warmup `428.09 ms`, 20 measured calls on 2019 tiles).

## Inputs & Architecture

- **28 spatial channels (`CHANNELS`):**
  - 23 `DIRECT` channels: `initial`, `distance`, `density`, `slope`, `up_e`, `up_n`, `elevation`, `canopy`, `grass`, `shrub`, `timber`, `burnable`, `east`, `north`, `downwind`, `m1`, `m10`, `m100`, `herb`, `woody`, `hour`, `area`, `frp`.
  - 5 physics-guidance channels: binary arrival masks (`iso`, `aniso`, `roth`) and normalized headroom (`eta_aniso`, `eta_roth`).
- **23 regional summary features (`summary`):** Used by the growth classifiers (`hours`, `area`, `perimeter`, `clusters_density`, `frp_max`, `frp_mean`, `relief`, `speed`, 12 near-front means within `distance <= 0.25`, and `log1p` newly burned counts from `iso`, `aniso`, `roth`).
- **Physics residual offset (`prior_logit`):** `guided_net` and `guided_tree` add their output to `-3.5 + 1.1*iso + 1.3*aniso + 1.1*roth`.
- **Monotonicity & history safety:** Probabilities are clipped to `[0, 1]` and accumulated via `np.maximum.accumulate` over horizons. Initial cells have new-burn probability pinned to `0`. `history_safe()` guarantees cumulative masks never lose previously burned cells.
- **Uncertainty:** Per-cell binary Shannon entropy in bits (`[0, 1]`).

## 2019 Cross-Fitted Model Selection (No 2023 or 2024 Exposure)

| Role | Model | Complexity | Calibration `[a, b]` | Frozen Threshold | 2019 OOF Criterion | Selected? |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Growth gate | **`logistic`** | 24 params | `[0.4223, 0.5780]` | **`0.67`** | log-loss **`0.5841`** | **Yes** |
| Growth gate | `lightgbm` | 397 leaves | `[0.3330, 0.4923]` | `0.68` | log-loss `0.6042` | No |
| Growth gate | `xgboost` | 446 leaves | `[0.2627, 0.5587]` | `0.68` | log-loss `0.6089` | No |
| Spatial | **`guided_net`** | 69,613 params | `[0.8454, -0.1756]` | **`0.20`** | `J` = **`0.2921`** | **Yes** |
| Spatial | `guided_tree` | 1,125 leaves | `[0.7468, -0.3445]` | `0.17` | `J` = `0.2912` | No |
| Spatial | `direct_tree` | 1,125 leaves | `[0.8334, -0.1907]` | `0.20` | `J` = `0.2902` | No |
| Spatial | `direct_net` | 69,073 params | `[0.8790, -0.2780]` | `0.20` | `J` = `0.2844` | No |

*`J = 0.7 × mean_incident(growth IoU) + 0.3 × mean_incident(total IoU)` on native 300 m grids.*

## 2023 Native-Grid Validation (`wildfire_only`, 178 incidents)

| Model | IoU | Growth IoU | False Growth | MAE (km²) | Bias (km²) | Dir Err (°) | Pixel AP | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `persistence` | 0.581 | 0.000 | 0.000 | 3.061 | -3.061 | — | 0.126 | 0.098 |
| `iso` | 0.524 | 0.210 | 0.828 | 2.615 | -0.881 | 83.1 | 0.266 | 0.117 |
| `aniso` | 0.496 | **0.213** | **0.938** | 2.773 | -0.357 | 78.8 | 0.263 | 0.126 |
| `roth` | 0.501 | 0.161 | 0.712 | 3.322 | -0.262 | 77.3 | 0.222 | 0.135 |
| `replay_aniso` *(oracle)* | 0.510 | 0.222 | 0.898 | 2.621 | -0.559 | 76.8 | 0.271 | 0.120 |
| `replay_roth` *(oracle)* | 0.527 | 0.169 | 0.673 | 3.000 | -0.760 | 74.2 | 0.229 | 0.121 |
| `direct_tree` | 0.470 | 0.195 | 0.897 | 3.684 | 1.068 | 80.2 | 0.443 | 0.080 |
| `guided_tree` | 0.458 | 0.205 | 0.941 | 3.826 | 1.479 | 74.3 | 0.457 | 0.080 |
| `direct_net` | 0.452 | **0.222** | 0.953 | 3.078 | 0.455 | 72.4 | **0.485** | **0.079** |
| `guided_net` *(ungated)* | 0.423 | 0.205 | 0.969 | 3.144 | 0.754 | 80.1 | 0.418 | 0.080 |
| **`gated`** (`logistic + guided_net`) | 0.485 | **0.180** | **0.544** | 2.977 | 0.093 | 77.7 | 0.418 | 0.080 |
| **`gated_ca`** (`logistic + aniso`) | **0.528** | 0.186 | **0.517** | 2.694 | -0.742 | 80.1 | 0.245 | 0.118 |

*Sample counts: `n_iou = 178`, `n_growth = 145`, `n_false_growth = 64`, `n_brier = 177` (1 fully-burned tile).*

### Critical False-Growth vs. Growth-IoU Trade-Off

- **`gated` vs. `aniso`:** Cuts false growth by **−39.3 percentage points** (`93.8% → 54.4%`, paired 95% CI `[-50.9, -27.3] pp`), improves pixel AP (`0.263 → 0.418`, `+0.156`) and Brier (`0.126 → 0.080`, `−0.047`), and reduces area bias magnitude (`−0.357 → +0.093 km²`), **at the cost of lower growth IoU** (`0.213 → 0.180`, `−0.034`, 95% CI `[-0.051, -0.015]`) and slightly higher MAE (`2.773 → 2.977 km²`, `+0.204`).
- **`gated_ca` vs. `aniso`:** Stronger false-growth reduction (`93.8% → 51.7%`, `−42.1 pp`) and higher total IoU (`0.496 → 0.528`, `+0.032`), with a smaller growth-IoU penalty (`0.213 → 0.186`, `−0.027`).
- **`direct_net` vs. `guided_net`:** On 2023 wildfires, the non-selected `direct_net` beat `guided_net` on pixel AP (`0.485` vs `0.418`, delta `−0.067`), total IoU (`0.452` vs `0.423`), and growth IoU (`0.222` vs `0.205`, CI `[-0.034, 0.000]`). Per protocol, selection stayed frozen to 2019 OOF.

### Growth Gate Discrimination (`wildfire_only`, `h = 0`, `n = 178`, prevalence `0.750`)

- `logistic`: AP `0.845`, AUC `0.649`, Brier `0.179`, ECE `0.051`, Precision `0.810`, Recall `0.791`, FG `0.558`.
- `lightgbm`: AP `0.848`, AUC `0.656`, Brier `0.182`, ECE `0.068`, Precision `0.814`, Recall `0.611`, FG `0.418`.
- `xgboost`: AP `0.847`, AUC `0.664`, Brier `0.182`, ECE `0.065`, Precision `0.821`, Recall `0.665`, FG `0.435`.

## Prescribed-Fire Transfer (`prescribed_only`, 85 incidents, zero refitting)

- `persistence`: IoU `0.706`, growth IoU `0.000`, FG `0.000`.
- `gated`: IoU `0.547`, growth IoU `0.131`, FG `0.469` (vs `aniso` IoU `0.521`, growth IoU `0.147`, FG `0.955`).
- `gated_ca`: IoU `0.578`, growth IoU `0.121`, FG `0.442`.
- `replay_roth`: IoU `0.616`, growth IoU `0.085`, FG `0.481`.

## Intended Use, Limitations & Locked Holdout Status

- **Intended use:** Offline research and baseline comparison for short-range (12–48 h) wildfire progression forecasting on 64 × 64 (100 m) CONUS tiles.
- **Not validated for:** Real-time life-safety decisions, Alaska/non-CONUS domains, active suppression counterfactuals, or 10-minute tactical spread verification.
- **Locked 2024 holdout:** **Not evaluated** in Phase 3. Remains strictly closed pending explicit authorization for final locked evaluation.
