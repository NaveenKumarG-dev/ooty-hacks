# Evaluation-Only Multi-Regime BLACKOUT Report — Phase 9.1

Executed strictly **post-freeze** (`artifacts/phase_9_1/frozen_regime_config.json`, **zero** BLACKOUT training or parameter tuning!) via [`scripts/p91_blackout_eval_only.py`](../../scripts/p91_blackout_eval_only.py). All previous submissions (`outputs/blackout/` and `outputs/blackout_generalized/`) remain byte-for-byte untouched. Figure: [`figures/p91_fig03_cal01_comparison.png`](figures/p91_fig03_cal01_comparison.png).

## Output Artifacts & Integrity
- **New submission:** `outputs/blackout_phase_9_1/blackout_submission.csv` (`40,960` rows, `SHA-256: 51B04E10AF2E8D12...`, all schema/probability/rock checks **PASS**, **`15/15` future-packet mutation tests PASS**).
- **Phase 1 submission intact:** `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`.
- **Phase 9 submission intact:** `5BEA649E3597E508...`.

## Post-Freeze `CAL01` Zero-Shot Progression (Zero Tuning!)

| Target | Phase 9 Zero-Shot (Brier / AUC) | **Phase 9.1 Multi-Regime Zero-Shot (Brier / AUC)** | Phase 1 `CAL01`-Calibrated Ref (Brier / AUC) |
|---|---:|---:|---:|
| `burning_now` | 0.0742 / 0.5000 | **0.0729 / 0.6430** | 0.0503 / 0.9205 |
| `affected_now` | 0.3560 / 0.5004 | **0.1892 / 0.9075** (`AP=0.7926, IoU=0.4919`) | 0.0549 / 0.9804 |
| `new_affected_3` | 0.0461 / 0.5000 | **0.0479 / 0.5808** | 0.0382 / 0.8849 |
| `new_affected_6` | 0.0870 / 0.5000 | **0.0871 / 0.6155** | 0.0614 / 0.8939 |
| **4-Target Mean** | 0.1408 / 0.5001 | **0.0993 / 0.6867** (`AP=0.2883`) | 0.0512 / 0.9199 |

## Per-Checkpoint Regime Tracking & Honest `ck=66` Instability Diagnosis

| Scenario | `ck=18` | `ck=30` | `ck=42` | `ck=54` | **`ck=66` (Instability!)** |
|---|---|---|---|---|---|
| `CAL01` (`E[aff]` / true) | `R3`: `192.9` / `170` | `R3`: `747.5` / `569` | `R2`: `382.1` / `1,211` | `R1`: `192.0` / `2,060` | **`R4`: `3,848.6` / `2,920`** |
| `BLIND01` (`E[aff]`) | `R2`: `40.3` | `R2`: `139.4` | `R2`: `448.1` | `R2`: `752.0` | **`R4`: `3,836.5`** |
| `BLIND02` (`E[aff]`) | `R2`: `106.3` | `R3`: `580.2` | `R2`: `450.3` | `R1`: `462.4` | **`R4`: `3,797.9`** |

- **Major real zero-shot progress:** Eliminating the broken Phase 9 logistic lifted zero-shot `CAL01` from extinction (`1.0` cell, `AUC=0.5001`) to **`AUC=0.6867`, `affected_now AUC=0.9075`, `Brier=0.0993`** — tracking `CAL01` closely at `ck=18` (`193 vs 170`) and `ck=30` (`748 vs 569`) with zero BLACKOUT fitting!
- **Honest unfixed defect caught post-freeze (`ck=66` blow-up):** Unnormalized additive marginal log-likelihood (`weight_temp=0.25` × raw batch packet count) swung weights abruptly from `R1_slow` to `R4_high` across all 3 scenarios by `ck=66` (with `~15,600` accumulated packets), causing `R4_high` to sweep the entire `3,890`-cell grid and cool out (`E[burn]=3.6, E[aff]=3,849`). Because we strictly forbid post-hoc tuning on `CAL01`, this was **NOT** patched for BLACKOUT — it is documented as the exact priority fix for any future Phase 9.2 (normalize `marg_ll` by `1 / max(1, sqrt(n_obs))` or `1 / n_obs`, validated independently on synthetic regimes!).
- **Submission guidance:** Phase 1 `outputs/blackout/blackout_submission.csv` (`Brier=0.0512, AUC=0.9199`) remains far stronger when mission-provided `CAL01` calibration is permitted.
