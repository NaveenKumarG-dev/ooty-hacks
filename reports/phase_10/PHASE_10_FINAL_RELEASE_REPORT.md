# FIRELINE — Phase 10 Consolidated Final Release Report
## Final BLACKOUT Model Selection, Compliance Verification & Integration Readiness

- **Release Branch:** `release/phase-10-final-integration` (from `research/phase-9-2-bayesian-stability` @ `6fffae6`)
- **Automated Regression Suite:** **`283 / 283 PASSED`** (`0` failed, `0` errors; `2m38s`)
- **Selected Competition Submission:** [`outputs/blackout/blackout_submission.csv`](../../outputs/blackout/blackout_submission.csv) (`40,960` rows)
- **Complete Submission SHA-256:** `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`
- **Submission-Readiness Verdict:** **`GO`** *(for selected official BLACKOUT submission under the governing participant PDF; generalized Phase 9.2 preserved separately as `generalized_observability`)*

---

## 1. Governing Rules & `CAL01` Development Allowance Disclosure
Per the organizer's confirmation that [`PS1_THE_BLACKOUT_Participant_Release.pdf`](../../PS1_THE_BLACKOUT_Participant_Release.pdf) governs the competition requirements (no separate formal approval beyond that confirmation is claimed), the official briefing states:
- *"Utilise the supplied datasets with the original 64 × 64 grid, 100 m cell resolution and 10-minute simulation interval."*
- *"Use the labelled CAL01 scenario for development; process BLIND01 and BLIND02 at the supplied checkpoints."*
- *"At each checkpoint, only packets available by that simulation step may be used. The event step represents measurement time; the available step represents arrival time."*
- *"Existing firefighting units and their operational constraints remain unchanged. Core execution must function offline."*
- *"Forecast targets: For each cell and blind checkpoint, estimate the probability of active burning, cumulative affected state and new spread within 30 and 60 minutes."*

**Model fitting & data exposure disclosure:**
- **Selected Phase 1 models (`transition_model.pkl`, `sensor_model.pkl`, `F_full_uncertainty`):** Fitted strictly on the supplied `core_reference/historical_transitions.csv` and labelled `CAL01` (`Leave-One-Checkpoint-Out` evaluation, `burn_duration=5, rate_scale=0.5, obs_weight=1.8, max_step_llr=4.0, M=256, seed=2026`). `cal01_only_selected = true`, `blind_tuned = false`.
- **Withheld blind data:** `datasets/blackout/raw/calibration_truth.csv` contains **only `["CAL01"]`**; zero `BLIND01` or `BLIND02` ground-truth labels exist in the repository or were used. No `BLIND01` / `BLIND02` accuracy is claimed.
- **No new training, no further `CAL01` optimization, and no regeneration of existing blind outputs occurred in Phase 10.**

---

## 2. Selected Release Configurations (`fireline/release_profiles.py`)

| Profile | Component | Selected Configuration | Provenance / Status |
|---|---|---|---|
| **`mission_calibrated_blackout`** *(selected)* | BLACKOUT reconstruction | Phase 1 Bayesian state assimilation (`F_full_uncertainty`) | `CAL01` LOO (`Brier=0.0512, LL=0.2017, AP=0.5227, AUC=0.9199`) |
| **`mission_calibrated_blackout`** *(selected)* | BLACKOUT forecasting | Phase 1 stochastic forecast model (`M=256`, causal persistence wind) | Frozen `outputs/blackout/blackout_submission.csv` (`A47446A4...`) |
| **`mission_calibrated_blackout`** *(selected)* | BLACKOUT fast containment | Phase 2 `v2_candidate_gen_only` (`horizon=6, allow_multiperiod=False`) | `CAL01` 60-min: `+8.72` cells vs `+0.42` P1 rolling (`53 ms`, `0` viol) |
| **`mission_calibrated_blackout`** *(selected)* | BLACKOUT strategic planning | Phase 2 `v2_marginal_expected` (`horizon=12, allow_multiperiod=True`) | `CAL01` 120-min: `+40.95` cells (`~8.7 s`, `0` viol) |
| **`generalized_observability`** *(preserved)* | Generalized observability | Phase 9.2 robust Bayesian regime-adaptive engine (`E_effective_n_weighted`) | Zero BLACKOUT fitting; untouched 5-scenario `Brier=0.0351, AUC=0.9455` |
| **`production_core_fireline`** *(unchanged)* | Core FIRELINE defaults | Phase 2.1 CA + REACT `phase3_v1`/`phase52_v4` + rolling MILP (`both`) | Production defaults & locked `2024` holdout untouched |
| **`experimental_and_archived`** *(preserved)* | Superseded / research | Phase 9, 9.1, 9.2 blind archives; Phase 2 CVaR; P1 rolling; P8.2 RL | Retained intact; **not** selected for submission |

---

