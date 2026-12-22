# FIRELINE — Phase 9.2 Final Scientific Freeze Report
## Robust Bayesian Evidence Fusion, High-Density Observation Stability & Submission Readiness

- **Branch:** `research/phase-9-2-bayesian-stability` (branched from `research/phase-9-1-regime-adaptation` @ `fcf56b1`)
- **Final Verdict:** **`CONDITIONAL GO`**
- **Exposure Disclosure:** Prior Phase 1–2 work inspected `CAL01` and BLACKOUT inputs, and Gate 1 read-only traced `CAL01` to diagnose the `ck=66` instability. Thus, this phase is transparently disclosed as a **defect-driven refinement** — NOT a blind test untouched by the repository — while guaranteeing **zero** BLACKOUT training, calibration, or parameter selection inside `fireline_phase9_2_robust_bayes_v1`.

## Executive Summary

Phase 9.2 concludes FIRELINE's targeted scientific refinement before submission:
1. **Isolated the exact Phase 9.1 Bayesian instability mechanism (Gate 1):** Packet-ID double-counting (`dbl_cnt = 0`) and floating-point overflow were **ruled out**. Three true causes drove instability:
   - **Prior-memory obliteration:** `mix_floor = 0.05` capped prior log-ratio at `4.55 nats`, while `0.25 × Δ(marg_ll)` scaled `O(N_cells)` — reaching **`28.64 nats`** on `CAL01` (`42/67` steps overpowering prior, `8` switches) and **`460.43 nats`** on `SYNTH_DENSE_1x` (`29/31` steps overpowering prior).
   - **Semantic pseudo-replication:** Re-broadcast packets with distinct `packet_id`s were summed unconditionally (`460.43 → 1,008.70 nats` on `SYNTH_PSEUDOREP_5x`).
   - **Uniform flat mixing (`mix_floor`) + mean-field over-spreading:** Enabled abrupt `R1 → R4` jumps under single noisy batches.
2. **Implemented stable evidence fusion, exact-once checkpointing & controlled Markov switching (Gates 2–4)** in [`fireline/observability/regime_adaptive.py`](../../fireline/observability/regime_adaptive.py): `logsumexp_1d`, `normalize_log_weights`, `RegimeCheckpoint`, `step_regime_filter_incremental`, semantic deduplication, reliability/Kish grouping, six fusion modes (`A`–`F`), and four transition matrices (`mix_floor`, `fixed_identity`, `tridiagonal_markov`, `persistent_diag_markov`), preserving full backward compatibility with Phase 9.1 defaults.
3. **High-density stress & untouched evaluation (Gates 5–6):**
   - Selected **`E_effective_n_weighted`** (`kish_effective_grouped`, `tridiagonal_markov`, `weight_temp=0.25`, `p_stay=0.90`, `n_ref_cells=25.0`; clearly documented as **tempered Kish power-posterior scoring**, not exact Bayes) strictly on the `8`-scenario dev stress suite (`1,468 → 63,810` pkts): **`Brier = 0.0432`, `AUC = 0.9533`**.
   - **Previous P9.1 held-out `4` regimes (regression, NOT newly untouched):** Log Loss **`0.3189 → 0.2787` (`-12.6%`)**, AUC **`0.9442 → 0.9459`**, IoU **`0.8132 → 0.8147`**, switches **`4.00 → 2.25` (`-43.8%`)**.
   - **NEW genuinely untouched `5`-scenario suite (`EVAL_SEED = 992026`):** Brier **`0.0410 → 0.0351` (`-14.4%`)**, Log Loss **`0.2481 → 0.1431` (`-42.3%`)**, AUC **`0.9317 → 0.9455`**, IoU **`0.7326 → 0.7335`**.
