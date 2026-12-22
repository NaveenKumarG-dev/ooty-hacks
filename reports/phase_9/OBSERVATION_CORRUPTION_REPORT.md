# Observation Corruption Engine Report (`fireline/observability/`)

Module: [`fireline/observability/corruption.py`](../../fireline/observability/corruption.py).

## Design & Provenance Guarantee
- **Independent synthetic sources:** `SRC_ALPHA` (`report_prob=0.35`, `noise=0.11`, `fp=0.04`, `fn=0.06`, `delay<=4`, `freq=1`), `SRC_BETA` (`0.30`, `0.18`, `0.10`, `0.12`, `delay<=6`, `freq=1`), `SRC_GAMMA` (`0.28`, `0.14`, `0.06`, `0.08`, `delay<=5`, `freq=2`).
- **Zero BLACKOUT leakage:** No source identifiers, noise levels, delay distributions, or reliability weights were copied from `CAL01`, `BLIND01`, `BLIND02`, or `sensor_sources.csv`.
- **Clearly labelled synthetic streams:** Every generated packet carries `is_synthetic_stream = True`. Streams are never presented as real satellite or drone observations.

## Supported Corruption Mechanisms
1. **Missingness:** Random cell missingness (`missing_rate`), contiguous `spatial_blackout_box`, `temporal_outage_window`, and `correlated_failure_prob`.
2. **Noise & bias:** Additive Gaussian noise, systematic source `bias`, false-positive spikes, false-negative drops, `-999` sentinel and `>1.0` out-of-bounds outliers.
3. **Delays & duplicates:** Random arrival delays (`event_step != available_step`), out-of-order packets, variable reporting frequency (`report_every_n_steps`), and `duplicate_rate` repeated `packet_id` records.
4. **Conflict:** `conflict_injection_rate` inverting valid readings (`0.02 ↔ 0.96`).
5. **Environmental uncertainty:** Wind speed/direction Gaussian noise, missing weather stations, `290 km/h / 725°` / `-999` weather outliers, weather latency, and configurable `abrupt_wind_shift_step` / `abrupt_wind_shift_deg`.

## Seven Deterministic Robustness Profiles Evaluated on Disjoint PyroStack `2023`
`nominal`, `spatial_blackout_box (20..44, 20..44)`, `temporal_outage_12_24`, `heavy_delay_10steps`, `contradictory_25pct`, `weather_missing_outliers (60% miss, 20% out)`, `abrupt_wind_shift_90deg (@ step 18)`.
