# Temporal Leakage Audit — Mission 01: THE BLACKOUT

## Causal Access Contract

Every inference module (`weather.py`, `assimilation.py`, `forecasting.py`, `containment_adapter.py`, `api.py`) receives observations **exclusively** via `CausalPacketStore.get_available_packets(scenario_id, cutoff_step)` (`fireline/blackout/packet_store.py`), which enforces:

```python
(scenario_id == s) & (event_step <= cutoff_step) & (available_step <= cutoff_step)
```

Defensive copies are returned on every call. `core_reference/weather.csv` is never used during inference or forecasting.

## Independent Protections Checked

| Leakage Vector | Mitigation | Status |
|---|---|---|
| Future `event_step > cutoff` thermal/weather packets | Excluded inside `CausalPacketStore` | **PASS** |
| Delayed packet (`event_step <= cutoff < available_step`) | Excluded at `cutoff`; included only at later checkpoints after arrival | **PASS** (`test_causal_cutoff_and_delayed_packet_boundary`) |
| Cross-scenario leakage (`CAL01` ↔ `BLIND01` ↔ `BLIND02`) | Exact `scenario_id == s` filter | **PASS** |
| Transition-model row leakage | `GroupKFold(n_splits=5)` grouped by `scenario_id` (120 groups); fold-local median imputation & scaling | **PASS** |
| Sensor-model checkpoint leakage | Leave-One-Checkpoint-Out (`exclude_cutoff=ck`) during `CAL01` selection & ablations | **PASS** |
| Blind hyperparameter tuning | `cal01_only_selected=true`, `blind_tuned=false` frozen prior to blind execution | **PASS** |
| Future-packet mutation (adversarial corrupt + drop) | Independently verified **bit-identical** outputs across ALL **15/15 checkpoints** (`CAL01`, `BLIND01`, `BLIND02` × `18, 30, 42, 54, 66`) | **PASS** |
| Cache contamination | No cross-checkpoint mutable state; each checkpoint replays from `t = 0` (`C2015`) | **PASS** |
| Containment-to-forecast contamination | `containment_adapter.py` never mutates `BlackoutForecast` or blind CSVs | **PASS** |
| PyroStack `2024` holdout | Never accessed | **PASS** |
