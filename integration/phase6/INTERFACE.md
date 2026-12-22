# Phase 6 integration reference

## Method and endpoint map

All paths below use /api/v1. The methods run in Python. Each body schema name refers to integration/phase6/contracts/NAME.json. A dash denotes no body. Supply request dictionaries or the matching Pydantic request type from fireline.integration.contracts. JSON Schema captures structural constraints. The runtime additionally checks timestamps, resource feasibility and state transitions. Extra request keys are rejected. Per-worker setup uses Settings. A Session has an opaque server-generated id. Store the object and return its snapshot.

| Method and route | Python call | Body | Result |
|---|---|---|---|
| GET /health | api.health() | — | Health |
| GET /capabilities | api.capabilities() | — | Capabilities |
| Startup only | api.register(environment) | Environment | Summary |
| GET /scenarios | api.scenarios() | — | Catalog |
| GET /scenarios/{id} | api.summary(id) | — | Summary |
| GET /scenarios/{id}/environment | api.environment(id) | — | Environment |
| POST /prevent/analyze | api.prevent(body) | Prevent | PreventResult |
| GET /prevent/scenarios/{id} | api.prevent with scenario_id and include_factors | — | PreventResult |
| POST /prevent/ignition-probability | api.ignition_probability() | — | Error 501 |
| POST /prevent/proxy/fire-day | api.proxy(body) | Proxy | ProxyResult |
| POST /prevent/recorded-start | api.recorded_start(body) | Recorded | RecordedResult |
| POST /react/forecast | api.forecast(body) | Forecast | ForecastResult |
| GET /react/forecasts/{id} | backend cache keyed by complete forecast request and release | — | ForecastResult |
| POST /simulations | api.simulation(body), store run, return run.snapshot() | Create | Snapshot 201 |
| GET /simulations/{sid} | run.snapshot() | — | Snapshot |
| POST /simulations/{sid}/{action} | run.transition with action from path | Transition | Action |
| POST /simulations/{sid}/step | run.step(body) | Advance | State |
| GET /simulations/{sid}/state | run.state() | — | State |
| GET /simulations/{sid}/history | run.history(include_deltas=True) | — | History |
| POST /simulations/{sid}/interventions | run.intervene(body) | Intervention | InterventionResult |
| GET /simulations/{sid}/resources | run.inventory() | — | Inventory |
| PUT /simulations/{sid}/resources | run.update_resources(body) | Update | Inventory |
| GET /simulations/{sid}/agents | agents array in run.inventory() | — | Inventory.agents |
| POST /simulations/{sid}/outages | run.outage(body) | Outage | Inventory |
| GET /simulations/{sid}/layers | run.layers() | — | Layers |
| POST /simulations/{sid}/checkpoints | run.checkpoint() | — | Checkpoint |
| POST /simulations/{sid}/restore | run.restore(body) | Restore | Snapshot |
| DELETE /simulations/{sid}/checkpoints/{key} | run.discard with checkpoint_id from path | Restore | Discard |
| POST /contain/optimize | api.optimize(body) for a new rollout | Optimize | Contain |
| GET /contain/plans/{scenario_id} | resolve owned session first, run.contain() | — | Contain |
| GET /simulations/compare?session_id=... | run.compare() | — | Compare |
| WS /ws/simulations/{sid} | run.frame(full=False) | — | Frame |

Resolve static paths before dynamic IDs. List sessions and asynchronous jobs in the backend. The library has no global session directory, persistent queue or network listener. When an optimize request includes session_id, use that owned run's contain method for current work. Reject conflicting overrides. The fresh optimizer requires a null session_id and returns endpoint results. To visualize ongoing assignments, inspect the plan during stepping. The v1 uncertainty flag explicitly selects the older rolling objective when true. The combined default keeps forecast entropy available while omitting its dispatch penalty.

## Data semantics

**Registration.** Supply one issue view per unique scenario_id. The server owns the registry. It accepts typed objects and dictionaries, never arbitrary remote paths, upload archives or pickle. The historical adapter fireline.integration.scenario.development_input accepts a trusted, already loaded 2019 or 2023 PyroStack sample. The kit carries derived JSON inputs so it needs no raw archives. Scenario origin and prediction origin are separate. Historical observations, synthetic examples, computed scores and simulated outcomes must retain their labels.

**Spatial.** Grid arrays are 64 rows by 64 columns. EPSG:5070 metres, 100 m square pixels, 40.96 km². Row zero is north and column zero west. For row r and column c use x = left + 100(c + 0.5), y = top − 100(r + 0.5). Bounds are west, south, east, north. Send [100,0,left,0,−100,top] as the affine. Derived coordinates use always-XY transforms. GeoJSON features use WGS84 longitude then latitude, with polygon edges on cell boundaries and agents at centers. Use the affine or reproject the full raster for precise overlay. A geographic bounding box alone does not guarantee alignment.

