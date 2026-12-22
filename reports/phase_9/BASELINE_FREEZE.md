# Phase 9 Baseline Freeze & Artifact Integrity Audit

- **Base branch & commit:** `research/blackout-phase-2-containment` @ `b4959ab`
- **Phase 9 branch:** `research/phase-9-generalized-fireline`
- **Baseline automated regression suite:** `268 / 268 PASSED` (`238` core + `24` BLACKOUT P1 + `6` BLACKOUT P2; Python `3.11.9`, SciPy `1.17.0`, PyTorch `2.5.1+cu121`)

## Verified Frozen SHA-256 Digests (Unmodified)

| Artifact | SHA-256 | Role |
|---|---|---|
| `releases/phase52_v4.zip` | `5AC62CA1887BB03B753107E2E9577B1E42888D00A325C5F639A6D3B170A09346` | Frozen production release |
| `releases/fireline_phase6_integration.zip` | `50D53F0F25C70FC92A735CF900D5FD68565D44BE6D38CCE6CD15C07C2B1BE0C8` | Frozen Phase 6 integration |
| `releases/phase3_v1.zip` | `5EF7EB4B232168FA0734205EC364BC889F081111A33619C6C120BBCDB06B2DCF` | Frozen REACT `phase3_v1` |
| `outputs/blackout/blackout_submission.csv` | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` | Preserved BLACKOUT P1 blind submission (`40,960` rows) |
| `outputs/blackout/BLIND01_predictions.csv` | `E27C97B32DED6DFD09C356D066CF281E83FFC3D2CDE97360D5057E2A34152935` | Preserved BLACKOUT P1 BLIND01 |
| `outputs/blackout/BLIND02_predictions.csv` | `8D993DDB116C5A3512F35BCDC4A9290A7AC710CF23B38A47120ECA2CDEFA750B` | Preserved BLACKOUT P1 BLIND02 |

## Separation of Generic Engineering vs Mission-Specific Fitted Artifacts

- **Generic engineering retained/reused:** `GenericCausalPacketStore`, physical `(u, v)` vector wind reconstruction with MAD outlier gating, age-structured `(D+2)`-state Bayesian filter, arrival-time feasibility filtering (`P(T_fire_arrival > T_completion + margin)`), exact residual cooldown carryover (`max(0, completion + cooldown - current_time)`), CRN counterfactual rollout, `fireline/contain/*` capability registry and `Simulation`.
- **Mission-specific artifacts archived (NOT reused in Phase 9 generalized core):**
  - `artifacts/blackout/transition_model.pkl` (trained on BLACKOUT `historical_transitions.csv`)
  - `artifacts/blackout/sensor_model.pkl` (histograms fitted on `CAL01`)
  - `artifacts/blackout/frozen_inference_config.json` (`burn_duration=5, rate_scale=0.50, obs_weight=1.80` selected on `CAL01`)
