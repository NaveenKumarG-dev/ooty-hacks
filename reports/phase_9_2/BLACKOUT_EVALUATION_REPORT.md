# Post-Freeze Evaluation-Only BLACKOUT Report — Phase 9.2 (Gate 7)

Executed strictly **post-freeze** (`artifacts/phase_9_2/frozen_configuration.json`, `SHA-256: 51674AE1CE295D265B034B614E0D8A6ACC1EA43A4E6C6E24C99A5C6C91D0F420`, **zero** BLACKOUT training, calibration, or post-freeze retuning!) via [`scripts/p92_blackout_eval_only.py`](../../scripts/p92_blackout_eval_only.py). Raw output: [`blackout_p92_eval.json`](blackout_p92_eval.json).

*Exposure disclosure:* Previous Phase 1 and Phase 2 work inspected `CAL01` and mission inputs; Gate 1 of Phase 9.2 also traced `CAL01` read-only for instability diagnosis. Consequently, this run is disclosed as a **defect-driven zero-mission-fitting evaluation**, not a blind mission untouched by prior phases.

## Output Integrity
- **New submission:** [`outputs/blackout_phase_9_2/blackout_submission.csv`](../../outputs/blackout_phase_9_2/blackout_submission.csv) (`40,960` rows, `SHA-256: B6E56D884441E600978AF77119D9EFCC6C31DCB00AEBD07AC47DD6B733C90235`, all schema/probability/rock invariants **PASS**, **`15 / 15` future-packet mutation tests PASS**, wall time `133.7 s`).
- **All three prior blind submissions verified byte-for-byte intact:**
  - Phase 1: `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`
  - Phase 9: `5BEA649E3597E5086AA349E5225B5324B4328B21F529C122F8230C7FD2A302BE`
  - Phase 9.1: `51B04E10AF2E8D12F222E06F777010A26ABBABBFCB8675554394663DEE76282E`

## Post-Freeze `CAL01` Evaluation-Only Metrics (`E_effective_n_weighted`)

| Target | Phase 9 Zero-Shot (Brier / AUC) | Phase 9.1 Zero-Shot (Brier / AUC) | **Phase 9.2 Zero-Shot (Brier / LL / AP / AUC / IoU)** | Phase 1 `CAL01`-Calibrated (Brier / AUC) |
|---|---:|---:|---:|---:|
| `burning_now` | 0.0742 / 0.5000 | 0.0729 / 0.6430 | **0.0700** / 0.7820 / 0.1541 / **0.6646** / 0.0409 | 0.0503 / 0.9205 |
| `affected_now` | 0.3560 / 0.5004 | 0.1892 / 0.9075 | **0.1649** / 0.5554 / **0.8346** / **0.9188** / 0.4877 | 0.0549 / 0.9804 |
| `new_affected_3` | 0.0461 / 0.5000 | 0.0479 / 0.5808 | **0.0459** / 0.7261 / 0.0647 / 0.5653 / 0.0000 | 0.0382 / 0.8849 |
| `new_affected_6` | 0.0870 / 0.5000 | 0.0871 / 0.6155 | **0.0822** / 1.0922 / 0.1468 / 0.5990 / 0.0164 | 0.0614 / 0.8939 |
| **4-Target Mean** | 0.1408 / 0.5001 | 0.0993 / 0.6867 (`LL=1.0460`) | **0.0907** / **0.7889** / **0.3001** / **0.6869** | **0.0512 / 0.9199** |

## Per-Checkpoint Regime Tracking & Remaining Honest Limitations

| Scenario | `ck=18` | `ck=30` | `ck=42` | `ck=54` | `ck=66` | Max Eff ΔLL (nats) |
|---|---|---|---|---|---|---:|
| `CAL01` (`E[aff]`, `sw`) | `R3`: `144.3` (`1`) | `R3`: `634.3` (`1`) | `R2`: `387.8` (`2`) | `R1`: `257.7` (`3`) | `R3`: `3,415.9` (`4`) *(P9.1: `R4`, `3,848.6`)* | **7.90** *(P9.1: `28.64`)* |
| `BLIND01` (`E[aff]`, `sw`) | `R2`: `73.8` (`4`) | `R2`: `152.1` (`2`) | `R2`: `320.0` (`2`) | `R2`: `455.1` (`4`) | `R3`: `3,158.4` (`5`) *(P9.1: `R4`, `3,836.5`)* | **8.29** |
| `BLIND02` (`E[aff]`, `sw`) | `R2`: `97.9` (`6`) | `R2`: `388.3` (`8`) | `R2`: `395.1` (`8`) | `R1`: `451.6` (`13`) | `R3`: `2,609.5` (`17`) *(P9.1: `R4`, `3,797.9`)* | **8.04** |

- **Real, post-freeze stability gains over Phase 9.1:** `max_eff_ll_span_nats` fell **`72.4%`** (`28.64 → 7.90` nats on `CAL01`), `CAL01` mean **Brier dropped `8.7%`** (`0.0993 → 0.0907`), **Log Loss dropped `24.6%`** (`1.0460 → 0.7889`), **AP rose** (`0.2883 → 0.3001`), `affected_now` **AUC reached `0.9188`** (`AP=0.8346`), and **all three `ck=66` checkpoints** moderated from `R4_high` (`3,798–3,849`) to `R3_moderate` (`2,610–3,416`) with live burning fronts (`E[burn]=61.2–79.0` vs P9.1's `3.1–3.8`).
- **Honest negative/residual findings (NOT retuned):**
  - `BLIND02 ck=66` accumulated `17` stepwise regime switches across `R1 ↔ R2 ↔ R3` (though weights remained smooth: `R1=0.21, R2=0.16, R3=0.30, R4=0.26, R5=0.07`).
  - `CAL01` `new_affected_3` / `6` calibration at `0.5` threshold remains weak (`IoU = 0.000 / 0.016`), and `Phase 1` (`CAL01`-calibrated, `Brier = 0.0512, AUC = 0.9199`) remains far stronger when mission calibration is permitted.
- **No `BLIND01` or `BLIND02` accuracy is claimed without organizer-provided ground-truth labels.**
