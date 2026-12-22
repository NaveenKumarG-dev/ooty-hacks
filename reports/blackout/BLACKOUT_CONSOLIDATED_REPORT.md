# FIRELINE — Mission 01: THE BLACKOUT Consolidated Scientific Report

> [!IMPORTANT]
> **Status: COMPLETED (Offline Research Benchmark).** All 40,960 blind prediction records (`BLIND01` + `BLIND02`), 15 experiment-derived scientific figures, independent verification (`11/11 PASS`), additive FastAPI endpoints, and full regression suite (`262/262 PASS`, zero regressions on the 238 existing tests) are complete. Outputs represent a **synthetic research benchmark** — not validated operational firefighting guidance.

## 1. Official Problem Statement
Reconstruct hidden evolving wildfire states from sparse, delayed, noisy, and contradictory multi-source observations under abrupt wind shifts (`64×64` grid, `100 m` resolution, `10 min` step), forecast cell-level probabilities of active burning (`burning_now`), cumulative affected state (`affected_now`), and newly affected areas at `+30 min` (`new_affected_3`) and `+60 min` (`new_affected_6`), and optimize simulated containment using the exact six authorized resources (`U1`–`U6`).

## 2. Requirement-to-Implementation Mapping

| Objective / Requirement | Classification | Evidence |
|---|---|---|
| Raw data audit, SHA-256 manifest, QC cleaning | **COMPLETED** | `DATASET_MANIFEST.json`, `DATA_QUALITY_REPORT.md`, `quality_control.py` |
| Strict temporal causality & 15-checkpoint mutation tests | **COMPLETED** | `packet_store.py`, `TEMPORAL_LEAKAGE_AUDIT.md`, `15/15 PASS` |
| Robust vector wind reconstruction & shift detection | **COMPLETED** | `weather.py`, `WEATHER_RECONSTRUCTION_REPORT.md` |
| Grouped-CV ignition transition model | **COMPLETED** | `transition_model.py`, `TRANSITION_MODEL_REPORT.md` |
| Multi-source thermal sensor reliability & fusion | **COMPLETED** | `sensor_fusion.py`, `SENSOR_RELIABILITY_REPORT.md` |
| Age-structured Bayesian state assimilation + delayed replay | **COMPLETED** | `assimilation.py`, `STATE_ASSIMILATION_MATHEMATICS.md` |
| Paired 30/60-min new-spread forecasts & uncertainty | **COMPLETED** | `forecasting.py`, `CAL01_EVALUATION.md` |
| Stress testing (10 controlled perturbations on `CAL01`) | **COMPLETED** | `ROBUSTNESS_REPORT.md`, `stress_test_results.json` |
| Fixed 6-unit containment adapter (`U1`–`U6`) | **COMPLETED** | `containment_adapter.py`, `CONTAINMENT_EVALUATION.md` |
| Final blind submission (`40,960` rows, zero blind tuning) | **COMPLETED** | `outputs/blackout/blackout_submission.csv`, `SUBMISSION_VALIDATION.md` |
| Additive FastAPI router (`/api/v1/blackout/...`) | **COMPLETED** | `fireline/blackout/api.py`, `backend/app.py`, `FRONTEND_HANDOVER.md` |
| 15 scientific figures + CSV data | **COMPLETED** | `reports/blackout/figures/`, `reports/blackout/figure_data/` |
| Independent verifier & full pytest suite | **COMPLETED** | `11/11 PASS`, `262/262 pytest PASS` |
| Phase 8.4 adaptive fleet-sizing | **DEFERRED** | Suspended per mission instructions |
| Blind scenario accuracy validation | **DEFERRED** | Ground truth withheld by organizers (never fabricated) |

## 3. Dataset Audit Summary
Ten official CSVs extracted untouched from `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` (`ECC1ED79...`). Key findings verified independently: `4,186 → 4,096` terrain cells (`90` exact dups, `0` conflicts, `186` `ft→m`, `206` rock cells matching `CAL01` `burnable==0` identically), `60,533` thermal packets (`1,354` dups, `1,977` null, `2,102` `-999`, `3,168` OOB, `27,778` `pct`, delay `0–12`), `4,087` weather packets (`171` dups, `2,063` `km/h`, extreme outliers up to `342`/`721°`), `12,120` historical transition rows (`120` scenarios, `303` null moisture, 8-neighbor distances `{100.0, 141.42} m`), and empirical `CAL01` active burn duration `~5–6` steps (`50–60 min`). Details: [`DATA_QUALITY_REPORT.md`](DATA_QUALITY_REPORT.md).

