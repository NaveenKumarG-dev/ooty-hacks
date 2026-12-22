# Temporal Leakage Audit — Phase 9

- **Incident-disjoint partition:** `10` PyroStack `2019` `wildfire_only` `train` vs `10` PyroStack `2023` `wildfire_only` `val` — **`id_overlap = 0`**, **`spatial_bbox_overlaps = 0`**, **`locked_2024_overlap = 0`**, **`d20_2014_overlap = 0`**, **`blackout_overlap = 0`**.
- **Post-partition synthetic corruption:** `fireline.observability.corruption.corrupt_trajectory()` is applied strictly per episode after partitioning, with deterministic seeds.
- **Causal packet access:** `GenericCausalPacketStore.get_available()` strictly enforces `scenario_id == s AND lo <= event_step <= cutoff AND available_step <= cutoff`.
- **15/15 BLACKOUT future-packet mutation invariance:** Verified inside [`scripts/p9_blackout_eval_only.py`](../../scripts/p9_blackout_eval_only.py) (`blackout_generalized_eval.json`) — corrupting or dropping unavailable packets produced bit-identical outputs across `CAL01`, `BLIND01`, and `BLIND02` (`18, 30, 42, 54, 66`).
- **Zero-tuning verification:** `generalized_frozen_config.json` (`2026-12-22T17:21:13Z`) was written and SHA-256-hashed **before** `2023` validation and **before** `CAL01`/`BLIND01`/`BLIND02` evaluation-only execution.
