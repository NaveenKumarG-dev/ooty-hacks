# Automated Test Results — Mission 01: THE BLACKOUT

Executed using `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m pytest -q` (Python `3.11.9`, PyTorch `2.5.1+cu121`, SciPy `1.17.0`).

## Outcome

- **Full regression suite + BLACKOUT tests:** **`262 / 262 PASSED` (`0` failed, `0` errors)**
  - Pre-existing FIRELINE regression suite (Phases 1–8.3, backend, WebSocket, integration): **`238 / 238 PASSED`**
  - New [`tests/test_blackout.py`](../../tests/test_blackout.py): **`24 / 24 PASSED`** (including 15 parametrized future-packet mutation invariance + probability invariant tests across every `(scenario, checkpoint)` pair)

## BLACKOUT Test Coverage (`tests/test_blackout.py`)

- `test_cell_id_roundtrip_and_bounds` — `C0000`, `C0063`, `C4032`, `C4095`, `C2015`, out-of-bounds rejection.
- `test_terrain_dedup_units_and_rock_mask` — `4,096` cells, `0` conflicts, `206` rock cells, `ft→m`.
- `test_packet_cleaning_units_and_dedup` — unique `packet_id`, `pct→frac`, `km/h→m/s`.
- `test_causal_cutoff_and_delayed_packet_boundary` — excludes delayed packets crossing cutoff; rejects invalid scenario ID.
- `test_repeated_packet_ids_deduplicated` — adversarial 100% duplicate batch removal.
- `test_future_packet_mutation_invariance_and_prob_invariants` (×15 checkpoints) — corrupt + drop mutation invariance + all structural probability bounds & rock masking.
- `test_adversarial_no_observations_and_missing_weather` — empty thermal & weather streams stay finite, zero rock leakage, missing fallback flagged.
- `test_adversarial_contradictory_thermals_and_abrupt_wind_shift` — conflict flagging (`0.99` vs `0.01`), probability normalization, causal `180°` wind-shift detection.
- `test_official_6_unit_constraints_continuity_and_zero_available` — exact `U1`–`U6` specs, conservation, cooldowns, zero-capacity adversarial input.
- `test_submission_file_exact_40960_and_api` — exact `40,960` row submission CSV + FastAPI `TestClient` checks (`200`, `422` on invalid policy, `404` on invalid scenario).
