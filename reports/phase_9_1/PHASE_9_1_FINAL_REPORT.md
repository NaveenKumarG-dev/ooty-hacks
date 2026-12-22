# FIRELINE — Phase 9.1 Final Report
## Cross-Domain Failure Diagnosis, Probability Stability & Regime-Adaptive Wildfire Intelligence

- **Branch:** `research/phase-9-1-regime-adaptation` (from `research/phase-9-generalized-fireline` @ `779670d`)
- **Final Verdict:** **`CONDITIONAL GO`**
- **Disclosure:** Because Phase 1 and Phase 2 previously inspected `CAL01` and BLACKOUT inputs, the repository as a whole does **not** claim zero prior mission exposure. However, Phase 9.1's `fireline_phase9_1_multiregime_v1` configuration, regime speeds, observation likelihoods, and hyperparameters (`weight_temp=0.25`, `mix_floor=0.05`) were developed and frozen strictly on `5` independent synthetic continuous-time hazard regimes with **zero** training, calibration, or post-freeze retuning on `CAL01`, `BLIND01`, `BLIND02`, BLACKOUT `historical_transitions.csv`, locked PyroStack `2024`, or Phase 8.1 `D20` (`2014`).

## Executive Summary

Phase 9.1 resolved three critical scientific questions from Phase 9:
1. **Diagnosed the Phase 9 `E[aff] = 1.0` / `AUC = 0.5001` failure:** It was **not** upward saturation to 100% burned — it was **immediate spread extinction to `1.001` expected affected cells** (`mean_p_aff = 0.000257`, `0` clipped cells), caused by Phase 9's sparse PyroStack `2019` logistic regression (`70/8,000 = 0.875%`, constant `fuel_density=0.65`) learning an inverted negative wind coefficient (`-0.1567`) and collinear moisture (`-32.4570`), producing `0.0019 m/min` spread speed.
2. **Decomposed PyroStack `2023` headline metrics:** `t0_persistence` alone scored `aff_all IoU = 0.9437, Brier = 0.0032` — proving Phase 9's headline `0.9508` was dominated by `t=0` already-affected cells rather than future fire spread (`generalized_hybrid NEW_ONLY IoU = 0.0575, AP = 0.2672`).
3. **Built & independently validated continuous-time multi-regime Bayesian filtering** (`fireline/observability/regime_adaptive.py`) + **repaired generalized CONTAIN** (`fireline/contain/generalized.py`):
   - **Held-out 4 unseen regimes:** `bayesian_regime_adaptive` won every metric (`Brier = 0.0519`, `LL = 0.2874`, `AP = 0.7390`, `AUC = 0.9421`, `aff_now IoU = 0.8797`, `MAE = 124.9` cells) vs `fixed_p9_pyrostack` (`Brier = 0.1577`, `AUC = 0.5054`, `IoU = 0.0100`, `MAE = 1,119.0`).
   - **Post-freeze zero-shot `CAL01`:** Lifted `AUC` from `0.5001 → 0.6867` (`affected_now AUC = 0.9075`, `IoU = 0.4919`), `Brier` from `0.1408 → 0.0993`, while honestly uncovering a post-freeze **`ck=66` weight oscillation defect** (unnormalized additive batch `marg_ll` swung `R1 → R4_high` across all three scenarios when accumulated packets reached `~15,600`). Not retuned post-freeze.
   - **Generalized CONTAIN safety fix:** `core_top=18` + `safe_m = cfg.margin + 1` cut `synthetic_14` burned area by **`19.4–24.3%`** across all three generalized modes and eliminated **`4 → 0` simulated flank contacts** on `pyrostack_2023_val`.
   - **Verification:** **`276 / 276` pytest PASS**, `15 / 15` BLACKOUT future-packet mutation tests PASS, all frozen archives and all three blind submissions preserved separately and intact.

## Explicit Answers to Phase 9.1 Acceptance Criteria (Section 15)

1. **What caused the probability saturation?**
   There was no upward probability saturation. `E[aff] = 1.0` meant `1.001` total affected cells (`mean_p_aff = 0.000257`, `frac_aff_near_1 = 0.0000`, `n_llr_clipped = 0`). The ignition seed cooled out at tick `6` before igniting a neighbor because Phase 9's sparse PyroStack `2019` logistic regression learned `wind_toward_target_ms = -0.1567` and `moisture = -32.4570` (`p_edge = 0.000192` at `8 m/s` tailwind). See [`PROBABILITY_SATURATION_DIAGNOSIS.md`](PROBABILITY_SATURATION_DIAGNOSIS.md).

