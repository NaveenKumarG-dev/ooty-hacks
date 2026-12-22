# Scientific Verification Report — BLACKOUT Phase 2 (Gate 5)

Independently verified via [`scripts/blackout_p2_verify.py`](../../scripts/blackout_p2_verify.py) ([`phase2_verification.json`](phase2_verification.json)) and Gate 1 forensics ([`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json)).

## Independent Verification Matrix (`7 / 7 PASS`)

| Check | Result | Evidence |
|---|---|---|
| `original_blind_outputs_unchanged` | **PASS** | All 4 files in `outputs/blackout/` (`blackout_submission.csv` `A47446A4...`, `BLIND01`, `BLIND02`, `inference_config.json`) match Phase 1 SHA-256 byte-for-byte |
| `frozen_releases_unchanged` | **PASS** | `phase52_v4.zip` (`5AC62CA1...`), `fireline_phase6_integration.zip` (`50D53F0F...`), `phase3_v1.zip` (`5EF7EB4B...`) byte-for-byte unchanged |
| `loco_sensor_exclusion_exact` | **PASS** | `fit_sensor_model_on_cal01(..., exclude_cutoff=ck)` removes **exactly** the matched truth samples from checkpoint `ck` on all `5/5` checkpoints |
| `raw_trajectory_probability_coherence` | **PASS** | Verified directly from **un-clamped** `(64, 64, 64)` sampled trajectories across all 5 `CAL01` checkpoints: `0 <= burning <= affected <= 1`, `0 <= new3 <= new6`, `affected + new6 <= 1`, rock cells identically `0.0` |
| `v2_decision_future_mutation_invariance` | **PASS** | Corrupting or dropping all unavailable packets yielded **identical** `v2` schedules and selected candidates across `CAL01` (`18, 30, 42, 54, 66`), `BLIND01` (`30`), and `BLIND02` (`30`) |
| `cvar_rockafellar_uryasev_exact` | **PASS** | Matches direct `scipy.optimize.minimize_scalar` Rockafellar-Uryasev minimization across `α ∈ {0.50, 0.80, 0.90, 0.95}` |
| `crn_barrier_monotonicity` | **PASS** | Under identical CRN draws, adding feasible unburned barriers never increases burned area on any trajectory |

## Gate 5.3 Anomaly Forensics (100% Resolved — Zero Silent Edits to Phase 1)

1. **Why `C_physics_only` obtained ROC-AUC `0.5007`:** Re-running `C_physics_only` across `CAL01` confirmed it is **spatially precise** (`11/11`, `32/34`, `71/76`, `133/138`, `214/220` overlap = `93–100%` precision!), **not** inverted or buggy. However, `AnisotropicCAModel(base_ros_ms=0.025)` severely under-spreads on synthetic `CAL01` (`220` predicted affected vs `2,920` observed at `ck=66`; `479` vs `6,930` aggregate) and outputs deterministic binary `0/1` masks — causing `~93%` of true positives to tie at `0.0`, producing degenerate `ROC-AUC = 0.5007`.
2. **Why `total_thermal_blackout` reported `0.9733` vs main `0.9199`:** Apples-to-oranges prose label comparison. `0.9733` is specifically **`affected_now_auc`** (one target, `M=64`), whereas `0.9199` is the **4-target mean ROC-AUC** (`F_full_uncertainty`, `M=128`, LOCO). Recomputed like-for-like:
   - `affected_now` ROC-AUC: `0.9804` (full) vs `0.9733` (total thermal blackout).
   - 4-target mean ROC-AUC: `0.9199` (full) vs **`0.8945`** (total thermal blackout).
3. **Phase 1 containment window aggregation:** The 5 evaluation windows (`[18,24]`, `[30,36]`, `[42,48]`, `[54,60]`, `[66,72]`) are **disjoint** (zero duplication). However, Phase 1 decremented unit cooldowns by only `6` ticks instead of `12` and reset cooldown to full `ceil(cooldown_min/10)` regardless of completion tick. Both defects are fixed cleanly inside `containment_v2.py` while keeping `containment_adapter.py` untouched for exact Phase 1 reproduction.
