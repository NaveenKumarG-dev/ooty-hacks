# Data Quality & SHA-256 Audit Report — THE BLACKOUT

Verified independently against `datasets/blackout/raw/` extracted from `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` (SHA-256: `ECC1ED79B0552878BA48B84152E3237C7B8B811C6AA6060655DC225BC7123E08`) and mission brief `PS1_THE_BLACKOUT_Participant_Release.pdf` (SHA-256: `21E9006CBAC9107DEF9D56DA1C6813838BB6CC307DCAF93ADA2854C707DB85B1`). Raw files were never modified.

## File Inventory & Integrity

| File | Raw Rows | Bytes | SHA-256 (prefix) |
|---|---:|---:|---|
| `calibration_truth.csv` | 20,480 | 512,096 | `714e413e4e30ccad` |
| `checkpoints.csv` | 15 | 363 | `822e009f9234b89c` |
| `scenario_catalog.csv` | 3 | 148 | `540100748f91166c` |
| `sensor_sources.csv` | 4 | 409 | `89c02ed44e4312fc` |
| `thermal_packets.csv` | 60,533 | 3,693,413 | `1ab771d23b1eb62f` |
| `weather_packets.csv` | 4,087 | 298,769 | `038e5ea616394e53` |
| `core_reference/historical_transitions.csv` | 12,120 | 422,732 | `6d9e1701bd7a789b` |
| `core_reference/resources.csv` | 6 | 169 | `97c6b4686413ea65` |
| `core_reference/terrain.csv` | 4,186 | 183,777 | `8429997840ac8ef9` |
| `core_reference/weather.csv` | 1,571 | 70,857 | `0754c27a5d2428b8` |

Full SHA-256 digests are recorded in [`DATASET_MANIFEST.json`](DATASET_MANIFEST.json).

## Cleaning & Identified Anomalies (Counts May Overlap)

| Table | Raw Issue | Verified Count | Handling (`fireline/blackout/quality_control.py`) |
|---|---|---:|---|
| `terrain.csv` | Duplicate `cell_id` rows | 90 exact (`0` conflicts) | Deduplicated to exactly `4,096` unique cells (`C0000`–`C4095`) |
| `terrain.csv` | Elevation in `ft` | 186 | Converted to meters (`× 0.3048`); raw value preserved |
| `terrain.csv` | `fuel_density == -999` / null `fuel_moisture` | 71 / 134 | Flagged via missingness masks; imputed with land-cover median (`0.0` fuel on rock) |
| `terrain.csv` | Non-burnable `rock` cells | 206 | Verified `206/206` identical to `CAL01` `burnable == 0` |
| `core_reference/weather.csv` | Duplicate `(station_id, hour)` | 35 | Deduplicated; reference only (never treated as future forecast) |
| `thermal_packets.csv` | Exact duplicate `packet_id` | 1,354 (`0` conflicts) | Deduplicated before causal filtering |
| `thermal_packets.csv` | Missing / `-999` sentinel / OOB normalized | 1,977 / 2,102 / 3,168 | Flagged invalid (never blindly clipped into `[0, 1]`) |
| `thermal_packets.csv` | Unit conversion (`pct` -> fraction) | 27,778 | Divided by `100.0`; raw value & unit preserved |
| `thermal_packets.csv` | Arrival delay (`available_step - event_step`) | `0..12` steps (med `2`, p95 `9`) | Enforced strictly in `CausalPacketStore` |
| `weather_packets.csv` | Exact duplicate `packet_id` | 171 | Deduplicated before causal filtering |
| `weather_packets.csv` | Unit conversion (`km/h` -> `m/s`) | 2,063 | Divided by `3.6`; speed/dir/temp/RH validity flags applied |
| `weather_packets.csv` | Extreme outliers / `-999` sentinels | speed `-999`: 54 (max `342`); dir `-999`: 58 (max `721`); RH `-999`: 63 (max `145`) | Flagged invalid (`speed ∈ [0, 35] m/s`, `dir ∈ [0, 360]°`, `RH ∈ [0, 100]%`) |
| `weather_packets.csv` | Arrival delay | `0..12` steps (med `1`) | Enforced strictly in `CausalPacketStore` |
| `historical_transitions.csv` | Missing `moisture` | 303 (across 120 scenarios) | Imputed inside CV training fold only + `moisture_missing` indicator |

## Coordinate Orientation & Spread Stencil Verification

- `cell_id = C{row*64 + col:04d}`, `x_m = col × 100` (East, `+u`), `y_m = row × 100` (North, `+v`).
- Verified empirically against `CAL01` wind shifts and plume centroid drift:
  - Steps `0–17`: wind FROM `~72°` (`u≈-6.2, v≈-2.0`) -> `t=18` plume centroid `(dx=-312 m, dy=-193 m)`.
  - Steps `24–41`: wind FROM `~195°` (`u≈+2.5, v≈+8.9`) -> `t=42` plume centroid `(dx=-467 m, dy=+352 m)`.
  - Steps `48–65`: wind FROM `~26°` (`u≈-3.6, v≈-7.3`) -> `t=66` plume centroid `(dx=-391 m, dy=+107 m)`.
- `historical_transitions.csv` `distance_m` contains exclusively `100.0 m` (6,099 rows) and `141.42 m` (6,021 rows), confirming the exact 8-neighbor spread stencil.
- Active burn duration empirically on `CAL01`: cells newly affected in `(18, 30]` (`399`) have `209` burning at `t=30` and `0` at `t=42`; cells newly affected in `(30, 42]` (`642`) have `338` burning at `t=42` and `0` at `t=54` — proving active duration is `~5–6` steps (`50–60 min`), **not** the legacy `120 min` default.
