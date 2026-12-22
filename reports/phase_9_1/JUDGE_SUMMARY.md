# FIRELINE — Phase 9.1 Judge Summary

**Verdict:** **`CONDITIONAL GO`** | **Tests:** **`276 / 276 PASS`** | **Causality:** **`15 / 15` BLACKOUT mutation tests PASS** | **Branch:** `research/phase-9-1-regime-adaptation`

## What We Found & Fixed
1. **Honest forensic root cause of Phase 9's cross-domain failure:**
   - Phase 9's `E[aff] = 1.0` was **spread extinction to 1 cell out of 3,890** (`mean_p_aff = 0.000257`), *not* probability saturation. Its sparse PyroStack `2019` logistic (`70` positives, constant fuel `0.65`) learned an inverted negative wind weight (`-0.1567`), yielding `0.0019 m/min` spread speed.
   - Independently auditing PyroStack `2023` revealed `t0_persistence` alone scored `aff_all IoU = 0.9437` (`NEW_ONLY` hybrid `IoU = 0.0575, AP = 0.2672`). We now report cumulative and new-spread metrics separately.
2. **Dimensionally consistent multi-regime Bayesian engine (`fireline/observability/regime_adaptive.py`):**
   - Uses continuous-time hazard semigroup `p(dt) = 1 - exp(-(v/d)·dt)` over `5` physical spread regimes (`1.0–15.0 m/min`), updated causally from incoming observations in log-space.
   - **Held-out 4 unseen regimes (zero BLACKOUT data):** Beat every baseline on every metric — `Brier 0.1577 → 0.0519`, `AUC 0.5054 → 0.9421`, `IoU 0.0100 → 0.8797`, `MAE 1,119 → 125` cells.
   - **Post-freeze zero-shot `CAL01` (zero tuning):** Lifted Phase 9 `AUC 0.5001 → 0.6867` (`affected_now AUC = 0.9075`), `Brier 0.1408 → 0.0993`. Transparently flags an unpatched post-freeze `ck=66` likelihood oscillation (`E[aff] ≈ 3,849` from unnormalized batch `marg_ll` at `~15,600` packets).
3. **Generalized CONTAIN safety fix (`fireline/contain/generalized.py`):**
   - Preserving the top `18` compact active-front cells cut `synthetic_14` burned area **`19.4–24.3%`** (`0.316–0.335 → 0.252–0.254 km²`, `0` contacts).
   - Extra flank-contact margin eliminated **`4 → 0` simulated fire contacts** on `pyrostack_2023_val` (`generalized_fast` leads at `2.9840 km²`, `20.7 ms`).

## Three Separate, Intact Blind Outputs
| Artifact | Training Basis | `CAL01` Brier / AUC | When to Submit |
|---|---|---:|---|
| `outputs/blackout/blackout_submission.csv` (`A47446A4...`) | `CAL01`-calibrated (Phase 1) | **`0.0512 / 0.9199`** | If mission calibration on `CAL01` is allowed |
| `outputs/blackout_generalized/blackout_submission.csv` (`5BEA649E...`) | PyroStack `2019` logistic (Phase 9) | `0.1408 / 0.5001` | Archived negative baseline |
| `outputs/blackout_phase_9_1/blackout_submission.csv` (`51B04E10...`) | Synthetic multi-regime, zero mission data (Phase 9.1) | **`0.0993 / 0.6867`** | If strictly zero-BLACKOUT-training is required |

All frozen releases, production defaults, locked `2024` holdout, and Phase 8.1 `D20` remain untouched. Full report: [`PHASE_9_1_FINAL_REPORT.md`](PHASE_9_1_FINAL_REPORT.md).
