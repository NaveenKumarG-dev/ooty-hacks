# Satellite-Initialized REACT → CONTAIN Handover Contract

**Contract Version:** `react_contain_handover_v2_satellite`  
**Phase Scope:** Validated reference-based handover prepared for Phase 10.4 without starting full interactive CONTAIN optimizer development.

---

## 1. Public Service Interface (No Private Dictionary Coupling)

Consumers retrieve validated server-side handover payloads via the public accessor on `SatelliteReactService`:

```python
ctx: SatelliteContainHandoverContext = svc.get_handover_context(handover_id, owner)
```

`SatelliteContainHandoverContext` exposes immutable fields:
- `public_metadata` (`dict`) — exact JSON contract returned over HTTP
- `state_mask_100m` (`(64, 64) bool`) — selected active-fire proxy (`frame_index=0`) or predicted cumulative frame (`frame_index>0`)
- `valid_mask_100m`, `burnable_mask_100m` (`(64, 64) bool`)
- `elevation_m`, `slope_deg`, `aspect_deg`, `fuel_code_40`, `canopy_cover_pct` (`(64, 64) float32`)
- `weather_issue` (`WeatherState`)
- `environment_dict` (`dict`) — `Environment`-contract payload compatible with `Scene()` / `Pipeline.simulation()`

---

## 2. REST Endpoints

- `POST /api/v1/react/satellite/forecasts/{forecast_id}/contain-handover` (`{"frame_index": 0..4}`) → creates handover (`sho-<16 hex>`)
- `GET /api/v1/react/satellite/handovers/{handover_id}` → returns validated owner-scoped public metadata

---

## 3. Public Metadata Fields

- `contract_version`, `handover_id`, `scenario_id`, `source_mode` (`"satellite_active_fire_detection"`)
- `selected_bbox_wgs84`, `satellite_product_id`, `satellite_product`, `satellite_acquisition_utc`
- `detection_model_id`, `detection_checkpoint_sha256`, `detection_quality_indicators`
- `detected_fire_state_representation` (`"binary_active_fire_20m_aggregated_any_hit_100m"`)
- `initial_state_semantics` (`"active_fire_lower_bound_proxy"`)
- `forecast_model_id`, `forecast_model_version`, `forecast_origin_utc`
- `selected_frame_index`, `selected_horizon_hours`, `selected_frame_timestamp_utc`, `state_semantics`
- `computation_domain`, `native_spatial_resolutions`, `fuel_source_tier`, `fuel_validated`
- `environmental_inputs_summary`, `causal_weather_available`, `weather_forcing_mode`, `weather_causality`
- `valid_forecast_frames`
- **`future_ground_truth_included: false`** (hard invariant)
- **`retrospective_outcome_derived: false`** (hard invariant)
- `phase_10_4_ready: true`, `warnings`

Note: Existing Phase 10.3 historical handover (`react_contain_handover_v1`, `ho-*`) remains completely unchanged and functional.