## 4. Mathematical Formulation & Justification
Full equations in [`STATE_ASSIMILATION_MATHEMATICS.md`](STATE_ASSIMILATION_MATHEMATICS.md): `(D+2)`-state age-structured Bayesian filter (`D=5`), 8-neighbor noisy-OR using grouped-CV `logistic_linear` edge probabilities scaled by `rate_scale=0.50`, robust `(u, v)` wind fields with MAD gating and shift segmentation, 10-bin smoothed thermal histograms mixed with `Uniform(0,1)` outlier density weighted by empirical `r_source × (0.45 + 0.55 q)` (`conflict × 0.65`, `max_step_llr=4.0`), and `M=256` paired stochastic trajectories guaranteeing exact probabilistic coherence.

## 5. Temporal Leakage Prevention
`CausalPacketStore.get_available_packets()` enforces `scenario_id == s AND event_step <= t AND available_step <= t`. Both corrupting and dropping every unavailable packet produced **bit-identical** outputs across all **15/15 checkpoints**. Details: [`TEMPORAL_LEAKAGE_AUDIT.md`](TEMPORAL_LEAKAGE_AUDIT.md).

## 6. Weather Modelling & Wind Shifts
Physical vector `(u, v)` reconstruction (never averaging angles) detected two causal wind shifts each in `CAL01` (steps `23, 44`), `BLIND01` (`26, 50`), and `BLIND02` (`20, 44`). Removing robust weather hurt all four `CAL01` metrics (`Brier 0.0512 → 0.0530`). Details: [`WEATHER_RECONSTRUCTION_REPORT.md`](WEATHER_RECONSTRUCTION_REPORT.md).

## 7. Transition Model Selection (`GroupKFold`, 120 Scenarios)
`logistic_linear` beat `logistic_physics`, `xgboost`, and `hist_gbdt` on log loss (`0.37139`), Brier (`0.11657`), and AP (`0.57615`), matching total ignitions (`2386.14 / 2386.00`) and passing **5/5** physical monotonicity checks. Details: [`TRANSITION_MODEL_REPORT.md`](TRANSITION_MODEL_REPORT.md).

## 8. Multi-Source Thermal Sensor Fusion (`CAL01`)
Empirical reliability ordering: `GROUND_A` (`0.834`, TPR `1.000`, FPR `0.075`, cooled FA `0.078`) > `DRONE_A` (`0.797`) > `SAT_A` (`0.784`, cooled FA `0.181`) > `DRONE_B` (`0.755`, FPR `0.139`). Details: [`SENSOR_RELIABILITY_REPORT.md`](SENSOR_RELIABILITY_REPORT.md).

## 9. `CAL01` Evaluation — Baselines, Ablations & Four Targets (`LOCO`, `M=128`)

| Experiment | Mean Brier | Mean Log Loss | Mean AP | Mean ROC-AUC |
|---|---:|---:|---:|---:|
| `A_latest_thermal` | 0.1708 | 1.4120 | 0.1936 | 0.5845 |
| `B_interp_only` | 0.1319 | 0.4461 | 0.2432 | 0.6281 |
| `C_physics_only` | 0.1388 | 2.2077 | 0.1509 | 0.5007 |
| `D_transition_only` (no obs) | 0.0548 | 0.2473 | 0.4873 | 0.9015 |
| `E_assim_no_uncertainty` | 0.0531 | 0.3052 | 0.4890 | 0.8810 |
| **`F_full_uncertainty` (SELECTED)** | **0.0512** | **0.2017** | **0.5227** | **0.9199** |
| `F_trend_forecast` | 0.0513 | 0.2024 | 0.5206 | 0.9195 |
| `Abl_no_reliability` | 0.0543 | 0.2197 | 0.4909 | 0.9071 |
| `Abl_no_delayed` | 0.0531 | 0.2247 | 0.5036 | 0.9098 |
| `Abl_no_robust_wx` | 0.0530 | 0.2180 | 0.5051 | 0.9127 |

