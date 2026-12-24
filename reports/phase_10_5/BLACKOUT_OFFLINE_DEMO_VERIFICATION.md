# BLACKOUT Offline Demonstration Verification

**Phase 10.5 · Milestone 5**

## 1. Zero-Network Execution

The BLACKOUT workspace operates **100% offline** with zero external network calls, zero external map tiles (pure SVG local Cartesian `64×64` canvas), and zero external APIs:
- Local inputs: `datasets/blackout/raw/core_reference/{terrain,resources}.csv`, `datasets/blackout/raw/{thermal,weather}_packets.csv`.
- Local frozen artifacts: `artifacts/blackout/frozen_inference_config.json`, transition model pickle, sensor likelihood model pickle.
- Live inference executed locally on CPU (`scripts/p10_5_verify_blackout.py`):
  - Cold runtime load: **`927.0 ms`**
  - `CAL01 ck42` live assimilation + `M=256` forecast: **`1,383.3 ms`**
  - `BLIND01 ck42` live assimilation + `M=256` forecast: **`1,385.9 ms`**
  - Tactical `v2_candidate_gen_only` (60 min): **`48.9 ms`**
  - Strategic `v2_marginal_expected` (120 min): **`3,584.1 ms`**
- No prerecorded prediction arrays are substituted as live inference. Cached checkpoint outputs are bounded in memory (`@lru_cache(maxsize=32)`) strictly within the running process after live computation.
