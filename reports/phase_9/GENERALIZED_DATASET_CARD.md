# Generalized Partial-Observability Dataset Card (PyroStack `2019` / `2023`)

- **Primary Source:** `D:\ooty-hacks\datasets\PyroStack` (`wildfire_only` incidents from `reports/phase_2_1/inputs.csv`; `174` available `2019 train`, `263` available `2023 val`).
- **Selected Split:** `10` `2019` `train` incidents + `10` `2023` `val` incidents selected deterministically across `wildfire_only` inventory.
- **Leakage Verification:** `id_overlap = 0`, **`spatial_bbox_overlaps = 0`**, `locked_2024_overlap = 0`, `d20_2014_overlap = 0`, `blackout_overlap = 0`.
- **Spatial / Temporal Grid:** `64 × 64`, `100 m` resolution, `10 min` simulation ticks (`T = 42` ticks = `7 h`; checkpoints `12, 24, 36`, horizons `+30/+60 min`).
- **Orientation Alignment:** PyroStack South-down rasters flipped vertically (`np.flipud`) into `y_m = row × 100` (North-up) matching `GenericTerrain` and meteorological `(u, v)`.
- **Supervision Disclosure:** Active-burning and cooled cell labels are **synthetic-supervision trajectories** produced by running real `2019`/`2023` PyroStack terrain, fuel, slope, aspect, moisture, and issue-time weather through the unmodified Phase 2.1 `AnisotropicCAModel` (`burn_duration = 60 min`). They are **not** real satellite/drone active-fire observations.
- **Synthetic Observation Streams:** Generated post-partition via [`fireline/observability/corruption.py`](../../fireline/observability/corruption.py) (`SRC_ALPHA`, `SRC_BETA`, `SRC_GAMMA`) with zero parameters copied from THE BLACKOUT.
- **Frozen `phase3_v1` REACT Compatibility:** Existing `phase3_v1` weights were trained on `12`-hour FEDS progression masks and are deliberately **not** fed `10`-minute partial thermal packets.
