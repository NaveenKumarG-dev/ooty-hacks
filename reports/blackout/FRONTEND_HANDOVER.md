# Frontend Handover — Mission 01: THE BLACKOUT Additive API

All existing FIRELINE PREVENT/REACT/CONTAIN endpoints and `Compare.json` / `contain_v1_1` contracts remain **unchanged**. The BLACKOUT module mounts additively under `/api/v1/blackout/...` in `backend/app.py`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/blackout/scenarios` | Lists `CAL01`, `BLIND01`, `BLIND02`, grid metadata (`64×64`, `100 m`, `10 min`), disclaimer. |
| `GET` | `/api/v1/blackout/checkpoints/{scenario_id}` | Lists checkpoints `18, 30, 42, 54, 66` and horizons (`3`, `6` steps). |
| `GET` | `/api/v1/blackout/state/{scenario_id}/{cutoff_step}` | `64×64` inferred `burning_now`, `affected_now`, `uncertainty_affected_std`, `entropy_affected`, plus **separate** observation layers (`observation_coverage_count`, `time_since_last_obs_steps`, `conflict_count`). |
| `GET` | `/api/v1/blackout/forecast/{scenario_id}/{cutoff_step}` | `64×64` `new_affected_3`, `new_affected_6`, `uncertainty_new6_std`, `entropy_new6`, trajectory count. |
| `GET` | `/api/v1/blackout/diagnostics/{scenario_id}/{cutoff_step}` | Weather reconstruction summary, detected wind shifts, sensor reliability, assimilation & forecast diagnostics. |
| `POST` | `/api/v1/blackout/contain/plan` | Body: `{"scenario_id": "BLIND01", "cutoff_step": 30, "policy": "predictive_uncertainty_aware"}`. Valid policies: `none`, `rolling_milp_fixed6`, `predictive_single_state`, `predictive_uncertainty_aware`. Returns fixed 6-unit (`U1`–`U6`) assignments, candidate rollouts, violations, latency, and updated unit states. |

## Important UI Labelling Rules

1. **Observed vs Inferred Separation:** Render `observation_coverage_count` / raw thermal packets visually distinct from `burning_now` and `affected_now` (`layer_origin: "reconstructed_probabilistic_inference"`). Never present inferred cells as directly observed ground truth.
2. **Spatial Alignment:** All `64×64` arrays are indexed `[row][col]` where `row = y_m / 100` (North = increasing row) and `col = x_m / 100` (East = increasing col); `cell_id = C{row*64 + col:04d}`.
3. **Blind Scenarios:** Do **not** display any ground-truth toggle for `BLIND01` or `BLIND02`.
4. **Research Disclaimer:** Surface the benchmark disclaimer noting synthetic research simulation only — not live firefighting instructions.

## Example Responses

`GET /api/v1/blackout/scenarios`:
```json
{
  "mission": "THE BLACKOUT",
  "grid": {"height": 64, "width": 64, "resolution_m": 100, "time_step_min": 10},
  "scenarios": [
    {"scenario_id": "CAL01", "split": "calibration", "checkpoints": [18, 30, 42, 54, 66]},
    {"scenario_id": "BLIND01", "split": "blind", "checkpoints": [18, 30, 42, 54, 66]},
    {"scenario_id": "BLIND02", "split": "blind", "checkpoints": [18, 30, 42, 54, 66]}
  ],
  "disclaimer": "Synthetic research benchmark only; not operational firefighting guidance."
}
```