2. **Was the reported domain gap correctly interpreted?**
   No. The `22.5×` raw transition prevalence ratio (`0.875%` in PyroStack `2019` vs `19.69%` in read-only BLACKOUT `historical_transitions.csv`) mixes covariate distributions (constant `0.65` fuel & calm hourly means vs `[0.05, 1.0]` fuel & `±12 m/s` wind) and cannot be treated as a physical velocity multiplier. See [`DOMAIN_SHIFT_AUDIT.md`](DOMAIN_SHIFT_AUDIT.md) and [`PHYSICAL_UNIT_VERIFICATION.md`](PHYSICAL_UNIT_VERIFICATION.md).

3. **Were the original PyroStack metrics scientifically valid?**
   They were leak-free and numerically accurate on cumulative affected cells, **but misleading if read as spread-prediction skill**: `t0_persistence` alone scored `aff_all IoU = 0.9437, Brier = 0.0032` vs `generalized_hybrid` `aff_all IoU = 0.9437, Brier = 0.0026`. On `NEW_ONLY` cells, `generalized_hybrid` achieved `IoU = 0.0575, AP = 0.2672` (beating `physics_only` `IoU = 0.0264, AP = 0.1984`). See [`PYROSTACK_METRIC_VERIFICATION.md`](PYROSTACK_METRIC_VERIFICATION.md).

4. **Does regime adaptation improve independent generalization?**
   Yes, substantially. Across `4` regime-disjoint held-out scenarios (`held_very_rapid_grass`, `held_abrupt_regime_shift`, `held_disconnected_fronts`, `held_wind_shift_180`), `bayesian_regime_adaptive` outperformed `fixed_p9_pyrostack`, `fixed_moderate_R3`, `uniform_multi_regime`, and `bayesian_adaptive_no_obs` on **every metric** (`Brier = 0.0519`, `LL = 0.2874`, `AP = 0.7390`, `AUC = 0.9421`, `IoU = 0.8797`, `MAE = 124.9` cells). See [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md).

5. **Does the model handle unseen fire dynamics more reliably?**
   Yes in the held-out regime suite and early-to-mid `CAL01` (`ck=18: 192.9 vs 170`, `ck=30: 747.5 vs 569`). **Caveat:** Under high packet density (`~15,600` accumulated packets by `ck=66`), unnormalized additive batch `marg_ll` causes abrupt weight oscillation (`R1 → R4_high`), overpredicting `E[aff] ≈ 3,800–3,849`. Normalization by `1/max(1, sqrt(N))` or `1/N` is required before deploying this filter unconditionally in high-rate sensor environments.

6. **Are all learned parameters independent of BLACKOUT?**
   Yes. `artifacts/phase_9_1/frozen_regime_config.json` contains **zero** parameters learned from `CAL01`, `BLIND01`, `BLIND02`, or `historical_transitions.csv`, and zero access to locked `2024` or Phase 8.1 `D20`. (Prior Phase 1–2 inspection of `CAL01` is disclosed.)

7. **Are existing artifacts and interfaces preserved?**
   Yes. All three frozen release archives (`phase52_v4.zip`, `fireline_phase6_integration.zip`, `phase3_v1.zip`), production defaults, Phase 1 (`outputs/blackout/blackout_submission.csv`, `A47446A4...`), and Phase 9 (`outputs/blackout_generalized/blackout_submission.csv`, `5BEA649E...`) remain byte-for-byte intact. Phase 9.1 writes solely to `outputs/blackout_phase_9_1/`.

8. **Does the revised engine improve the permitted mission evaluation?**
   **Yes over Phase 9 zero-shot** (`Brier 0.1408 → 0.0993`, `AUC 0.5001 → 0.6867`, `affected_now AUC 0.5004 → 0.9075`, `IoU 0.4919`), **but NOT over mission-calibrated Phase 1** (`Brier = 0.0512, AUC = 0.9199`) due to the unpatched `ck=66` likelihood oscillation and mission-agnostic sensor priors. See [`BLACKOUT_EVALUATION_REPORT.md`](BLACKOUT_EVALUATION_REPORT.md).

