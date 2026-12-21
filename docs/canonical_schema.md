# FIRELINE Canonical Wildfire Data Schema (`v1.0.0`)

## 1. Purpose

The canonical schema decouples **source datasets** (PyroStack, BurnMD, or an unseen organizer dataset) from **downstream modules** (`PREVENT`, `REACT`, `CONTAIN`, and `evaluation`).

Implementation: [`fireline/data/schema.py`](../fireline/data/schema.py) and [`configs/feature_registry.yaml`](../configs/feature_registry.yaml).

## 2. Official Competition Grid

| Parameter | Value |
| --- | --- |
| Grid dimensions | `64 × 64` cells |
| Spatial resolution | `100 m × 100 m` per cell |
| Total domain area | `40.96 km²` (`6.4 km × 6.4 km`) |
| Simulation time step | `10 minutes` |
| Canonical CRS | `EPSG:5070` (NAD83 / Conus Albers; overridable per adapter) |

## 3. Array Layout (`.npz` + `.json` Sidecar)

Each canonical sample persists two paired files:

- `<sample_id>.npz` (compressed NumPy archive):
  - `static_data`: `float32`, shape `(C_static, H, W)`
  - `static_valid_mask`: `bool`, shape `(C_static, H, W)`
  - `weather_data`: `float32`, shape `(T_w, C_weather, H, W)`
  - `weather_valid_mask`: `bool`, shape `(T_w, C_weather, H, W)`
  - `fire_data`: `float32`, shape `(T_f, C_fire, H, W)`
  - `fire_valid_mask`: `bool`, shape `(T_f, C_fire, H, W)`
- `<sample_id>.json`: validated `CanonicalSampleMetadata` JSON sidecar containing:
  - `schema_version`, `sample_id`, `incident_id`, `source_dataset`, `year`, `region`, `split`
  - `sample_origin`: `historical_observation` | `simulation_generated` | `hybrid_forecast`
  - `spatial`: CRS, shape, resolution, affine transform `(a, b, c, d, e, f)`, bounds, anchor strategy
  - `fire_timestamps_utc` and `weather_timestamps_utc` (ISO-8601 UTC strings)
  - `fire_temporal_origin` and `weather_temporal_origin`: `observed_native` | `interpolated_non_ground_truth` | `simulated_step`
  - `layer_provenance`: per-channel units, native spatial/temporal resolution, `is_upsampled`, `is_downsampled`, `valid_fraction`, `fill_policy`
  - `interventions`: optional list of `InterventionEvent` objects for future `CONTAIN` actions (empty for historical observations)
  - `notes`: explicit provenance flags (e.g., anchor source, CRS handling)

## 4. Storage Separation

Processed samples are written strictly into origin-segregated subdirectories:

```text
artifacts/processed/
├── historical/    # Observed historical data (e.g., PyroStack)
└── simulated/     # Simulator-generated rollouts (Phase 2+; never mixed with historical)
```

## 5. Strict Scientific Guardrails

1. **Resolution honesty:** Resampling 9 km ERA5-Land or 600 m RTMA fields onto a 100 m grid sets `is_upsampled = true` and preserves `native_spatial_res_m`. It does **not** increase true information content.
2. **Temporal honesty:** PyroStack fire masks are observed every 12 hours (`observed_native`). Any future temporal interpolation must be tagged `interpolated_non_ground_truth` and must **never** be treated as genuine 10-minute ground truth.
3. **No future-boundary leakage:** Operational window extraction uses `window_anchor_strategy = "initial_ignition"` (earliest observed fire centroid or external initial point), never the final accumulated burn perimeter.
4. **Explicit validity masks:** Invalid/NoData cells are stored as `NaN` with `valid_mask = False`. Downstream models and validation enforce that all `valid_mask == True` positions are finite.
5. **No silent fabrication:** Missing required scientific inputs (`elevation_m`, `slope_deg`, `aspect_deg`, `wind_speed_ms`, `wind_dir_deg`, `fire_area`) raise `SchemaValidationError`.

## 6. Future `CONTAIN` Intervention Schema Slot

`InterventionEvent` records:
- `step_index` (int ≥ 0)
- `timestamp_utc` (optional ISO-8601)
- `agent_id` (optional str)
- `action_type` (e.g., `control_line`, `water_drop`, `retardant_drop`, `burnout`)
- `target_rows`, `target_cols` (list of grid cell indices)
- `intensity` (optional float ≥ 0)
- `source` (`SampleOrigin`, typically `simulation_generated`)

Historical PyroStack samples always keep `interventions: []` because agent-level operational trajectories are not present in the dataset.
