# Generalized Forecast & Reconstruction Evaluation (Disjoint PyroStack `2023`)

Evaluated strictly on `10` incident-disjoint, spatial-bbox-disjoint PyroStack `2023` `wildfire_only` fires (`118,620` burnable cell-checkpoints across `ck ∈ {12, 24, 36}`; **synthetic Phase 2.1 CA supervision** + `fireline.observability` corruptions; zero `2024`, zero `D20`, zero `BLACKOUT` data). Raw data: [`observability_eval_raw.json`](observability_eval_raw.json). Figure: [`figures/p9_fig01_reconstruction_2023.png`](figures/p9_fig01_reconstruction_2023.png).

## 1. Independent `2019` Transition Model (`GroupKFold` by `event_id`, `n=8,000`, `70` positives = `0.875%`)

| Model | Brier | Log Loss | ROC-AUC | AP | ECE |
|---|---:|---:|---:|---:|---:|
| **`logistic_linear` (SELECTED)** | **0.00869** | **0.04421** | **0.83166** | **0.03265** | **0.00125** |
| `hist_gbdt` | 0.00900 | 0.05525 | 0.75137 | 0.03024 | 0.00491 |

*Important regime note:* Phase 2.1 `AnisotropicCAModel(base_ros_ms=0.005)` produces a very sparse ignition rate (`0.875%` positive transitions vs `19.7%` in THE BLACKOUT) and constant burnable fuel density proxy (`0.65`).

## 2. Disjoint `2023` Validation — Six Reconstruction Baselines

| Method | Mean Brier | Mean Log Loss | Mean AP | Mean ROC-AUC | `affected_now` IoU |
|---|---:|---:|---:|---:|---:|
| `latest_obs` | 0.0407 | 0.5656 | 0.1524 | **0.7419** | 0.3773 |
| `spatial_interp` | 0.0242 | 0.1263 | 0.2495 | 0.7373 | 0.6586 |
| `physics_only` (`use_obs=False`) | 0.0020 | 0.0392 | 0.2497 | 0.6273 | 0.9410 |
| `bayesian_no_delay` | 0.0020 | 0.0389 | 0.2498 | 0.6325 | 0.9417 |
| `bayesian_no_reliability` (`r=0.85`) | **0.0018** | **0.0336** | **0.2849** | 0.6855 | **0.9611** |
| `generalized_hybrid` (full) | 0.0019 | 0.0365 | 0.2647 | 0.6552 | 0.9508 |

## 3. Honest Interpretation
- `generalized_hybrid` reduced mean Brier by **`95.3%`** vs `latest_obs` (`0.0407 → 0.0019`) and **`92.1%`** vs `spatial_interp` (`0.0242 → 0.0019`), raising `affected_now` IoU from `0.3773 / 0.6586` to **`0.9508`**.
- `bayesian_no_reliability` slightly edged `generalized_hybrid` (`Brier 0.0018` vs `0.0019`, `IoU 0.9611` vs `0.9508`) because `r=0.85` gave slightly stronger observation weight on the clean synthetic nominal stream than `r_base * (0.45 + 0.55 q)`.
- Low `new_3` (`0.13%` prevalence) and `burning_now` (`0.17%` prevalence) base rates under slow `base_ros_ms=0.005` mechanics compress 4-target mean AUC relative to `affected_now` AUC.