9. **Are simulated resource feasibility concerns resolved?**
   Yes for all generalized modes. Adding `core_top=18` and `safe_m = cfg.margin + 1` eliminated **`4 → 0` simulated flank contacts** on `pyrostack_2023_val` in `generalized_marginal` and `generalized_strategic`, kept `generalized_fast` #1 on `pyrostack_2023_val` (`2.9840 km²`, `0` contacts, `20.7 ms`), and lowered `synthetic_14` burned area by **`19.4–24.3%`** (`0.2521–0.2543 km²`, `0` contacts). `rolling` still exhibits `1` contact on `synthetic_14` (`0.2314 km²`); Phase 8.3 `predictive_rollout_v1` remains lower on `synthetic_14` (`0.2093 km²`, `4/14` contained, `94.6 ms`). See [`CONTAIN_SAFETY_VERIFICATION.md`](CONTAIN_SAFETY_VERIFICATION.md).

## Verdict: **`CONDITIONAL GO`**
- **GO** for the scientific diagnosis, continuous-time hazard semigroup formulation, multi-regime Bayesian architecture on held-out unseen regimes, PyroStack metric transparency, and generalized CONTAIN safety repairs (`276/276` tests pass).
- **CONDITIONAL** on two clear follow-ups before replacing Phase 1 or Phase 9 production defaults:
  1. **Packet-count normalization of `marg_ll`** (`1/sqrt(N)` or `1/N`, validated strictly on synthetic high-rate sensor streams — never tuned on `CAL01`) to eliminate the `ck=66` regime oscillation.
  2. **Submission selection clarity:** If mission-provided `CAL01` calibration is permitted by competition rules, submit **Phase 1** (`outputs/blackout/blackout_submission.csv`, `Brier=0.0512, AUC=0.9199`). If strictly zero-BLACKOUT-fitting is mandated, submit **Phase 9.1** (`outputs/blackout_phase_9_1/blackout_submission.csv`, `AUC=0.6867`, `affected_now AUC=0.9075`), explicitly disclosing the `ck=66` instability caveat.

## Deliverable Index (`reports/phase_9_1/`)
- Diagnostics: [`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json), [`PROBABILITY_SATURATION_DIAGNOSIS.md`](PROBABILITY_SATURATION_DIAGNOSIS.md), [`STATE_TRANSITION_TRACE.csv`](STATE_TRANSITION_TRACE.csv), [`DOMAIN_SHIFT_AUDIT.md`](DOMAIN_SHIFT_AUDIT.md), [`PHYSICAL_UNIT_VERIFICATION.md`](PHYSICAL_UNIT_VERIFICATION.md), [`PYROSTACK_METRIC_VERIFICATION.md`](PYROSTACK_METRIC_VERIFICATION.md)
- Regimes & Math: [`SYNTHETIC_REGIME_DATASET_CARD.md`](SYNTHETIC_REGIME_DATASET_CARD.md), [`REGIME_ADAPTATION_MATHEMATICS.md`](REGIME_ADAPTATION_MATHEMATICS.md), [`LITERATURE_EVIDENCE.md`](LITERATURE_EVIDENCE.md), [`INDEPENDENT_MODEL_COMPARISON.csv`](INDEPENDENT_MODEL_COMPARISON.csv), [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md)
- Safety, Config & Mission Eval: [`CONTAIN_SAFETY_VERIFICATION.md`](CONTAIN_SAFETY_VERIFICATION.md), [`FROZEN_CONFIGURATION.json`](FROZEN_CONFIGURATION.json), [`BLACKOUT_EVALUATION_REPORT.md`](BLACKOUT_EVALUATION_REPORT.md), [`TEST_RESULTS.md`](TEST_RESULTS.md), [`ARTIFACT_MANIFEST.json`](ARTIFACT_MANIFEST.json), [`JUDGE_SUMMARY.md`](JUDGE_SUMMARY.md)
- Figures: [`p91_fig01_extinction_trace.png`](figures/p91_fig01_extinction_trace.png), [`p91_fig02_heldout_regimes.png`](figures/p91_fig02_heldout_regimes.png), [`p91_fig03_cal01_comparison.png`](figures/p91_fig03_cal01_comparison.png)
