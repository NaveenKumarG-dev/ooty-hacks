# FIRELINE — Phase 9 Consolidated Scientific Report

**Generalized Wildfire Intelligence, Predictive Containment & Evaluation-Only BLACKOUT Execution**
**Branch:** `research/phase-9-generalized-fireline` (branched from `b4959ab`)
**Verdict:** **`CONDITIONAL GO` (Core Generalized Engine Verified; Negative Zero-Shot Domain-Gap Documented)**

## 1. Executive Summary
Phase 9 decouples FIRELINE's partial-observability reconstruction and containment enhancements from THE BLACKOUT bundle, implementing reusable `fireline/observability/` (independent synthetic corruptions, causal packet store, vector weather reconstruction, parametric Bayesian filter with unknown-sensor prior, evaluation-only mission adapter) and `fireline/contain/generalized.py` (`GeneralizedSimulation` reusing unmodified `Simulation` physics).

- **Independent PyroStack `2019 → 2023` Observability Validation (`id_overlap=0`, `spatial_bbox_overlaps=0`, zero `2024`/`D20`/`BLACKOUT`):**
  - `generalized_hybrid` achieved **`Brier=0.0019`, `affected_now IoU=0.9508`** vs `latest_obs` (`0.0407 / 0.3773`) and `spatial_interp` (`0.0242 / 0.6586`), and stayed **`IoU 0.9427–0.9508`** across all 7 severe corruption profiles ([`GENERALIZED_FORECAST_EVALUATION.md`](GENERALIZED_FORECAST_EVALUATION.md), [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md)).
- **Matched Generalized CONTAIN (`14` synthetic + `10` disjoint PyroStack `2023`):**
  - On **PyroStack `2023` (`n=10`)**, `generalized_fast` beat `rolling`, `predictive_rollout_v1`, and `nearest_feasible` (**`2.9850 km²`, `−0.0250 km²` vs `rolling`, `−0.0680 km²` vs `predictive_rollout_v1`, `0` violations, `21.0 ms`**).
  - On **`synthetic_14`**, Phase 8.3 `predictive_rollout_v1` remained strongest (`0.2093 km²`, `4/14` strict containments); `6×6` sector diversity hurt compact point ignitions, and `generalized_marginal`/`strategic` incurred `4` fire-contact violations on `2023` val ([`STATISTICAL_EVALUATION.md`](STATISTICAL_EVALUATION.md)).
- **Frozen Evaluation-Only BLACKOUT Execution (Honest Negative Zero-Shot Result):**
  - Wrote separate `outputs/blackout_generalized/blackout_submission.csv` (`40,960` valid rows, `SHA-256: 5BEA649E3597E508...`, `15/15` future-packet mutation-invariant; Phase 1 `outputs/blackout/` untouched!).
  - Unadapted PyroStack `2019` (`base_ros_ms=0.005`, **`0.875%`** positive transitions) suffered a **22× spread-rate domain gap** against THE BLACKOUT (`19.7%`), collapsing predictions to `E[aff]=1.0` (`CAL01` eval-only `Brier=0.1408, AUC=0.5001`) while still detecting all `2` causal wind shifts per scenario ([`BLACKOUT_EVALUATION_REPORT.md`](BLACKOUT_EVALUATION_REPORT.md)).
- **Verification & Regression:** **`273 / 273` pytest PASSED** (`268` existing + `5` new Phase 9 tests); all 3 frozen archives and Phase 1 blind outputs byte-for-byte unchanged ([`BASELINE_FREEZE.md`](BASELINE_FREEZE.md), [`TEST_RESULTS.md`](TEST_RESULTS.md)).

## 2. Deliverable Index (`reports/phase_9/`)
- Audit & Provenance: [`BASELINE_FREEZE.md`](BASELINE_FREEZE.md), [`DATASET_EXPOSURE_AUDIT.md`](DATASET_EXPOSURE_AUDIT.md), [`MODEL_PROVENANCE_REGISTRY.json`](MODEL_PROVENANCE_REGISTRY.json), [`TEMPORAL_LEAKAGE_AUDIT.md`](TEMPORAL_LEAKAGE_AUDIT.md)
- Data & Theory: [`GENERALIZED_DATASET_CARD.md`](GENERALIZED_DATASET_CARD.md), [`OBSERVATION_CORRUPTION_REPORT.md`](OBSERVATION_CORRUPTION_REPORT.md), [`STATE_RECONSTRUCTION_MATHEMATICS.md`](STATE_RECONSTRUCTION_MATHEMATICS.md), [`GENERALIZED_CONTAIN_ARCHITECTURE.md`](GENERALIZED_CONTAIN_ARCHITECTURE.md), [`LITERATURE_EVIDENCE.md`](LITERATURE_EVIDENCE.md)
- Empirical Results: [`GENERALIZED_FORECAST_EVALUATION.md`](GENERALIZED_FORECAST_EVALUATION.md), [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md), [`STATISTICAL_EVALUATION.md`](STATISTICAL_EVALUATION.md), [`MATCHED_CONTAINMENT_RESULTS.csv`](MATCHED_CONTAINMENT_RESULTS.csv), [`BLACKOUT_FROZEN_CONFIGURATION.json`](BLACKOUT_FROZEN_CONFIGURATION.json), [`BLACKOUT_EVALUATION_REPORT.md`](BLACKOUT_EVALUATION_REPORT.md)
- Integration & Verification: [`FRONTEND_HANDOVER.md`](FRONTEND_HANDOVER.md), [`TEST_RESULTS.md`](TEST_RESULTS.md), [`ARTIFACT_MANIFEST.json`](ARTIFACT_MANIFEST.json), [`JUDGE_SUMMARY.md`](JUDGE_SUMMARY.md), plus 4 figures under `reports/phase_9/figures/`.

## 3. Clear Recommendation for Hackathon Submission
- Retain frozen **`both` rolling MILP** as production default; expose **`predictive_rollout_v1`** (compact fires) and **`generalized_fast`** (large multi-km² fires) as opt-in modes.
- Keep `fireline/observability/` as our reusable partial-observability engine.
- For **THE BLACKOUT** competitive scoring:
  - If organizer rules permit calibration on provided `CAL01`/`historical_transitions.csv`, submit **Phase 1 `outputs/blackout/blackout_submission.csv`** (`Brier=0.0512, AUC=0.9199`, paired with Phase 2 `v2_candidate_gen_only` `+8.72` cells avoided at `53 ms`!).
  - Do **not** submit the unadapted zero-shot `outputs/blackout_generalized/blackout_submission.csv` (`AUC=0.5001`); present it honestly as scientific evidence of why spread-rate calibration across fire regimes matters.
