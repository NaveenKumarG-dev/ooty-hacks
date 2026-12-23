# BLACKOUT Forecast Verification

**Phase 10.5 · Milestone 3** · Source: [blackout_verification_results.json](file:///D:/ooty-hacks/reports/phase_10_5/blackout_verification_results.json)

## 1. Official Forecast Targets & Semantics

- **`burning_now`:** Inferred active-burning probability posterior at `cutoff_step` (`P(B)`).
- **`affected_now`:** Inferred cumulative affected-area probability posterior (`P(A)`, `>= burning_now`).
- **`new_affected_3` (`+30 min`):** Cells unaffected at `cutoff_step` that become affected within 3 ticks.
- **`new_affected_6` (`+60 min`):** Cells unaffected at `cutoff_step` that become affected within 6 ticks (`>= new_affected_3`, `new_affected_6 + affected_now <= 1.0`).
- **Uncertainty:** `uncertainty_new6_std` (ensemble standard deviation) and `entropy_new6` (Shannon entropy in bits) over `M=256` paired stochastic trajectories with `seed=2026`.

## 2. Live Execution Verification (`CAL01 ck42`)

- `E[burning_now]`: `248.7` cells
- `E[affected_now]`: `1,007.6` cells (`2,654 / 3,890` burnable cells observed at least once = `68.2%`)
- `E[new_affected_3]` (`+30 min`): `152.7` cells
- `E[new_affected_6]` (`+60 min`): `290.3` cells
- Thermal packets available / valid used: `10,666 / 9,748` (`7,333` delayed packets used causally, `93` conflicts)
- Reconstructed wind at `ck42`: `7.9 m/s` from `210.8°` (SSW → NNE)
- Runtime: `883–927 ms` cold load, `1,383 ms` (`CAL01 ck42`), `1,386 ms` (`BLIND01 ck42`).

## 3. Historical `CAL01` Reference Metrics (Displayed Only on `CAL01`)

From `reports/blackout/CAL01_EVALUATION.md` (`LOCO`, `M=128`, `F_full_uncertainty`, NOT live evaluation and NEVER shown on `BLIND01`/`BLIND02`):
- Mean ROC-AUC: **`0.9199`**
- Mean Brier: **`0.0512`**
- Mean Log Loss: **`0.2017`**
- Mean AP: **`0.5227`**
