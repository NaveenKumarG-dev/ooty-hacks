# FIRELINE — BLACKOUT Phase 2 Final Consolidated Scientific Report

**Branch:** `research/blackout-phase-2-containment` (branched cleanly from `431c3a7`)
**Final Verdict:** **`CONDITIONAL GO`** — Opt-in integration verified; production defaults preserved.

## 1. What Was Wrong With Phase 1 Containment?
Exact reproduction (`diff = 0.00e+00`, [`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json)) revealed two genuine implementation defects plus severe resource scarcity:
1. **Late-arrival targeting (primary software defect):** `_eligible_targets()` ranked cells by `1.5*new6 + 1.0*new3` with **zero `P(T_fire_arrival > T_completion)` filtering**, causing **90.8%** of `rolling_milp_fixed6` assignments (`12/14` tasks saved **`0.000` cells**!), `82.1%` of `predictive_uncertainty_aware`, and `76.8%` of `predictive_single_state` to arrive *after* the target had already ignited ([`RESOURCE_UTILIZATION_AUDIT.md`](RESOURCE_UTILIZATION_AUDIT.md)).
2. **Cooldown carryover defect:** `containment_adapter.py` unconditionally reset every treated unit's cooldown to full `ceil(cooldown_min/10)` instead of `max(0, comp_tick + cd_ticks - elapsed)` across the `12`-tick inter-checkpoint interval ([`CONTAINMENT_FAILURE_DIAGNOSIS.md`](CONTAINMENT_FAILURE_DIAGNOSIS.md)).
3. **Minor planning weather choice:** Phase 1 used static `weather.history[ck]` instead of causal `weather.forecast[ck + h]`. Unit positions and capacities **did** persist correctly (never reset).

## 2. Was the Dominant Limitation the Planner, Resources, Simulator, or Evaluation?
- **For the `+0.17–0.92` vs `+8.72` (60-min) / `+40.95` (120-min) gap:** The **planner** (missing arrival-time feasibility filtering, cooldown over-charging, and single-task-per-checkpoint restriction).
- **For why strict containment remains `0/1` (`+0.69%–1.92%` total reduction):** **Fundamental resource insufficiency and corner-start travel delay.** Six units holding `59` total cells starting `3–8` ticks away face `1,255–2,135` newly burned cells. Even a retrospective non-causal `CAL01`-truth `93`-cell ring loses **`93%` of its effectiveness** (`492 → 33` cells saved) from just a 30-minute arrival delay ([`RESOURCE_FEASIBILITY_REPORT.md`](RESOURCE_FEASIBILITY_REPORT.md)).
- **Simulator:** Sound and strictly causal (`fire` advances before barriers take effect; CRN draws preserved).
- **Evaluation:** Phase 1's 5 windows were disjoint (no duplicate summation); Gate 5.3 resolved both reported anomalies cleanly ([`SCIENTIFIC_VERIFICATION.md`](SCIENTIFIC_VERIFICATION.md)).

## 3. Architecture Implemented
Isolated, opt-in [`fireline/blackout/containment_v2.py`](../../fireline/blackout/containment_v2.py) keeping Phase 1's `containment_adapter.py` untouched:
- Causal fire-arrival ensemble (`MatchedEnsemble`, shared CRN tensors, causal `weather.forecast[ck + h]`).
- Adaptive feasibility filtering (`T_comp <= H`, `P_threat >= 0.15`, `P_timely >= 0.50`, `5×5` downstream threat, rock-barrier anchoring, `3×3`-sector diversity).
- Exact residual cooldown carryover (`max(0, comp_tick + cd_ticks - elapsed)`).
- Two-stage bounded search portfolio (`hold_idle`, `feas_threat_milp`, `milp_solo_marginal`, `milp_risk_adjusted`, `coordinated_wall_greedy`, optional `multiperiod_wall_schedule`) with exact Rockafellar-Uryasev `CVaR_80` objective and failure-risk penalty ([`OPTIMIZATION_MATHEMATICS.md`](OPTIMIZATION_MATHEMATICS.md), [`PLANNER_ARCHITECTURE.md`](PLANNER_ARCHITECTURE.md)).

## 4. Measurable Improvement (`CAL01`, Official `U1`–`U6`, `0` Violations)
- **Table A (strict matched 60-min single-task, `none = 1,254.84` cells, `M=64`):**
  - Phase 1 `rolling_milp_fixed6`: **`+0.42` cells** (`+0.03%`, `failR=0.86`, `5.5 ms`)
  - Phase 1 `predictive_uncertainty_aware`: **`+2.53` cells** (`+0.20%`, `failR=0.68`, `92.9 ms`)
  - **`v2_candidate_gen_only`**: **`+8.72` cells** (`+0.69%`, `CI95=[+8.03, +9.41]`, `failR=0.43`, **`53.0 ms`**) — **`20.8×` Phase 1 rolling MILP, `3.4×` Phase 1 uncertainty-aware**
  - `v2_marginal_expected`: `+8.61` cells (`CVaR_80=1306.67` best, `2118 ms`)
  - `blackout_predictive_contain_v2`: `+8.17` cells (`failR=0.40`, `2148 ms`)
- **Table B (separately labelled 120-min multi-period, `none_12t = 2,134.72` cells, `M=64`):**
  - `v2_candidate_gen_only_12t`: `+35.69` cells (`+1.67%`, `108 ms`)
  - **`v2_marginal_expected_12t_mp`**: **`+40.95` cells** (`+1.92%`, `CI95=[+38.48, +43.59]`, `8683 ms`)
  - `blackout_predictive_contain_v2_12t_mp`: `+39.22` cells (`+1.84%`, `7571 ms`)
- **Stability:** Multi-seed (`2026/2027/2028`), ensemble sweep (`M=32..256: +8.17..+8.70`), and robustness (`8/8` stress cases beat Phase 1 by `+1.88..+7.94` cells, `0` violations). Details: [`STATISTICAL_EVALUATION.md`](STATISTICAL_EVALUATION.md), [`ROBUSTNESS_REPORT.md`](ROBUSTNESS_REPORT.md).

## 5. Did Uncertainty-Aware CVaR Optimization Outperform Simpler Alternatives?
**No — and we report this negative nuance honestly.** While `v2_candidate_gen_only` and `v2_marginal_expected` decisively beat Phase 1, adding `CVaR_80` + failure-risk penalties (`λ=0.25, β=0.02, γ=0.15`) scored **slightly lower** than pure expected marginal value (`λ=β=γ=0`) across **all 3 seeds and both Table A & B** (`+8.17 vs +8.61`, `+39.22 vs +40.95`), because under extreme fleet scarcity penalizing risk/travel drops slightly risky high-leverage targets. In 60-min single-task mode, fast `v2_candidate_gen_only` (`53 ms`) matched full rollout (`2,118 ms`) at `40×` lower latency; in 120-min multi-period scheduling, counterfactual rollout added `+5.26` cells (`+14.7%`).

## 6. Constraints, Blind Outputs, Regression Tests & Readiness
- **Official constraints preserved:** **YES** — exact `U1`–`U6`, `64×64`, `100 m`, `10 min`, zero replenishment, zero extra units, zero violations across all runs.
- **Original blind outputs unchanged:** **YES** — byte-for-byte SHA-256 verified (`blackout_submission.csv` `A47446A4...`, all 3 frozen zips unchanged).
- **Regression tests:** **`268 / 268 PASSED`** (`262` existing + `6` new Phase 2 tests; [`TEST_RESULTS.md`](TEST_RESULTS.md)).
- **Independent verification:** **`7 / 7 PASS`** ([`SCIENTIFIC_VERIFICATION.md`](SCIENTIFIC_VERIFICATION.md)).
- **Hackathon submission suitability:** **YES as opt-in demonstration** (`v2_candidate_gen_only` for fast real-time UI demos at `53 ms`, `v2_marginal_expected` for offline multi-period analysis); retain existing default `"predictive_uncertainty_aware"` in API contract until team approves promotion ([`FRONTEND_HANDOVER.md`](FRONTEND_HANDOVER.md)).

## 7. Remaining Limitations
- Single labelled calibration scenario (`CAL01`); Monte Carlo CIs reflect world variance, not cross-incident generalization.
- Fixed 6-unit corner-staged fleet makes strict containment physically unattainable on this fire size (`0` strict containments).
- Synthetic benchmark semantics (Manhattan routing, `1`-tick service duration, binary barrier cells, no spotting/suppression physics calibration).
- Multi-period counterfactual rollout takes `4–9 s` per checkpoint on CPU (suitable offline, slower than `53 ms` heuristic).

## Final Verdict: **`CONDITIONAL GO`**
Verified `20.8×` matched improvement over Phase 1 rolling MILP (`+8.72` vs `+0.42` cells at 60 min; `+40.95` cells in 120-min multi-period scheduling), zero constraint violations, resolved anomalies, intact blind submission, and `268/268` passing tests — while honestly recognizing single-scenario scope (`CAL01`), fundamental 6-unit resource scarcity, and strong performance of the simpler feasibility-filtered baseline (`v2_candidate_gen_only`). Keep production defaults unchanged and expose Phase 2 planners opt-in.