**Static layers.** elevation_m is metres, slope_deg is [0,90), aspect_deg is clockwise relative to grid north with −1 for flat, canopy_cover_pct is percent. fuel_model_40 contains mapped Scott and Burgan codes. valid_domain_mask is the analysis domain. burnable_mask is recomputed using the engine's fuel table. Missing terrain on valid cells, unknown valid fuel or fire outside the domain fail registration. roads_mask uses positive values as traversable road cells. water_sources_mask defaults to fuel code 98. blocked_mask restricts ground routing. asset_weights are nonnegative synthetic importance weights. Absent roads add no road advantage. Absent asset weights contribute zero and convey no asset-loss evidence. Optional fuel_model_13 and existing_veg_type are display metadata.

**Time and meteorology.** Use offset-aware ISO 8601 timestamps. Output is UTC. Select the latest issue weather at or before issue and less than one hour old. Later mock observations are discarded on export. wind_speed_ms is m/s and wind_dir_from_deg is meteorological FROM clockwise from true north. Add the projected true-north azimuth once for internal computations. Do not rotate the JSON before submission. Dead and live fuel moisture are percentages, temperature and dewpoint °C, pressure hPa, precipitation a completed trailing 24-hour total in mm. The Arkansas example sums hourly increments of the archived cumulative precipitation field, restarting at 01 UTC. This retrospective reconstruction gives no guarantee of live release time. Invalid weather on valid terrain fails closed. Optional temperature and rain are required for PREVENT and combined dispatch unless supplied as explicit PREVENT-only overrides. Null field cells are unavailable. PREVENT masks invalid observations. Partial essential weather arrays are rejected.

**PREVENT.** No fire required. The six factor names are heat, dry_day, wind, slope, dryness and fine_load. Rank high temperature, low rain, adjusted wind, slope, low relative moisture and fine fuel load, then rank their sum across valid burnable cells. Percentiles use midranks. sensitivity_points is the maximum absolute change after dropping one factor. risk_class codes are 0 invalid, 1 below 20, 2 from 20, 3 from 40, 4 from 60, 5 from 80. Bounds are lower inclusive. Null ignition_probability always means unavailable. Proxy uses completed-day temperature °C, humidity %, wind km/h, rain mm and FFMC and DMC indices for the UCI label only. Original, adapted and site_weather use 30 daily rows D−31 through D−2 for one Oregon circle, with T2M_MAX in °C, RH2M %, WS10M m/s and PRECTOTCORR mm. Supported sites are medford, roseburg, klamath, bend, pendleton, eugene, burns, baker, coos and hillsboro. center_lat_lon is latitude then longitude and is not GeoJSON. Agency record incidence within 40 km has different coverage and meaning from ignition.

**REACT.** Supply a nonempty initial_fire_mask and preferably the observed initial_frp_w_m2. Missing whole FRP follows the stable model's zero convention with a note, while research spread heads require FRP. The stable head uses the logistic event gate 0.67 and guided network spatial cutoff 0.20. Growth and pixel probabilities are separate. Thresholds govern new proposals. Earlier accepted growth persists, and cumulative_mask includes the seed. Binary entropy in bits omits forcing and model uncertainty. Each new_burned_area_km2 counts cumulative additions since issue. One cell is 0.01 km². Arrival grids are elapsed minutes under each physics model with null for unreached cells. The physics clock does not create new historical observations.

**Explicit model configuration.** Pipeline(settings={"react":"native_rank"}) opts into an alternative. A non-null Forecast.model_id or Create.react_model overrides configuration. Phase 5 phase5_v2 identifies itself as expanded_fusion. Phase 5.1 first-issue alternatives are adaptive, direct_cal, fusion and joint. Second-issue single and history support 12, 24 or 36 h. History requires previous and previous_at exactly 12 h earlier and is forecast-only. Phase 5.2 combines augment, native or context with fixed, rank or open, joined by an underscore. Context requires issue detections and line masks plus seven hourly timestamps, temperature and dewpoint ending at issue. Missing context is rejected here to avoid silently changing models. For stable or phase5_v2 forecasts only, optional hourly states must be labeled forecast, be available at issue, and have complete ordered hourly valid times starting at issue. No future observation replay. Session weather always persists the issue field.

## Simulation contract

