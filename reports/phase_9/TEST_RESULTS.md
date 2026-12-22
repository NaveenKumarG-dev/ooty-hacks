# Automated Test Results — Phase 9

Executed with `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m pytest -q` (Python `3.11.9`).

## Outcome

- **Complete repository suite:** **`273 / 273 PASSED` (`0` failed, `0` errors)**
  - Pre-existing FIRELINE + BLACKOUT P1 + P2 tests: **`268 / 268 PASSED`**
  - New [`tests/test_phase9_generalized.py`](../../tests/test_phase9_generalized.py): **`5 / 5 PASSED`**

## Coverage (`tests/test_phase9_generalized.py`)
- `test_remaining_cooldown_exact` — exact residual cooldown math & negative-input rejection.
- `test_synthetic_corruption_reproducible_and_distinct_sources` — deterministic seed replay, synthetic-stream flagging, distinct generic sources (`SRC_ALPHA/BETA/GAMMA`), spatial blackout box exclusion.
- `test_unknown_sensor_prior_and_bounded_replay_and_causality` — bounded replay window, unseen-sensor conservative prior likelihood direction, future-packet mutation invariance, unclamped probability coherence.
- `test_generalized_contain_modes_conservation_and_fallback` — all 4 opt-in generalized CONTAIN modes run cleanly with `0` violations and budget conservation.
- `test_frozen_config_no_forbidden_exposure_and_blackout_output` — zero `2024`/`D20`/`BLACKOUT`/spatial-bbox overlap, frozen model SHA-256 verification, Phase 1 `outputs/blackout/blackout_submission.csv` intact (`A47446A4...`), new `outputs/blackout_generalized/blackout_submission.csv` (`40,960` valid rows, unique keys, zero NaN, all invariants).
