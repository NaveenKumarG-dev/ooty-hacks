# CONTAIN Interactive API Contract

**Milestone 10.4.4** · Prefix: `/api/v1/contain/interactive` · WebSocket: `/api/v1/ws/contain/runs/{run_id}`

All existing endpoints (`/api/v1/contain/optimize`, `/api/v1/simulations/*`, PREVENT, REACT, BLACKOUT) remain untouched and backward-compatible. Authentication matches existing local-peer / optional `FIRELINE_API_TOKEN` bearer-token guard.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/capabilities` | Agent catalog, presets, strategies, engines, bounds, unsupported interventions, disclaimers |
| `GET` | `/scenarios/synthetic` | List 14 existing synthetic research fixtures |
| `POST` | `/scenarios/import-handover` | Import validated `ho-*` or `sho-*` handover via public service interface |
| `POST` | `/scenarios/historical` | Initialize eligible PyroStack incident (`incident_id`, `checkpoint_index`) causally |
| `POST` | `/scenarios/synthetic` | Load named existing synthetic fixture |
| `GET` | `/scenarios/{scenario_ref}` | Scenario metadata, grid bounds, environmental summary, wind GeoJSON |
| `GET` | `/scenarios/{scenario_ref}/overlay/{layer}.png` | Warped north-up `EPSG:3857` PNG (`initial_fire`, `elevation_m`, `slope_deg`, `fuel_group`, `canopy_cover_pct`, `terrain_barriers`) |
| `GET` | `/scenarios/{scenario_ref}/inspect-cell?lat=&lon=` | Inverse-project WGS84 click to `(row, col)`, slope, validity, fire overlap |
| `POST` | `/scenarios/{scenario_ref}/resources/auto-place` | Deterministic valid placement (`preset`, optional `counts`, `depot`) |
| `POST` | `/scenarios/{scenario_ref}/resources/validate` | Strict per-unit validation without silent repositioning |
| `POST` | `/runs` | Start async matched uncontrolled + controlled simulation (`202 Accepted`) |
| `GET` | `/runs/{run_id}/status` | Real lifecycle stage, `current_step`, `total_steps`, timings, error |
| `POST` | `/runs/{run_id}/cancel` | Cooperative cancellation (`threading.Event`) |
| `GET` | `/runs/{run_id}/result` | Full summary, compact `timeline_agents`, `unit_trajectories`, `assignments`, `interventions`, `explainability_cycles`, `conservation`, `feasibility` |
| `GET` | `/runs/{run_id}/frames` | Frame manifest and metric series |
| `GET` | `/runs/{run_id}/frames/{step_index}` | Discrete frame payload & overlay URLs |
| `GET` | `/runs/{run_id}/frames/{step_index}/overlay/{kind}.png` | Cached `EPSG:3857` PNG (`uncontrolled`, `controlled`, `diff`, `avoided`) |
| `GET` | `/runs/{run_id}/agents` | Final agent states & per-unit summaries |
| `GET` | `/runs/{run_id}/interventions` | Genuine executed intervention events |
| `GET` | `/runs/{run_id}/assignments` | Task assignments & planner explainability cycles |
| `GET` | `/runs/{run_id}/resources` | Depot series, conservation mass-balance check, unit summaries |
| `GET` | `/runs/{run_id}/comparison` | Matched comparison metrics, feasibility reports, scientific warnings |
| `WS` | `/api/v1/ws/contain/runs/{run_id}` | Live stage pushes; accepts `{"type": "ping"}` and `{"type": "cancel"}` |

## Request Validation

All request models use Pydantic v2 `ConfigDict(extra="forbid")`:
- `handover_id`: regex `^(ho|sho)-[a-f0-9]{8,32}$`
- `scenario_ref`: regex `^cs-[a-f0-9]{8,32}$`
- `horizon_ticks`: integer `6..144` (1 h – 24 h)
- `fleet.units`: max 24 units, `row`/`col` `0..63`, strict `AgentSpecOverrides`
- Arbitrary filesystem paths are never accepted.
