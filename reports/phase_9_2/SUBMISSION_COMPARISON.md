# BLACKOUT Blind Submission Comparison & Eligibility Guide — Phase 9.2

All four submission artifacts exist in **separate, immutable directories**, each containing `40,960` valid rows passing every schema, non-NaN, bounds, monotonicity, and non-burnable rock invariant. **No `BLIND01` / `BLIND02` accuracy is claimed without official organizer labels.**

| Artifact Path | SHA-256 | Model / Provenance | BLACKOUT Data Used? | `CAL01` Brier | `CAL01` Log Loss | `CAL01` AP | `CAL01` ROC-AUC | Recommended Eligibility |
|---|---|---|---|---:|---:|---:|---:|---|
| [`outputs/blackout/blackout_submission.csv`](../../outputs/blackout/blackout_submission.csv) | `A47446A4...` | Phase 1 `F_full_uncertainty` (`CAL01` LOO + `historical_transitions.csv`) | **Yes** (`CAL01` + ref transitions) | **`0.0512`** | **`0.2017`** | **`0.5227`** | **`0.9199`** | **Primary submission** if organizer permits training/calibration on `CAL01` & supplied core reference data |
| [`outputs/blackout_generalized/blackout_submission.csv`](../../outputs/blackout_generalized/blackout_submission.csv) | `5BEA649E...` | Phase 9 PyroStack `2019` logistic | **No** (PyroStack `2019` only) | `0.1408` | *(extinction)* | — | `0.5001` | Archived negative cross-domain baseline (do **not** submit) |
| [`outputs/blackout_phase_9_1/blackout_submission.csv`](../../outputs/blackout_phase_9_1/blackout_submission.csv) | `51B04E10...` | Phase 9.1 multi-regime Bayes (unnormalized batch LL) | **No** (5 synthetic dev regimes) | `0.0993` | `1.0460` | `0.2883` | `0.6867` | Archived superseded zero-shot multi-regime run |
| [`outputs/blackout_phase_9_2/blackout_submission.csv`](../../outputs/blackout_phase_9_2/blackout_submission.csv) | `B6E56D88...` | Phase 9.2 `E_effective_n_weighted` (Kish + `tridiagonal_markov`) | **No** (8 synthetic dev stress regimes; prior P1–P2 exposure disclosed) | **`0.0907`** | **`0.7889`** | **`0.3001`** | **`0.6869`** | **Best zero-BLACKOUT-fitting submission** (`affected_now AUC = 0.9188`, `AP = 0.8346`, `15/15` mutation invariance PASS) |

## Decision Rule for Judges / Team Submission
1. **If THE BLACKOUT permits using the supplied `CAL01` and `core_reference/historical_transitions.csv`:** Submit **`outputs/blackout/blackout_submission.csv`** (Phase 1, `Brier = 0.0512, AUC = 0.9199`).
2. **If organizers enforce strict zero-BLACKOUT-training / evaluation-only adaptation:** Submit **`outputs/blackout_phase_9_2/blackout_submission.csv`** (Phase 9.2, `Brier = 0.0907, LL = 0.7889, AUC = 0.6869`, zero mission data used for fitting or parameter selection, honestly disclosing prior Phase 1–2 inspection).
3. **Never touch or submit** the archived Phase 9 extinction baseline (`5BEA649E...`).