4. **Reconciled historical PyroStack `0.9508` vs `0.9437` to six decimals (Gate 6C):** `p9_exact_known_rel_ens48 = 0.950837` vs `p91_audit_empty_rel_ens32 = 0.943656` (caused by `known_reliability={}` fallback in Phase 9.1's audit script + `+0.0006` from `n_ensemble` `48 → 32`; zero dataset/leakage defect).
5. **Post-freeze evaluation-only BLACKOUT run (Gate 7):** Improved zero-BLACKOUT-fitting `CAL01` from Phase 9.1 (`Brier 0.0993, LL 1.0460, AP 0.2883, AUC 0.6867`) to **`Brier = 0.0907 (-8.7%), LL = 0.7889 (-24.6%), AP = 0.3001, AUC = 0.6869`** (`affected_now AUC = 0.9188, AP = 0.8346`), moderated all three `ck=66` predictions from `R4_high` (`3,798–3,849`) to `R3_moderate` (`2,610–3,416`), cut `CAL01` peak effective ΔLL by **`72.4%`** (`28.64 → 7.90 nats`), and passed **`15 / 15` future-packet mutation tests**. Residual limitation transparently disclosed: `BLIND02 ck=66` accumulated `17` stepwise switches across `R1 ↔ R2 ↔ R3`, and `new_affected_3/6` calibration remains weak compared to `CAL01`-calibrated Phase 1 (`Brier 0.0512, AUC 0.9199`).
6. **Final CONTAIN check & full regression suite:** Official BLACKOUT `6`-unit fleet (`U1–U6`) untouched; `generalized_fast` leads `pyrostack_2023_val` (`2.9840 km²`, `0` contacts); `predictive_rollout_v1` leads `synthetic_14` (`0.2050 km²`, `4/14` contained, `0` contacts); all three generalized modes maintain **`0` contacts** across both suites. **`280 / 280` pytest PASS**.

## Verdict: **`CONDITIONAL GO`** (Ready for Final Hackathon Submission)
- **GO** on scientific rigor, mathematical stability, exact-once checkpointing, zero leakage (`15/15` mutation tests), complete artifact preservation, and `280/280` passing tests.
- **CONDITIONAL** solely on choosing the right submission file for the organizer's official rules (and noting that Phase 9.2 is a tempered, defect-driven refinement rather than exact Bayes):
  - If **`CAL01` calibration is permitted** → submit **`outputs/blackout/blackout_submission.csv`** (Phase 1, `Brier = 0.0512, AUC = 0.9199`).
  - If **strict zero-BLACKOUT-fitting is required** → submit **`outputs/blackout_phase_9_2/blackout_submission.csv`** (Phase 9.2, `Brier = 0.0907, LL = 0.7889, AUC = 0.6869`).
  - **No further architecture changes or training phases are recommended before deadline.**

## Deliverable Index (`reports/phase_9_2/`)
[`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json) | [`BAYESIAN_INSTABILITY_DIAGNOSIS.md`](BAYESIAN_INSTABILITY_DIAGNOSIS.md) | [`OBSERVATION_EVIDENCE_AUDIT.md`](OBSERVATION_EVIDENCE_AUDIT.md) | [`LIKELIHOOD_TRACE.csv`](LIKELIHOOD_TRACE.csv) | [`ROBUST_BAYESIAN_MATHEMATICS.md`](ROBUST_BAYESIAN_MATHEMATICS.md) | [`HIGH_DENSITY_STRESS_TEST_RESULTS.csv`](HIGH_DENSITY_STRESS_TEST_RESULTS.csv) | [`INDEPENDENT_VALIDATION_REPORT.md`](INDEPENDENT_VALIDATION_REPORT.md) | [`HISTORICAL_METRIC_RECONCILIATION.md`](HISTORICAL_METRIC_RECONCILIATION.md) | [`MODEL_PROVENANCE_REGISTRY.json`](MODEL_PROVENANCE_REGISTRY.json) | [`FROZEN_CONFIGURATION.json`](FROZEN_CONFIGURATION.json) | [`BLACKOUT_EVALUATION_REPORT.md`](BLACKOUT_EVALUATION_REPORT.md) | [`SUBMISSION_COMPARISON.md`](SUBMISSION_COMPARISON.md) | [`TEST_RESULTS.md`](TEST_RESULTS.md) | [`ARTIFACT_MANIFEST.json`](ARTIFACT_MANIFEST.json) | [`FINAL_JUDGE_SUMMARY.md`](FINAL_JUDGE_SUMMARY.md)
