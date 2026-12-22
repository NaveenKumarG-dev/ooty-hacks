# Multi-Source Thermal Sensor Reliability Report

Fitted strictly on `CAL01` exact `(event_step, cell_id)` matches against `calibration_truth.csv` (and evaluated via **Leave-One-Checkpoint-Out (`LOCO`)** during model selection and ablations to prevent checkpoint label leakage). Source diagnostics exported to [`sensor_diagnostics.json`](sensor_diagnostics.json).

## Empirical Source Diagnostics (`CAL01`)

| Source | Total Packets | Valid Fraction | Missing | `-999` Sentinel | OOB | Conflict Fraction | Delay Med / p95 (steps) | Matched Truth | Burning TPR@0.5 | Unburned FPR@0.5 | Cooled ≥0.5 Rate | Empirical `r_source` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`GROUND_A`** | 6,182 | 0.914 | 201 | 212 | 119 | 0.0063 | 2.0 / 9.0 | 379 | **1.000** | **0.075** | **0.078** | **0.834** |
| `DRONE_A` | 4,534 | 0.918 | 154 | 152 | 65 | 0.0132 | 2.0 / 9.0 | 544 | 0.913 | 0.077 | 0.095 | 0.797 |
| `SAT_A` | 4,516 | 0.907 | 169 | 164 | 85 | 0.0086 | 2.0 / 9.0 | 825 | 0.911 | 0.083 | **0.181** | 0.784 |
| `DRONE_B` | 4,500 | 0.920 | 139 | 145 | 77 | 0.0138 | 2.0 / 9.0 | 529 | 0.881 | **0.139** | 0.145 | **0.755** |

## Key Scientific Observations

1. **Non-uniform failure modes:** `GROUND_A` is the sharpest burning detector (`TPR=1.000, FPR=0.075, cooled false alarm=0.078`), whereas `DRONE_B` has the highest unburned false-alarm rate (`13.9%`) and `SAT_A` has the highest cooled-cell false-alarm rate (`18.1%`).
2. **Low readings are ambiguous:** Cooled (previously affected) cells emit low thermal values alongside unaffected cells; likelihood tables explicitly preserve all three state classes (`unaffected`, `burning`, `cooled`) so cooling never erroneously resets `affected_now` toward `0`.
3. **Robust mixture & conflict handling:** Every likelihood mixes the 10-bin Laplace-smoothed histogram with a `Uniform(0, 1)` outlier component weighted by `r_eff = clip(r_source * (0.45 + 0.55 * quality_hint), 0.15, 0.95) * (0.65 if conflict_flag else 1.0)`. Per-cell-step log-likelihood spread is capped at `max_step_llr = 4.0`.
4. **LOCO Ablation Proof:** Removing empirical source reliability (`Abl_no_reliability`) degraded **every** metric simultaneously (`mean_brier`: `0.0512 → 0.0543`, `log_loss`: `0.2017 → 0.2197`, `AP`: `0.5227 → 0.4909`, `AUC`: `0.9199 → 0.9071`).