Per-target (`F_full_uncertainty`, burnable `n=19,450`):
- `burning_now`: `Brier=0.0503`, `LL=0.1889`, `AUC=0.9205`, `AP=0.4616`, `ECE=0.0214`, `F1@0.15=0.5079`.
- `affected_now`: `Brier=0.0549`, `LL=0.2067`, **`AUC=0.9804`, `AP=0.9604`**, `ECE=0.0402`, **`F1@0.5=0.8895`, `IoU@0.5=0.8010`**.
- `new_affected_3`: `Brier=0.0382`, `LL=0.1648`, `AUC=0.8849`, `AP=0.2550`, `ECE=0.0151`, `F1@0.10=0.3417`.
- `new_affected_6`: `Brier=0.0614`, `LL=0.2465`, `AUC=0.8939`, `AP=0.4140`, `ECE=0.0251`, `F1@0.15=0.4815`.

Every component strictly improved every aggregate metric over its ablation. Full per-checkpoint breakdown (`ck 18..66`): [`CAL01_EVALUATION.md`](CAL01_EVALUATION.md).

## 10. Stress Tests & Uncertainty Response (`CAL01`)
Duplicate packets yielded identical metrics (`0.0511`); 15% corrupted weather outliers (`0.0509`) and 80% missing weather (`0.0510`) were neutralized; total thermal blackout degraded smoothly to `0.0549` (AUC `0.9733`). Adversarial 20% flipped readings degraded Brier to `0.0661` while raising entropy `+13.3%` (`0.1432 → 0.1622`). Details: [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md).

## 11. Fixed 6-Unit Containment (`U1`–`U6`, Persistent State)
Zero constraint violations across all policies. Against `1,285.58` cumulative 60-min new burned cells (`±19.81` std): `rolling_milp_fixed6` avoided `+0.17` cells (`9.0 ms`), `predictive_single_state` avoided `+0.92` (`18.5 ms`), and `predictive_uncertainty_aware` avoided `+0.79` (`71.6 ms`). Six corner-staged single-cell units without replenishment are severely resource-constrained against a fire of this scale; differences are well within ensemble variance. Details: [`CONTAINMENT_EVALUATION.md`](CONTAINMENT_EVALUATION.md).

## 12. Runtime, Verification, Tests & Integration
- **Runtime:** `19.09 s` end-to-end offline for all 15 checkpoints (`M=256`, `0.80–1.58 s/checkpoint`, CPU-only). Details: [`RUNTIME_BENCHMARKS.md`](RUNTIME_BENCHMARKS.md).
- **Independent Verification:** `11/11 PASS` ([`INDEPENDENT_VERIFICATION.md`](INDEPENDENT_VERIFICATION.md)).
- **Regression Suite:** **`262/262 PASSED`** (`238` existing + `24` new BLACKOUT tests; [`TEST_RESULTS.md`](TEST_RESULTS.md)).
- **Blind Outputs:** `outputs/blackout/blackout_submission.csv` (`40,960` rows, SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`; [`SUBMISSION_VALIDATION.md`](SUBMISSION_VALIDATION.md)).
- **API Integration:** Additive `/api/v1/blackout/...` router mounted in `backend/app.py`; zero breaking changes ([`FRONTEND_HANDOVER.md`](FRONTEND_HANDOVER.md)).
- **Frozen Releases:** `phase52_v4.zip`, `fireline_phase6_integration.zip`, and `phase3_v1.zip` SHA-256 verified intact.

## 13. Scientific Limitations & Reproducibility
Key limitations (single calibration scenario, withheld blind truth, noisy-OR scalar calibration, unobserved future wind shifts, synthetic barrier semantics) are documented honestly in [`LIMITATIONS.md`](LIMITATIONS.md). Complete artifact hashes: [`ARTIFACT_MANIFEST.json`](ARTIFACT_MANIFEST.json).

Offline reproduction sequence (`C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe`, `PYTHONPATH=.`):
```powershell
python scripts/blackout_audit_data.py
python scripts/blackout_train_transition.py
python scripts/blackout_evaluate_cal01.py
python scripts/blackout_stress_test.py
python scripts/blackout_eval_containment.py
python scripts/blackout_generate_predictions.py
python scripts/blackout_plot_figures.py
python scripts/blackout_verify.py
python -m pytest -q
```

## 14. Final Readiness Verdict
**READY FOR SUBMISSION (Mission 01: THE BLACKOUT).** Offline blind submission (`40,960` verified rows), strict temporal causality (`15/15` mutation-invariant checkpoints), scientific ablation proof, fixed 6-unit containment adapter, additive backend API, 15 experiment-derived figures, and `262/262` passing tests are complete while preserving all prior FIRELINE releases and production defaults.
