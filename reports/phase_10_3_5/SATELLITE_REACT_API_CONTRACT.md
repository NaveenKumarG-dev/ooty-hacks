# Satellite REACT API Contract (`react_satellite_v1`)

All endpoints are mounted additively in `backend/app.py` without modifying existing Phase 6, PREVENT, Phase 10.3 Historical REACT, CONTAIN, or BLACKOUT routes. Protected by the same local-peer / bearer-token dependency as Phase 10.3.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/react/satellite/capabilities` | Detection model manifest summary, STAC policy, BBOX constraints, supported/blocked engines, read-only local Indian demo scenes |
| `POST` | `/api/v1/react/satellite/scenes/search` | Causal Sentinel-2 L2A STAC search (`<= requested_date 23:59:59Z`), exact vs earlier availability, offline mode support |
| `POST` | `/api/v1/react/satellite/detections` | Start async (`202`) or sync (`200`) acquisition + active-fire detection job (`det-<16 hex>`) |
| `GET` | `/api/v1/react/satellite/detections/{detection_id}` | Poll genuine pipeline stage (`queued`, `searching_imagery`, `acquiring_imagery`, `preparing_spectral_inputs`, `running_detection`, `validating_detected_fire`, `completed`, `failed`) |
| `GET` | `/api/v1/react/satellite/detections/{detection_id}/result` | Full detection metadata, connected regions, quality indicators, EPSG:3857 RGB/SWIR/mask/prob/cloud overlays |
| `GET` | `/api/v1/react/satellite/detections/{detection_id}/compatibility` | Build 64×64 @ 100 m window around `region_id`, acquire terrain/fuel/causal weather, return per-engine compatibility matrix |
| `POST` | `/api/v1/react/satellite/forecasts` | Execute compatible spread forecasting engine (enforces no-fire block, engine block, explicit acknowledgements) |
| `GET` | `/api/v1/react/satellite/forecasts/{forecast_id}` | Poll forecast job lifecycle (`sf-<16 hex>`) |
| `GET` | `/api/v1/react/satellite/forecasts/{forecast_id}/result` | Return discrete frames (`T0` proxy + `+12h..+48h` simulated), overlays, provenance, warnings (`ground_truth_evaluation_available: false`) |
| `POST` | `/api/v1/react/satellite/forecasts/{forecast_id}/contain-handover` | Create validated ground-truth-free handover (`sho-<16 hex>`) |
| `GET` | `/api/v1/react/satellite/handovers/{handover_id}` | Retrieve validated handover public metadata |
| `WS` | `/api/v1/ws/react/satellite/jobs/{job_id}` | Live lifecycle notifications for both `det-*` and `sf-*` jobs |
