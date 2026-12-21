# Hidden Organizer Dataset Ingestion Guide

FIRELINE separates **dataset-specific adapters** from the **canonical schema** so an unseen organizer dataset can be ingested with zero changes to downstream simulation, AI, or containment code.

## How to Onboard an Unseen Dataset

1. **Copy the template adapter configuration:**
   ```text
   configs/adapters/organizer_template.yaml -> configs/adapters/<organizer_name>.yaml
   ```
2. **Update the declarative mapping:**
   - `grid.target_crs`, `grid.height`, `grid.width`, `grid.resolution_m`, `grid.time_step_minutes`
   - `static_mapping`, `weather_mapping`, `fire_mapping`: map organizer source raster keys to canonical names in [`configs/feature_registry.yaml`](../configs/feature_registry.yaml) and specify explicit unit conversions (`identity`, `kelvin_to_celsius`, `mph_to_ms`, `m_to_mm`, `pa_to_hpa`, `tenths_m_to_m`, `landfire_cbd_to_kg_m3`, `binary_gt_zero`).
   - `required_fields`: keep essential inputs enforced so missing variables fail fast.
3. **Run ingestion through `GenericGeoAdapter`:**

   ```python
   from pathlib import Path
   from fireline.data.adapters import AdapterConfig, GenericGeoAdapter

   cfg = AdapterConfig.load("configs/adapters/<organizer_name>.yaml")
   adapter = GenericGeoAdapter(cfg)
   sample = adapter.load_sample(
       source={
           "dem": Path("path/to/dem.tif"),
           "slope": Path("path/to/slope.tif"),
           "aspect": Path("path/to/aspect.tif"),
           "wind_speed": Path("path/to/wind_speed.tif"),
           "wind_direction": Path("path/to/wind_dir.tif"),
           "active_fire": Path("path/to/fire_mask.tif"),
       },
       incident_id="eval_001",
       year=2026,
       fire_timestamps_utc=["..."],
       weather_timestamps_utc=["..."],
   )
   ```

## Validation Guarantees

- **Missing required fields:** Immediately raises `SchemaValidationError` listing the missing canonical names — never silently fills zeros or fabricates variables.
- **Missing or unrecognized CRS:** Raises `SchemaValidationError`.
- **Band-count vs. timestamp mismatch:** Raises `SchemaValidationError`.
- **Non-finite values inside valid masks:** Raises `SchemaValidationError`.
- **Resampling fidelity:** Continuous layers use bilinear resampling; categorical/binary/circular-angle layers (`fuel_model_*`, `existing_veg_type`, `roads_mask`, `fire_area`, `aspect_deg`, `wind_dir_deg`) use nearest-neighbor resampling.
- **Unit conversions:** Explicit and tested in `fireline/data/feature_registry.py`. New conversions can be added without modifying the schema.
