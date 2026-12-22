# Blind Submission Validation Report

Generated strictly offline using frozen `CAL01`-selected config (`artifacts/blackout/frozen_inference_config.json`, `cal01_only_selected=true`, `blind_tuned=false`). Full manifest: [`BLIND_INFERENCE_MANIFEST.json`](BLIND_INFERENCE_MANIFEST.json).

## Output Files & SHA-256 Hashes (`outputs/blackout/`)

| File | Rows | SHA-256 |
|---|---:|---|
| `blackout_submission.csv` | **40,960** | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` |
| `BLIND01_predictions.csv` | 20,480 | `E27C97B32DED6DFD09C356D066CF281E83FFC3D2CDE97360D5057E2A34152935` |
| `BLIND02_predictions.csv` | 20,480 | `8D993DDB116C5A3512F35BCDC4A9290A7AC710CF23B38A47120ECA2CDEFA750B` |
| `inference_config.json` | — | `F8B34EFA76F40ED75992F6450E5D333DC527DBD53C0296CC2055365869DBAB86` |

## Schema & Validation Checks (`outputs/blackout/submission_validation.json`)

Columns: `scenario_id,cutoff_step,cell_id,burning_now,affected_now,new_affected_3,new_affected_6`.

| Check | Result |
|---|---|
| `row_count == 40960` (`2 × 5 × 4096`) | **PASS** |
| Exact columns & unique `(scenario_id, cutoff_step, cell_id)` keys | **PASS** |
| Scenarios exact (`["BLIND01", "BLIND02"]`) & checkpoints `[18, 30, 42, 54, 66]` | **PASS** |
| `4,096` cells per checkpoint, zero NaN/missing, all finite | **PASS** |
| Probability bounds `[0.0, 1.0]` | **PASS** |
| `burning_now <= affected_now` | **PASS** |
| `new_affected_3 <= new_affected_6` | **PASS** |
| `new_affected_6 + affected_now <= 1.0` | **PASS** |
| Non-burnable rock cells identically `0.0` | **PASS** |

## Summary Expected Area Totals (Diagnostic Sanity Only — No Ground Truth Available)

| Scenario | Checkpoint | `E[burning]` | `E[affected]` | `E[new_3]` | `E[new_6]` | Valid Causal Thermal Used | Delayed Used | Conflicts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `BLIND01` | 18 | 63.4 | 112.1 | 53.4 | 108.2 | 4,542 | 3,312 | 77 |
| `BLIND01` | 30 | 162.8 | 434.0 | 104.0 | 197.5 | 7,289 | 5,485 | 116 |
| `BLIND01` | 42 | 262.9 | 963.3 | 158.9 | 289.0 | 9,756 | 7,375 | 130 |
| `BLIND01` | 54 | 389.9 | 1798.5 | 251.8 | 448.4 | 12,652 | 9,628 | 165 |
| `BLIND01` | 66 | 370.0 | 2788.3 | 162.7 | 256.8 | 15,652 | 11,899 | 191 |
| `BLIND02` | 18 | 67.8 | 126.0 | 55.2 | 109.2 | 4,554 | 3,377 | 68 |
| `BLIND02` | 30 | 160.6 | 460.6 | 96.2 | 183.0 | 7,294 | 5,543 | 106 |
| `BLIND02` | 42 | 253.6 | 973.4 | 174.0 | 326.8 | 9,813 | 7,445 | 138 |
| `BLIND02` | 54 | 345.8 | 1756.6 | 250.8 | 477.8 | 12,688 | 9,643 | 178 |
| `BLIND02` | 66 | 406.8 | 2825.3 | 175.1 | 277.4 | 15,695 | 11,970 | 213 |

> [!WARNING]
> Blind ground-truth labels are unavailable. These summaries reflect probabilistic inference sanity only and must **not** be interpreted as verified blind accuracy.
