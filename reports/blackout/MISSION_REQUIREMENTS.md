# Mission 01: THE BLACKOUT — Requirements & Traceability Matrix

> [!IMPORTANT]
> This is an **offline synthetic research benchmark** (`PS1_THE_BLACKOUT_Participant_Release.pdf` and `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip`). Outputs are research estimates and simulated plans — **not validated operational firefighting instructions**.

## Official Problem Statement

Reconstruct the hidden evolving wildfire state, manage corrupted/delayed/conflicting multi-source observations under changing winds, forecast cell-level probabilities of active burning, cumulative affected state, and newly affected area over the next 30 and 60 minutes, and optimize fixed 6-unit containment decisions under partial observability.

## Mandatory Constraints

| Constraint | Requirement | Implementation | Verification |
|---|---|---|---|
| Spatial grid | `64 × 64` cells, `100 m` resolution (`4,096` cells) | `fireline/blackout/config.py`, `terrain.py` | `scripts/blackout_verify.py`, `tests/test_blackout.py` |
| Time step | `10 min` per simulation tick | `DT_MIN = 10.0`, `HORIZON_1 = 3`, `HORIZON_2 = 6` | Config & API contracts |
| Labelled development | `CAL01` only (`20,480` rows across checkpoints `18,30,42,54,66`) | `scripts/blackout_evaluate_cal01.py`, LOCO sensor fitting | Frozen config flags (`cal01_only_selected=true`, `blind_tuned=false`) |
| Blind evaluation | `BLIND01` and `BLIND02` (`40,960` rows total) | `scripts/blackout_generate_predictions.py` | `submission_validation.json` |
| Strict temporal causality | `scenario_id == s AND event_step <= t AND available_step <= t` | `fireline/blackout/packet_store.py` | 15/15 checkpoint future-packet mutation tests |
| Fixed firefighting fleet | Exactly `U1`–`U6` from `core_reference/resources.csv` | `fireline/blackout/containment_adapter.py` | Resource spec & conservation checks |
| Offline execution | Zero runtime network calls | Pure Python/NumPy/SciPy/scikit-learn/FastAPI | Local CLI execution |
| Preservation | Keep Phase 2.1, REACT `phase3_v1`, `both` default, frozen zips, `2024` holdout untouched | Isolated `fireline/blackout/` package + additive API router | Hash check & full pytest regression suite |

## Requirement-to-Implementation Mapping

1. **Objective 1 (Hidden-state reconstruction):** `fireline/blackout/assimilation.py` — age-structured `(D+2)`-state Bayesian spatiotemporal forward filter replaying strictly causal packets from `t = 0` (`C2015`).
2. **Objective 2 (Unreliable multi-source data & shifting winds):** `quality_control.py`, `weather.py` (vector `(u,v)` reconstruction, MAD outlier rejection, causal wind-shift segmentation), `sensor_fusion.py` (CAL01-calibrated smoothed histogram + Uniform(0,1) outlier mixture + `quality_hint` + cross-source conflict down-weighting).
3. **Objective 3 (Cell-level probabilities & 30/60-min new-spread forecasts):** `forecasting.py` — paired stochastic trajectory ensemble enforcing `0 <= burning_now <= affected_now <= 1`, `0 <= new_affected_3 <= new_affected_6 <= 1`, `new_affected_6 + affected_now <= 1`, and `0` on non-burnable rock cells.
4. **Objective 4 (Uncertainty-aware containment with fixed `U1`–`U6`):** `containment_adapter.py` — hard-constrained MILP candidate generator + multi-state rollout optimizer with persistent unit state across sequential checkpoints, strictly separated from blind forecast targets.
