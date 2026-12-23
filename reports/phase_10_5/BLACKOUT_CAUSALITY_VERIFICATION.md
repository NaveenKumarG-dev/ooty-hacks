# BLACKOUT Temporal Causality Verification

**Phase 10.5 · Milestone 2**

## 1. Hard Causal Enforcement (`CausalPacketStore`)

Every sensor ingestion step (`thermal_packets.csv`, `weather_packets.csv`) passes solely through `CausalPacketStore.get_available_packets(scenario_id, cutoff_step)`, enforcing:
- `packet.scenario_id == scenario_id` (zero cross-scenario leakage)
- `packet.event_step <= cutoff_step` (zero future events)
- `packet.available_step <= cutoff_step` (delayed packets appear only once actually available)

## 2. Automated Perturbation Test

`tests/test_blackout_phase10_5.py::test_blackout_strict_temporal_causality_perturbation` ran `BLIND01` at `ck=30` (`M=64`) under three store states:
1. Original unmodified store (`ref`).
2. `with_perturbed_unavailable("BLIND01", 30, drop_all=True)` — **ALL** future/unavailable thermal & weather packets deleted.
3. `with_perturbed_unavailable("BLIND01", 30, drop_all=False)` — **ALL** future/unavailable packets corrupted (`thermal_norm=0.99`, `u=25`, `v=-25`).

**Result:** `obs_count_map`, `burning_now`, `affected_now`, `new_affected_3`, and `new_affected_6` matched to `atol = 1e-12` (**bit-identical causal invariance**).

## 3. UI & Blind-Label Causality

- Checkpoints play strictly across discrete actual checkpoints `[18, 30, 42, 54, 66]`; no intermediate observations are synthesized.
- Switching checkpoints immediately clears any prior containment plan so stale assignments are never displayed against a new checkpoint.
- `BLIND01` and `BLIND02` never display `CAL01` accuracy scores or hidden future labels.
