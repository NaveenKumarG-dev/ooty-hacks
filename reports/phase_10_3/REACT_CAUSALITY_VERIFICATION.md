# FIRELINE — Phase 10.3: Causality & Leakage Verification Report

**Date:** 2026-12-23

## 1. Architectural Separation Controls

1. **Dataset allowlist (`allowlist.py`):** Hard-locks access strictly to `datasets/PyroStack/fires_2019/cubes` and `datasets/PyroStack/fires_2023/cubes`. Rejects any identifier containing `"2024"`, `"holdout"`, or `"blind"`, path separators, or symlink escapes. Locked 2024 holdout was never opened, listed, hashed, or read.
2. **Causal band-level GeoTIFF I/O (`loader.py`):**
   - Reads `farea.tif` band `[checkpoint_index + 1]` **ONLY** (plus `[prev_band]` strictly when `model_id == "history"` and `t_{prev} == t_k - 12 h`). Never reads bands `> checkpoint_index + 1`.
   - Window anchoring uses ONLY the origin checkpoint's observed pixels — never future final perimeters.
   - Records exact `fire_bands_read`, `weather_bands_read`, `future_fire_bands_read`, and `future_weather_bands_read` in `causal_audit` (exposed directly in the UI `Env` tab).
3. **Weather forcing distinction:**
   - `issue_persistence` (default): reads ONLY weather bands `<= w_idx` (25 consecutive hourly steps `[w_idx-23..w_idx+1]` ending at `issue_ts` for 24 h rain accumulation). `is_causal_weather = True`, `future_weather_bands_read = False`.
   - `retrospective_historical_weather`: explicitly labeled `"Retrospective forecasting using historical weather"`, `is_causal_weather = False`, `future_weather_bands_read = True`. Disabled for models that do not consume hourly arrival weather (`native_rank`, `history`).
4. **Post-forecast evaluation isolation (`evaluator.py`):** Never imported by `loader.py` or inference code; accepts only immutable completed forecast arrays and opens future `farea.tif` bands strictly after inference finishes.
5. **Handover isolation (`service.py:create_contain_handover`):** Literally never calls `evaluator.py`; always emits `future_ground_truth_included = False`, `retrospective_outcome_derived = False`, and explicitly flags non-causal weather or simulated predicted states (`frame_index > 0`).

## 2. Automated Causality Test Results (`tests/test_react_historical.py`)

| Test | Verification | Result |
|---|---|---|
| `test_allowlist_blocks_2024_holdout_and_path_traversal` | Rejects `2024`, `holdout`, `blind`, `../`, malformed IDs | **PASS** |
| `test_production_engine_equivalence_and_causal_band_reads` | `bundle.fire_bands_read == [1]`, bit-exact match vs direct `Pipeline._predict` | **PASS** |
| `test_future_fire_label_corruption_invariance` | Copied real `AR3584609352320190422` cube to `tmp_path`, overwrote **all** bands `>= 2` with `1.0` and separately `0.0`: initial mask, predicted cumulative masks, and `new_burn_probability` remained **bit-exact identical (`atol=0.0`)** | **PASS** |
| `test_physics_only_and_retrospective_weather_semantics` | Retrospective weather sets `is_causal_weather=False`, `future_weather_bands_read=True`, `future_fire_bands_read=False`, handover `weather_causality="retrospective_non_causal"` | **PASS** |
| `test_fastapi_endpoints_caching_validation_and_existing_routes` | `GET /incidents?year=2024` → `403`, `GET /incidents/CA123451234520240701` → `403`, `history` on ck 0 / `48h` → `422`, `native_rank` + retrospective weather → `422` | **PASS** |

## 3. Observation & Exposure Labeling Integrity

- `farea` is consistently labeled **cumulative affected area** (never active burning).
- `fline` availability is checked honestly at each origin; unavailable/empty `fline` emits an explicit warning.
- `train_2019_wildfire` incidents carry an amber **IN-SAMPLE TRAINING EXPOSURE** warning inside the Evaluation panel so users never mistake training fit for independent validation.
- Single-incident evaluation scores include an explicit warning separating them from aggregate 2023 development benchmarks (`reports/phase_5_2/spread.md`).
