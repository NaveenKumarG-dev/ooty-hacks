# Judge Summary — FIRELINE BLACKOUT Phase 2

## What Happened
1. **Why Phase 1 CONTAIN barely helped (`+0.17` to `+0.92` cells avoided):** Gate 1 reproduced Phase 1 exactly (`diff = 0.00e+00`) and uncovered two concrete software defects:
   - **90.8% late-arrival targeting** (`12/14` `rolling_milp_fixed6` tasks arrived *after* the target burned, saving `0.000` cells each) because targets lacked `P(T_fire_arrival > T_completion)` filtering.
   - **Cooldown over-charging** (`cooldown_remaining_ticks` reset to full `ceil(cd/10)` instead of `max(0, comp_tick + cd - elapsed)`).
2. **What Phase 2 delivered (`blackout_predictive_contain_v2` & `v2_candidate_gen_only`):**
   - **Matched 60-min (`Table A`, `U1`–`U6`, `0` violations):** `+0.42` → **`+8.72` cells avoided (`20.8×` vs Phase 1 rolling MILP, `3.4×` vs Phase 1 uncertainty-aware, `53 ms/checkpoint`!)**; `v2_marginal_expected`: `+8.61`; full `v2`: `+8.17` (consistent across 3 seeds & `M=32..256` & `8/8` stress tests).
   - **120-min Multi-Period (`Table B`, `U1`–`U6`, `0` violations):** `v2_marginal_expected_12t_mp` achieved **`+40.95` cells avoided (`+1.92%`, `CI95=[+38.48, +43.59]`)**!
3. **Why total containment is still physically impossible:** Official fleet `U1`–`U6` holds only `59` total cells starting `3–8` ticks from the `t=18` fire. Even a non-causal `CAL01`-truth `93`-cell ring loses **`93%` of its effectiveness** (`492 → 33` cells saved) from just a 30-minute arrival delay.
4. **Anomalies resolved & blind outputs preserved:**
   - `C_physics_only` `0.5007` AUC = degenerate deterministic binary mask under-spreading (`220` vs `2,920` cells; `95%+` spatial precision).
   - `total_thermal_blackout` `0.9733` vs main `0.9199` = single-target `affected_now` AUC vs 4-target mean AUC (true 4-target blackout mean AUC is `0.8945`).
   - Original `40,960`-row blind submission & frozen zips verified **byte-for-byte unchanged**.

## Verdict: **CONDITIONAL GO**
Substantial, reproducible engineering and algorithmic improvement (`20.8×` in 60-min matched evaluation, `+40.95` cells in 120-min multi-period scheduling, zero violations, full causality), retained as **opt-in** while production defaults remain unchanged because absolute reduction is modest (`+0.69%–1.92%`) on a single calibration scenario (`CAL01`) under fixed 6-unit scarcity.