## 3. Final Compliance Verification (`reports/phase_10/compliance_verification.json`)

| Gate | Check | Result |
|---|---|---|
| Submission hash | `outputs/blackout/blackout_submission.csv` matches Phase 1 manifest | **PASS** (`A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`) |
| Constituent & model hashes | `BLIND01/02_predictions.csv`, `transition_model.pkl`, `sensor_model.pkl` | **PASS** (exact match to `BLIND_INFERENCE_MANIFEST.json`) |
| Config parity | `outputs/blackout/inference_config.json == artifacts/blackout/frozen_inference_config.json` | **PASS** (`cal01_only_selected=True, blind_tuned=False`) |
| Schema & row count | Exact 7 columns, `40,960` rows (`2 × 5 × 4,096`), unique keys, checkpoints `{18,30,42,54,66}` | **PASS** |
| Forecast targets & consistency | No NaN/Inf, `[0,1]`, `burn ≤ aff`, `new3 ≤ new6 ≤ 1 - aff` | **PASS** |
| Non-burnable mask | All `206` rock cells identically `0.0` | **PASS** |
| Temporal causality | `event_step <= cutoff_step AND available_step <= cutoff_step`; Phase 1 independent verification `11/11 PASS` | **PASS** |
| No blind truth used | `calibration_truth.csv` scenarios = `["CAL01"]` only | **PASS** |
| Official resource constraints | `64×64`, `100 m`, `10 min`, exact `6` units `["U1","U2","U3","U4","U5","U6"]`, zero replenishment | **PASS** |
| Preserved releases & P9–P9.2 | `phase52_v4.zip`, `fireline_phase6_integration.zip`, `phase3_v1.zip`, and P9/P9.1/P9.2 artifacts | **PASS** (9/9 SHA-256 verified) |

---

## 4. Backend & Frontend Integration Summary
- **Single source of truth:** [`fireline/release_profiles.py`](../../fireline/release_profiles.py) defines separated profiles plus `assert_compatible_profile_combination(profile_id, planner_policy)` rejecting cross-profile mixing (e.g., `generalized_fast` cannot run inside `mission_calibrated_blackout`).
- **Additive FastAPI changes** in [`fireline/blackout/api.py`](../../fireline/blackout/api.py):
  - `GET /api/v1/blackout/release-profiles` — returns exact profile metadata, selected submission SHA-256, and compatibility rules.
  - `POST /api/v1/blackout/contain/plan` — preserves default `"predictive_uncertainty_aware"`, adds optional `horizon_ticks` / `allow_multiperiod` fields for strategic `v2_marginal_expected`, enforces compatibility guard (`422` on cross-profile mismatch), and attaches additive `execution_profile`, `model_id`, `planner_tier`, and `resource_semantics` fields.
  - `GET /api/v1/blackout/state/...` and `/forecast/...` attach additive `execution_profile` and `model_id` badges.
- **Frontend handover contract:** [`integration/docs/phase10_frontend_handover.json`](../../integration/docs/phase10_frontend_handover.json) specifies discovery endpoint, required badges, and UI mode payloads (`frontend/` currently contains only `.gitkeep`; teammates' React UI remains untouched).

---

## 5. Blind Output Expectation Summary *(No Labels — Not Accuracy!)*
From `compliance_verification.json` (`outputs/blackout/blackout_submission.csv`, `M=256`, `seed=2026`):
- **`BLIND01` (`E[affected]` / `E[new_60m]`):** `ck18: 112.1 / 108.2`, `ck30: 434.0 / 197.5`, `ck42: 963.3 / 289.0`, `ck54: 1,798.5 / 448.4`, `ck66: 2,788.3 / 256.8`.
- **`BLIND02` (`E[affected]` / `E[new_60m]`):** `ck18: 126.0 / 109.2`, `ck30: 460.6 / 183.0`, `ck42: 973.4 / 326.8`, `ck54: 1,756.6 / 477.8`, `ck66: 2,825.3 / 277.4`.

---

## 6. Verification & Known Limitations
- **Full test suite:** **`283 / 283 PASSED`** (`280` existing + `3` new in [`tests/test_phase10_release.py`](../../tests/test_phase10_release.py), exit code `0`, `2m38s`).
- **Known limitations:** Synthetic benchmark only (not operational firefighting software); `CAL01` is a single calibration scenario; strict containment remains physically infeasible (`0/1`) under fixed 6-unit corner-start constraints; Phase 9.2 uses tempered Kish power-posterior inference (not exact Bayes) and remains cleanly separated from BLACKOUT execution.

## Final Submission-Readiness Verdict: **`GO`**
All Phase 10 compliance, provenance, hash, profile-separation, API integration, and regression gates passed. Ready for manual review and submission of **`outputs/blackout/blackout_submission.csv`** (`A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`). No automatic Git push or competition submission was executed.
