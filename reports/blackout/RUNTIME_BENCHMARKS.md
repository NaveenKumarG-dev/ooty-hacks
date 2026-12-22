# Runtime Benchmarks — Mission 01: THE BLACKOUT

Measured on local Windows CPU (Python `3.11.9`, vectorized NumPy/SciPy; zero GPU required for inference since the `64×64` 8-neighbor filter and `M=256` ensemble already execute in ~`1 s` per checkpoint).

## Measured Offline Pipeline Latency (`scripts/blackout_generate_predictions.py`, `M=256`)

| Stage | Wall Time (s) |
|---|---:|
| Raw CSV load, QC cleaning, store & artifact load | 0.65 |
| Checkpoint `18` (`CAL01` / `BLIND01` / `BLIND02`) | 0.80 / 0.82 / 0.82 |
| Checkpoint `30` (`CAL01` / `BLIND01` / `BLIND02`) | 0.98 / 1.06 / 1.11 |
| Checkpoint `42` (`CAL01` / `BLIND01` / `BLIND02`) | 1.23 / 1.22 / 1.16 |
| Checkpoint `54` (`CAL01` / `BLIND01` / `BLIND02`) | 1.42 / 1.42 / 1.37 |
| Checkpoint `66` (`CAL01` / `BLIND01` / `BLIND02`) | 1.58 / 1.53 / 1.58 |
| **Total end-to-end (all 15 checkpoints + CSV write + validation)** | **19.09** |

## Containment Planning Latency (Mean per Checkpoint, `U1`–`U6`)

| Policy | Mean Latency (ms) |
|---|---:|
| `none` | 3.6 |
| `rolling_milp_fixed6` | 9.0 |
| `predictive_single_state` | 18.5 |
| `predictive_uncertainty_aware` (8 posterior worlds) | 71.6 |
