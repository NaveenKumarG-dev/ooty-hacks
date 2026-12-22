# Historical Ignition Transition Model Report

Trained strictly on `core_reference/historical_transitions.csv` (`12,120` rows across `120` distinct `scenario_id` groups, base positive rate `0.19686`, `2,386` positive ignitions) via `scripts/blackout_train_transition.py`.

## Validation Protocol

- **Split:** `GroupKFold(n_splits=5)` grouped by `scenario_id` — zero scenario overlap between train and validation folds; `scenario_id` never used as a feature.
- **Preprocessing:** Fold-local median imputation for the `303` missing `moisture` rows + binary `moisture_missing` indicator + fold-local standardization for logistic models.
- **Artifact:** `artifacts/blackout/transition_model.pkl` (summary in [`transition_model_summary.json`](transition_model_summary.json)).

## 5-Fold Grouped Out-of-Fold Comparison

| Model | Log Loss | Brier | ROC-AUC | Avg Precision | ECE | F1@0.5 | Pred / Obs Ignitions |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`logistic_linear` (SELECTED)** | **0.37139** | **0.11657** | 0.83176 | **0.57615** | 0.00862 | 0.46881 | **2386.14 / 2386.00** |
| `logistic_physics` | 0.37146 | 0.11658 | **0.83180** | 0.57559 | 0.00677 | **0.47163** | 2385.90 / 2386.00 |
| `xgboost` | 0.37446 | 0.11754 | 0.82885 | 0.56730 | **0.00425** | 0.46555 | 2376.26 / 2386.00 |
| `hist_gbdt` | 0.37601 | 0.11800 | 0.82700 | 0.56373 | 0.00681 | 0.46974 | 2378.73 / 2386.00 |

`logistic_linear` achieved the best log loss, Brier score, and average precision while being maximally interpretable, fast for `64×64` vectorized 8-neighbor inference, and physically monotonic across every driver.

## Learned Coefficients (Raw Feature Scale, Refitted on All 120 Historical Scenarios)

| Feature | Coefficient | Physical Sign Check |
|---|---:|---|
| `intercept` | `-1.12991` | — |
| `fuel_density` | `+3.09980` | Higher fuel → higher ignition probability (`0.2→0.8`: `0.0798 → 0.3579`) — **PASS** |
| `moisture` | `-5.20602` | Higher moisture → lower ignition probability (`0.1→0.4`: `0.2701 → 0.0720`) — **PASS** |
| `moisture_missing` | `+0.10384` | Missing-moisture slice calibrated (`mean_pred=0.18151` vs `obs=0.18152`, `n=303`) |
| `slope_deg` | `+0.04542` | Uphill → higher probability (`-15°→+20°`: `0.1001 → 0.3529`) — **PASS** |
| `wind_toward_target_ms` | `+0.12267` | Tailwind → higher probability (`-5→+8 m/s`: `0.1064 → 0.3698`) — **PASS** |
| `distance_m` | `-0.00893` | Shorter step → higher probability (`100→141.42 m`: `0.1803 → 0.1319`) — **PASS** |

## Calibration Note on Multi-Neighbor Noisy-OR

Pointwise edge probabilities are calibrated for single-neighbor transition records in `historical_transitions.csv`. When combined across 8 simultaneous active neighbors via the conditional-independence noisy-OR assumption in `assimilation.py`, the resulting unscaled spread rate (`rate_scale=1.0`) over-ignites on `CAL01` because active neighbors are spatially correlated. A single scalar `rate_scale` is therefore selected strictly on `CAL01` (with Leave-One-Checkpoint-Out sensor fitting) and held frozen for `BLIND01` and `BLIND02`.
