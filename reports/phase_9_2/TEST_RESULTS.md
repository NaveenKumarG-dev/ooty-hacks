# Automated Test Results — Phase 9.2

Executed with `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m pytest -q` (Python `3.11.9`, SciPy `1.17.0`, PyTorch `2.5.1+cu121`) via background task `task-800` (duration `1m38s`, exit code `0`).

## Outcome
- **Complete repository suite:** **`280 / 280 PASSED` (`0` failed, `0` errors)** (`72 + 72 + 72 + 64 = 280` test dots, `100%`)
  - Pre-existing FIRELINE + BLACKOUT P1/P2 + Phase 9 + Phase 9.1 tests: **`276 / 276 PASSED`**
  - New [`tests/test_phase9_2.py`](../../tests/test_phase9_2.py): **`4 / 4 PASSED`**

## New Coverage (`tests/test_phase9_2.py`)
1. **`test_logsumexp_stability_and_transition_matrices`** — overflow/underflow-safe `normalize_log_weights` at `±1e6`, `logsumexp_1d` identity, row-stochastic checks for all 4 transition matrices (`mix_floor`, `fixed_identity`, `tridiagonal_markov`, `persistent_diag_markov`), zero non-adjacent jumps in `tridiagonal_markov`.
2. **`test_checkpoint_exact_once_no_double_counting_and_semantic_pseudorep_invariance`** — `RegimeCheckpoint` exact-once assimilation (`n_skipped_seen == 1`, zero duplicate effect), semantic duplicate rejection with fresh `packet_id`, and full-stream invariance under both exact `packet_id` duplication and semantic pseudo-replication.
3. **`test_delayed_replay_equivalence_high_density_stability_and_mutation`** — out-of-order shuffled arrival equivalence, probability mass conservation (`sum == 1.0`), finite nonnegative normalized regime weights, non-burnable cells identically `0.0`, future-packet perturbation & drop mutation invariance, and legitimate responsiveness under an abrupt high-density `2.0 → 13.0 m/min` shift (`w(R1_slow) < 0.50`).
4. **`test_frozen_config_submissions_and_fixed_fleet_integrity`** — frozen provenance flags (`blackout_bundle_used_for_training_or_tuning == False`, `locked_2024_accessed == False`, `d20_2014_accessed == False`), all 4 separate `40,960`-row blind submission files intact with exact SHA-256 verification on prior 3, official BLACKOUT `6`-unit `resources.csv` untouched, and `generalized_fast` `violations == 0`.

## Additional Minor Fix During Verification
- Initial `task-787` run passed `279/280`; the single failure was the diagnostic counter assertion `r_sem.diagnostics["n_sem_dropped"] > 0` because `step_regime_filter_incremental` already blocked all semantic duplicates in its `seen_sem` guard (`n_skipped_seen`) before `_group_step_observations` ran — weights were already bit-identical. Added `n_skipped_seen` to `run_multi_regime_filter` diagnostics and re-verified **`280 / 280 PASSED`**.
