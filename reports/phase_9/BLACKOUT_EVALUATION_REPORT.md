# Evaluation-Only Generalized BLACKOUT Report (Negative Zero-Shot Domain-Gap Finding)

Executed strictly **post-freeze** via [`scripts/p9_blackout_eval_only.py`](../../scripts/p9_blackout_eval_only.py) using [`BLACKOUT_FROZEN_CONFIGURATION.json`](BLACKOUT_FROZEN_CONFIGURATION.json) (`fireline_phase9_generalized_v1`, trained exclusively on PyroStack `2019` + synthetic corruptions — **zero** BLACKOUT rows, **zero** tuning on `CAL01`/`BLIND01`/`BLIND02`). Figure: [`figures/p9_fig04_blackout_generalized_vs_p1.png`](figures/p9_fig04_blackout_generalized_vs_p1.png).

## Output Artifacts
- **New evaluation-only submission:** `outputs/blackout_generalized/blackout_submission.csv` (`40,960` rows, `SHA-256: 5BEA649E3597E508...`, all schema/probability/rock-mask checks **PASS**, `15/15` future-packet mutation tests **PASS**).
- **Preserved Phase 1 submission (byte-for-byte unchanged):** `outputs/blackout/blackout_submission.csv` (`SHA-256: A47446A485C13558...`).

## Post-Freeze `CAL01` Comparison (Zero Tuning)

| Target | Phase 1 `CAL01`-Calibrated Brier / AUC | Phase 9 Generalized (Eval-Only) Brier / AUC |
|---|---:|---:|
| `burning_now` | **0.0503 / 0.9205** | 0.0742 / 0.5000 |
| `affected_now` | **0.0549 / 0.9804** | 0.3560 / 0.5004 |
| `new_affected_3` | **0.0382 / 0.8849** | 0.0461 / 0.5000 |
| `new_affected_6` | **0.0614 / 0.8939** | 0.0870 / 0.5000 |
| **4-Target Mean** | **0.0512 / 0.9199** | **0.1408 / 0.5001** |

## Exact Scientific Root Cause of Zero-Shot Failure (Transparent Disclosure)
1. **22× ignition-rate domain shift:** PyroStack `2019` under `AnisotropicCAModel(base_ros_ms=0.005)` produced only **`0.875%` positive transitions** (`70 / 8,000` rows, constant fuel proxy `0.65`) — **22× slower** than THE BLACKOUT synthetic regime (`19.7%` positive transitions). Scaled further by `rate_scale = 0.45`, the frozen PyroStack model predicted near-zero ignition (`E[aff] = 1.0`, only the seed `C2015`, which cooled out by `t=6` before spreading).
2. **Prior dominance under `max_step_llr = 4.0`:** Because the propagation prior was `~10⁻⁴` across unburned cells (`ln p ≈ -9.2`), clamping per-step sensor log-likelihood updates to `4.0` prevented unknown-source thermal packets (`r_unknown = 0.60`) from overcoming the extinct prior — collapsing blind predictions to `E[burn]=0, E[aff]=1.0, E[n3]=0, E[n6]=0` while still correctly detecting `2` causal wind shifts per scenario!
3. **Practical implication for submission:**
   - **Never submit `outputs/blackout_generalized/blackout_submission.csv` as the competitive blind forecast** — it documents a textbook **unadapted zero-shot physics-rate mismatch** without any silent tuning.
   - If the competition organizers permit mission-provided `CAL01`/`historical_transitions.csv` calibration, submit **Phase 1 `outputs/blackout/blackout_submission.csv`** (`Brier = 0.0512, AUC = 0.9199`).
   - Prior exposure note: The team examined `CAL01`/BLACKOUT inputs in Phases 1–2; Phase 9 cleanly demonstrates what happens when an independently frozen PyroStack configuration is evaluated **without** any BLACKOUT-specific calibration.
