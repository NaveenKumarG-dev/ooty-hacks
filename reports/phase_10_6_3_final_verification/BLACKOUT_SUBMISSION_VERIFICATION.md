# FIRELINE — Official BLACKOUT Submission Verification (Phase 10.6.3)

| Check | Expected | Actual | Status |
|---|---|---|---|
| Path | `outputs/blackout/blackout_submission.csv` | `outputs/blackout/blackout_submission.csv` | **OK** |
| File size | `1,755,302` bytes | `1,755,302` bytes | **OK** |
| SHA-256 | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` | **EXACT MATCH** |
| Row count | `40,960` | `40,960` (`BLIND01`: `20,480`, `BLIND02`: `20,480`) | **OK** |
| Cutoffs | `[18, 30, 42, 54, 66]` | `[18, 30, 42, 54, 66]` | **OK** |
| Cells per cutoff | `4,096` (`64×64`) | `4,096` | **OK** |
| Duplicate keys | `0` | `0` | **OK** |
| Columns | `scenario_id, cutoff_step, cell_id, burning_now, affected_now, new_affected_3, new_affected_6` | Exact match | **OK** |
| Probability range | Finite in `[0.0, 1.0]` | `0` invalid, `min=0.0`, `max=1.0` | **OK** |

No replacement predictions were generated. No hidden blind ground-truth labels were accessed.