**Lifecycle.** Creation returns initialized. Start enters running. Pause and resume switch running and paused. Step only when running, 1–288 ticks within the requested horizon. A completed run requires reset or restore. Stop ends a live run. Reset reconstructs both episodes, clears checkpoints, retains current configuration and returns to initialized. An engine failure marks failed. Restore or reset before reuse. Each mutated session is protected by a lock. Multiple HTTP workers need sticky ownership or a dedicated simulation worker. Session IDs and checkpoint keys are opaque identifiers, never authorization tokens.

**Clocks.** Each tick advances ten minutes. The default horizon is 72 ticks or 12 h. Wall elapsed time includes pauses. Playback speed is presentation metadata. The frontend scheduler or backend job advances steps. State codes are 0 unburned, 1 burning, 2 spent, 3 blocked or nonburnable and 4 invalid. burned_mask includes burning and spent. active_front_mask tracks burning cells adjacent to unburned fuel. Arrival null means unreached. Layers for water and retardant show current bonus percentage points and rate multiplier. Boundary crossing indicates possible truncation.

**Planning.** The default deterministic anisotropic engine and both policy retain Phase 2.1 parameters and the rolling mixed-integer planner. Isotropic and grouped surface-spread alternatives use isotropic_ca and rothermel_travel_time. Changing the simulation engine does not alter the trained forecast priors. Use mode physics_only or baseline for unstaffed progression. The policy called physics_only instead keeps a fleet with physical threat scoring. Alternative policies are listed in capabilities. The wide, timed, line, portfolio and constrained research choices require a deterministic 72-tick anisotropic session with one substep. The no-action arm shares the same engine settings, seed, initial state, weather and time. Stochastic sigma changes repeatable seeded forcing, and paired trajectories can diverge after intervention.

**Resources.** Totals include initial vehicle loads, debited before depot assignment. The defaults provide one hand crew, dozer, engine, helicopter and tanker. Together they have 28 line cells, 12,600 L water and 8,000 L retardant including reserves. Override Resources before any commitment. Bases are row-column pairs keyed by hand_crew, dozer, engine, helicopter or air_tanker. If omitted, stage at feasible cells near fixed demonstration locations. With explicit bases, only listed units deploy up to each cap. Quantities are whole litres or 100 m line cells. Inventory reports agents, current depot balances, remaining task ticks and separate per-unit withdrawal allowances. Outages can abort tasks. Status, cooldown, progress, current task, remaining load and route are distinct. Agent speed is cells per tick before terrain costs.

**Intervention.** Staffed runs queue one target per eligible idle unit with travel and work time and the configured dose. Omit strength for normal requests. Immediate cells_modified is zero. Refill targets the base and reposition changes staging. Unstaffed controls accept unique paired rows and cols with no agent. Apply water as positive moisture percentage points up to 150, retardant as a fraction up to 1, or a permanent line on eligible unburned cells. Water and retardant half-lives are 90 and 240 minutes. Burnout is unavailable. Direct placements have no resource accounting. The treatment layer shows executions. Planned recommendations are separate and can be canceled. Legacy example crew names cannot be assumed to exist in a live run.

**Replay.** Checkpoints include both episodes, RNG state, edge progress, treatment buffers, jobs, inventory, timeline and lifecycle. They reside in process memory with a limit of eight per session. Discard old keys explicitly. Reset clears all. Restoring truncates the active history and advances the event sequence. There is no cross-process or restart recovery. A full reconnect always begins from a snapshot. Frame is a current-state envelope. Advance one tick per delta, drop duplicate seq values, fetch a snapshot on gaps, and refresh agents and treatment buffers separately. Each changed_cells item is [row,column,new state,arrival minutes or null]. History includes step zero. The library supplies payloads for the transport team, without a socket server or durable replay queue.

**Comparison.** Both arms count burned plus burning. Area avoided equals baseline minus treated, with percent relative to baseline. Negative values indicate a simulated loss. Planner time is cumulative seconds. Travel is km, line is metres, asset_km2 is weighted burned area. Contact violations remove overtaken agents. Confirmed containment requires three consecutive settled ticks with no boundary escape, active fire or outstanding edge toward unburned fuel. Progress is binary and a missing containment time stays null. A completed session can remain uncontained.

**Error contract.** IntegrationError provides status and a JSON body with error.code, message, optional field, details, request_id, timestamp_utc and contract_version. Use 403 for the lock, 404 for missing IDs, 409 for duplicate registration and lifecycle conflicts, 422 for malformed or infeasible requests, 501 for unsupported capabilities, 503 for missing or unverifiable models and 500 for unexpected processing failures. Keep internal traces server-side. Error examples are stored under examples/errors.
