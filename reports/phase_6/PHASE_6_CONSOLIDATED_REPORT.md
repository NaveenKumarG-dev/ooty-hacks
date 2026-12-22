# FIRELINE • Phase 6 integration readiness

**22 December 2026 · Engineering checkpoint**

## Verdict and scope

**GO for offline integration and demonstration. CONDITIONAL GO for the shared application.** The library can now serve the FastAPI team and the frontend team can consume verified fixtures. The HTTP and WebSocket transports, browser rendering and end-to-end application load have not been tested here. The application owners still need to wire and exercise those components. This checkpoint grants no operational, public deployment or locked evaluation approval.

- All 195 repository tests passed. The extracted kit passed all 42 integration tests. All 40 schema definitions and 53 payloads passed validation.
- Stable defaults remain within_grid_rank_v1, phase3_v1 logistic + guided network, frozen Phase 2.1 anisotropic propagation, combined rolling MILP dispatch and issue persistence. Phase 5.2 supplies the archive. Its research variants remain explicit.
- Four paired offline workflows completed. Warm per-case median 48 h forecast times ranged from 257 to 288 ms. The initial benchmark peak was 659.77 MiB. The independent extraction peaked at 663.1 MiB. No hardware acceleration or model download was required at runtime.
- No production frontend or backend changes, retraining, holdout access or deployment occurred. The deadline supplied by the team is 24 December 2026.

![Saved issue ranks, 12-hour growth scores and paired simulation results][workflow]

The left two columns show computed issue-time products. The right two show matched simulations. The historical input comes from [Kondur et al., PyroStack v1](https://zenodo.org/records/20434804), CC BY 4.0. The kit redistributes derived issue fields with attribution and transformation notes. It contains no future perimeters. Arkansas denotes the input location. All agent movements and outcomes are simulated, including those on the historical input.

## Starting point and preservation

The clean checkout started at 4aad08d6d6d1cfef82a6fc8c0277f436ee10711d. The unmodified suite passed all 153 tests in 31.84 s. The review covered the Phase 1 through 5.2 consolidated record, the shared interface and mock inventory, model selection, prior control and forecast benchmarks, the frozen protocol, the previous release manifest and the archive itself. No training, retuning, new performance comparison for model selection or holdout execution was undertaken.

- Phases 1 and 1.1 established the canonical, masked geospatial grid, the chronological registry and separation of source resolution from resampled rasters. Reuse issue-only data. Never offer arbitrary path access through HTTP.
- Phases 2 and 2.1 established directed travel-time propagation, fuel and terrain validity, progressive arrival and treatment buffers. Save the complete dynamic state, including partially traversed edges. A colored grid alone is insufficient to restore a simulation.
- Phase 3 supplied calibrated first-issue forecasts and a within-grid susceptibility ranking. The v1 mock guide predates the later implementation. The new interface calls the frozen numerical routines, avoiding mock substitution.
- Phase 4 provided the resource-constrained simulation, inventory accounting, travel and work delays. The later 1.1 CONTAIN schema permits simulated origin. Version 1.0 restricts this endpoint to synthetic examples.
- Phases 5, 5.1 and 5.2 investigated changes to weather, masking and resource use. On the previously inspected 2023 registry, the training-selected native rank alternative changed growth IoU from 0.17995 to 0.17035 and recall from 0.79860 to 0.72287. The constrained controller gained about 0.405 ha per 12-hour fixed-weather case but increased planning cost and lost some protections under changed weather. These are historical selection findings. The present demonstrations never choose models from their outcomes.

**Frozen configuration.** The archive contains 33 inference files and its manifest. At startup the loader verifies the trusted ZIP digest before extraction, checks membership and every internal file hash, requires the locked flag to remain false, and loads the stable model on CPU. The model archive is unchanged. Opt-in heads are cached per pipeline. Each worker owns a temporary extraction cleaned up at shutdown.

```json
{
  "defaults": {
    "react": "phase3_v1",
    "model": "logistic+guided_net",
    "prevent": "within_grid_rank_v1",
    "ignition_probability": null,
    "contain": "both",
    "physics": "aniso",
    "weather": "issue_persistence"
  },
  "physics": {
    "aniso": {
      "rate": 0.005,
      "wind": 0.08
    },
    "iso": {
      "rate": 0.004
    },
    "grouped": {
      "rate": 0.2,
      "waf": 0.7,
      "grass": 0.25,
      "woody": 2.0
    }
  },
  "input": {
    "grid": [
      64,
      64
    ],
    "resolution_m": 100,
    "tick_minutes": 10,
    "first_issue_hours": [
      12,
      24,
      36,
      48
    ],
    "second_issue_hours": [
      12,
      24,
      36
    ],
    "history_spacing_h": 12,
    "native_scoring_m": 300
  },
  "settings": {
    "withdrawal_ticks": 24,
    "horizon": 72,
    "interval": 6,
    "preview": 18,
    "margin": 1,
    "top": 18,
    "budget": 220,
    "timeout": 0.3,
    "confirm": 3
  },
  "fleet": {
    "hand_crew": {
      "action": "control_line",
      "speed": 2,
      "capacity": 6,
      "dose": 1,
      "work": 3,
      "cooldown": 1,
      "slope_limit": 42,
      "strength": 1,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "dozer": {
      "action": "control_line",
      "speed": 3,
      "capacity": 10,
      "dose": 1,
      "work": 2,
      "cooldown": 1,
      "slope_limit": 25,
      "strength": 1,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "engine": {
      "action": "water",
      "speed": 4,
      "capacity": 3000,
      "dose": 1000,
      "work": 1,
      "cooldown": 1,
      "slope_limit": 20,
      "strength": 65,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "helicopter": {
      "action": "water",
      "speed": 12,
      "capacity": 1600,
      "dose": 800,
      "work": 1,
      "cooldown": 2,
      "slope_limit": 90,
      "strength": 52,
      "aerial": true,
      "refill": 2,
      "roads_only": false
    },
    "air_tanker": {
      "action": "retardant",
      "speed": 20,
      "capacity": 4000,
      "dose": 2000,
      "work": 1,
      "cooldown": 3,
      "slope_limit": 90,
      "strength": 0.91,
      "aerial": true,
      "refill": 2,
      "roads_only": false
    }
  },
  "depot": {
    "control_line": 12,
    "water": 8000,
    "retardant": 4000
  },
  "half_life_min": {
    "water": 90,
    "retardant": 240
  },
  "gate": {
    "cal": [
      0.42227990250726755,
      0.5779862840199086
    ],
    "threshold": 0.6700000000000004,
    "oof_logloss": 0.5840868116698298
  },
  "spatial": {
    "cal": [
      0.8453571911399906,
      -0.17562737881307502
    ],
    "threshold": 0.2,
    "oof_J": 0.2920504769487195
  }
}
```

Phase 2.1 uses metres per second for empirical base rates. Grouped spread uses relative scale parameters and canopy wind adjustment. Travel follows 16 neighbors with 10-minute ticks and 120-minute active duration. Each agent's speed is free cells per tick. Work, cooldown and refill are ticks. Line supply is 100 m cells. Liquid supplies are litres. Contact, blocking and treatment assumptions remain research approximations.

**Integrity boundary.** SHA-256 of the split inventory is a393d4a301784145828c538fe14c5a0e3f18bc91f2f1c674466dfc4134bad085. SHA-256 of the frozen authorization protocol is 77014b11b6311b702e4d2110416442410f7d98b44b0fb2a5bc5a3bfbcf37b5c6. The reader accepts explicit development views, rejects locked IDs, test splits and 2024 issue timestamps, and has no public path resolver. Historical conversion used only the prior Arkansas 2019 release input. No 2024 data was loaded or evaluated. Metadata validation cannot detect a deliberately mislabeled upload. Restrict registry writes to trusted operators and keep the evaluation archive outside the serving environment.

## Architecture and integration repairs

The new fireline.integration package is independent of FastAPI and React. Its public boundary exposes Pipeline, Settings and IntegrationError. Pipeline.simulation returns a session object. Schema generation uses typed Pydantic request definitions and the authoritative earlier REACT and CONTAIN result schemas. Ordinary responses are JSON-compatible dictionaries. Schemas for the versioned result shapes ship as standalone files. Model output and simulation evidence are tested independently of the original development caches.

| Risk found in the earlier handoff | Implemented behavior |
|---|---|
| Older guide called implemented CONTAIN methods placeholders | Publish actual generated plans, 1.1 simulated origin and a gated legacy synthetic adapter. |
| Legacy forecast metadata could refer to a different incident | Build fresh timestamps, coordinates, initial footprint, cutoffs and optional polygons per request, then use the original serializer. |
| A scenario file can include future fields and final-area metadata | Use only the declared latest eligible weather. Suppress outcome summaries and later weather on export. Require availability and timestamps for hourly forecast input. |
| True and grid north differ on CONUS Albers | Recalculate the true-north correction and geographic bounds from affine geometry. Preserve true-north input on the wire. |
| Model and engine selection used different names and file roots | Pin the release, map public names explicitly, and support all three physics engines with the selected parameters. |
| Instant intervention mocks could bypass stock or travel limits | Separate unstaffed physics placement from scheduled work. Debit initial loads from total supply and reject infeasible staging or assignments. |
| A lone treated checkpoint leaves an unmatched control | Capture both arms, timing, agent state and playback history. Keep event sequence monotone across branches. Reject cross-session keys. |
| Concurrent advance requests can overshoot an endpoint | Serialize session mutation, check remaining ticks before advancing, and keep failed sessions out of normal state reads. |
| Missing JSON and numerical conventions | Require finite inputs, distinguish missing values from valid zeros, use null for unreached arrivals and unsupported cell ignition, and serialize exported evidence with nonfinite values forbidden. |

**Examples.** The underlying forecast adapter applies cumulative masking. Source input origin appears in the registered summary and forecast notes. PREVENT uses relative percentiles without allocating an Oregon or UCI score to a cell. Intervention timestamps reflect execution boundaries. Display recommendations separately from executed actions. The unstaffed no-action trajectory always retains the same issue, forcing, tick, physics parameters, substeps and seed.

## Demonstrations and measurements

All four scenarios ran PREVENT, a four-lead REACT prediction and paired simulation with combined dispatch. The Arkansas case reuses the prior release's historical example. The slow, rapid and firefighting examples come from the original synthetic integration fixtures. These were selected by scenario purpose before execution. All outcomes are shown. A fifth registered input, high_susceptibility, exercises the original POST request in regression testing. The comparison between slow and rapid illustrates differing inputs. It does not isolate a causal weather or terrain effect.

**Issue data and predictions.** Wind is the grid mean in m/s and slope in degrees. Valid is the count of ranked cells. Forecast cells are cumulative predicted additions at 12, 24, 36 and 48 h relative to the initial footprint. Zero additions remain meaningful. A run can predict no new area at 12 h even when the independent simulator spreads.

| input                     |   wind |   slope |   valid | forecast_cells        |
|:--------------------------|-------:|--------:|--------:|:----------------------|
| model_ar35846_2019        |  2.554 |  11.388 |    4010 | 0 / 315 / 407 / 516   |
| active_slow_fire          |  3.194 |   2.188 |    4051 | 229 / 280 / 316 / 362 |
| rapid_propagation         | 13.992 |   5.172 |    4051 | 0 / 356 / 548 / 756   |
| firefighting_intervention |  8.495 |   3.843 |    4051 | 226 / 325 / 459 / 611 |

**Simulated endpoints.** Area columns are km² after 72 paired ticks. Moves count changes in agent grid position per tick. Treatments count executed actions. Exhaustion indicates at least one exhausted agent. It can occur while other resources remain available.

| input                     |   baseline |   treated |   avoided |   moves |   treatments |   water_L |   retardant_L |   line_m |   travel_km | exhausted   |
|:--------------------------|-----------:|----------:|----------:|--------:|-------------:|----------:|--------------:|---------:|------------:|:------------|
| model_ar35846_2019        |      1.490 |     1.350 |     0.140 |      93 |           30 |     10800 |          8000 |     1400 |      30.600 | True        |
| active_slow_fire          |      0.550 |     0.400 |     0.150 |      71 |           36 |     11800 |          8000 |     1900 |      22.100 | True        |
| rapid_propagation         |      1.050 |     0.470 |     0.580 |      92 |           30 |     10800 |          8000 |     1400 |      30.700 | True        |
| firefighting_intervention |      0.850 |     0.500 |     0.350 |      94 |           31 |     10800 |          8000 |     1500 |      32.400 | True        |

None of these four runs reached the strict containment endpoint. They recorded no active-fire contact removals, boundary contacts or mixed-integer fallback. A positive avoided-area difference in a paired simulation is not evidence of field effectiveness. These cases demonstrate integration. They cannot measure forecast accuracy or validate intervention policy.

### CPU timing protocol

Windows, 64-bit CPython 3.11.9, torch 2.5.1+cu121, two torch threads, one OpenBLAS and OpenMP thread. CUDA devices were hidden before torch import and availability was checked. The demonstration blocks Python socket connection, DNS and datagram audit events and disables PROJ networking. This demonstrates a CPU execution path with local assets. It is not a firewall audit or a test of every dependency build. The package verification repeats with an extracted source tree and the existing environment, without development caches.

The process took **17.176 seconds** including imports, repeated calls, extra exports and four paired simulations. Import and startup before model loading took 7355.166 ms. Archive verification, extraction and model loading took **418.930 ms**. Working set measured 547.79 MiB after imports and 549.88 MiB after initialization. Peak process working set was **659.77 MiB**, including retained results and Python overhead. Multiple worker processes can multiply this cost.

**Per-case milliseconds.** Registration excludes disk read. PREVENT and warm 48-hour REACT use three-call medians. First REACT is the first invocation on each input in the same process. Only the first Arkansas call sees a cold predictor. Encoding is the five-call median for compact UTF-8 JSON. Session creation uses the median of two calls including a 12-hour forecast and both episode initializations. Times exclude HTTP and UI. These small samples describe local performance, not service-level guarantees.

| input                     |   register |   PREVENT |   first_REACT |   warm_REACT |   encode |   create |   RSS_MiB |
|:--------------------------|-----------:|----------:|--------------:|-------------:|---------:|---------:|----------:|
| model_ar35846_2019        |     33.384 |    27.171 |       709.726 |      283.432 |   12.262 |   68.666 |   625.360 |
| active_slow_fire          |     41.148 |    41.333 |       286.498 |      279.682 |   14.493 |   80.507 |   646.000 |
| rapid_propagation         |     34.932 |    22.687 |       255.864 |      287.900 |   24.055 |   78.173 |   650.920 |
| firefighting_intervention |     45.210 |    23.842 |       267.408 |      256.817 |   16.849 |   67.380 |   654.240 |

**Paired step milliseconds.** Each measurement includes control, reference and a state response. Scheduled is the median across the 12 six-tick planning opportunities. p95 uses nearest rank over 72 steps. Sum_72 excludes separate plan and map requests. Planner sum is the treated simulator's internal planning and agent advance counter. Never treat the scheduler's wall interval as simulation time.

| input                     |   median |    p95 |     max |   scheduled_median |   sum_72 |   planner_sum |
|:--------------------------|---------:|-------:|--------:|-------------------:|---------:|--------------:|
| model_ar35846_2019        |    2.554 | 39.709 |  72.129 |             32.133 |  587.722 |       433.176 |
| active_slow_fire          |    1.703 | 21.050 |  33.135 |             16.297 |  356.685 |       220.870 |
| rapid_propagation         |    1.887 | 26.528 |  52.457 |             18.676 |  420.438 |       301.720 |
| firefighting_intervention |    3.227 | 28.695 | 127.861 |             21.347 |  574.934 |       425.921 |

**Uncompressed payload bytes.** Forecast here excludes optional geometry and physical arrival fields. Delta is the first step event. The last state and complete session snapshot differ in metadata and intervention content. Retain a snapshot for reconnect and refresh treatment grids since sparse deltas cover state and arrival only.

| input                     |   environment |   prevent |   react |   snapshot |   contain |   history |   delta |   layers |   state |
|:--------------------------|--------------:|----------:|--------:|-----------:|----------:|----------:|--------:|---------:|--------:|
| model_ar35846_2019        |       1028581 |    514131 |  869508 |     143041 |     11335 |     42138 |     941 |    10942 |  136899 |
| active_slow_fire          |        517768 |    570344 |  874640 |     143775 |     12785 |     34940 |     741 |    12184 |  136665 |
| rapid_propagation         |        497195 |    570253 |  868932 |     143057 |     11397 |     36975 |     709 |    11040 |  136926 |
| firefighting_intervention |        493198 |    570434 |  872211 |     143114 |     11630 |     36951 |     741 |    11615 |  136813 |

Budget for warm inference on a CPU worker, keep a single initialized model set per process, avoid putting model execution on the ASGI event loop and send static rasters once. Separate repeated forecast requests by full scenario, timestamp, options and release identity. No cross-user caching or performance extrapolation is assumed.

## FastAPI and React handover

**Use the verified Phase 6 source and phase52_v4.zip together.** The API team owns HTTP, WebSocket transport and session routing. The Python package runs the actual offline models and paired simulations. No server is started by importing it.

## Run from the extracted kit root

On the existing FIRELINE machine use the configured Python 3.11 environment. For a new Windows machine, prepare dependencies while connected. The [PyTorch CPU installation instructions](https://pytorch.org/get-started/previous-versions/) provide the CPU index. The kit contains code, inputs and weights. It excludes Python and wheel files. The older project ML extra pins a CUDA build, so use the dedicated requirements below.

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
& $py -m pip install -r integration/phase6/requirements.txt
& $py -m pip install --no-deps .
```

Once dependencies are installed, use the following commands without a network connection. The output folder must be new. On the original laptop the existing interpreter is C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe.

```powershell
& $py -m scripts.p6_verify
& $py -m pytest -q tests/test_phase6.py
& $py -m scripts.p6_demo --output demo-run
```

## FastAPI owner

Initialize once per worker in lifespan startup, close on shutdown, and use server-owned scenario files. Keep each Session with its creating worker. Run blocking calls in a bounded worker pool. Return dictionaries directly. Map IntegrationError.status and IntegrationError.body to JSONResponse. Preserve the existing request ID when available. Bind IDs to authenticated owners before permitting mutation.

```python
import json
from pathlib import Path
import torch
from fireline.integration import Pipeline, IntegrationError

torch.set_num_threads(2)
api = Pipeline("releases/phase52_v4.zip")
for path in sorted(Path("integration/phase6/inputs").glob("*.json")):
    api.register(json.loads(path.read_bytes()))
request = {"scenario_id": "firefighting_intervention"}
rank = api.prevent(request)
forecast = api.forecast({**request, "include_geojson_perimeters": True})
run = api.simulation({**request, "max_steps": 72})
created = run.snapshot()
run.transition({"action": "start"})
state = run.step()
event = run.frame()
saved = run.checkpoint()
run.step({"steps": 71})
comparison = run.compare()
restored = run.restore({"checkpoint_id": saved["checkpoint_id"]})
plan = run.contain()
print(created["session_id"], comparison["metrics"], restored["current_step"])
api.close()  # lifespan shutdown
```

## Vite and React owner

Start from integration/phase6/examples/firefighting_intervention and model_ar35846_2019. Read initial.json, delta.json, history.json, timeline.json, layers.json and forecast_layers.json. Use compare.json for the same-tick no-action comparison. The inputs folder supplies issue-only terrain and weather. The synthetic_mock directory is explicitly illustrative. Generated predictions and simulation outputs have their own provenance.

Use row-major [row][column] grids with row zero at the north edge. GeoJSON positions are [longitude, latitude]. Draw null as unavailable. Distinguish the 10-minute simulation clock from the 12/24/36/48-hour forecast tabs. Apply changed_cells to state and arrival grids. Fetch a full snapshot on sequence gaps, restore, reset or reconnect. Read inventory and treatment fields separately when needed.

**Display limits.** PREVENT is a within-grid percentile. Cell ignition probability is unavailable. Fire response and avoided area are simulated outcomes with assumed resources. A planning recommendation can be rejected, delayed or aborted. Never count a proposed action as executed.

See INTERFACE.md for method and endpoint mappings and contracts/*.json for the 40 machine-readable schemas. Use the default configuration for the demonstration. Any experimental selection must be explicit.

### Tested integration dependencies

```text
# CPU runtime on CPython 3.11. Install torch 2.5.1 from the CPU index separately.
numpy==2.4.4
scipy==1.17.0
pandas==3.0.1
pydantic==2.12.5
pyproj==3.7.2
shapely==2.1.2
rasterio==1.4.4
affine==2.4.0
geopandas==1.1.2
pyarrow==20.0.0
PyYAML==6.0.3
matplotlib==3.10.8
tqdm==4.67.3
psutil==7.2.2
numba==0.65.0
scikit-learn==1.8.0
lightgbm==4.7.0
xgboost==3.2.0
jsonschema==4.26.0
pytest==9.0.2
```

## Integration reference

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

## Verification and distribution

**Regression.** The pre-change rerun passed 153 tests. The complete post-change run passed **195 tests in 33.90 seconds**. Matching exact test node IDs confirmed all 153 existing tests plus 42 new integration cases. The standalone archive repeated the 42 integration cases using only packaged files and installed libraries. The brief redirected test log on this Windows host also shows an ignored pyreadline3 console-handle exception after pytest exited successfully. The full suite and extracted-kit tests ended cleanly.

**Checks.** The new tests cover archive corruption and shutdown, required inputs, coordinate limits, malformed or missing grids, future times, forbidden identifiers, nullability, historical forecast parity, explicit models, late forecast availability, simultaneous session requests, weather rotation, resource bounds, manual work and outages. They also cover seeded substeps on all three engines, consistent time labels, invalid transitions, strict JSON, checkpoint limits, restored inventory and deterministic outcomes. Arkansas masks matched the Phase 5.2 release example at all four leads and probability arrays matched at 1e−6 absolute tolerance. WGS84 agent positions round-trip to the projected cell centers within 0.05 m. Tests of the proxy and recorded-start routes use independent synthetic inputs.

**Payload audit.** Reconstructing both complete histories from sparse updates reproduced the final fire states and arrival grids. Coordinates in the no-action maps rasterized back to the same burned counts as the comparison. Control arms matched the treated clock in every replay. The benchmark and model assertions are recorded below.

```text
40 schema definitions and 53 payloads passed
firefighting_intervention 72 matching deltas, arrivals, totals and timestamps
model_ar35846_2019 72 matching deltas, arrivals, totals and timestamps
Frozen archive verified 33 files
```

**Release artifact.** Calculate the outer hash before extracting the kit. SHA256SUMS.json then covers every other file inside, including the source and model ZIP. The handover and API reference are under integration/phase6. The full repository has the consolidated report, earlier history, benchmark scripts and release verification logs. The portable kit is a runtime and integration-test subset. It carries no raw data archive, credential, production application or locked evaluation runner.

```json
{
  "archive": "releases/fireline_phase6_integration.zip",
  "sha256": "50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8",
  "bytes": 6142704,
  "files_excluding_index": 183,
  "index_sha256": "82c6e866b3d057d344629a6e16cd921e52f2f74166ec69c55db58a2dba7ab397",
  "source_commit": "47108964074b8b5fb2ebc00d98648ce37c711dac",
  "model_sha256": "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346"
}
```

The first offline wheel build was blocked when pip tried to rename a file in its Windows cache. Retrying with --no-cache-dir and a temporary installation target succeeded. We checked the imported module's installed path, executed the handover code, verified the kit schemas and weights, ran the 42 tests and repeated all four scenarios. All recorded per-arm metrics other than runtime and every comparison metric matched. The source package was installed using the local interpreter's existing dependencies. No fresh network installation of a CPU-only PyTorch wheel was performed.

```text
{'archive': 'releases/fireline_phase6_integration.zip', 'sha256': '50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8', 'bytes': 6142704, 'files_excluding_index': 183, 'index_sha256': '82c6e866b3d057d344629a6e16cd921e52f2f74166ec69c55db58a2dba7ab397', 'source_commit': '47108964074b8b5fb2ebc00d98648ce37c711dac', 'model_sha256': '5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346'}
All kit checksums verified 183
('-m', 'pip')
Installed handover example
sim-2b1df91a226c4245b9514ce6de91b56f {'horizon_steps': 72, 'horizon_hours': 12.0, 'baseline_burned_cells': 85, 'baseline_burned_area_km2': 0.85, 'intervention_burned_cells': 50, 'intervention_burned_area_km2': 0.5, 'burned_area_avoided_km2': 0.35000000000000003, 'burned_area_avoided_pct': 41.1764705882353, 'containment_progress_pct': 0.0, 'water_utilization_pct': 85.71428571428571, 'retardant_utilization_pct': 100.0, 'line_utilization_pct': 53.57142857142857, 'resource_exhausted': True} 1
('-m', 'scripts.p6_verify')
40 schema definitions and 53 payloads passed
firefighting_intervention 72 matching deltas, arrivals, totals and timestamps
model_ar35846_2019 72 matching deltas, arrivals, totals and timestamps
Frozen archive verified 33 files
('-m', 'pytest')
..........................................                               [100%]
42 passed in 16.43s
('-m', 'scripts.p6_demo')
Running model_ar35846_2019
Running active_slow_fire
Running rapid_propagation
Running firefighting_intervention
Offline workflows passed 4 663.1
Matched outcome model_ar35846_2019
Matched outcome active_slow_fire
Matched outcome rapid_propagation
Matched outcome firefighting_intervention
Verified standalone kit
```

**Reproduction from the full source tree.** Use the same Python environment and working directory as the handover. For a non-destructive check use scripts.p6_verify, pytest and a fresh demo output folder. The following commands are for maintainers in a separate copy. Regeneration can change timestamps, session IDs, timings and file digests. The input conversion step requires the original unlocked 2019 sample. It is unnecessary in the portable kit.

```powershell
& $py -m scripts.p6_inputs
& $py -m scripts.p6_contracts
& $py -m scripts.p6_demo --output new-demo
& $py -m scripts.p6_verify
& $py -m pytest -v -o "addopts="
& $py -m scripts.p6_preview
& $py -m scripts.p6_package
& $py -m scripts.p6_report
```

The versioned examples are the recorded benchmark input to verification and reporting. The fresh new-demo directory allows a separate replay. The package builder requires all included files to be tracked and emits its own release record. Re-run reporting after package verification only with the matching evidence logs.

## Remaining work and acceptance conditions

| Owner | Action before the shared demo | Check |
|---|---|---|
| FastAPI | Initialize and health-check the release in lifespan startup. Install bounded worker execution and owner-scoped session routing. Map exceptions and lifecycle codes. | A bad archive gives 503. An unknown scenario gives 404. Repeated final-step requests cannot advance twice. |
| FastAPI and transport | Implement the routes, request-size and concurrency bounds, checkpoint expiry, scheduled playback and full resynchronization after a gap. | A restarted worker invalidates in-memory sessions. Reconnect from current snapshot. Never accept serialized Python state from a client. |
| Vite and React | Render the two complete fixture sets first. Verify orientation, null colors, forecast tabs, resource labels, intervention timestamps and the baseline comparison. | Confirm north-west pixel position and agent placement. One simulated hour equals six advances at every playback speed. |
| Joint QA | Repeat Arkansas and the three synthetic workflows through the actual HTTP and WebSocket paths. Verify UI latency and failure recovery on the target laptop. | Compare numeric masks, counts and outcomes while ignoring unique IDs, timestamps of execution and latency. |

The system uses local session state, a single default forcing field, simplified fuel and treatment behavior, synthetic staging and incomplete exposure information. The archive contains no validated absolute ignition model or operational suppression model. A relative score is local to its grid. Do not compare it as an absolute probability across regions. None of the four demonstration outcomes establishes field safety. Keep the 2024 protocol locked. Further experiments, deployment and scientific validation are outside this checkpoint.

## Response error examples

```json
{
  "conflict": {
    "error": {
      "code": "INVALID_TRANSITION",
      "message": "Action unavailable in completed",
      "field": "status",
      "details": {}
    },
    "request_id": "req-3c2dfd12284e4ba0bde1e04728ad48be",
    "timestamp_utc": "2026-12-22T06:49:59.041376Z",
    "contract_version": "1.1.0"
  },
  "invalid": {
    "error": {
      "code": "UNSUPPORTED_FORECAST_HORIZON",
      "message": "Input should be 12, 24, 36 or 48",
      "field": "max_horizon_hours",
      "details": {}
    },
    "request_id": "req-ff7a775657e543e4ab582a128cd06276",
    "timestamp_utc": "2026-12-22T06:49:59.041376Z",
    "contract_version": "1.1.0"
  },
  "locked": {
    "error": {
      "code": "LOCKED_HOLDOUT",
      "message": "Locked split.",
      "field": "scenario_id",
      "details": {}
    },
    "request_id": "req-bfc602746e6b4bf2932e5830826cc277",
    "timestamp_utc": "2026-12-22T06:49:59.041376Z",
    "contract_version": "1.1.0"
  },
  "unknown": {
    "error": {
      "code": "NOT_FOUND",
      "message": "Unknown scenario.",
      "field": "scenario_id",
      "details": {}
    },
    "request_id": "req-fff0f69d0f5b4bee846985e3d7ea3064",
    "timestamp_utc": "2026-12-22T06:49:59.041376Z",
    "contract_version": "1.1.0"
  },
  "unsupported": {
    "error": {
      "code": "UNAVAILABLE",
      "message": "Absolute cell ignition probability is unavailable.",
      "field": null,
      "details": {}
    },
    "request_id": "req-11cb5ad50852413f9306c832b28e650b",
    "timestamp_utc": "2026-12-22T06:49:59.041376Z",
    "contract_version": "1.1.0"
  }
}
```

## Git audit

Source checkpoint 4aad08d6d6d1cfef82a6fc8c0277f436ee10711d. Phase 6 added files without changing previous tracked files. The following history runs through the report generator. The documentation-only publication commit necessarily follows the report it contains. Identify it with git log -1 --format=%H -- reports/phase_6/PHASE_6_CONSOLIDATED_REPORT.md.

```text
5bec6cff8e7b4aed2feb6df73989be16d19d3526 feat(integration): verify frozen CPU release and expose validated issue-time model interfaces
47108964074b8b5fb2ebc00d98648ce37c711dac feat(simulation): coordinate matched episodes with replay, agent control and map layers
2994bf5a104a6a935347934d6d90a15d871670bd feat(contracts): publish verified v1 payloads, offline scenarios and paired CPU benchmarks
587d3324f811cd3b72f53b2bac481aead9d68fe7 test(integration): cover concurrency, optional heads, replay and geographic alignment across 195 tests
1a8a9f369580e5b077a77544dff422b29323a293 docs(integration): map FastAPI and React contracts and verify the worker startup example
e3f8ae47ca2d1c8e61f5d142434e8a527e42b39c build(release): ship standalone integration kit and verify installed replay without dataset caches
99af996d5a2d87fd3444946ddd9c583cb62e4a73 docs(qa): assemble independently reviewable contracts, timings and verification records
```

## Complete regression log

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.0.2, pluggy-1.6.0 -- C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
rootdir: D:\ooty-hacks
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.12.1, langsmith-0.7.4, zarr-3.1.5
collecting ... collected 195 items

tests/test_contain.py::test_route PASSED                                 [  0%]
tests/test_contain.py::test_bad_agent PASSED                             [  1%]
tests/test_contain.py::test_assignment_and_timeout PASSED                [  1%]
tests/test_contain.py::test_invalid_predictions PASSED                   [  2%]
tests/test_contain.py::test_causal_checkpoint[dozer-control_line] PASSED [  2%]
tests/test_contain.py::test_causal_checkpoint[engine-water] PASSED       [  3%]
tests/test_contain.py::test_causal_checkpoint[air_tanker-retardant] PASSED [  3%]
tests/test_contain.py::test_resupply_conservation_and_conflict PASSED    [  4%]
tests/test_contain.py::test_boundary_and_inflight PASSED                 [  4%]
tests/test_contain.py::test_replan_and_budget PASSED                     [  5%]
tests/test_contain.py::test_exhausted_withdrawal PASSED                  [  5%]
tests/test_contain.py::test_strategies_and_boundary PASSED               [  6%]
tests/test_contain.py::test_wire_and_examples PASSED                     [  6%]
tests/test_contain.py::test_replay_and_conflicts PASSED                  [  7%]
tests/test_contain.py::test_return_and_abort PASSED                      [  7%]
tests/test_contain.py::test_contract_resource_totals PASSED              [  8%]
tests/test_contain.py::test_credit_and_restricted_road PASSED            [  8%]
tests/test_contain.py::test_barrier_gap_and_horizon PASSED               [  9%]
tests/test_discovery.py::test_ignored_macos_metadata PASSED              [  9%]
tests/test_discovery.py::test_veg_fm_topo_layer_matching PASSED          [ 10%]
tests/test_phase1_1_validation.py::test_pre_reproject_sentinel_masking_prevents_bleeding PASSED [ 10%]
tests/test_phase1_1_validation.py::test_categorical_resampling_preserves_exact_codes PASSED [ 11%]
tests/test_phase1_1_validation.py::test_nodata_propagation_and_mask_aware_bilinear PASSED [ 11%]
tests/test_phase1_1_validation.py::test_circular_wind_direction_and_uv_convention PASSED [ 12%]
tests/test_phase1_1_validation.py::test_deaccumulate_era5_tp_reset_at_01_utc PASSED [ 12%]
tests/test_phase1_1_validation.py::test_splits_v2_prevents_2024_and_burnmd_leakage PASSED [ 13%]
tests/test_phase1_1_validation.py::test_real_pyrostack_integration_forecast_guard_and_compact_roundtrip PASSED [ 13%]
tests/test_phase1_1_validation.py::test_real_pyrostack_missing_required_wind_fails_loudly PASSED [ 14%]
tests/test_phase1_1_validation.py::test_separated_clusters_anchor_on_observation PASSED [ 14%]
tests/test_phase21.py::test_hourly_weather[us] PASSED                    [ 15%]
tests/test_phase21.py::test_hourly_weather[ns] PASSED                    [ 15%]
tests/test_phase21.py::test_year_guard_before_io PASSED                  [ 16%]
tests/test_phase21.py::test_epsg5070_true_north_rotation PASSED          [ 16%]
tests/test_phase3.py::test_locked_and_mismatched_id PASSED               [ 17%]
tests/test_phase3.py::test_native_subpixel_geometry PASSED               [ 17%]
tests/test_phase3.py::test_components_band_one PASSED                    [ 18%]
tests/test_phase3.py::test_prior_right_censoring PASSED                  [ 18%]
tests/test_phase3.py::test_temporal_gate PASSED                          [ 19%]
tests/test_phase3.py::test_offline_react_checkpoint PASSED               [ 20%]
tests/test_phase3.py::test_no_incident_leakage PASSED                    [ 20%]
tests/test_phase3.py::test_future_corruption_and_missing_inputs PASSED   [ 21%]
tests/test_phase3.py::test_packaged_inference PASSED                     [ 21%]
tests/test_phase5.py::test_no_reversed_calibration PASSED                [ 22%]
tests/test_phase5.py::test_calendar PASSED                               [ 22%]
tests/test_phase5.py::test_expansion_boundaries PASSED                   [ 23%]
tests/test_phase5.py::test_format_parity PASSED                          [ 23%]
tests/test_phase5.py::test_physics_baselines PASSED                      [ 24%]
tests/test_phase5.py::test_arms_and_censoring PASSED                     [ 24%]
tests/test_phase5.py::test_issue_aware_and_monotone PASSED               [ 25%]
tests/test_phase5.py::test_release_and_contract PASSED                   [ 25%]
tests/test_phase5.py::test_native_2014_index PASSED                      [ 26%]
tests/test_phase51.py::test_seal_requires_confirmation PASSED            [ 26%]
tests/test_phase51.py::test_gap_is_not_a_seal PASSED                     [ 27%]
tests/test_phase51.py::test_delay_prevents_orders PASSED                 [ 27%]
tests/test_phase51.py::test_rollout_is_private_and_repeatable PASSED     [ 28%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[budget110] PASSED [ 28%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[budget440] PASSED [ 29%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[twin] PASSED [ 29%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[slow_build] PASSED [ 30%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[no_refill] PASSED [ 30%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[lines_only] PASSED [ 31%]
tests/test_phase51.py::test_sensitivity_does_not_change_strength[distant] PASSED [ 31%]
tests/test_phase51.py::test_motion_zero_and_direction PASSED             [ 32%]
tests/test_phase51.py::test_past_only PASSED                             [ 32%]
tests/test_phase51.py::test_different_cuts_preserve_past PASSED          [ 33%]
tests/test_phase51.py::test_prefix_probability_and_mask[adaptive] PASSED [ 33%]
tests/test_phase51.py::test_prefix_probability_and_mask[joint] PASSED    [ 34%]
tests/test_phase51.py::test_prefix_probability_and_mask[direct_cal] PASSED [ 34%]
tests/test_phase51.py::test_prefix_probability_and_mask[fusion] PASSED   [ 35%]
tests/test_phase51.py::test_prefix_probability_and_mask[single] PASSED   [ 35%]
tests/test_phase51.py::test_prefix_probability_and_mask[history] PASSED  [ 36%]
tests/test_phase51.py::test_weather_release_validity_and_kind PASSED     [ 36%]
tests/test_phase51.py::test_geographic_warning_and_range PASSED          [ 37%]
tests/test_phase51.py::test_local_offset_cutoff PASSED                   [ 37%]
tests/test_phase51.py::test_offline_defaults_and_corruption PASSED       [ 38%]
tests/test_phase51.py::test_checkpoint_outputs PASSED                    [ 38%]
tests/test_phase51.py::test_wire_treatment_of_hourly_forecast PASSED     [ 39%]
tests/test_phase51.py::test_deployment_strategy_parity PASSED            [ 40%]
tests/test_phase51.py::test_cardinal_minimum_separator PASSED            [ 40%]
tests/test_phase52.py::test_cartesian_symmetry[True-0] PASSED            [ 41%]
tests/test_phase52.py::test_cartesian_symmetry[True-1] PASSED            [ 41%]
tests/test_phase52.py::test_cartesian_symmetry[True-2] PASSED            [ 42%]
tests/test_phase52.py::test_cartesian_symmetry[True-3] PASSED            [ 42%]
tests/test_phase52.py::test_cartesian_symmetry[False-0] PASSED           [ 43%]
tests/test_phase52.py::test_cartesian_symmetry[False-1] PASSED           [ 43%]
tests/test_phase52.py::test_cartesian_symmetry[False-2] PASSED           [ 44%]
tests/test_phase52.py::test_cartesian_symmetry[False-3] PASSED           [ 44%]
tests/test_phase52.py::test_projection_and_differentiation PASSED        [ 45%]
tests/test_phase52.py::test_rank_against_all_subsets PASSED              [ 45%]
tests/test_phase52.py::test_no_cross_fold_neighbors PASSED               [ 46%]
tests/test_phase52.py::test_time_and_input_lock PASSED                   [ 46%]
tests/test_phase52.py::test_geographic_panel PASSED                      [ 47%]
tests/test_phase52.py::test_context_missing_data_fallback PASSED         [ 47%]
tests/test_phase52.py::test_forecast_pairing PASSED                      [ 48%]
tests/test_phase52.py::test_portfolio_rejects_unsafe_gains PASSED        [ 48%]
tests/test_phase52.py::test_portfolio_no_advance PASSED                  [ 49%]
tests/test_phase52.py::test_portfolio_original_endpoints_and_reserves PASSED [ 49%]
tests/test_phase52.py::test_shift_replanning PASSED                      [ 50%]
tests/test_phase52.py::test_calendar_cutoff_and_unseen PASSED            [ 50%]
tests/test_phase52.py::test_calendar_known_study_effect PASSED           [ 51%]
tests/test_phase52.py::test_cluster_case_weighting PASSED                [ 51%]
tests/test_phase52.py::test_dispatch_budget_veto[withdrawal_used] PASSED [ 52%]
tests/test_phase52.py::test_dispatch_budget_veto[budget_used] PASSED     [ 52%]
tests/test_phase52.py::test_budget_confirmation_geography_and_endpoints PASSED [ 53%]
tests/test_phase52.py::test_verified_bundle_and_defaults PASSED          [ 53%]
tests/test_phase52.py::test_examples_match_contract[react] PASSED        [ 54%]
tests/test_phase52.py::test_examples_match_contract[native_rank] PASSED  [ 54%]
tests/test_phase52.py::test_examples_match_contract[contain] PASSED      [ 55%]
tests/test_phase52.py::test_calendar_archive_and_dates PASSED            [ 55%]
tests/test_phase52.py::test_offline_context_fallback_and_prefix PASSED   [ 56%]
tests/test_phase6.py::test_archive_closed_and_corrupt PASSED             [ 56%]
tests/test_phase6.py::test_reject_input[locked] PASSED                   [ 57%]
tests/test_phase6.py::test_reject_input[split] PASSED                    [ 57%]
tests/test_phase6.py::test_reject_input[name] PASSED                     [ 58%]
tests/test_phase6.py::test_reject_input[future] PASSED                   [ 58%]
tests/test_phase6.py::test_reject_input[crs] PASSED                      [ 59%]
tests/test_phase6.py::test_reject_input[bounds] PASSED                   [ 60%]
tests/test_phase6.py::test_reject_input[weather] PASSED                  [ 60%]
tests/test_phase6.py::test_reject_input[nan] PASSED                      [ 61%]
tests/test_phase6.py::test_reject_input[shape] PASSED                    [ 61%]
tests/test_phase6.py::test_reject_input[slope] PASSED                    [ 62%]
tests/test_phase6.py::test_reject_input[unknown] PASSED                  [ 62%]
tests/test_phase6.py::test_reject_input[negative] PASSED                 [ 63%]
tests/test_phase6.py::test_reject_input[speed] PASSED                    [ 63%]
tests/test_phase6.py::test_prior_contract_and_stable_numeric_parity PASSED [ 64%]
tests/test_phase6.py::test_v1_requests_and_geo PASSED                    [ 64%]
tests/test_phase6.py::test_opt_in[phase5_v2] PASSED                      [ 65%]
tests/test_phase6.py::test_opt_in[adaptive] PASSED                       [ 65%]
tests/test_phase6.py::test_opt_in[native_rank] PASSED                    [ 66%]
tests/test_phase6.py::test_opt_in[history] PASSED                        [ 66%]
tests/test_phase6.py::test_opt_in[context_rank] PASSED                   [ 67%]
tests/test_phase6.py::test_hourly_explicit_and_available[logistic+guided_net] PASSED [ 67%]
tests/test_phase6.py::test_hourly_explicit_and_available[phase5_v2] PASSED [ 68%]
tests/test_phase6.py::test_legacy_ingest_and_no_future PASSED            [ 68%]
tests/test_phase6.py::test_no_seed_prevent_only PASSED                   [ 69%]
tests/test_phase6.py::test_checkpoint_replay_and_legacy_schemas PASSED   [ 69%]
tests/test_phase6.py::test_resources_and_manual_dispatch PASSED          [ 70%]
tests/test_phase6.py::test_physics_and_delta[isotropic_ca] PASSED        [ 70%]
tests/test_phase6.py::test_physics_and_delta[anisotropic_ca] PASSED      [ 71%]
tests/test_phase6.py::test_physics_and_delta[rothermel_travel_time] PASSED [ 71%]
tests/test_phase6.py::test_historical_end_to_end_geo_and_time PASSED     [ 72%]
tests/test_phase6.py::test_determinism_and_isolation PASSED              [ 72%]
tests/test_phase6.py::test_optimizer_and_research_opt_in PASSED          [ 73%]
tests/test_phase6.py::test_public_shapes PASSED                          [ 73%]
tests/test_phase6.py::test_recorded_is_separate[original] PASSED         [ 74%]
tests/test_phase6.py::test_recorded_is_separate[adapted] PASSED          [ 74%]
tests/test_phase6.py::test_recorded_is_separate[site_weather] PASSED     [ 75%]
tests/test_phase6.py::test_complete_context_and_history PASSED           [ 75%]
tests/test_phase6.py::test_nodata_and_recovery PASSED                    [ 76%]
tests/test_phase6.py::test_same_session_concurrent_final_tick PASSED     [ 76%]
tests/test_phase6.py::test_allowed_layer_orientation PASSED              [ 77%]
tests/test_phase6.py::test_checkpoint_limit_and_reset PASSED             [ 77%]
tests/test_prevent.py::test_relative_ties_and_missing PASSED             [ 78%]
tests/test_prevent.py::test_lagged_calendar PASSED                       [ 78%]
tests/test_prevent.py::test_proxy_checkpoints PASSED                     [ 79%]
tests/test_prevent.py::test_source_if_downloaded PASSED                  [ 80%]
tests/test_react_physics.py::test_flat_no_wind_isotropic_symmetry_and_grid_bias PASSED [ 80%]
tests/test_react_physics.py::test_wind_driven_directional_spread_rtma_from_convention PASSED [ 81%]
tests/test_react_physics.py::test_uphill_exceeds_flat_exceeds_downhill PASSED [ 81%]
tests/test_react_physics.py::test_non_burnable_barrier_blocks_spread PASSED [ 82%]
tests/test_react_physics.py::test_changing_dynamic_weather_turns_fire_front PASSED [ 82%]
tests/test_react_physics.py::test_multiple_ignition_sources_and_boundary_contact PASSED [ 83%]
tests/test_react_physics.py::test_high_ros_exceeding_one_cell_per_step_is_stable PASSED [ 83%]
tests/test_react_physics.py::test_reproducibility_serialization_reset_and_interventions PASSED [ 84%]
tests/test_react_physics.py::test_invalid_inputs_and_models PASSED       [ 84%]
tests/test_rothermel_reference.py::test_andrews_2018_figure46_and_finney_ellipse PASSED [ 85%]
tests/test_rothermel_reference.py::test_all_fuels[30] PASSED             [ 85%]
tests/test_rothermel_reference.py::test_all_fuels[75] PASSED             [ 86%]
tests/test_rothermel_reference.py::test_all_fuels[120] PASSED            [ 86%]
tests/test_schema_and_adapters.py::test_unit_conversions PASSED          [ 87%]
tests/test_schema_and_adapters.py::test_feature_registry_loads PASSED    [ 87%]
tests/test_schema_and_adapters.py::test_schema_rejects_nan_inside_valid_mask PASSED [ 88%]
tests/test_schema_and_adapters.py::test_generic_adapter_fails_on_missing_required_fields PASSED [ 88%]
tests/test_schema_and_adapters.py::test_generic_adapter_ingests_valid_synthetic_bundle PASSED [ 89%]
tests/test_splits.py::test_chronological_and_geographic_splits_disjoint PASSED [ 89%]
tests/test_splits.py::test_verify_no_leakage_catches_overlap PASSED      [ 90%]
tests/test_wavefront.py::test_forward_slowness_in_both_regimes[1] PASSED [ 90%]
tests/test_wavefront.py::test_forward_slowness_in_both_regimes[3] PASSED [ 91%]
tests/test_wavefront.py::test_forward_slowness_in_both_regimes[60] PASSED [ 91%]
tests/test_wavefront.py::test_no_borrowing_after_weather_shift PASSED    [ 92%]
tests/test_wavefront.py::test_thin_wall[line-0.05] PASSED                [ 92%]
tests/test_wavefront.py::test_thin_wall[line-1.5] PASSED                 [ 93%]
tests/test_wavefront.py::test_thin_wall[invalid-0.05] PASSED             [ 93%]
tests/test_wavefront.py::test_thin_wall[invalid-1.5] PASSED              [ 94%]
tests/test_wavefront.py::test_thin_wall[fuel-0.05] PASSED                [ 94%]
tests/test_wavefront.py::test_thin_wall[fuel-1.5] PASSED                 [ 95%]
tests/test_wavefront.py::test_thin_wall[unknown-0.05] PASSED             [ 95%]
tests/test_wavefront.py::test_thin_wall[unknown-1.5] PASSED              [ 96%]
tests/test_wavefront.py::test_no_corner_cutting PASSED                   [ 96%]
tests/test_wavefront.py::test_history_survives_masks_and_dynamic_line PASSED [ 97%]
tests/test_wavefront.py::test_suppression_and_restore[water-100.0-90.0] PASSED [ 97%]
tests/test_wavefront.py::test_suppression_and_restore[retardant-0.99-240.0] PASSED [ 98%]
tests/test_wavefront.py::test_substeps_and_launch_lifetime PASSED        [ 98%]
tests/test_wavefront.py::test_weather_content_cache_and_wrong_shape PASSED [ 99%]
tests/test_wavefront.py::test_crossed_or_reinforcing_wind_and_slope PASSED [100%]

============================ 195 passed in 33.90s =============================
```

## Full contract appendix

Each section is a complete standalone JSON Schema 2020-12 document. Required arrays specify mandatory fields. Defaults and null options are distinct. Additional validation is described in the reference above. The schemas for Timeline and ForecastLayers describe multi-step demonstration exports. The independently reproduced v1 forecast and v1.0 and v1.1 CONTAIN contracts preserve their original wire definitions.

### Action

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Action",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "action": {
      "type": "string"
    },
    "previous_status": {
      "enum": [
        "initialized",
        "running",
        "paused",
        "stopped",
        "failed",
        "completed"
      ]
    },
    "status": {
      "enum": [
        "initialized",
        "running",
        "paused",
        "stopped",
        "failed",
        "completed"
      ]
    },
    "current_step": {
      "type": "integer"
    },
    "simulation_time_min": {
      "type": "number"
    },
    "message": {
      "type": "string"
    },
    "updated_at_utc": {
      "type": "string",
      "format": "date-time"
    }
  },
  "required": [
    "contract_version",
    "session_id",
    "action",
    "previous_status",
    "status",
    "current_step",
    "simulation_time_min",
    "message",
    "updated_at_utc"
  ],
  "additionalProperties": false
}
```

### Advance

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Advance",
  "additionalProperties": false,
  "properties": {
    "steps": {
      "default": 1,
      "maximum": 288,
      "minimum": 1,
      "title": "Steps",
      "type": "integer"
    }
  },
  "type": "object"
}
```

### Capabilities

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Capabilities",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "api_prefix": {
      "type": "string"
    },
    "is_mock": {
      "type": "boolean"
    },
    "grid_height": {
      "type": "integer"
    },
    "grid_width": {
      "type": "integer"
    },
    "resolution_m": {
      "type": "number"
    },
    "time_step_minutes": {
      "type": "integer"
    },
    "simulation_area_km2": {
      "type": "number"
    },
    "canonical_crs": {
      "type": "string"
    },
    "supported_forecast_horizons_h": {
      "type": "array",
      "items": {
        "type": "integer"
      }
    },
    "supported_interventions": {
      "type": "object",
      "properties": {
        "control_line": {
          "type": "boolean"
        },
        "water": {
          "type": "boolean"
        },
        "retardant": {
          "type": "boolean"
        },
        "burnout": {
          "type": "boolean"
        }
      },
      "required": [
        "control_line",
        "water",
        "retardant",
        "burnout"
      ],
      "additionalProperties": false
    },
    "models": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "model_id": {
            "type": "string"
          },
          "module": {
            "type": "string"
          },
          "version": {
            "type": "string"
          },
          "availability": {
            "type": "string"
          },
          "description": {
            "type": "string"
          },
          "supported_horizons_h": {
            "anyOf": [
              {
                "type": "array",
                "items": {
                  "type": "integer"
                }
              },
              {
                "type": "null"
              }
            ]
          },
          "limitations": {
            "type": "array",
            "items": {
              "type": "string"
            }
          },
          "is_provisional": {
            "type": "boolean"
          }
        },
        "required": [
          "model_id",
          "module",
          "version",
          "availability",
          "description",
          "supported_horizons_h",
          "limitations",
          "is_provisional"
        ],
        "additionalProperties": false
      }
    },
    "locked_holdout_note": {
      "type": "string"
    },
    "release": {
      "type": "string"
    },
    "sha256": {
      "type": "string"
    },
    "configuration": {
      "additionalProperties": false,
      "properties": {
        "react": {
          "default": "logistic+guided_net",
          "enum": [
            "logistic+guided_net",
            "phase5_v2",
            "adaptive",
            "fusion",
            "direct_cal",
            "joint",
            "history",
            "single",
            "native_rank",
            "native_fixed",
            "native_open",
            "context_rank",
            "context_fixed",
            "context_open",
            "augment_rank",
            "augment_fixed",
            "augment_open"
          ],
          "title": "React",
          "type": "string"
        },
        "physics": {
          "default": "anisotropic_ca",
          "enum": [
            "anisotropic_ca",
            "isotropic_ca",
            "rothermel_travel_time"
          ],
          "title": "Physics",
          "type": "string"
        },
        "contain": {
          "default": "both",
          "enum": [
            "both",
            "rolling",
            "greedy",
            "static",
            "hungarian",
            "milp",
            "physics_only",
            "nearest",
            "none",
            "top64",
            "sequence",
            "linked",
            "wide",
            "timed",
            "line",
            "portfolio",
            "constrained"
          ],
          "title": "Contain",
          "type": "string"
        },
        "weather": {
          "const": "issue_persistence",
          "default": "issue_persistence",
          "title": "Weather",
          "type": "string"
        },
        "prevent": {
          "const": "within_grid_rank_v1",
          "default": "within_grid_rank_v1",
          "title": "Prevent",
          "type": "string"
        }
      },
      "title": "Settings",
      "type": "object"
    },
    "policies": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "device": {
      "const": "cpu"
    }
  },
  "required": [
    "contract_version",
    "api_prefix",
    "is_mock",
    "grid_height",
    "grid_width",
    "resolution_m",
    "time_step_minutes",
    "simulation_area_km2",
    "canonical_crs",
    "supported_forecast_horizons_h",
    "supported_interventions",
    "models",
    "locked_holdout_note",
    "release",
    "sha256",
    "configuration",
    "policies",
    "device"
  ],
  "additionalProperties": false
}
```

### Catalog

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Catalog",
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "scenario_id": {
        "type": "string",
        "pattern": "^[A-Za-z0-9_-]{1,100}$"
      },
      "incident_id": {
        "type": "string",
        "pattern": "^[A-Za-z0-9_-]{1,100}$"
      },
      "data_origin": {
        "type": "string"
      },
      "forecast_issue_time_utc": {
        "type": "string",
        "format": "date-time"
      },
      "has_fire": {
        "type": "boolean"
      },
      "spatial": {
        "additionalProperties": false,
        "properties": {
          "crs": {
            "const": "EPSG:5070",
            "default": "EPSG:5070",
            "title": "Crs",
            "type": "string"
          },
          "height": {
            "const": 64,
            "default": 64,
            "title": "Height",
            "type": "integer"
          },
          "width": {
            "const": 64,
            "default": 64,
            "title": "Width",
            "type": "integer"
          },
          "resolution_m": {
            "const": 100.0,
            "default": 100.0,
            "title": "Resolution M",
            "type": "number"
          },
          "transform": {
            "description": "North-up affine [100,0,left,0,-100,top] in metres.",
            "items": {
              "type": "number"
            },
            "maxItems": 6,
            "minItems": 6,
            "title": "Transform",
            "type": "array"
          },
          "bounds": {
            "description": "West, south, east, north in projected metres.",
            "items": {
              "type": "number"
            },
            "maxItems": 4,
            "minItems": 4,
            "title": "Bounds",
            "type": "array"
          },
          "bounds_wgs84": {
            "anyOf": [
              {
                "items": {
                  "type": "number"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Bounds Wgs84"
          },
          "grid_north_offset_deg": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Grid North Offset Deg"
          },
          "window_anchor_strategy": {
            "default": "initial_ignition",
            "title": "Window Anchor Strategy",
            "type": "string"
          },
          "anchor_x": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Anchor X"
          },
          "anchor_y": {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Anchor Y"
          }
        },
        "required": [
          "transform",
          "bounds"
        ],
        "title": "Spatial",
        "type": "object"
      }
    },
    "required": [
      "scenario_id",
      "incident_id",
      "data_origin",
      "forecast_issue_time_utc",
      "has_fire",
      "spatial"
    ],
    "additionalProperties": false
  }
}
```

### Checkpoint

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Checkpoint",
  "type": "object",
  "properties": {
    "checkpoint_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "step_index": {
      "type": "integer"
    },
    "status": {
      "enum": [
        "initialized",
        "running",
        "paused",
        "stopped",
        "failed",
        "completed"
      ]
    }
  },
  "required": [
    "checkpoint_id",
    "session_id",
    "step_index",
    "status"
  ],
  "additionalProperties": false
}
```

### Compare

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Compare",
  "type": "object",
  "properties": {
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "scenario_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "release": {
      "type": "string"
    },
    "policy": {
      "type": "string"
    },
    "physics": {
      "type": "string"
    },
    "react_model": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "input_origin": {
      "type": "string"
    },
    "data_origin": {
      "type": "string"
    },
    "metrics": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
      "properties": {
        "horizon_steps": {
          "minimum": 0,
          "title": "Horizon Steps",
          "type": "integer"
        },
        "horizon_hours": {
          "minimum": 0.0,
          "title": "Horizon Hours",
          "type": "number"
        },
        "baseline_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Baseline Burned Cells",
          "type": "integer"
        },
        "baseline_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Baseline Burned Area Km2",
          "type": "number"
        },
        "intervention_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Intervention Burned Cells",
          "type": "integer"
        },
        "intervention_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Intervention Burned Area Km2",
          "type": "number"
        },
        "burned_area_avoided_km2": {
          "title": "Burned Area Avoided Km2",
          "type": "number"
        },
        "burned_area_avoided_pct": {
          "title": "Burned Area Avoided Pct",
          "type": "number"
        },
        "containment_progress_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Containment Progress Pct",
          "type": "number"
        },
        "water_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Water Utilization Pct",
          "type": "number"
        },
        "retardant_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Retardant Utilization Pct",
          "type": "number"
        },
        "line_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Line Utilization Pct",
          "type": "number"
        },
        "resource_exhausted": {
          "default": false,
          "title": "Resource Exhausted",
          "type": "boolean"
        }
      },
      "required": [
        "horizon_steps",
        "horizon_hours",
        "baseline_burned_cells",
        "baseline_burned_area_km2",
        "intervention_burned_cells",
        "intervention_burned_area_km2",
        "burned_area_avoided_km2",
        "burned_area_avoided_pct",
        "containment_progress_pct",
        "water_utilization_pct",
        "retardant_utilization_pct",
        "line_utilization_pct"
      ],
      "title": "ContainComparisonMetrics",
      "type": "object"
    },
    "treated": {
      "type": "object",
      "properties": {
        "policy": {
          "type": "string"
        },
        "contain_min": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "steps": {
          "type": "number"
        },
        "burned_km2": {
          "type": "number"
        },
        "new_km2": {
          "type": "number"
        },
        "contained": {
          "type": "number"
        },
        "escape": {
          "type": "number"
        },
        "asset_km2": {
          "type": "number"
        },
        "water_l": {
          "type": "number"
        },
        "retardant_l": {
          "type": "number"
        },
        "line_m": {
          "type": "number"
        },
        "travel_km": {
          "type": "number"
        },
        "utilisation": {
          "type": "number"
        },
        "tasks": {
          "type": "number"
        },
        "completion": {
          "type": "number"
        },
        "refills": {
          "type": "number"
        },
        "refill_demand": {
          "type": "number"
        },
        "aborts": {
          "type": "number"
        },
        "violations": {
          "type": "number"
        },
        "unreachable": {
          "type": "number"
        },
        "fallbacks": {
          "type": "number"
        },
        "reroutes": {
          "type": "number"
        },
        "withdrawal_used": {
          "type": "number"
        },
        "budget_used": {
          "type": "number"
        },
        "planner_s": {
          "type": "number"
        },
        "total_s": {
          "type": "number"
        }
      },
      "required": [
        "policy",
        "contain_min",
        "steps",
        "burned_km2",
        "new_km2",
        "contained",
        "escape",
        "asset_km2",
        "water_l",
        "retardant_l",
        "line_m",
        "travel_km",
        "utilisation",
        "tasks",
        "completion",
        "refills",
        "refill_demand",
        "aborts",
        "violations",
        "unreachable",
        "fallbacks",
        "reroutes",
        "withdrawal_used",
        "budget_used",
        "planner_s",
        "total_s"
      ],
      "additionalProperties": false
    },
    "baseline": {
      "type": "object",
      "properties": {
        "policy": {
          "type": "string"
        },
        "contain_min": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "steps": {
          "type": "number"
        },
        "burned_km2": {
          "type": "number"
        },
        "new_km2": {
          "type": "number"
        },
        "contained": {
          "type": "number"
        },
        "escape": {
          "type": "number"
        },
        "asset_km2": {
          "type": "number"
        },
        "water_l": {
          "type": "number"
        },
        "retardant_l": {
          "type": "number"
        },
        "line_m": {
          "type": "number"
        },
        "travel_km": {
          "type": "number"
        },
        "utilisation": {
          "type": "number"
        },
        "tasks": {
          "type": "number"
        },
        "completion": {
          "type": "number"
        },
        "refills": {
          "type": "number"
        },
        "refill_demand": {
          "type": "number"
        },
        "aborts": {
          "type": "number"
        },
        "violations": {
          "type": "number"
        },
        "unreachable": {
          "type": "number"
        },
        "fallbacks": {
          "type": "number"
        },
        "reroutes": {
          "type": "number"
        },
        "withdrawal_used": {
          "type": "number"
        },
        "budget_used": {
          "type": "number"
        },
        "planner_s": {
          "type": "number"
        },
        "total_s": {
          "type": "number"
        }
      },
      "required": [
        "policy",
        "contain_min",
        "steps",
        "burned_km2",
        "new_km2",
        "contained",
        "escape",
        "asset_km2",
        "water_l",
        "retardant_l",
        "line_m",
        "travel_km",
        "utilisation",
        "tasks",
        "completion",
        "refills",
        "refill_demand",
        "aborts",
        "violations",
        "unreachable",
        "fallbacks",
        "reroutes",
        "withdrawal_used",
        "budget_used",
        "planner_s",
        "total_s"
      ],
      "additionalProperties": false
    },
    "disclaimer": {
      "type": "string"
    }
  },
  "required": [
    "session_id",
    "scenario_id",
    "release",
    "policy",
    "physics",
    "react_model",
    "input_origin",
    "data_origin",
    "metrics",
    "treated",
    "baseline",
    "disclaimer"
  ],
  "additionalProperties": false
}
```

### Contain

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ContainOptimizationResponse",
  "$defs": {
    "AgentState": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
      "properties": {
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "name": {
          "title": "Name",
          "type": "string"
        },
        "status": {
          "$ref": "#/$defs/AgentStatus"
        },
        "row": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Row",
          "type": "number"
        },
        "col": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Col",
          "type": "number"
        },
        "lon": {
          "anyOf": [
            {
              "maximum": 180.0,
              "minimum": -180.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lon"
        },
        "lat": {
          "anyOf": [
            {
              "maximum": 90.0,
              "minimum": -90.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lat"
        },
        "speed_cells_per_step": {
          "minimum": 0.0,
          "title": "Speed Cells Per Step",
          "type": "number"
        },
        "capacity_water_l": {
          "minimum": 0.0,
          "title": "Capacity Water L",
          "type": "number"
        },
        "remaining_water_l": {
          "minimum": 0.0,
          "title": "Remaining Water L",
          "type": "number"
        },
        "capacity_retardant_l": {
          "minimum": 0.0,
          "title": "Capacity Retardant L",
          "type": "number"
        },
        "remaining_retardant_l": {
          "minimum": 0.0,
          "title": "Remaining Retardant L",
          "type": "number"
        },
        "capacity_line_cells": {
          "minimum": 0,
          "title": "Capacity Line Cells",
          "type": "integer"
        },
        "remaining_line_cells": {
          "minimum": 0,
          "title": "Remaining Line Cells",
          "type": "integer"
        },
        "cooldown_remaining_min": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Cooldown Remaining Min",
          "type": "number"
        },
        "task_progress": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Task Progress",
          "type": "number"
        },
        "active_task": {
          "anyOf": [
            {
              "$ref": "#/$defs/ContainTask"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "planned_route": {
          "description": "Sequence of (row, col) grid waypoints.",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "title": "Planned Route",
          "type": "array"
        },
        "planned_route_wgs84": {
          "anyOf": [
            {
              "items": {
                "maxItems": 2,
                "minItems": 2,
                "prefixItems": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "number"
                  }
                ],
                "type": "array"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Sequence of [lon, lat] WGS84 waypoints.",
          "title": "Planned Route Wgs84"
        },
        "is_provisional": {
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "required": [
        "agent_id",
        "agent_type",
        "name",
        "status",
        "row",
        "col",
        "speed_cells_per_step",
        "capacity_water_l",
        "remaining_water_l",
        "capacity_retardant_l",
        "remaining_retardant_l",
        "capacity_line_cells",
        "remaining_line_cells"
      ],
      "title": "AgentState",
      "type": "object"
    },
    "AgentStatus": {
      "description": "[PROVISIONAL] Phase 4 agent operational states.",
      "enum": [
        "idle",
        "dispatched",
        "en_route",
        "working",
        "refilling",
        "cooldown",
        "exhausted",
        "out_of_service"
      ],
      "title": "AgentStatus",
      "type": "string"
    },
    "AgentType": {
      "description": "[PROVISIONAL] Phase 4 firefighting agent types.",
      "enum": [
        "hand_crew",
        "engine",
        "air_tanker",
        "helicopter",
        "dozer"
      ],
      "title": "AgentType",
      "type": "string"
    },
    "ContainComparisonMetrics": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
      "properties": {
        "horizon_steps": {
          "minimum": 0,
          "title": "Horizon Steps",
          "type": "integer"
        },
        "horizon_hours": {
          "minimum": 0.0,
          "title": "Horizon Hours",
          "type": "number"
        },
        "baseline_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Baseline Burned Cells",
          "type": "integer"
        },
        "baseline_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Baseline Burned Area Km2",
          "type": "number"
        },
        "intervention_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Intervention Burned Cells",
          "type": "integer"
        },
        "intervention_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Intervention Burned Area Km2",
          "type": "number"
        },
        "burned_area_avoided_km2": {
          "title": "Burned Area Avoided Km2",
          "type": "number"
        },
        "burned_area_avoided_pct": {
          "title": "Burned Area Avoided Pct",
          "type": "number"
        },
        "containment_progress_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Containment Progress Pct",
          "type": "number"
        },
        "water_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Water Utilization Pct",
          "type": "number"
        },
        "retardant_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Retardant Utilization Pct",
          "type": "number"
        },
        "line_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Line Utilization Pct",
          "type": "number"
        },
        "resource_exhausted": {
          "default": false,
          "title": "Resource Exhausted",
          "type": "boolean"
        }
      },
      "required": [
        "horizon_steps",
        "horizon_hours",
        "baseline_burned_cells",
        "baseline_burned_area_km2",
        "intervention_burned_cells",
        "intervention_burned_area_km2",
        "burned_area_avoided_km2",
        "burned_area_avoided_pct",
        "containment_progress_pct",
        "water_utilization_pct",
        "retardant_utilization_pct",
        "line_utilization_pct"
      ],
      "title": "ContainComparisonMetrics",
      "type": "object"
    },
    "ContainConstraintViolation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Reports infeasible assignments or resource shortfalls.",
      "properties": {
        "code": {
          "title": "Code",
          "type": "string"
        },
        "severity": {
          "enum": [
            "warning",
            "error"
          ],
          "title": "Severity",
          "type": "string"
        },
        "message": {
          "title": "Message",
          "type": "string"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "task_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Task Id"
        },
        "shortfall_amount": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Amount"
        },
        "shortfall_unit": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Unit"
        }
      },
      "required": [
        "code",
        "severity",
        "message"
      ],
      "title": "ContainConstraintViolation",
      "type": "object"
    },
    "ContainTask": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Assigned tactical task for a firefighting agent.",
      "properties": {
        "task_id": {
          "title": "Task Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "task_type": {
          "$ref": "#/$defs/ContainTaskType"
        },
        "status": {
          "$ref": "#/$defs/ContainTaskStatus"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "assigned_step": {
          "minimum": 0,
          "title": "Assigned Step",
          "type": "integer"
        },
        "estimated_duration_min": {
          "minimum": 0.0,
          "title": "Estimated Duration Min",
          "type": "number"
        },
        "progress": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Progress",
          "type": "number"
        },
        "priority": {
          "maximum": 5,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        },
        "rationale": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Rationale"
        }
      },
      "required": [
        "task_id",
        "agent_id",
        "task_type",
        "status",
        "assigned_step",
        "estimated_duration_min",
        "progress",
        "priority"
      ],
      "title": "ContainTask",
      "type": "object"
    },
    "ContainTaskStatus": {
      "enum": [
        "pending",
        "in_progress",
        "completed",
        "aborted",
        "infeasible"
      ],
      "title": "ContainTaskStatus",
      "type": "string"
    },
    "ContainTaskType": {
      "description": "[PROVISIONAL] Phase 4 tactical task types.",
      "enum": [
        "build_control_line",
        "drop_retardant",
        "drop_water",
        "patrol_hold",
        "refill",
        "reposition"
      ],
      "title": "ContainTaskType",
      "type": "string"
    },
    "GeoJsonFeature": {
      "additionalProperties": false,
      "properties": {
        "type": {
          "const": "Feature",
          "default": "Feature",
          "title": "Type",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "geometry": {
          "additionalProperties": true,
          "title": "Geometry",
          "type": "object"
        },
        "properties": {
          "type": "object",
          "additionalProperties": true,
          "title": "Properties"
        }
      },
      "required": [
        "geometry"
      ],
      "title": "GeoJsonFeature",
      "type": "object"
    },
    "GeoJsonFeatureCollection": {
      "additionalProperties": false,
      "description": "RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat]).",
      "properties": {
        "type": {
          "const": "FeatureCollection",
          "default": "FeatureCollection",
          "title": "Type",
          "type": "string"
        },
        "crs_standard": {
          "const": "EPSG:4326",
          "default": "EPSG:4326",
          "title": "Crs Standard",
          "type": "string"
        },
        "source_crs": {
          "default": "EPSG:5070",
          "title": "Source Crs",
          "type": "string"
        },
        "features": {
          "items": {
            "$ref": "#/$defs/GeoJsonFeature"
          },
          "title": "Features",
          "type": "array"
        }
      },
      "required": [
        "features"
      ],
      "title": "GeoJsonFeatureCollection",
      "type": "object"
    },
    "InterventionActionType": {
      "description": "Mirrors fireline.react.interventions.InterventionActionType.\n\nNOTE: 'burnout' currently raises NotImplementedError in WildfireSimEnv.",
      "enum": [
        "control_line",
        "retardant",
        "water",
        "burnout"
      ],
      "title": "InterventionActionType",
      "type": "string"
    },
    "InterventionRecordModel": {
      "additionalProperties": false,
      "description": "[IMPLEMENTED] Mirrors fireline.react.interventions.InterventionRecord.",
      "properties": {
        "step_index": {
          "minimum": 0,
          "title": "Step Index",
          "type": "integer"
        },
        "timestamp_utc": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Timestamp Utc"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "rows": {
          "items": {
            "type": "integer"
          },
          "title": "Rows",
          "type": "array"
        },
        "cols": {
          "items": {
            "type": "integer"
          },
          "title": "Cols",
          "type": "array"
        },
        "strength": {
          "minimum": 0.0,
          "title": "Strength",
          "type": "number"
        },
        "cells_modified": {
          "minimum": 0,
          "title": "Cells Modified",
          "type": "integer"
        }
      },
      "required": [
        "step_index",
        "action_type",
        "rows",
        "cols",
        "strength",
        "cells_modified"
      ],
      "title": "InterventionRecordModel",
      "type": "object"
    },
    "ModelAvailability": {
      "enum": [
        "available",
        "limited",
        "unavailable",
        "provisional"
      ],
      "title": "ModelAvailability",
      "type": "string"
    },
    "ResourceAllocationRecommendation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Suggested Phase 4 resource dispatch assignment.",
      "properties": {
        "recommendation_id": {
          "title": "Recommendation Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "start_step": {
          "minimum": 0,
          "title": "Start Step",
          "type": "integer"
        },
        "estimated_cost_water_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Water L",
          "type": "number"
        },
        "estimated_cost_retardant_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Retardant L",
          "type": "number"
        },
        "estimated_area_saved_km2": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Estimated Area Saved Km2"
        },
        "confidence": {
          "anyOf": [
            {
              "maximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Confidence"
        },
        "rationale": {
          "title": "Rationale",
          "type": "string"
        }
      },
      "required": [
        "recommendation_id",
        "agent_id",
        "agent_type",
        "action_type",
        "target_cells",
        "start_step",
        "rationale"
      ],
      "title": "ResourceAllocationRecommendation",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "description": "Offline CONTAIN scenario responses, including v1 synthetic fixtures",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "plan_id": {
      "title": "Plan Id",
      "type": "string"
    },
    "scenario_id": {
      "title": "Scenario Id",
      "type": "string"
    },
    "session_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Session Id"
    },
    "data_origin": {
      "enum": [
        "provisional_synthetic",
        "simulated"
      ]
    },
    "is_provisional": {
      "const": true,
      "default": true,
      "title": "Is Provisional",
      "type": "boolean"
    },
    "model_availability": {
      "$ref": "#/$defs/ModelAvailability",
      "default": "provisional"
    },
    "status": {
      "enum": [
        "feasible",
        "partial_feasible",
        "infeasible",
        "resource_exhausted"
      ],
      "title": "Status",
      "type": "string"
    },
    "agents": {
      "items": {
        "$ref": "#/$defs/AgentState"
      },
      "title": "Agents",
      "type": "array"
    },
    "recommendations": {
      "items": {
        "$ref": "#/$defs/ResourceAllocationRecommendation"
      },
      "title": "Recommendations",
      "type": "array"
    },
    "interventions_planned": {
      "items": {
        "$ref": "#/$defs/InterventionRecordModel"
      },
      "title": "Interventions Planned",
      "type": "array"
    },
    "metrics": {
      "$ref": "#/$defs/ContainComparisonMetrics"
    },
    "constraint_violations": {
      "items": {
        "$ref": "#/$defs/ContainConstraintViolation"
      },
      "title": "Constraint Violations",
      "type": "array"
    },
    "agents_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "routes_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "interventions_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "disclaimer": {
      "default": "PROVISIONAL PHASE 4 CONTRACT: All CONTAIN recommendations, agents, and metrics in v1.0.0 fixtures are synthetic placeholders. Phase 4 CONTAIN algorithms are not implemented.",
      "title": "Disclaimer",
      "type": "string"
    }
  },
  "required": [
    "plan_id",
    "scenario_id",
    "status",
    "agents",
    "recommendations",
    "interventions_planned",
    "metrics"
  ],
  "type": "object"
}
```

### Create

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Create",
  "$defs": {
    "Resources": {
      "additionalProperties": false,
      "properties": {
        "max_hand_crews": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Hand Crews",
          "type": "integer"
        },
        "max_dozers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Dozers",
          "type": "integer"
        },
        "max_engines": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Engines",
          "type": "integer"
        },
        "max_helicopters": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Helicopters",
          "type": "integer"
        },
        "max_air_tankers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Air Tankers",
          "type": "integer"
        },
        "total_water_liters": {
          "default": 12600,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Water Liters",
          "type": "number"
        },
        "total_retardant_liters": {
          "default": 8000,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Retardant Liters",
          "type": "number"
        },
        "max_control_line_cells": {
          "default": 28,
          "maximum": 4096,
          "minimum": 0,
          "title": "Max Control Line Cells",
          "type": "integer"
        },
        "is_provisional": {
          "const": true,
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "title": "Resources",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    },
    "model_id": {
      "anyOf": [
        {
          "enum": [
            "anisotropic_ca",
            "isotropic_ca",
            "rothermel_travel_time"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Model Id"
    },
    "mode": {
      "default": "contain_simulation",
      "enum": [
        "contain_simulation",
        "physics_only",
        "baseline",
        "simulation"
      ],
      "title": "Mode",
      "type": "string"
    },
    "max_steps": {
      "default": 72,
      "maximum": 288,
      "minimum": 1,
      "title": "Max Steps",
      "type": "integer"
    },
    "playback_speed": {
      "default": 1,
      "maximum": 60,
      "minimum": 0.25,
      "title": "Playback Speed",
      "type": "number"
    },
    "weather_mode": {
      "const": "issue_persistence",
      "default": "issue_persistence",
      "title": "Weather Mode",
      "type": "string"
    },
    "seed": {
      "default": 2026,
      "maximum": 4294967295,
      "minimum": 0,
      "title": "Seed",
      "type": "integer"
    },
    "stochastic_sigma": {
      "default": 0,
      "maximum": 1,
      "minimum": 0,
      "title": "Stochastic Sigma",
      "type": "number"
    },
    "n_substeps": {
      "default": 1,
      "maximum": 12,
      "minimum": 1,
      "title": "N Substeps",
      "type": "integer"
    },
    "burn_duration_min": {
      "const": 120.0,
      "default": 120.0,
      "title": "Burn Duration Min",
      "type": "number"
    },
    "resources": {
      "anyOf": [
        {
          "$ref": "#/$defs/Resources"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "bases": {
      "anyOf": [
        {
          "additionalProperties": {
            "items": {
              "items": {
                "exclusiveMaximum": 64,
                "minimum": 0,
                "type": "integer"
              },
              "maxItems": 2,
              "minItems": 2,
              "type": "array"
            },
            "type": "array"
          },
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Bases"
    },
    "policy": {
      "anyOf": [
        {
          "enum": [
            "both",
            "rolling",
            "greedy",
            "static",
            "hungarian",
            "milp",
            "physics_only",
            "nearest",
            "none",
            "top64",
            "sequence",
            "linked",
            "wide",
            "timed",
            "line",
            "portfolio",
            "constrained"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Policy"
    },
    "react_model": {
      "anyOf": [
        {
          "enum": [
            "logistic+guided_net",
            "phase5_v2",
            "adaptive",
            "fusion",
            "direct_cal",
            "joint",
            "history",
            "single",
            "native_rank",
            "native_fixed",
            "native_open",
            "context_rank",
            "context_fixed",
            "context_open",
            "augment_rank",
            "augment_fixed",
            "augment_open"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "React Model"
    }
  },
  "required": [
    "scenario_id"
  ],
  "type": "object"
}
```

### Delta

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Delta",
  "type": "object",
  "properties": {
    "step_index": {
      "type": "integer"
    },
    "simulation_time_min": {
      "type": "number"
    },
    "simulation_timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "burned_cells": {
      "type": "integer"
    },
    "burning_cells": {
      "type": "integer"
    },
    "burned_area_km2": {
      "type": "number"
    },
    "changed_cells": {
      "type": "array",
      "items": {
        "type": "array",
        "prefixItems": [
          {
            "type": "integer",
            "minimum": 0,
            "maximum": 63
          },
          {
            "type": "integer",
            "minimum": 0,
            "maximum": 63
          },
          {
            "enum": [
              0,
              1,
              2,
              3,
              4
            ]
          },
          {
            "anyOf": [
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ]
          }
        ],
        "minItems": 4,
        "maxItems": 4
      }
    },
    "active_front_cells_rc": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "integer",
          "minimum": 0,
          "maximum": 63
        },
        "minItems": 2,
        "maxItems": 2
      }
    },
    "boundary_crossed": {
      "type": "boolean"
    }
  },
  "required": [
    "step_index",
    "simulation_time_min",
    "simulation_timestamp_utc",
    "burned_cells",
    "burning_cells",
    "burned_area_km2",
    "changed_cells",
    "active_front_cells_rc",
    "boundary_crossed"
  ],
  "additionalProperties": false
}
```

### Discard

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Discard",
  "type": "object",
  "properties": {
    "checkpoint_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    }
  },
  "required": [
    "checkpoint_id"
  ],
  "additionalProperties": false
}
```

### Environment

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Environment",
  "$defs": {
    "Context": {
      "additionalProperties": false,
      "properties": {
        "detections": {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Detections",
          "type": "array"
        },
        "line": {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Line",
          "type": "array"
        },
        "timestamps": {
          "items": {
            "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
            "type": "string"
          },
          "maxItems": 7,
          "minItems": 7,
          "title": "Timestamps",
          "type": "array"
        },
        "temperature_c": {
          "items": {
            "exclusiveMaximum": 80,
            "exclusiveMinimum": -100,
            "type": "number"
          },
          "maxItems": 7,
          "minItems": 7,
          "title": "Temperature C",
          "type": "array"
        },
        "dewpoint_c": {
          "items": {
            "exclusiveMaximum": 80,
            "exclusiveMinimum": -100,
            "type": "number"
          },
          "maxItems": 7,
          "minItems": 7,
          "title": "Dewpoint C",
          "type": "array"
        }
      },
      "required": [
        "detections",
        "line",
        "timestamps",
        "temperature_c",
        "dewpoint_c"
      ],
      "title": "Context",
      "type": "object"
    },
    "Spatial": {
      "additionalProperties": false,
      "properties": {
        "crs": {
          "const": "EPSG:5070",
          "default": "EPSG:5070",
          "title": "Crs",
          "type": "string"
        },
        "height": {
          "const": 64,
          "default": 64,
          "title": "Height",
          "type": "integer"
        },
        "width": {
          "const": 64,
          "default": 64,
          "title": "Width",
          "type": "integer"
        },
        "resolution_m": {
          "const": 100.0,
          "default": 100.0,
          "title": "Resolution M",
          "type": "number"
        },
        "transform": {
          "description": "North-up affine [100,0,left,0,-100,top] in metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 6,
          "minItems": 6,
          "title": "Transform",
          "type": "array"
        },
        "bounds": {
          "description": "West, south, east, north in projected metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 4,
          "minItems": 4,
          "title": "Bounds",
          "type": "array"
        },
        "bounds_wgs84": {
          "anyOf": [
            {
              "items": {
                "type": "number"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Bounds Wgs84"
        },
        "grid_north_offset_deg": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Grid North Offset Deg"
        },
        "window_anchor_strategy": {
          "default": "initial_ignition",
          "title": "Window Anchor Strategy",
          "type": "string"
        },
        "anchor_x": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor X"
        },
        "anchor_y": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor Y"
        }
      },
      "required": [
        "transform",
        "bounds"
      ],
      "title": "Spatial",
      "type": "object"
    },
    "Weather": {
      "additionalProperties": false,
      "properties": {
        "timestamp_utc": {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "title": "Timestamp Utc",
          "type": "string"
        },
        "temporal_origin": {
          "default": "observed_native",
          "enum": [
            "observed_native",
            "synthetic",
            "forecast",
            "historical_observation"
          ],
          "title": "Temporal Origin",
          "type": "string"
        },
        "wind_convention": {
          "const": "meteorological_from_true_north_deg",
          "default": "meteorological_from_true_north_deg",
          "title": "Wind Convention",
          "type": "string"
        },
        "wind_speed_ms": {
          "items": {
            "items": {
              "maximum": 60,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Wind Speed Ms",
          "type": "array"
        },
        "wind_dir_from_deg": {
          "items": {
            "items": {
              "maximum": 360,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Wind Dir From Deg",
          "type": "array"
        },
        "dead_fm_1h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 1H Pct",
          "type": "array"
        },
        "dead_fm_10h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 10H Pct",
          "type": "array"
        },
        "dead_fm_100h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 100H Pct",
          "type": "array"
        },
        "live_herb_fm_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Live Herb Fm Pct",
          "type": "array"
        },
        "live_woody_fm_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Live Woody Fm Pct",
          "type": "array"
        },
        "temperature_c": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "exclusiveMaximum": 80,
                      "exclusiveMinimum": -100,
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Temperature C"
        },
        "precipitation_24h_mm": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "maximum": 5000,
                      "minimum": 0,
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Precipitation 24H Mm"
        },
        "dewpoint_c": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Dewpoint C"
        },
        "surface_pressure_hpa": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Surface Pressure Hpa"
        },
        "valid_mask": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "type": "boolean"
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Valid Mask"
        }
      },
      "required": [
        "timestamp_utc",
        "wind_speed_ms",
        "wind_dir_from_deg",
        "dead_fm_1h_pct",
        "dead_fm_10h_pct",
        "dead_fm_100h_pct",
        "live_herb_fm_pct",
        "live_woody_fm_pct"
      ],
      "title": "Weather",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "contract_version": {
      "default": "1.1.0",
      "enum": [
        "1.0.0",
        "1.1.0"
      ],
      "title": "Contract Version",
      "type": "string"
    },
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    },
    "incident_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Incident Id",
      "type": "string"
    },
    "source_dataset": {
      "title": "Source Dataset",
      "type": "string"
    },
    "data_origin": {
      "enum": [
        "synthetic_mock",
        "provisional_synthetic",
        "historical_observation"
      ],
      "title": "Data Origin",
      "type": "string"
    },
    "year": {
      "title": "Year",
      "type": "integer"
    },
    "region": {
      "title": "Region",
      "type": "string"
    },
    "split": {
      "enum": [
        "train",
        "val",
        "mock",
        "development"
      ],
      "title": "Split",
      "type": "string"
    },
    "forecast_issue_time_utc": {
      "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
      "title": "Forecast Issue Time Utc",
      "type": "string"
    },
    "spatial": {
      "$ref": "#/$defs/Spatial"
    },
    "time_step_minutes": {
      "const": 10,
      "default": 10,
      "title": "Time Step Minutes",
      "type": "integer"
    },
    "weather_issue_index": {
      "default": 0,
      "minimum": 0,
      "title": "Weather Issue Index",
      "type": "integer"
    },
    "weather_sequence": {
      "items": {
        "$ref": "#/$defs/Weather"
      },
      "maxItems": 48,
      "minItems": 1,
      "title": "Weather Sequence",
      "type": "array"
    },
    "elevation_m": {
      "items": {
        "items": {
          "anyOf": [
            {
              "maximum": 9000,
              "minimum": -500,
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "maxItems": 64,
        "minItems": 64,
        "type": "array"
      },
      "maxItems": 64,
      "minItems": 64,
      "title": "Elevation M",
      "type": "array"
    },
    "slope_deg": {
      "items": {
        "items": {
          "anyOf": [
            {
              "exclusiveMaximum": 90,
              "minimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "maxItems": 64,
        "minItems": 64,
        "type": "array"
      },
      "maxItems": 64,
      "minItems": 64,
      "title": "Slope Deg",
      "type": "array"
    },
    "aspect_deg": {
      "items": {
        "items": {
          "anyOf": [
            {
              "maximum": 360,
              "minimum": -1,
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "maxItems": 64,
        "minItems": 64,
        "type": "array"
      },
      "maxItems": 64,
      "minItems": 64,
      "title": "Aspect Deg",
      "type": "array"
    },
    "canopy_cover_pct": {
      "anyOf": [
        {
          "items": {
            "items": {
              "anyOf": [
                {
                  "maximum": 100,
                  "minimum": 0,
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Canopy Cover Pct"
    },
    "fuel_model_40": {
      "items": {
        "items": {
          "anyOf": [
            {
              "maximum": 255,
              "minimum": 0,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ]
        },
        "maxItems": 64,
        "minItems": 64,
        "type": "array"
      },
      "maxItems": 64,
      "minItems": 64,
      "title": "Fuel Model 40",
      "type": "array"
    },
    "valid_domain_mask": {
      "items": {
        "items": {
          "type": "boolean"
        },
        "maxItems": 64,
        "minItems": 64,
        "type": "array"
      },
      "maxItems": 64,
      "minItems": 64,
      "title": "Valid Domain Mask",
      "type": "array"
    },
    "initial_fire_mask": {
      "anyOf": [
        {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Initial Fire Mask"
    },
    "initial_frp_w_m2": {
      "anyOf": [
        {
          "items": {
            "items": {
              "anyOf": [
                {
                  "maximum": 10000000.0,
                  "minimum": 0,
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Initial Frp W M2"
    },
    "roads_mask": {
      "anyOf": [
        {
          "items": {
            "items": {
              "anyOf": [
                {
                  "type": "integer"
                },
                {
                  "type": "null"
                }
              ]
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Roads Mask"
    },
    "water_sources_mask": {
      "anyOf": [
        {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Water Sources Mask"
    },
    "blocked_mask": {
      "anyOf": [
        {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Blocked Mask"
    },
    "asset_weights": {
      "anyOf": [
        {
          "items": {
            "items": {
              "maximum": 100000.0,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Asset Weights"
    },
    "context": {
      "anyOf": [
        {
          "$ref": "#/$defs/Context"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "notes": {
      "default": [],
      "items": {
        "type": "string"
      },
      "title": "Notes",
      "type": "array"
    },
    "observation_mode": {
      "default": "operational_forecast",
      "title": "Observation Mode",
      "type": "string"
    },
    "initialization_mode": {
      "default": "earliest_observed_pixel",
      "title": "Initialization Mode",
      "type": "string"
    },
    "burnable_mask": {
      "anyOf": [
        {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Burnable Mask"
    },
    "fuel_model_13": {
      "anyOf": [
        {
          "items": {
            "items": {
              "anyOf": [
                {
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Fuel Model 13"
    },
    "existing_veg_type": {
      "anyOf": [
        {
          "items": {
            "items": {
              "anyOf": [
                {
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Existing Veg Type"
    },
    "layer_provenance": {
      "additionalProperties": true,
      "default": {},
      "title": "Layer Provenance",
      "type": "object"
    },
    "domain_integrity": {
      "anyOf": [
        {
          "additionalProperties": true,
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Domain Integrity"
    },
    "water_sources_geojson": {
      "anyOf": [
        {
          "additionalProperties": true,
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Water Sources Geojson"
    }
  },
  "required": [
    "scenario_id",
    "incident_id",
    "source_dataset",
    "data_origin",
    "year",
    "region",
    "split",
    "forecast_issue_time_utc",
    "spatial",
    "weather_sequence",
    "elevation_m",
    "slope_deg",
    "aspect_deg",
    "fuel_model_40",
    "valid_domain_mask"
  ],
  "type": "object"
}
```

### Error

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Error",
  "type": "object",
  "properties": {
    "error": {
      "type": "object",
      "properties": {
        "code": {
          "type": "string"
        },
        "message": {
          "type": "string"
        },
        "field": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ]
        },
        "details": {
          "type": "object"
        }
      },
      "required": [
        "code",
        "message",
        "field",
        "details"
      ],
      "additionalProperties": false
    },
    "request_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    }
  },
  "required": [
    "error",
    "request_id",
    "timestamp_utc",
    "contract_version"
  ],
  "additionalProperties": false
}
```

### Forecast

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Forecast",
  "$defs": {
    "Hourly": {
      "additionalProperties": false,
      "properties": {
        "initialized": {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "title": "Initialized",
          "type": "string"
        },
        "available": {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "title": "Available",
          "type": "string"
        },
        "source": {
          "minLength": 1,
          "title": "Source",
          "type": "string"
        },
        "states": {
          "items": {
            "$ref": "#/$defs/Weather"
          },
          "maxItems": 48,
          "minItems": 12,
          "title": "States",
          "type": "array"
        }
      },
      "required": [
        "initialized",
        "available",
        "source",
        "states"
      ],
      "title": "Hourly",
      "type": "object"
    },
    "Weather": {
      "additionalProperties": false,
      "properties": {
        "timestamp_utc": {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "title": "Timestamp Utc",
          "type": "string"
        },
        "temporal_origin": {
          "default": "observed_native",
          "enum": [
            "observed_native",
            "synthetic",
            "forecast",
            "historical_observation"
          ],
          "title": "Temporal Origin",
          "type": "string"
        },
        "wind_convention": {
          "const": "meteorological_from_true_north_deg",
          "default": "meteorological_from_true_north_deg",
          "title": "Wind Convention",
          "type": "string"
        },
        "wind_speed_ms": {
          "items": {
            "items": {
              "maximum": 60,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Wind Speed Ms",
          "type": "array"
        },
        "wind_dir_from_deg": {
          "items": {
            "items": {
              "maximum": 360,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Wind Dir From Deg",
          "type": "array"
        },
        "dead_fm_1h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 1H Pct",
          "type": "array"
        },
        "dead_fm_10h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 10H Pct",
          "type": "array"
        },
        "dead_fm_100h_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Dead Fm 100H Pct",
          "type": "array"
        },
        "live_herb_fm_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Live Herb Fm Pct",
          "type": "array"
        },
        "live_woody_fm_pct": {
          "items": {
            "items": {
              "maximum": 500,
              "minimum": 0,
              "type": "number"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "title": "Live Woody Fm Pct",
          "type": "array"
        },
        "temperature_c": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "exclusiveMaximum": 80,
                      "exclusiveMinimum": -100,
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Temperature C"
        },
        "precipitation_24h_mm": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "maximum": 5000,
                      "minimum": 0,
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Precipitation 24H Mm"
        },
        "dewpoint_c": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Dewpoint C"
        },
        "surface_pressure_hpa": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "anyOf": [
                    {
                      "type": "number"
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Surface Pressure Hpa"
        },
        "valid_mask": {
          "anyOf": [
            {
              "items": {
                "items": {
                  "type": "boolean"
                },
                "maxItems": 64,
                "minItems": 64,
                "type": "array"
              },
              "maxItems": 64,
              "minItems": 64,
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Valid Mask"
        }
      },
      "required": [
        "timestamp_utc",
        "wind_speed_ms",
        "wind_dir_from_deg",
        "dead_fm_1h_pct",
        "dead_fm_10h_pct",
        "dead_fm_100h_pct",
        "live_herb_fm_pct",
        "live_woody_fm_pct"
      ],
      "title": "Weather",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    },
    "issue_time_utc": {
      "anyOf": [
        {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Issue Time Utc"
    },
    "max_horizon_hours": {
      "default": 48,
      "enum": [
        12,
        24,
        36,
        48
      ],
      "title": "Max Horizon Hours",
      "type": "integer"
    },
    "model_id": {
      "anyOf": [
        {
          "enum": [
            "logistic+guided_net",
            "phase5_v2",
            "adaptive",
            "fusion",
            "direct_cal",
            "joint",
            "history",
            "single",
            "native_rank",
            "native_fixed",
            "native_open",
            "context_rank",
            "context_fixed",
            "context_open",
            "augment_rank",
            "augment_fixed",
            "augment_open"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Model Id"
    },
    "include_physics_arrival": {
      "default": false,
      "title": "Include Physics Arrival",
      "type": "boolean"
    },
    "include_geojson_perimeters": {
      "default": false,
      "title": "Include Geojson Perimeters",
      "type": "boolean"
    },
    "previous": {
      "anyOf": [
        {
          "items": {
            "items": {
              "type": "boolean"
            },
            "maxItems": 64,
            "minItems": 64,
            "type": "array"
          },
          "maxItems": 64,
          "minItems": 64,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Previous"
    },
    "previous_at": {
      "anyOf": [
        {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Previous At"
    },
    "hourly": {
      "anyOf": [
        {
          "$ref": "#/$defs/Hourly"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    }
  },
  "required": [
    "scenario_id"
  ],
  "type": "object"
}
```

### ForecastLayers

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ForecastLayers",
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "type": {
        "const": "FeatureCollection"
      },
      "crs_standard": {
        "const": "EPSG:4326"
      },
      "source_crs": {
        "const": "EPSG:5070"
      },
      "features": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "type": {
              "const": "Feature"
            },
            "id": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ]
            },
            "properties": {
              "type": "object"
            },
            "geometry": {
              "type": "object",
              "properties": {
                "type": {
                  "enum": [
                    "Polygon",
                    "MultiPolygon",
                    "LineString",
                    "Point"
                  ]
                },
                "coordinates": {
                  "type": "array"
                }
              },
              "required": [
                "type",
                "coordinates"
              ],
              "additionalProperties": false
            }
          },
          "required": [
            "type",
            "id",
            "properties",
            "geometry"
          ],
          "additionalProperties": false
        }
      }
    },
    "required": [
      "type",
      "crs_standard",
      "source_crs",
      "features"
    ],
    "additionalProperties": false
  }
}
```

### ForecastResult

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ReactForecastResponse",
  "$defs": {
    "DataOrigin": {
      "description": "Explicit provenance tag separating real model outputs from synthetic mock data.",
      "enum": [
        "historical_observation",
        "model_generated",
        "simulation_generated",
        "hybrid_forecast",
        "synthetic_mock",
        "provisional_synthetic"
      ],
      "title": "DataOrigin",
      "type": "string"
    },
    "ForecastHorizonHours": {
      "description": "Supported AI REACT forecast horizons (hours). Distinct from 10-min physics steps.",
      "enum": [
        12,
        24,
        36,
        48
      ],
      "title": "ForecastHorizonHours",
      "type": "integer"
    },
    "GeoJsonFeature": {
      "additionalProperties": false,
      "properties": {
        "type": {
          "const": "Feature",
          "default": "Feature",
          "title": "Type",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "geometry": {
          "additionalProperties": true,
          "title": "Geometry",
          "type": "object"
        },
        "properties": {
          "type": "object",
          "additionalProperties": true,
          "title": "Properties"
        }
      },
      "required": [
        "geometry"
      ],
      "title": "GeoJsonFeature",
      "type": "object"
    },
    "GeoJsonFeatureCollection": {
      "additionalProperties": false,
      "description": "RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat]).",
      "properties": {
        "type": {
          "const": "FeatureCollection",
          "default": "FeatureCollection",
          "title": "Type",
          "type": "string"
        },
        "crs_standard": {
          "const": "EPSG:4326",
          "default": "EPSG:4326",
          "title": "Crs Standard",
          "type": "string"
        },
        "source_crs": {
          "default": "EPSG:5070",
          "title": "Source Crs",
          "type": "string"
        },
        "features": {
          "items": {
            "$ref": "#/$defs/GeoJsonFeature"
          },
          "title": "Features",
          "type": "array"
        }
      },
      "required": [
        "features"
      ],
      "title": "GeoJsonFeatureCollection",
      "type": "object"
    },
    "ModelAvailability": {
      "enum": [
        "available",
        "limited",
        "unavailable",
        "provisional"
      ],
      "title": "ModelAvailability",
      "type": "string"
    },
    "ReactHorizonForecast": {
      "additionalProperties": false,
      "description": "Prediction slice at one supported AI forecast horizon (12, 24, 36, or 48 h).",
      "properties": {
        "horizon_hours": {
          "$ref": "#/$defs/ForecastHorizonHours"
        },
        "equivalent_sim_steps_10min": {
          "description": "horizon_hours * 6 (clarifies relation to 10-minute physics steps).",
          "title": "Equivalent Sim Steps 10Min",
          "type": "integer"
        },
        "target_time_utc": {
          "title": "Target Time Utc",
          "type": "string"
        },
        "growth_probability": {
          "description": "Incident-level probability of new burn growth by horizon.",
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Growth Probability",
          "type": "number"
        },
        "growth_gate_threshold": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Growth Gate Threshold",
          "type": "number"
        },
        "growth_gate_open": {
          "title": "Growth Gate Open",
          "type": "boolean"
        },
        "spatial_probability_threshold": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Spatial Probability Threshold",
          "type": "number"
        },
        "new_burn_probability": {
          "description": "Per-cell calibrated probability of newly burned status [0,1]; 0 on initial fire.",
          "items": {
            "items": {
              "anyOf": [
                {
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "type": "array"
          },
          "title": "New Burn Probability",
          "type": "array"
        },
        "new_burn_mask": {
          "description": "History-safe binary newly burned mask gated by growth_gate_open.",
          "items": {
            "items": {
              "type": "boolean"
            },
            "type": "array"
          },
          "title": "New Burn Mask",
          "type": "array"
        },
        "cumulative_mask": {
          "description": "Cumulative fire mask = initial_fire_mask OR new_burn_mask (monotonically non-decreasing).",
          "items": {
            "items": {
              "type": "boolean"
            },
            "type": "array"
          },
          "title": "Cumulative Mask",
          "type": "array"
        },
        "uncertainty_entropy_bits": {
          "description": "Per-cell binary Shannon entropy H(p) in bits [0, 1].",
          "items": {
            "items": {
              "anyOf": [
                {
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "type": "array"
          },
          "title": "Uncertainty Entropy Bits",
          "type": "array"
        },
        "new_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "New Burned Cells",
          "type": "integer"
        },
        "new_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "New Burned Area Km2",
          "type": "number"
        },
        "cumulative_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Cumulative Burned Cells",
          "type": "integer"
        },
        "cumulative_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Cumulative Burned Area Km2",
          "type": "number"
        },
        "mean_uncertainty_bits": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Mean Uncertainty Bits",
          "type": "number"
        },
        "max_uncertainty_bits": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Max Uncertainty Bits",
          "type": "number"
        },
        "perimeter_geojson": {
          "anyOf": [
            {
              "$ref": "#/$defs/GeoJsonFeatureCollection"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "horizon_hours",
        "equivalent_sim_steps_10min",
        "target_time_utc",
        "growth_probability",
        "growth_gate_threshold",
        "growth_gate_open",
        "spatial_probability_threshold",
        "new_burn_probability",
        "new_burn_mask",
        "cumulative_mask",
        "uncertainty_entropy_bits",
        "new_burned_cells",
        "new_burned_area_km2",
        "cumulative_burned_cells",
        "cumulative_burned_area_km2",
        "mean_uncertainty_bits",
        "max_uncertainty_bits"
      ],
      "title": "ReactHorizonForecast",
      "type": "object"
    },
    "SpatialMetadataModel": {
      "additionalProperties": false,
      "description": "[IMPLEMENTED] Mirrors fireline.data.schema.SpatialMetadata.",
      "properties": {
        "crs": {
          "default": "EPSG:5070",
          "title": "Crs",
          "type": "string"
        },
        "height": {
          "default": 64,
          "title": "Height",
          "type": "integer"
        },
        "width": {
          "default": 64,
          "title": "Width",
          "type": "integer"
        },
        "resolution_m": {
          "default": 100.0,
          "title": "Resolution M",
          "type": "number"
        },
        "transform": {
          "description": "Rasterio north-up affine coefficients (a, b, c, d, e, f). Row-major origin (c, f) is top-left corner; pixel center (r, c) = (x0 + (col + 0.5)*a, y0 + (row + 0.5)*e).",
          "maxItems": 6,
          "minItems": 6,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Transform",
          "type": "array"
        },
        "bounds": {
          "description": "Projected CRS bounds (left, bottom, right, top) in meters.",
          "maxItems": 4,
          "minItems": 4,
          "prefixItems": [
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            },
            {
              "type": "number"
            }
          ],
          "title": "Bounds",
          "type": "array"
        },
        "bounds_wgs84": {
          "anyOf": [
            {
              "maxItems": 4,
              "minItems": 4,
              "prefixItems": [
                {
                  "type": "number"
                },
                {
                  "type": "number"
                },
                {
                  "type": "number"
                },
                {
                  "type": "number"
                }
              ],
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "[DERIVED] Approximate WGS84 bounding box (min_lon, min_lat, max_lon, max_lat).",
          "title": "Bounds Wgs84"
        },
        "grid_north_offset_deg": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "[DERIVED] Clockwise rotation from projected +y axis to true north (deg).",
          "title": "Grid North Offset Deg"
        },
        "window_anchor_strategy": {
          "default": "initial_ignition",
          "title": "Window Anchor Strategy",
          "type": "string"
        },
        "anchor_x": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor X"
        },
        "anchor_y": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor Y"
        }
      },
      "required": [
        "transform",
        "bounds"
      ],
      "title": "SpatialMetadataModel",
      "type": "object"
    },
    "WeatherMode": {
      "description": "How weather forcing is supplied over a forecast or simulation rollout.",
      "enum": [
        "issue_persistence",
        "hourly_series",
        "hourly_replay_oracle"
      ],
      "title": "WeatherMode",
      "type": "string"
    }
  },
  "additionalProperties": false,
  "description": "Complete REACT forecast response aligned with fireline.predictive.forecast.Prediction.",
  "properties": {
    "contract_version": {
      "default": "1.0.0",
      "title": "Contract Version",
      "type": "string"
    },
    "scenario_id": {
      "title": "Scenario Id",
      "type": "string"
    },
    "data_origin": {
      "$ref": "#/$defs/DataOrigin"
    },
    "model_id": {
      "default": "logistic+guided_net",
      "title": "Model Id",
      "type": "string"
    },
    "model_version": {
      "default": "phase3_v1",
      "title": "Model Version",
      "type": "string"
    },
    "model_availability": {
      "$ref": "#/$defs/ModelAvailability",
      "default": "available"
    },
    "weather_mode": {
      "$ref": "#/$defs/WeatherMode",
      "default": "issue_persistence"
    },
    "issue_time_utc": {
      "title": "Issue Time Utc",
      "type": "string"
    },
    "spatial": {
      "$ref": "#/$defs/SpatialMetadataModel"
    },
    "supported_horizons_h": {
      "items": {
        "$ref": "#/$defs/ForecastHorizonHours"
      },
      "title": "Supported Horizons H",
      "type": "array"
    },
    "physics_time_step_minutes": {
      "default": 10,
      "title": "Physics Time Step Minutes",
      "type": "integer"
    },
    "initial_fire_mask": {
      "items": {
        "items": {
          "type": "boolean"
        },
        "type": "array"
      },
      "title": "Initial Fire Mask",
      "type": "array"
    },
    "initial_burned_cells": {
      "maximum": 4096,
      "minimum": 0,
      "title": "Initial Burned Cells",
      "type": "integer"
    },
    "initial_burned_area_km2": {
      "maximum": 40.96,
      "minimum": 0.0,
      "title": "Initial Burned Area Km2",
      "type": "number"
    },
    "horizons": {
      "items": {
        "$ref": "#/$defs/ReactHorizonForecast"
      },
      "title": "Horizons",
      "type": "array"
    },
    "physics_arrival_time_min": {
      "anyOf": [
        {
          "additionalProperties": {
            "items": {
              "items": {
                "anyOf": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "type": "array"
            },
            "type": "array"
          },
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional per-engine arrival time in minutes from issue time (null represents unreached / numpy +inf). Keys e.g. 'isotropic_ca', 'anisotropic_ca', 'rothermel_travel_time'.",
      "title": "Physics Arrival Time Min"
    },
    "inference_latency_ms": {
      "anyOf": [
        {
          "minimum": 0.0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Inference Latency Ms"
    },
    "notes": {
      "items": {
        "type": "string"
      },
      "title": "Notes",
      "type": "array"
    },
    "limitations": {
      "items": {
        "type": "string"
      },
      "title": "Limitations",
      "type": "array"
    }
  },
  "required": [
    "scenario_id",
    "data_origin",
    "issue_time_utc",
    "spatial",
    "supported_horizons_h",
    "initial_fire_mask",
    "initial_burned_cells",
    "initial_burned_area_km2",
    "horizons"
  ],
  "type": "object"
}
```

### Frame

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Frame",
  "type": "object",
  "properties": {
    "event_id": {
      "type": "string"
    },
    "event_type": {
      "const": "fire.state_updated"
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "seq": {
      "type": "integer"
    },
    "wall_clock_utc": {
      "type": "string",
      "format": "date-time"
    },
    "simulation_time_min": {
      "type": "number"
    },
    "simulation_timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "playback_speed": {
      "type": "number"
    },
    "data_origin": {
      "type": "string"
    },
    "is_provisional": {
      "type": "boolean"
    },
    "payload": {
      "oneOf": [
        {
          "type": "object",
          "properties": {
            "update_mode": {
              "const": "full"
            },
            "snapshot": {
              "type": "object",
              "properties": {
                "step_index": {
                  "type": "integer"
                },
                "simulation_time_min": {
                  "type": "number"
                },
                "simulation_timestamp_utc": {
                  "type": "string",
                  "format": "date-time"
                },
                "burned_cells": {
                  "type": "integer"
                },
                "burning_cells": {
                  "type": "integer"
                },
                "burned_area_km2": {
                  "type": "number"
                },
                "state_grid": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "enum": [
                        0,
                        1,
                        2,
                        3,
                        4
                      ]
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "arrival_time_min": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "anyOf": [
                        {
                          "type": "number"
                        },
                        {
                          "type": "null"
                        }
                      ]
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "burned_mask": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "boolean"
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "active_front_mask": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "boolean"
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "firebreak_mask": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "boolean"
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "retardant_damping": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "number"
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "water_moisture_bonus_pct": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "number"
                    },
                    "minItems": 64,
                    "maxItems": 64
                  },
                  "minItems": 64,
                  "maxItems": 64
                },
                "active_front_cells": {
                  "type": "integer"
                },
                "boundary_crossed": {
                  "type": "boolean"
                },
                "boundary_contact_steps": {
                  "type": "integer"
                }
              },
              "required": [
                "step_index",
                "simulation_time_min",
                "simulation_timestamp_utc",
                "burned_cells",
                "burning_cells",
                "burned_area_km2",
                "state_grid",
                "arrival_time_min",
                "burned_mask",
                "active_front_mask",
                "firebreak_mask",
                "retardant_damping",
                "water_moisture_bonus_pct",
                "active_front_cells",
                "boundary_crossed",
                "boundary_contact_steps"
              ],
              "additionalProperties": false
            }
          },
          "required": [
            "update_mode",
            "snapshot"
          ],
          "additionalProperties": false
        },
        {
          "type": "object",
          "properties": {
            "update_mode": {
              "const": "delta"
            },
            "delta": {
              "type": "object",
              "properties": {
                "step_index": {
                  "type": "integer"
                },
                "simulation_time_min": {
                  "type": "number"
                },
                "simulation_timestamp_utc": {
                  "type": "string",
                  "format": "date-time"
                },
                "burned_cells": {
                  "type": "integer"
                },
                "burning_cells": {
                  "type": "integer"
                },
                "burned_area_km2": {
                  "type": "number"
                },
                "changed_cells": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "prefixItems": [
                      {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 63
                      },
                      {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 63
                      },
                      {
                        "enum": [
                          0,
                          1,
                          2,
                          3,
                          4
                        ]
                      },
                      {
                        "anyOf": [
                          {
                            "type": "number"
                          },
                          {
                            "type": "null"
                          }
                        ]
                      }
                    ],
                    "minItems": 4,
                    "maxItems": 4
                  }
                },
                "active_front_cells_rc": {
                  "type": "array",
                  "items": {
                    "type": "array",
                    "items": {
                      "type": "integer",
                      "minimum": 0,
                      "maximum": 63
                    },
                    "minItems": 2,
                    "maxItems": 2
                  }
                },
                "boundary_crossed": {
                  "type": "boolean"
                }
              },
              "required": [
                "step_index",
                "simulation_time_min",
                "simulation_timestamp_utc",
                "burned_cells",
                "burning_cells",
                "burned_area_km2",
                "changed_cells",
                "active_front_cells_rc",
                "boundary_crossed"
              ],
              "additionalProperties": false
            }
          },
          "required": [
            "update_mode",
            "delta"
          ],
          "additionalProperties": false
        }
      ]
    }
  },
  "required": [
    "event_id",
    "event_type",
    "session_id",
    "seq",
    "wall_clock_utc",
    "simulation_time_min",
    "simulation_timestamp_utc",
    "playback_speed",
    "data_origin",
    "is_provisional",
    "payload"
  ],
  "additionalProperties": false
}
```

### Health

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Health",
  "type": "object",
  "properties": {
    "status": {
      "type": "string"
    },
    "service": {
      "type": "string"
    },
    "is_mock": {
      "type": "boolean"
    },
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "models_loaded": {
      "type": "boolean"
    },
    "warnings": {
      "type": "array",
      "items": {
        "type": "string"
      }
    }
  },
  "required": [
    "status",
    "service",
    "is_mock",
    "contract_version",
    "timestamp_utc",
    "models_loaded",
    "warnings"
  ],
  "additionalProperties": false
}
```

### History

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "History",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "scenario_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "data_origin": {
      "const": "simulation_generated"
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "time_step_minutes": {
      "const": 10
    },
    "total_steps": {
      "type": "integer"
    },
    "points": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "step_index": {
            "type": "integer"
          },
          "simulation_time_min": {
            "type": "number"
          },
          "simulation_timestamp_utc": {
            "type": "string",
            "format": "date-time"
          },
          "burned_cells": {
            "type": "integer"
          },
          "burning_cells": {
            "type": "integer"
          },
          "burned_area_km2": {
            "type": "number"
          },
          "active_front_cells": {
            "type": "integer"
          },
          "interventions_at_step": {
            "type": "integer"
          },
          "delta": {
            "anyOf": [
              {
                "type": "object",
                "properties": {
                  "step_index": {
                    "type": "integer"
                  },
                  "simulation_time_min": {
                    "type": "number"
                  },
                  "simulation_timestamp_utc": {
                    "type": "string",
                    "format": "date-time"
                  },
                  "burned_cells": {
                    "type": "integer"
                  },
                  "burning_cells": {
                    "type": "integer"
                  },
                  "burned_area_km2": {
                    "type": "number"
                  },
                  "changed_cells": {
                    "type": "array",
                    "items": {
                      "type": "array",
                      "prefixItems": [
                        {
                          "type": "integer",
                          "minimum": 0,
                          "maximum": 63
                        },
                        {
                          "type": "integer",
                          "minimum": 0,
                          "maximum": 63
                        },
                        {
                          "enum": [
                            0,
                            1,
                            2,
                            3,
                            4
                          ]
                        },
                        {
                          "anyOf": [
                            {
                              "type": "number"
                            },
                            {
                              "type": "null"
                            }
                          ]
                        }
                      ],
                      "minItems": 4,
                      "maxItems": 4
                    }
                  },
                  "active_front_cells_rc": {
                    "type": "array",
                    "items": {
                      "type": "array",
                      "items": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 63
                      },
                      "minItems": 2,
                      "maxItems": 2
                    }
                  },
                  "boundary_crossed": {
                    "type": "boolean"
                  }
                },
                "required": [
                  "step_index",
                  "simulation_time_min",
                  "simulation_timestamp_utc",
                  "burned_cells",
                  "burning_cells",
                  "burned_area_km2",
                  "changed_cells",
                  "active_front_cells_rc",
                  "boundary_crossed"
                ],
                "additionalProperties": false
              },
              {
                "type": "null"
              }
            ]
          }
        },
        "required": [
          "step_index",
          "simulation_time_min",
          "simulation_timestamp_utc",
          "burned_cells",
          "burning_cells",
          "burned_area_km2",
          "active_front_cells",
          "interventions_at_step",
          "delta"
        ],
        "additionalProperties": false
      }
    }
  },
  "required": [
    "contract_version",
    "scenario_id",
    "data_origin",
    "session_id",
    "time_step_minutes",
    "total_steps",
    "points"
  ],
  "additionalProperties": false
}
```

### Intervention

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Intervention",
  "additionalProperties": false,
  "properties": {
    "action_type": {
      "enum": [
        "control_line",
        "water",
        "retardant",
        "burnout",
        "refill",
        "reposition"
      ],
      "title": "Action Type",
      "type": "string"
    },
    "rows": {
      "items": {
        "exclusiveMaximum": 64,
        "minimum": 0,
        "type": "integer"
      },
      "maxItems": 4096,
      "minItems": 1,
      "title": "Rows",
      "type": "array"
    },
    "cols": {
      "items": {
        "exclusiveMaximum": 64,
        "minimum": 0,
        "type": "integer"
      },
      "maxItems": 4096,
      "minItems": 1,
      "title": "Cols",
      "type": "array"
    },
    "strength": {
      "anyOf": [
        {
          "exclusiveMinimum": 0,
          "maximum": 150,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Strength"
    },
    "agent_id": {
      "anyOf": [
        {
          "pattern": "^[A-Za-z0-9_-]{1,100}$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Agent Id"
    }
  },
  "required": [
    "action_type",
    "rows",
    "cols"
  ],
  "type": "object"
}
```

### InterventionResult

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "InterventionResult",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "step_index": {
      "type": "integer"
    },
    "action_type": {
      "type": "string"
    },
    "cells_requested": {
      "type": "integer"
    },
    "cells_modified": {
      "type": "integer"
    },
    "effective_strength": {
      "type": "number"
    },
    "data_origin": {
      "type": "string"
    },
    "message": {
      "type": "string"
    }
  },
  "required": [
    "contract_version",
    "session_id",
    "step_index",
    "action_type",
    "cells_requested",
    "cells_modified",
    "effective_strength",
    "data_origin",
    "message"
  ],
  "additionalProperties": false
}
```

### Inventory

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Inventory",
  "type": "object",
  "properties": {
    "config": {
      "anyOf": [
        {
          "additionalProperties": false,
          "properties": {
            "max_hand_crews": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Hand Crews",
              "type": "integer"
            },
            "max_dozers": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Dozers",
              "type": "integer"
            },
            "max_engines": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Engines",
              "type": "integer"
            },
            "max_helicopters": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Helicopters",
              "type": "integer"
            },
            "max_air_tankers": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Air Tankers",
              "type": "integer"
            },
            "total_water_liters": {
              "default": 12600,
              "maximum": 100000000.0,
              "minimum": 0,
              "multipleOf": 1,
              "title": "Total Water Liters",
              "type": "number"
            },
            "total_retardant_liters": {
              "default": 8000,
              "maximum": 100000000.0,
              "minimum": 0,
              "multipleOf": 1,
              "title": "Total Retardant Liters",
              "type": "number"
            },
            "max_control_line_cells": {
              "default": 28,
              "maximum": 4096,
              "minimum": 0,
              "title": "Max Control Line Cells",
              "type": "integer"
            },
            "is_provisional": {
              "const": true,
              "default": true,
              "title": "Is Provisional",
              "type": "boolean"
            }
          },
          "title": "Resources",
          "type": "object"
        },
        {
          "type": "null"
        }
      ]
    },
    "remaining_depot": {
      "type": "object",
      "properties": {
        "water": {
          "type": "integer"
        },
        "control_line": {
          "type": "integer"
        },
        "retardant": {
          "type": "integer"
        }
      },
      "required": [
        "water",
        "control_line",
        "retardant"
      ],
      "additionalProperties": false
    },
    "task_ticks_left": {
      "type": "integer"
    },
    "withdrawal_ticks_left": {
      "type": "object",
      "additionalProperties": {
        "type": "integer"
      }
    },
    "agents": {
      "type": "array",
      "items": {
        "additionalProperties": false,
        "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
        "properties": {
          "agent_id": {
            "title": "Agent Id",
            "type": "string"
          },
          "agent_type": {
            "$ref": "#/$defs/AgentType"
          },
          "name": {
            "title": "Name",
            "type": "string"
          },
          "status": {
            "$ref": "#/$defs/AgentStatus"
          },
          "row": {
            "exclusiveMaximum": 64.0,
            "minimum": 0.0,
            "title": "Row",
            "type": "number"
          },
          "col": {
            "exclusiveMaximum": 64.0,
            "minimum": 0.0,
            "title": "Col",
            "type": "number"
          },
          "lon": {
            "anyOf": [
              {
                "maximum": 180.0,
                "minimum": -180.0,
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Lon"
          },
          "lat": {
            "anyOf": [
              {
                "maximum": 90.0,
                "minimum": -90.0,
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Lat"
          },
          "speed_cells_per_step": {
            "minimum": 0.0,
            "title": "Speed Cells Per Step",
            "type": "number"
          },
          "capacity_water_l": {
            "minimum": 0.0,
            "title": "Capacity Water L",
            "type": "number"
          },
          "remaining_water_l": {
            "minimum": 0.0,
            "title": "Remaining Water L",
            "type": "number"
          },
          "capacity_retardant_l": {
            "minimum": 0.0,
            "title": "Capacity Retardant L",
            "type": "number"
          },
          "remaining_retardant_l": {
            "minimum": 0.0,
            "title": "Remaining Retardant L",
            "type": "number"
          },
          "capacity_line_cells": {
            "minimum": 0,
            "title": "Capacity Line Cells",
            "type": "integer"
          },
          "remaining_line_cells": {
            "minimum": 0,
            "title": "Remaining Line Cells",
            "type": "integer"
          },
          "cooldown_remaining_min": {
            "default": 0.0,
            "minimum": 0.0,
            "title": "Cooldown Remaining Min",
            "type": "number"
          },
          "task_progress": {
            "default": 0.0,
            "maximum": 1.0,
            "minimum": 0.0,
            "title": "Task Progress",
            "type": "number"
          },
          "active_task": {
            "anyOf": [
              {
                "$ref": "#/$defs/ContainTask"
              },
              {
                "type": "null"
              }
            ],
            "default": null
          },
          "planned_route": {
            "description": "Sequence of (row, col) grid waypoints.",
            "items": {
              "maxItems": 2,
              "minItems": 2,
              "prefixItems": [
                {
                  "type": "number"
                },
                {
                  "type": "number"
                }
              ],
              "type": "array"
            },
            "title": "Planned Route",
            "type": "array"
          },
          "planned_route_wgs84": {
            "anyOf": [
              {
                "items": {
                  "maxItems": 2,
                  "minItems": 2,
                  "prefixItems": [
                    {
                      "type": "number"
                    },
                    {
                      "type": "number"
                    }
                  ],
                  "type": "array"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "description": "Sequence of [lon, lat] WGS84 waypoints.",
            "title": "Planned Route Wgs84"
          },
          "is_provisional": {
            "default": true,
            "title": "Is Provisional",
            "type": "boolean"
          }
        },
        "required": [
          "agent_id",
          "agent_type",
          "name",
          "status",
          "row",
          "col",
          "speed_cells_per_step",
          "capacity_water_l",
          "remaining_water_l",
          "capacity_retardant_l",
          "remaining_retardant_l",
          "capacity_line_cells",
          "remaining_line_cells"
        ],
        "title": "AgentState",
        "type": "object"
      }
    }
  },
  "required": [
    "config",
    "remaining_depot",
    "task_ticks_left",
    "withdrawal_ticks_left",
    "agents"
  ],
  "additionalProperties": false,
  "$defs": {
    "AgentState": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
      "properties": {
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "name": {
          "title": "Name",
          "type": "string"
        },
        "status": {
          "$ref": "#/$defs/AgentStatus"
        },
        "row": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Row",
          "type": "number"
        },
        "col": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Col",
          "type": "number"
        },
        "lon": {
          "anyOf": [
            {
              "maximum": 180.0,
              "minimum": -180.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lon"
        },
        "lat": {
          "anyOf": [
            {
              "maximum": 90.0,
              "minimum": -90.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lat"
        },
        "speed_cells_per_step": {
          "minimum": 0.0,
          "title": "Speed Cells Per Step",
          "type": "number"
        },
        "capacity_water_l": {
          "minimum": 0.0,
          "title": "Capacity Water L",
          "type": "number"
        },
        "remaining_water_l": {
          "minimum": 0.0,
          "title": "Remaining Water L",
          "type": "number"
        },
        "capacity_retardant_l": {
          "minimum": 0.0,
          "title": "Capacity Retardant L",
          "type": "number"
        },
        "remaining_retardant_l": {
          "minimum": 0.0,
          "title": "Remaining Retardant L",
          "type": "number"
        },
        "capacity_line_cells": {
          "minimum": 0,
          "title": "Capacity Line Cells",
          "type": "integer"
        },
        "remaining_line_cells": {
          "minimum": 0,
          "title": "Remaining Line Cells",
          "type": "integer"
        },
        "cooldown_remaining_min": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Cooldown Remaining Min",
          "type": "number"
        },
        "task_progress": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Task Progress",
          "type": "number"
        },
        "active_task": {
          "anyOf": [
            {
              "$ref": "#/$defs/ContainTask"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "planned_route": {
          "description": "Sequence of (row, col) grid waypoints.",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "title": "Planned Route",
          "type": "array"
        },
        "planned_route_wgs84": {
          "anyOf": [
            {
              "items": {
                "maxItems": 2,
                "minItems": 2,
                "prefixItems": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "number"
                  }
                ],
                "type": "array"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Sequence of [lon, lat] WGS84 waypoints.",
          "title": "Planned Route Wgs84"
        },
        "is_provisional": {
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "required": [
        "agent_id",
        "agent_type",
        "name",
        "status",
        "row",
        "col",
        "speed_cells_per_step",
        "capacity_water_l",
        "remaining_water_l",
        "capacity_retardant_l",
        "remaining_retardant_l",
        "capacity_line_cells",
        "remaining_line_cells"
      ],
      "title": "AgentState",
      "type": "object"
    },
    "AgentStatus": {
      "description": "[PROVISIONAL] Phase 4 agent operational states.",
      "enum": [
        "idle",
        "dispatched",
        "en_route",
        "working",
        "refilling",
        "cooldown",
        "exhausted",
        "out_of_service"
      ],
      "title": "AgentStatus",
      "type": "string"
    },
    "AgentType": {
      "description": "[PROVISIONAL] Phase 4 firefighting agent types.",
      "enum": [
        "hand_crew",
        "engine",
        "air_tanker",
        "helicopter",
        "dozer"
      ],
      "title": "AgentType",
      "type": "string"
    },
    "ContainComparisonMetrics": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
      "properties": {
        "horizon_steps": {
          "minimum": 0,
          "title": "Horizon Steps",
          "type": "integer"
        },
        "horizon_hours": {
          "minimum": 0.0,
          "title": "Horizon Hours",
          "type": "number"
        },
        "baseline_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Baseline Burned Cells",
          "type": "integer"
        },
        "baseline_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Baseline Burned Area Km2",
          "type": "number"
        },
        "intervention_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Intervention Burned Cells",
          "type": "integer"
        },
        "intervention_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Intervention Burned Area Km2",
          "type": "number"
        },
        "burned_area_avoided_km2": {
          "title": "Burned Area Avoided Km2",
          "type": "number"
        },
        "burned_area_avoided_pct": {
          "title": "Burned Area Avoided Pct",
          "type": "number"
        },
        "containment_progress_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Containment Progress Pct",
          "type": "number"
        },
        "water_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Water Utilization Pct",
          "type": "number"
        },
        "retardant_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Retardant Utilization Pct",
          "type": "number"
        },
        "line_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Line Utilization Pct",
          "type": "number"
        },
        "resource_exhausted": {
          "default": false,
          "title": "Resource Exhausted",
          "type": "boolean"
        }
      },
      "required": [
        "horizon_steps",
        "horizon_hours",
        "baseline_burned_cells",
        "baseline_burned_area_km2",
        "intervention_burned_cells",
        "intervention_burned_area_km2",
        "burned_area_avoided_km2",
        "burned_area_avoided_pct",
        "containment_progress_pct",
        "water_utilization_pct",
        "retardant_utilization_pct",
        "line_utilization_pct"
      ],
      "title": "ContainComparisonMetrics",
      "type": "object"
    },
    "ContainConstraintViolation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Reports infeasible assignments or resource shortfalls.",
      "properties": {
        "code": {
          "title": "Code",
          "type": "string"
        },
        "severity": {
          "enum": [
            "warning",
            "error"
          ],
          "title": "Severity",
          "type": "string"
        },
        "message": {
          "title": "Message",
          "type": "string"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "task_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Task Id"
        },
        "shortfall_amount": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Amount"
        },
        "shortfall_unit": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Unit"
        }
      },
      "required": [
        "code",
        "severity",
        "message"
      ],
      "title": "ContainConstraintViolation",
      "type": "object"
    },
    "ContainTask": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Assigned tactical task for a firefighting agent.",
      "properties": {
        "task_id": {
          "title": "Task Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "task_type": {
          "$ref": "#/$defs/ContainTaskType"
        },
        "status": {
          "$ref": "#/$defs/ContainTaskStatus"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "assigned_step": {
          "minimum": 0,
          "title": "Assigned Step",
          "type": "integer"
        },
        "estimated_duration_min": {
          "minimum": 0.0,
          "title": "Estimated Duration Min",
          "type": "number"
        },
        "progress": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Progress",
          "type": "number"
        },
        "priority": {
          "maximum": 5,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        },
        "rationale": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Rationale"
        }
      },
      "required": [
        "task_id",
        "agent_id",
        "task_type",
        "status",
        "assigned_step",
        "estimated_duration_min",
        "progress",
        "priority"
      ],
      "title": "ContainTask",
      "type": "object"
    },
    "ContainTaskStatus": {
      "enum": [
        "pending",
        "in_progress",
        "completed",
        "aborted",
        "infeasible"
      ],
      "title": "ContainTaskStatus",
      "type": "string"
    },
    "ContainTaskType": {
      "description": "[PROVISIONAL] Phase 4 tactical task types.",
      "enum": [
        "build_control_line",
        "drop_retardant",
        "drop_water",
        "patrol_hold",
        "refill",
        "reposition"
      ],
      "title": "ContainTaskType",
      "type": "string"
    },
    "GeoJsonFeature": {
      "additionalProperties": false,
      "properties": {
        "type": {
          "const": "Feature",
          "default": "Feature",
          "title": "Type",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "geometry": {
          "additionalProperties": true,
          "title": "Geometry",
          "type": "object"
        },
        "properties": {
          "type": "object",
          "additionalProperties": true,
          "title": "Properties"
        }
      },
      "required": [
        "geometry"
      ],
      "title": "GeoJsonFeature",
      "type": "object"
    },
    "GeoJsonFeatureCollection": {
      "additionalProperties": false,
      "description": "RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat]).",
      "properties": {
        "type": {
          "const": "FeatureCollection",
          "default": "FeatureCollection",
          "title": "Type",
          "type": "string"
        },
        "crs_standard": {
          "const": "EPSG:4326",
          "default": "EPSG:4326",
          "title": "Crs Standard",
          "type": "string"
        },
        "source_crs": {
          "default": "EPSG:5070",
          "title": "Source Crs",
          "type": "string"
        },
        "features": {
          "items": {
            "$ref": "#/$defs/GeoJsonFeature"
          },
          "title": "Features",
          "type": "array"
        }
      },
      "required": [
        "features"
      ],
      "title": "GeoJsonFeatureCollection",
      "type": "object"
    },
    "InterventionActionType": {
      "description": "Mirrors fireline.react.interventions.InterventionActionType.\n\nNOTE: 'burnout' currently raises NotImplementedError in WildfireSimEnv.",
      "enum": [
        "control_line",
        "retardant",
        "water",
        "burnout"
      ],
      "title": "InterventionActionType",
      "type": "string"
    },
    "InterventionRecordModel": {
      "additionalProperties": false,
      "description": "[IMPLEMENTED] Mirrors fireline.react.interventions.InterventionRecord.",
      "properties": {
        "step_index": {
          "minimum": 0,
          "title": "Step Index",
          "type": "integer"
        },
        "timestamp_utc": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Timestamp Utc"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "rows": {
          "items": {
            "type": "integer"
          },
          "title": "Rows",
          "type": "array"
        },
        "cols": {
          "items": {
            "type": "integer"
          },
          "title": "Cols",
          "type": "array"
        },
        "strength": {
          "minimum": 0.0,
          "title": "Strength",
          "type": "number"
        },
        "cells_modified": {
          "minimum": 0,
          "title": "Cells Modified",
          "type": "integer"
        }
      },
      "required": [
        "step_index",
        "action_type",
        "rows",
        "cols",
        "strength",
        "cells_modified"
      ],
      "title": "InterventionRecordModel",
      "type": "object"
    },
    "ModelAvailability": {
      "enum": [
        "available",
        "limited",
        "unavailable",
        "provisional"
      ],
      "title": "ModelAvailability",
      "type": "string"
    },
    "ResourceAllocationRecommendation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Suggested Phase 4 resource dispatch assignment.",
      "properties": {
        "recommendation_id": {
          "title": "Recommendation Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "start_step": {
          "minimum": 0,
          "title": "Start Step",
          "type": "integer"
        },
        "estimated_cost_water_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Water L",
          "type": "number"
        },
        "estimated_cost_retardant_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Retardant L",
          "type": "number"
        },
        "estimated_area_saved_km2": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Estimated Area Saved Km2"
        },
        "confidence": {
          "anyOf": [
            {
              "maximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Confidence"
        },
        "rationale": {
          "title": "Rationale",
          "type": "string"
        }
      },
      "required": [
        "recommendation_id",
        "agent_id",
        "agent_type",
        "action_type",
        "target_cells",
        "start_step",
        "rationale"
      ],
      "title": "ResourceAllocationRecommendation",
      "type": "object"
    }
  }
}
```

### Layers

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Layers",
  "type": "object",
  "properties": {
    "agents": {
      "type": "object",
      "properties": {
        "type": {
          "const": "FeatureCollection"
        },
        "crs_standard": {
          "const": "EPSG:4326"
        },
        "source_crs": {
          "const": "EPSG:5070"
        },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": {
                "const": "Feature"
              },
              "id": {
                "anyOf": [
                  {
                    "type": "string"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "properties": {
                "type": "object"
              },
              "geometry": {
                "type": "object",
                "properties": {
                  "type": {
                    "enum": [
                      "Polygon",
                      "MultiPolygon",
                      "LineString",
                      "Point"
                    ]
                  },
                  "coordinates": {
                    "type": "array"
                  }
                },
                "required": [
                  "type",
                  "coordinates"
                ],
                "additionalProperties": false
              }
            },
            "required": [
              "type",
              "id",
              "properties",
              "geometry"
            ],
            "additionalProperties": false
          }
        }
      },
      "required": [
        "type",
        "crs_standard",
        "source_crs",
        "features"
      ],
      "additionalProperties": false
    },
    "routes": {
      "type": "object",
      "properties": {
        "type": {
          "const": "FeatureCollection"
        },
        "crs_standard": {
          "const": "EPSG:4326"
        },
        "source_crs": {
          "const": "EPSG:5070"
        },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": {
                "const": "Feature"
              },
              "id": {
                "anyOf": [
                  {
                    "type": "string"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "properties": {
                "type": "object"
              },
              "geometry": {
                "type": "object",
                "properties": {
                  "type": {
                    "enum": [
                      "Polygon",
                      "MultiPolygon",
                      "LineString",
                      "Point"
                    ]
                  },
                  "coordinates": {
                    "type": "array"
                  }
                },
                "required": [
                  "type",
                  "coordinates"
                ],
                "additionalProperties": false
              }
            },
            "required": [
              "type",
              "id",
              "properties",
              "geometry"
            ],
            "additionalProperties": false
          }
        }
      },
      "required": [
        "type",
        "crs_standard",
        "source_crs",
        "features"
      ],
      "additionalProperties": false
    },
    "interventions": {
      "type": "object",
      "properties": {
        "type": {
          "const": "FeatureCollection"
        },
        "crs_standard": {
          "const": "EPSG:4326"
        },
        "source_crs": {
          "const": "EPSG:5070"
        },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": {
                "const": "Feature"
              },
              "id": {
                "anyOf": [
                  {
                    "type": "string"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "properties": {
                "type": "object"
              },
              "geometry": {
                "type": "object",
                "properties": {
                  "type": {
                    "enum": [
                      "Polygon",
                      "MultiPolygon",
                      "LineString",
                      "Point"
                    ]
                  },
                  "coordinates": {
                    "type": "array"
                  }
                },
                "required": [
                  "type",
                  "coordinates"
                ],
                "additionalProperties": false
              }
            },
            "required": [
              "type",
              "id",
              "properties",
              "geometry"
            ],
            "additionalProperties": false
          }
        }
      },
      "required": [
        "type",
        "crs_standard",
        "source_crs",
        "features"
      ],
      "additionalProperties": false
    },
    "treated": {
      "type": "object",
      "properties": {
        "type": {
          "const": "FeatureCollection"
        },
        "crs_standard": {
          "const": "EPSG:4326"
        },
        "source_crs": {
          "const": "EPSG:5070"
        },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": {
                "const": "Feature"
              },
              "id": {
                "anyOf": [
                  {
                    "type": "string"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "properties": {
                "type": "object"
              },
              "geometry": {
                "type": "object",
                "properties": {
                  "type": {
                    "enum": [
                      "Polygon",
                      "MultiPolygon",
                      "LineString",
                      "Point"
                    ]
                  },
                  "coordinates": {
                    "type": "array"
                  }
                },
                "required": [
                  "type",
                  "coordinates"
                ],
                "additionalProperties": false
              }
            },
            "required": [
              "type",
              "id",
              "properties",
              "geometry"
            ],
            "additionalProperties": false
          }
        }
      },
      "required": [
        "type",
        "crs_standard",
        "source_crs",
        "features"
      ],
      "additionalProperties": false
    },
    "baseline": {
      "type": "object",
      "properties": {
        "type": {
          "const": "FeatureCollection"
        },
        "crs_standard": {
          "const": "EPSG:4326"
        },
        "source_crs": {
          "const": "EPSG:5070"
        },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": {
                "const": "Feature"
              },
              "id": {
                "anyOf": [
                  {
                    "type": "string"
                  },
                  {
                    "type": "null"
                  }
                ]
              },
              "properties": {
                "type": "object"
              },
              "geometry": {
                "type": "object",
                "properties": {
                  "type": {
                    "enum": [
                      "Polygon",
                      "MultiPolygon",
                      "LineString",
                      "Point"
                    ]
                  },
                  "coordinates": {
                    "type": "array"
                  }
                },
                "required": [
                  "type",
                  "coordinates"
                ],
                "additionalProperties": false
              }
            },
            "required": [
              "type",
              "id",
              "properties",
              "geometry"
            ],
            "additionalProperties": false
          }
        }
      },
      "required": [
        "type",
        "crs_standard",
        "source_crs",
        "features"
      ],
      "additionalProperties": false
    }
  },
  "required": [
    "agents",
    "routes",
    "interventions",
    "treated",
    "baseline"
  ],
  "additionalProperties": false
}
```

### LegacyContain

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ContainOptimizationResponse",
  "$defs": {
    "AgentState": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
      "properties": {
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "name": {
          "title": "Name",
          "type": "string"
        },
        "status": {
          "$ref": "#/$defs/AgentStatus"
        },
        "row": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Row",
          "type": "number"
        },
        "col": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Col",
          "type": "number"
        },
        "lon": {
          "anyOf": [
            {
              "maximum": 180.0,
              "minimum": -180.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lon"
        },
        "lat": {
          "anyOf": [
            {
              "maximum": 90.0,
              "minimum": -90.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lat"
        },
        "speed_cells_per_step": {
          "minimum": 0.0,
          "title": "Speed Cells Per Step",
          "type": "number"
        },
        "capacity_water_l": {
          "minimum": 0.0,
          "title": "Capacity Water L",
          "type": "number"
        },
        "remaining_water_l": {
          "minimum": 0.0,
          "title": "Remaining Water L",
          "type": "number"
        },
        "capacity_retardant_l": {
          "minimum": 0.0,
          "title": "Capacity Retardant L",
          "type": "number"
        },
        "remaining_retardant_l": {
          "minimum": 0.0,
          "title": "Remaining Retardant L",
          "type": "number"
        },
        "capacity_line_cells": {
          "minimum": 0,
          "title": "Capacity Line Cells",
          "type": "integer"
        },
        "remaining_line_cells": {
          "minimum": 0,
          "title": "Remaining Line Cells",
          "type": "integer"
        },
        "cooldown_remaining_min": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Cooldown Remaining Min",
          "type": "number"
        },
        "task_progress": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Task Progress",
          "type": "number"
        },
        "active_task": {
          "anyOf": [
            {
              "$ref": "#/$defs/ContainTask"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "planned_route": {
          "description": "Sequence of (row, col) grid waypoints.",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "title": "Planned Route",
          "type": "array"
        },
        "planned_route_wgs84": {
          "anyOf": [
            {
              "items": {
                "maxItems": 2,
                "minItems": 2,
                "prefixItems": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "number"
                  }
                ],
                "type": "array"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Sequence of [lon, lat] WGS84 waypoints.",
          "title": "Planned Route Wgs84"
        },
        "is_provisional": {
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "required": [
        "agent_id",
        "agent_type",
        "name",
        "status",
        "row",
        "col",
        "speed_cells_per_step",
        "capacity_water_l",
        "remaining_water_l",
        "capacity_retardant_l",
        "remaining_retardant_l",
        "capacity_line_cells",
        "remaining_line_cells"
      ],
      "title": "AgentState",
      "type": "object"
    },
    "AgentStatus": {
      "description": "[PROVISIONAL] Phase 4 agent operational states.",
      "enum": [
        "idle",
        "dispatched",
        "en_route",
        "working",
        "refilling",
        "cooldown",
        "exhausted",
        "out_of_service"
      ],
      "title": "AgentStatus",
      "type": "string"
    },
    "AgentType": {
      "description": "[PROVISIONAL] Phase 4 firefighting agent types.",
      "enum": [
        "hand_crew",
        "engine",
        "air_tanker",
        "helicopter",
        "dozer"
      ],
      "title": "AgentType",
      "type": "string"
    },
    "ContainComparisonMetrics": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
      "properties": {
        "horizon_steps": {
          "minimum": 0,
          "title": "Horizon Steps",
          "type": "integer"
        },
        "horizon_hours": {
          "minimum": 0.0,
          "title": "Horizon Hours",
          "type": "number"
        },
        "baseline_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Baseline Burned Cells",
          "type": "integer"
        },
        "baseline_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Baseline Burned Area Km2",
          "type": "number"
        },
        "intervention_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Intervention Burned Cells",
          "type": "integer"
        },
        "intervention_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Intervention Burned Area Km2",
          "type": "number"
        },
        "burned_area_avoided_km2": {
          "title": "Burned Area Avoided Km2",
          "type": "number"
        },
        "burned_area_avoided_pct": {
          "title": "Burned Area Avoided Pct",
          "type": "number"
        },
        "containment_progress_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Containment Progress Pct",
          "type": "number"
        },
        "water_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Water Utilization Pct",
          "type": "number"
        },
        "retardant_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Retardant Utilization Pct",
          "type": "number"
        },
        "line_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Line Utilization Pct",
          "type": "number"
        },
        "resource_exhausted": {
          "default": false,
          "title": "Resource Exhausted",
          "type": "boolean"
        }
      },
      "required": [
        "horizon_steps",
        "horizon_hours",
        "baseline_burned_cells",
        "baseline_burned_area_km2",
        "intervention_burned_cells",
        "intervention_burned_area_km2",
        "burned_area_avoided_km2",
        "burned_area_avoided_pct",
        "containment_progress_pct",
        "water_utilization_pct",
        "retardant_utilization_pct",
        "line_utilization_pct"
      ],
      "title": "ContainComparisonMetrics",
      "type": "object"
    },
    "ContainConstraintViolation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Reports infeasible assignments or resource shortfalls.",
      "properties": {
        "code": {
          "title": "Code",
          "type": "string"
        },
        "severity": {
          "enum": [
            "warning",
            "error"
          ],
          "title": "Severity",
          "type": "string"
        },
        "message": {
          "title": "Message",
          "type": "string"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "task_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Task Id"
        },
        "shortfall_amount": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Amount"
        },
        "shortfall_unit": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Unit"
        }
      },
      "required": [
        "code",
        "severity",
        "message"
      ],
      "title": "ContainConstraintViolation",
      "type": "object"
    },
    "ContainTask": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Assigned tactical task for a firefighting agent.",
      "properties": {
        "task_id": {
          "title": "Task Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "task_type": {
          "$ref": "#/$defs/ContainTaskType"
        },
        "status": {
          "$ref": "#/$defs/ContainTaskStatus"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "assigned_step": {
          "minimum": 0,
          "title": "Assigned Step",
          "type": "integer"
        },
        "estimated_duration_min": {
          "minimum": 0.0,
          "title": "Estimated Duration Min",
          "type": "number"
        },
        "progress": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Progress",
          "type": "number"
        },
        "priority": {
          "maximum": 5,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        },
        "rationale": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Rationale"
        }
      },
      "required": [
        "task_id",
        "agent_id",
        "task_type",
        "status",
        "assigned_step",
        "estimated_duration_min",
        "progress",
        "priority"
      ],
      "title": "ContainTask",
      "type": "object"
    },
    "ContainTaskStatus": {
      "enum": [
        "pending",
        "in_progress",
        "completed",
        "aborted",
        "infeasible"
      ],
      "title": "ContainTaskStatus",
      "type": "string"
    },
    "ContainTaskType": {
      "description": "[PROVISIONAL] Phase 4 tactical task types.",
      "enum": [
        "build_control_line",
        "drop_retardant",
        "drop_water",
        "patrol_hold",
        "refill",
        "reposition"
      ],
      "title": "ContainTaskType",
      "type": "string"
    },
    "GeoJsonFeature": {
      "additionalProperties": false,
      "properties": {
        "type": {
          "const": "Feature",
          "default": "Feature",
          "title": "Type",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "geometry": {
          "additionalProperties": true,
          "title": "Geometry",
          "type": "object"
        },
        "properties": {
          "type": "object",
          "additionalProperties": true,
          "title": "Properties"
        }
      },
      "required": [
        "geometry"
      ],
      "title": "GeoJsonFeature",
      "type": "object"
    },
    "GeoJsonFeatureCollection": {
      "additionalProperties": false,
      "description": "RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat]).",
      "properties": {
        "type": {
          "const": "FeatureCollection",
          "default": "FeatureCollection",
          "title": "Type",
          "type": "string"
        },
        "crs_standard": {
          "const": "EPSG:4326",
          "default": "EPSG:4326",
          "title": "Crs Standard",
          "type": "string"
        },
        "source_crs": {
          "default": "EPSG:5070",
          "title": "Source Crs",
          "type": "string"
        },
        "features": {
          "items": {
            "$ref": "#/$defs/GeoJsonFeature"
          },
          "title": "Features",
          "type": "array"
        }
      },
      "required": [
        "features"
      ],
      "title": "GeoJsonFeatureCollection",
      "type": "object"
    },
    "InterventionActionType": {
      "description": "Mirrors fireline.react.interventions.InterventionActionType.\n\nNOTE: 'burnout' currently raises NotImplementedError in WildfireSimEnv.",
      "enum": [
        "control_line",
        "retardant",
        "water",
        "burnout"
      ],
      "title": "InterventionActionType",
      "type": "string"
    },
    "InterventionRecordModel": {
      "additionalProperties": false,
      "description": "[IMPLEMENTED] Mirrors fireline.react.interventions.InterventionRecord.",
      "properties": {
        "step_index": {
          "minimum": 0,
          "title": "Step Index",
          "type": "integer"
        },
        "timestamp_utc": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Timestamp Utc"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "rows": {
          "items": {
            "type": "integer"
          },
          "title": "Rows",
          "type": "array"
        },
        "cols": {
          "items": {
            "type": "integer"
          },
          "title": "Cols",
          "type": "array"
        },
        "strength": {
          "minimum": 0.0,
          "title": "Strength",
          "type": "number"
        },
        "cells_modified": {
          "minimum": 0,
          "title": "Cells Modified",
          "type": "integer"
        }
      },
      "required": [
        "step_index",
        "action_type",
        "rows",
        "cols",
        "strength",
        "cells_modified"
      ],
      "title": "InterventionRecordModel",
      "type": "object"
    },
    "ModelAvailability": {
      "enum": [
        "available",
        "limited",
        "unavailable",
        "provisional"
      ],
      "title": "ModelAvailability",
      "type": "string"
    },
    "ResourceAllocationRecommendation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Suggested Phase 4 resource dispatch assignment.",
      "properties": {
        "recommendation_id": {
          "title": "Recommendation Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "start_step": {
          "minimum": 0,
          "title": "Start Step",
          "type": "integer"
        },
        "estimated_cost_water_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Water L",
          "type": "number"
        },
        "estimated_cost_retardant_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Retardant L",
          "type": "number"
        },
        "estimated_area_saved_km2": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Estimated Area Saved Km2"
        },
        "confidence": {
          "anyOf": [
            {
              "maximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Confidence"
        },
        "rationale": {
          "title": "Rationale",
          "type": "string"
        }
      },
      "required": [
        "recommendation_id",
        "agent_id",
        "agent_type",
        "action_type",
        "target_cells",
        "start_step",
        "rationale"
      ],
      "title": "ResourceAllocationRecommendation",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "description": "[PROVISIONAL] Synthetic Phase 4 CONTAIN contract placeholder.",
  "properties": {
    "contract_version": {
      "default": "1.0.0",
      "title": "Contract Version",
      "type": "string"
    },
    "plan_id": {
      "title": "Plan Id",
      "type": "string"
    },
    "scenario_id": {
      "title": "Scenario Id",
      "type": "string"
    },
    "session_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Session Id"
    },
    "data_origin": {
      "const": "provisional_synthetic",
      "default": "provisional_synthetic",
      "title": "Data Origin",
      "type": "string"
    },
    "is_provisional": {
      "const": true,
      "default": true,
      "title": "Is Provisional",
      "type": "boolean"
    },
    "model_availability": {
      "$ref": "#/$defs/ModelAvailability",
      "default": "provisional"
    },
    "status": {
      "enum": [
        "feasible",
        "partial_feasible",
        "infeasible",
        "resource_exhausted"
      ],
      "title": "Status",
      "type": "string"
    },
    "agents": {
      "items": {
        "$ref": "#/$defs/AgentState"
      },
      "title": "Agents",
      "type": "array"
    },
    "recommendations": {
      "items": {
        "$ref": "#/$defs/ResourceAllocationRecommendation"
      },
      "title": "Recommendations",
      "type": "array"
    },
    "interventions_planned": {
      "items": {
        "$ref": "#/$defs/InterventionRecordModel"
      },
      "title": "Interventions Planned",
      "type": "array"
    },
    "metrics": {
      "$ref": "#/$defs/ContainComparisonMetrics"
    },
    "constraint_violations": {
      "items": {
        "$ref": "#/$defs/ContainConstraintViolation"
      },
      "title": "Constraint Violations",
      "type": "array"
    },
    "agents_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "routes_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "interventions_geojson": {
      "anyOf": [
        {
          "$ref": "#/$defs/GeoJsonFeatureCollection"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "disclaimer": {
      "default": "PROVISIONAL PHASE 4 CONTRACT: All CONTAIN recommendations, agents, and metrics in v1.0.0 fixtures are synthetic placeholders. Phase 4 CONTAIN algorithms are not implemented.",
      "title": "Disclaimer",
      "type": "string"
    }
  },
  "required": [
    "plan_id",
    "scenario_id",
    "status",
    "agents",
    "recommendations",
    "interventions_planned",
    "metrics"
  ],
  "type": "object"
}
```

### Optimize

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Optimize",
  "$defs": {
    "Resources": {
      "additionalProperties": false,
      "properties": {
        "max_hand_crews": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Hand Crews",
          "type": "integer"
        },
        "max_dozers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Dozers",
          "type": "integer"
        },
        "max_engines": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Engines",
          "type": "integer"
        },
        "max_helicopters": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Helicopters",
          "type": "integer"
        },
        "max_air_tankers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Air Tankers",
          "type": "integer"
        },
        "total_water_liters": {
          "default": 12600,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Water Liters",
          "type": "number"
        },
        "total_retardant_liters": {
          "default": 8000,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Retardant Liters",
          "type": "number"
        },
        "max_control_line_cells": {
          "default": 28,
          "maximum": 4096,
          "minimum": 0,
          "title": "Max Control Line Cells",
          "type": "integer"
        },
        "is_provisional": {
          "const": true,
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "title": "Resources",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    },
    "session_id": {
      "anyOf": [
        {
          "pattern": "^[A-Za-z0-9_-]{1,100}$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Session Id"
    },
    "horizon_hours": {
      "default": 12,
      "exclusiveMinimum": 0,
      "maximum": 48,
      "title": "Horizon Hours",
      "type": "number"
    },
    "objective": {
      "const": "minimize_burned_area",
      "default": "minimize_burned_area",
      "title": "Objective",
      "type": "string"
    },
    "resources": {
      "anyOf": [
        {
          "$ref": "#/$defs/Resources"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "use_react_uncertainty": {
      "default": false,
      "title": "Use React Uncertainty",
      "type": "boolean"
    },
    "seed": {
      "default": 2026,
      "maximum": 4294967295,
      "minimum": 0,
      "title": "Seed",
      "type": "integer"
    }
  },
  "required": [
    "scenario_id"
  ],
  "type": "object"
}
```

### Outage

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Outage",
  "additionalProperties": false,
  "properties": {
    "agent_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Agent Id",
      "type": "string"
    }
  },
  "required": [
    "agent_id"
  ],
  "type": "object"
}
```

### Prevent

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Prevent",
  "additionalProperties": false,
  "properties": {
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    },
    "timestamp_utc": {
      "anyOf": [
        {
          "pattern": "^\\d{4}-\\d\\d-\\d\\dT.+(Z|[+-]\\d\\d:\\d\\d)$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Timestamp Utc"
    },
    "include_factors": {
      "default": true,
      "title": "Include Factors",
      "type": "boolean"
    },
    "override_temperature_c": {
      "anyOf": [
        {
          "exclusiveMaximum": 80,
          "exclusiveMinimum": -100,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Override Temperature C"
    },
    "override_precipitation_24h_mm": {
      "anyOf": [
        {
          "maximum": 5000,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Override Precipitation 24H Mm"
    },
    "override_wind_speed_ms": {
      "anyOf": [
        {
          "maximum": 60,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Override Wind Speed Ms"
    },
    "override_dead_fm_1h_pct": {
      "anyOf": [
        {
          "maximum": 500,
          "minimum": 0,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Override Dead Fm 1H Pct"
    }
  },
  "required": [
    "scenario_id"
  ],
  "type": "object"
}
```

### PreventResult

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PreventResult",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "scenario_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "data_origin": {
      "const": "model_generated"
    },
    "model": {
      "const": "within_grid_rank_v1"
    },
    "model_availability": {
      "type": "string"
    },
    "timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "spatial": {
      "additionalProperties": false,
      "properties": {
        "crs": {
          "const": "EPSG:5070",
          "default": "EPSG:5070",
          "title": "Crs",
          "type": "string"
        },
        "height": {
          "const": 64,
          "default": 64,
          "title": "Height",
          "type": "integer"
        },
        "width": {
          "const": 64,
          "default": 64,
          "title": "Width",
          "type": "integer"
        },
        "resolution_m": {
          "const": 100.0,
          "default": 100.0,
          "title": "Resolution M",
          "type": "number"
        },
        "transform": {
          "description": "North-up affine [100,0,left,0,-100,top] in metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 6,
          "minItems": 6,
          "title": "Transform",
          "type": "array"
        },
        "bounds": {
          "description": "West, south, east, north in projected metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 4,
          "minItems": 4,
          "title": "Bounds",
          "type": "array"
        },
        "bounds_wgs84": {
          "anyOf": [
            {
              "items": {
                "type": "number"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Bounds Wgs84"
        },
        "grid_north_offset_deg": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Grid North Offset Deg"
        },
        "window_anchor_strategy": {
          "default": "initial_ignition",
          "title": "Window Anchor Strategy",
          "type": "string"
        },
        "anchor_x": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor X"
        },
        "anchor_y": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor Y"
        }
      },
      "required": [
        "transform",
        "bounds"
      ],
      "title": "Spatial",
      "type": "object"
    },
    "relative_percentile": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "anyOf": [
            {
              "type": "number",
              "minimum": 0,
              "maximum": 100
            },
            {
              "type": "null"
            }
          ]
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "valid_mask": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "boolean"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "sensitivity_points": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "anyOf": [
            {
              "type": "number",
              "minimum": 0,
              "maximum": 100
            },
            {
              "type": "null"
            }
          ]
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "factor_percentiles": {
      "anyOf": [
        {
          "type": "object",
          "properties": {
            "heat": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            },
            "dry_day": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            },
            "wind": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            },
            "slope": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            },
            "dryness": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            },
            "fine_load": {
              "type": "array",
              "items": {
                "type": "array",
                "items": {
                  "anyOf": [
                    {
                      "type": "number",
                      "minimum": 0,
                      "maximum": 100
                    },
                    {
                      "type": "null"
                    }
                  ]
                },
                "minItems": 64,
                "maxItems": 64
              },
              "minItems": 64,
              "maxItems": 64
            }
          },
          "required": [
            "heat",
            "dry_day",
            "wind",
            "slope",
            "dryness",
            "fine_load"
          ],
          "additionalProperties": false
        },
        {
          "type": "null"
        }
      ]
    },
    "risk_class": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "enum": [
            0,
            1,
            2,
            3,
            4,
            5
          ]
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "risk_class_method": {
      "type": "string"
    },
    "risk_class_counts": {
      "type": "object",
      "properties": {
        "invalid": {
          "type": "integer"
        },
        "low": {
          "type": "integer"
        },
        "moderate": {
          "type": "integer"
        },
        "high": {
          "type": "integer"
        },
        "very_high": {
          "type": "integer"
        },
        "extreme": {
          "type": "integer"
        }
      },
      "required": [
        "invalid",
        "low",
        "moderate",
        "high",
        "very_high",
        "extreme"
      ],
      "additionalProperties": false
    },
    "valid_cell_count": {
      "type": "integer"
    },
    "mean_relative_percentile": {
      "type": "number"
    },
    "max_relative_percentile": {
      "type": "number"
    },
    "mean_sensitivity_points": {
      "type": "number"
    },
    "ignition_probability": {
      "type": "null"
    },
    "ignition_probability_availability": {
      "const": "unavailable"
    },
    "ignition_probability_blocker": {
      "type": "string"
    },
    "limitations": {
      "type": "array",
      "items": {
        "type": "string"
      }
    }
  },
  "required": [
    "contract_version",
    "scenario_id",
    "data_origin",
    "model",
    "model_availability",
    "timestamp_utc",
    "spatial",
    "relative_percentile",
    "valid_mask",
    "sensitivity_points",
    "factor_percentiles",
    "risk_class",
    "risk_class_method",
    "risk_class_counts",
    "valid_cell_count",
    "mean_relative_percentile",
    "max_relative_percentile",
    "mean_sensitivity_points",
    "ignition_probability",
    "ignition_probability_availability",
    "ignition_probability_blocker",
    "limitations"
  ],
  "additionalProperties": false
}
```

### Proxy

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Proxy",
  "additionalProperties": false,
  "properties": {
    "model": {
      "default": "logistic",
      "enum": [
        "logistic",
        "lightgbm",
        "xgboost"
      ],
      "title": "Model",
      "type": "string"
    },
    "calibrated": {
      "default": false,
      "title": "Calibrated",
      "type": "boolean"
    },
    "temp_c": {
      "exclusiveMaximum": 80,
      "exclusiveMinimum": -100,
      "title": "Temp C",
      "type": "number"
    },
    "rh_pct": {
      "maximum": 100,
      "minimum": 0,
      "title": "Rh Pct",
      "type": "number"
    },
    "wind_kmh": {
      "maximum": 216,
      "minimum": 0,
      "title": "Wind Kmh",
      "type": "number"
    },
    "rain_mm": {
      "maximum": 5000,
      "minimum": 0,
      "title": "Rain Mm",
      "type": "number"
    },
    "ffmc": {
      "maximum": 101,
      "minimum": 0,
      "title": "Ffmc",
      "type": "number"
    },
    "dmc": {
      "maximum": 5000,
      "minimum": 0,
      "title": "Dmc",
      "type": "number"
    }
  },
  "required": [
    "temp_c",
    "rh_pct",
    "wind_kmh",
    "rain_mm",
    "ffmc",
    "dmc"
  ],
  "type": "object"
}
```

### ProxyResult

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProxyResult",
  "type": "object",
  "properties": {
    "model": {
      "type": "string"
    },
    "model_version": {
      "type": "string"
    },
    "data_origin": {
      "type": "string"
    },
    "score": {
      "type": "number"
    },
    "calibrated": {
      "type": "boolean"
    },
    "is_ignition_probability": {
      "const": false
    },
    "ignition_probability": {
      "type": "null"
    },
    "limitations": {
      "type": "array",
      "items": {
        "type": "string"
      }
    }
  },
  "required": [
    "model",
    "model_version",
    "data_origin",
    "score",
    "calibrated",
    "is_ignition_probability",
    "ignition_probability",
    "limitations"
  ],
  "additionalProperties": false
}
```

### Recorded

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Recorded",
  "$defs": {
    "Daily": {
      "additionalProperties": false,
      "properties": {
        "date": {
          "pattern": "^\\d{4}-\\d\\d-\\d\\d$",
          "title": "Date",
          "type": "string"
        },
        "T2M_MAX": {
          "exclusiveMaximum": 80,
          "exclusiveMinimum": -100,
          "title": "T2M Max",
          "type": "number"
        },
        "RH2M": {
          "maximum": 100,
          "minimum": 0,
          "title": "Rh2M",
          "type": "number"
        },
        "WS10M": {
          "maximum": 60,
          "minimum": 0,
          "title": "Ws10M",
          "type": "number"
        },
        "PRECTOTCORR": {
          "maximum": 5000,
          "minimum": 0,
          "title": "Prectotcorr",
          "type": "number"
        }
      },
      "required": [
        "date",
        "T2M_MAX",
        "RH2M",
        "WS10M",
        "PRECTOTCORR"
      ],
      "title": "Daily",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "site": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Site",
      "type": "string"
    },
    "day": {
      "pattern": "^\\d{4}-\\d\\d-\\d\\d$",
      "title": "Day",
      "type": "string"
    },
    "weather": {
      "items": {
        "$ref": "#/$defs/Daily"
      },
      "maxItems": 30,
      "minItems": 30,
      "title": "Weather",
      "type": "array"
    },
    "model": {
      "default": "site_weather",
      "enum": [
        "site_weather",
        "adapted",
        "original"
      ],
      "title": "Model",
      "type": "string"
    }
  },
  "required": [
    "site",
    "day",
    "weather"
  ],
  "type": "object"
}
```

### RecordedResult

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RecordedResult",
  "type": "object",
  "properties": {
    "model_version": {
      "type": "string"
    },
    "data_origin": {
      "type": "string"
    },
    "target": {
      "type": "string"
    },
    "center_lat_lon": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 2,
      "maxItems": 2
    },
    "radius_km": {
      "type": "number"
    },
    "site": {
      "type": "string"
    },
    "day": {
      "type": "string"
    },
    "last_weather": {
      "type": "string"
    },
    "recorded_start_probability": {
      "type": "number"
    },
    "ignition_probability": {
      "type": "null"
    },
    "model_id": {
      "type": "string"
    },
    "geographic_transfer": {
      "type": "boolean"
    },
    "outside_training_range": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "applicability": {
      "type": "string"
    },
    "uncertainty": {
      "type": "string"
    }
  },
  "required": [
    "model_version",
    "data_origin",
    "target",
    "center_lat_lon",
    "radius_km",
    "site",
    "day",
    "last_weather",
    "recorded_start_probability",
    "ignition_probability",
    "model_id"
  ],
  "additionalProperties": false
}
```

### Restore

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Restore",
  "additionalProperties": false,
  "properties": {
    "checkpoint_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Checkpoint Id",
      "type": "string"
    }
  },
  "required": [
    "checkpoint_id"
  ],
  "type": "object"
}
```

### Scenario

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Scenario",
  "additionalProperties": false,
  "properties": {
    "scenario_id": {
      "pattern": "^[A-Za-z0-9_-]{1,100}$",
      "title": "Scenario Id",
      "type": "string"
    }
  },
  "required": [
    "scenario_id"
  ],
  "type": "object"
}
```

### Settings

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Settings",
  "additionalProperties": false,
  "properties": {
    "react": {
      "default": "logistic+guided_net",
      "enum": [
        "logistic+guided_net",
        "phase5_v2",
        "adaptive",
        "fusion",
        "direct_cal",
        "joint",
        "history",
        "single",
        "native_rank",
        "native_fixed",
        "native_open",
        "context_rank",
        "context_fixed",
        "context_open",
        "augment_rank",
        "augment_fixed",
        "augment_open"
      ],
      "title": "React",
      "type": "string"
    },
    "physics": {
      "default": "anisotropic_ca",
      "enum": [
        "anisotropic_ca",
        "isotropic_ca",
        "rothermel_travel_time"
      ],
      "title": "Physics",
      "type": "string"
    },
    "contain": {
      "default": "both",
      "enum": [
        "both",
        "rolling",
        "greedy",
        "static",
        "hungarian",
        "milp",
        "physics_only",
        "nearest",
        "none",
        "top64",
        "sequence",
        "linked",
        "wide",
        "timed",
        "line",
        "portfolio",
        "constrained"
      ],
      "title": "Contain",
      "type": "string"
    },
    "weather": {
      "const": "issue_persistence",
      "default": "issue_persistence",
      "title": "Weather",
      "type": "string"
    },
    "prevent": {
      "const": "within_grid_rank_v1",
      "default": "within_grid_rank_v1",
      "title": "Prevent",
      "type": "string"
    }
  },
  "type": "object"
}
```

### Snapshot

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Snapshot",
  "type": "object",
  "properties": {
    "contract_version": {
      "enum": [
        "1.0.0",
        "1.1.0"
      ]
    },
    "scenario_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "data_origin": {
      "const": "simulation_generated"
    },
    "session_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "time_step_minutes": {
      "const": 10
    },
    "model_id": {
      "type": "string"
    },
    "mode": {
      "type": "string"
    },
    "status": {
      "enum": [
        "initialized",
        "running",
        "paused",
        "stopped",
        "failed",
        "completed"
      ]
    },
    "weather_mode": {
      "const": "issue_persistence"
    },
    "created_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "updated_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "wall_clock_elapsed_s": {
      "type": "number"
    },
    "playback_speed": {
      "type": "number"
    },
    "current_step": {
      "type": "integer"
    },
    "max_steps": {
      "type": "integer"
    },
    "simulation_time_min": {
      "type": "number"
    },
    "simulation_timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "seed": {
      "type": "integer"
    },
    "latest_seq": {
      "type": "integer"
    },
    "spatial": {
      "additionalProperties": false,
      "properties": {
        "crs": {
          "const": "EPSG:5070",
          "default": "EPSG:5070",
          "title": "Crs",
          "type": "string"
        },
        "height": {
          "const": 64,
          "default": 64,
          "title": "Height",
          "type": "integer"
        },
        "width": {
          "const": 64,
          "default": 64,
          "title": "Width",
          "type": "integer"
        },
        "resolution_m": {
          "const": 100.0,
          "default": 100.0,
          "title": "Resolution M",
          "type": "number"
        },
        "transform": {
          "description": "North-up affine [100,0,left,0,-100,top] in metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 6,
          "minItems": 6,
          "title": "Transform",
          "type": "array"
        },
        "bounds": {
          "description": "West, south, east, north in projected metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 4,
          "minItems": 4,
          "title": "Bounds",
          "type": "array"
        },
        "bounds_wgs84": {
          "anyOf": [
            {
              "items": {
                "type": "number"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Bounds Wgs84"
        },
        "grid_north_offset_deg": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Grid North Offset Deg"
        },
        "window_anchor_strategy": {
          "default": "initial_ignition",
          "title": "Window Anchor Strategy",
          "type": "string"
        },
        "anchor_x": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor X"
        },
        "anchor_y": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor Y"
        }
      },
      "required": [
        "transform",
        "bounds"
      ],
      "title": "Spatial",
      "type": "object"
    },
    "state": {
      "type": "object",
      "properties": {
        "step_index": {
          "type": "integer"
        },
        "simulation_time_min": {
          "type": "number"
        },
        "simulation_timestamp_utc": {
          "type": "string",
          "format": "date-time"
        },
        "burned_cells": {
          "type": "integer"
        },
        "burning_cells": {
          "type": "integer"
        },
        "burned_area_km2": {
          "type": "number"
        },
        "state_grid": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "enum": [
                0,
                1,
                2,
                3,
                4
              ]
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "arrival_time_min": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "anyOf": [
                {
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ]
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "burned_mask": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "type": "boolean"
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "active_front_mask": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "type": "boolean"
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "firebreak_mask": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "type": "boolean"
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "retardant_damping": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "type": "number"
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "water_moisture_bonus_pct": {
          "type": "array",
          "items": {
            "type": "array",
            "items": {
              "type": "number"
            },
            "minItems": 64,
            "maxItems": 64
          },
          "minItems": 64,
          "maxItems": 64
        },
        "active_front_cells": {
          "type": "integer"
        },
        "boundary_crossed": {
          "type": "boolean"
        },
        "boundary_contact_steps": {
          "type": "integer"
        }
      },
      "required": [
        "step_index",
        "simulation_time_min",
        "simulation_timestamp_utc",
        "burned_cells",
        "burning_cells",
        "burned_area_km2",
        "state_grid",
        "arrival_time_min",
        "burned_mask",
        "active_front_mask",
        "firebreak_mask",
        "retardant_damping",
        "water_moisture_bonus_pct",
        "active_front_cells",
        "boundary_crossed",
        "boundary_contact_steps"
      ],
      "additionalProperties": false
    },
    "interventions_applied": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "agent_id": {
            "anyOf": [
              {
                "type": "string",
                "pattern": "^[A-Za-z0-9_-]{1,100}$"
              },
              {
                "type": "null"
              }
            ]
          },
          "step_index": {
            "type": "integer"
          },
          "action_type": {
            "type": "string"
          },
          "rows": {
            "type": "array",
            "items": {
              "type": "integer",
              "minimum": 0,
              "maximum": 63
            }
          },
          "cols": {
            "type": "array",
            "items": {
              "type": "integer",
              "minimum": 0,
              "maximum": 63
            }
          },
          "cells_modified": {
            "type": "integer"
          },
          "strength": {
            "type": "number"
          },
          "timestamp_utc": {
            "type": "string",
            "format": "date-time"
          }
        },
        "required": [
          "agent_id",
          "step_index",
          "action_type",
          "rows",
          "cols",
          "cells_modified",
          "strength",
          "timestamp_utc"
        ],
        "additionalProperties": false
      }
    },
    "resources": {
      "anyOf": [
        {
          "additionalProperties": false,
          "properties": {
            "max_hand_crews": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Hand Crews",
              "type": "integer"
            },
            "max_dozers": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Dozers",
              "type": "integer"
            },
            "max_engines": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Engines",
              "type": "integer"
            },
            "max_helicopters": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Helicopters",
              "type": "integer"
            },
            "max_air_tankers": {
              "default": 1,
              "maximum": 8,
              "minimum": 0,
              "title": "Max Air Tankers",
              "type": "integer"
            },
            "total_water_liters": {
              "default": 12600,
              "maximum": 100000000.0,
              "minimum": 0,
              "multipleOf": 1,
              "title": "Total Water Liters",
              "type": "number"
            },
            "total_retardant_liters": {
              "default": 8000,
              "maximum": 100000000.0,
              "minimum": 0,
              "multipleOf": 1,
              "title": "Total Retardant Liters",
              "type": "number"
            },
            "max_control_line_cells": {
              "default": 28,
              "maximum": 4096,
              "minimum": 0,
              "title": "Max Control Line Cells",
              "type": "integer"
            },
            "is_provisional": {
              "const": true,
              "default": true,
              "title": "Is Provisional",
              "type": "boolean"
            }
          },
          "title": "Resources",
          "type": "object"
        },
        {
          "type": "null"
        }
      ]
    },
    "error": {
      "type": "null"
    }
  },
  "required": [
    "contract_version",
    "scenario_id",
    "data_origin",
    "session_id",
    "time_step_minutes",
    "model_id",
    "mode",
    "status",
    "weather_mode",
    "created_at_utc",
    "updated_at_utc",
    "wall_clock_elapsed_s",
    "playback_speed",
    "current_step",
    "max_steps",
    "simulation_time_min",
    "simulation_timestamp_utc",
    "seed",
    "latest_seq",
    "spatial",
    "state",
    "interventions_applied",
    "resources",
    "error"
  ],
  "additionalProperties": false
}
```

### State

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "State",
  "type": "object",
  "properties": {
    "step_index": {
      "type": "integer"
    },
    "simulation_time_min": {
      "type": "number"
    },
    "simulation_timestamp_utc": {
      "type": "string",
      "format": "date-time"
    },
    "burned_cells": {
      "type": "integer"
    },
    "burning_cells": {
      "type": "integer"
    },
    "burned_area_km2": {
      "type": "number"
    },
    "state_grid": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "enum": [
            0,
            1,
            2,
            3,
            4
          ]
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "arrival_time_min": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ]
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "burned_mask": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "boolean"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "active_front_mask": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "boolean"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "firebreak_mask": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "boolean"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "retardant_damping": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "number"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "water_moisture_bonus_pct": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "number"
        },
        "minItems": 64,
        "maxItems": 64
      },
      "minItems": 64,
      "maxItems": 64
    },
    "active_front_cells": {
      "type": "integer"
    },
    "boundary_crossed": {
      "type": "boolean"
    },
    "boundary_contact_steps": {
      "type": "integer"
    }
  },
  "required": [
    "step_index",
    "simulation_time_min",
    "simulation_timestamp_utc",
    "burned_cells",
    "burning_cells",
    "burned_area_km2",
    "state_grid",
    "arrival_time_min",
    "burned_mask",
    "active_front_mask",
    "firebreak_mask",
    "retardant_damping",
    "water_moisture_bonus_pct",
    "active_front_cells",
    "boundary_crossed",
    "boundary_contact_steps"
  ],
  "additionalProperties": false
}
```

### Summary

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Summary",
  "type": "object",
  "properties": {
    "scenario_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "incident_id": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_-]{1,100}$"
    },
    "data_origin": {
      "type": "string"
    },
    "forecast_issue_time_utc": {
      "type": "string",
      "format": "date-time"
    },
    "has_fire": {
      "type": "boolean"
    },
    "spatial": {
      "additionalProperties": false,
      "properties": {
        "crs": {
          "const": "EPSG:5070",
          "default": "EPSG:5070",
          "title": "Crs",
          "type": "string"
        },
        "height": {
          "const": 64,
          "default": 64,
          "title": "Height",
          "type": "integer"
        },
        "width": {
          "const": 64,
          "default": 64,
          "title": "Width",
          "type": "integer"
        },
        "resolution_m": {
          "const": 100.0,
          "default": 100.0,
          "title": "Resolution M",
          "type": "number"
        },
        "transform": {
          "description": "North-up affine [100,0,left,0,-100,top] in metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 6,
          "minItems": 6,
          "title": "Transform",
          "type": "array"
        },
        "bounds": {
          "description": "West, south, east, north in projected metres.",
          "items": {
            "type": "number"
          },
          "maxItems": 4,
          "minItems": 4,
          "title": "Bounds",
          "type": "array"
        },
        "bounds_wgs84": {
          "anyOf": [
            {
              "items": {
                "type": "number"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Bounds Wgs84"
        },
        "grid_north_offset_deg": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Grid North Offset Deg"
        },
        "window_anchor_strategy": {
          "default": "initial_ignition",
          "title": "Window Anchor Strategy",
          "type": "string"
        },
        "anchor_x": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor X"
        },
        "anchor_y": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Anchor Y"
        }
      },
      "required": [
        "transform",
        "bounds"
      ],
      "title": "Spatial",
      "type": "object"
    }
  },
  "required": [
    "scenario_id",
    "incident_id",
    "data_origin",
    "forecast_issue_time_utc",
    "has_fire",
    "spatial"
  ],
  "additionalProperties": false
}
```

### Timeline

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Timeline",
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "step_index": {
        "type": "integer"
      },
      "agents": {
        "type": "array",
        "items": {
          "additionalProperties": false,
          "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
          "properties": {
            "agent_id": {
              "title": "Agent Id",
              "type": "string"
            },
            "agent_type": {
              "$ref": "#/$defs/AgentType"
            },
            "name": {
              "title": "Name",
              "type": "string"
            },
            "status": {
              "$ref": "#/$defs/AgentStatus"
            },
            "row": {
              "exclusiveMaximum": 64.0,
              "minimum": 0.0,
              "title": "Row",
              "type": "number"
            },
            "col": {
              "exclusiveMaximum": 64.0,
              "minimum": 0.0,
              "title": "Col",
              "type": "number"
            },
            "lon": {
              "anyOf": [
                {
                  "maximum": 180.0,
                  "minimum": -180.0,
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ],
              "default": null,
              "title": "Lon"
            },
            "lat": {
              "anyOf": [
                {
                  "maximum": 90.0,
                  "minimum": -90.0,
                  "type": "number"
                },
                {
                  "type": "null"
                }
              ],
              "default": null,
              "title": "Lat"
            },
            "speed_cells_per_step": {
              "minimum": 0.0,
              "title": "Speed Cells Per Step",
              "type": "number"
            },
            "capacity_water_l": {
              "minimum": 0.0,
              "title": "Capacity Water L",
              "type": "number"
            },
            "remaining_water_l": {
              "minimum": 0.0,
              "title": "Remaining Water L",
              "type": "number"
            },
            "capacity_retardant_l": {
              "minimum": 0.0,
              "title": "Capacity Retardant L",
              "type": "number"
            },
            "remaining_retardant_l": {
              "minimum": 0.0,
              "title": "Remaining Retardant L",
              "type": "number"
            },
            "capacity_line_cells": {
              "minimum": 0,
              "title": "Capacity Line Cells",
              "type": "integer"
            },
            "remaining_line_cells": {
              "minimum": 0,
              "title": "Remaining Line Cells",
              "type": "integer"
            },
            "cooldown_remaining_min": {
              "default": 0.0,
              "minimum": 0.0,
              "title": "Cooldown Remaining Min",
              "type": "number"
            },
            "task_progress": {
              "default": 0.0,
              "maximum": 1.0,
              "minimum": 0.0,
              "title": "Task Progress",
              "type": "number"
            },
            "active_task": {
              "anyOf": [
                {
                  "$ref": "#/$defs/ContainTask"
                },
                {
                  "type": "null"
                }
              ],
              "default": null
            },
            "planned_route": {
              "description": "Sequence of (row, col) grid waypoints.",
              "items": {
                "maxItems": 2,
                "minItems": 2,
                "prefixItems": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "number"
                  }
                ],
                "type": "array"
              },
              "title": "Planned Route",
              "type": "array"
            },
            "planned_route_wgs84": {
              "anyOf": [
                {
                  "items": {
                    "maxItems": 2,
                    "minItems": 2,
                    "prefixItems": [
                      {
                        "type": "number"
                      },
                      {
                        "type": "number"
                      }
                    ],
                    "type": "array"
                  },
                  "type": "array"
                },
                {
                  "type": "null"
                }
              ],
              "default": null,
              "description": "Sequence of [lon, lat] WGS84 waypoints.",
              "title": "Planned Route Wgs84"
            },
            "is_provisional": {
              "default": true,
              "title": "Is Provisional",
              "type": "boolean"
            }
          },
          "required": [
            "agent_id",
            "agent_type",
            "name",
            "status",
            "row",
            "col",
            "speed_cells_per_step",
            "capacity_water_l",
            "remaining_water_l",
            "capacity_retardant_l",
            "remaining_retardant_l",
            "capacity_line_cells",
            "remaining_line_cells"
          ],
          "title": "AgentState",
          "type": "object"
        }
      },
      "metrics": {
        "additionalProperties": false,
        "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
        "properties": {
          "horizon_steps": {
            "minimum": 0,
            "title": "Horizon Steps",
            "type": "integer"
          },
          "horizon_hours": {
            "minimum": 0.0,
            "title": "Horizon Hours",
            "type": "number"
          },
          "baseline_burned_cells": {
            "maximum": 4096,
            "minimum": 0,
            "title": "Baseline Burned Cells",
            "type": "integer"
          },
          "baseline_burned_area_km2": {
            "maximum": 40.96,
            "minimum": 0.0,
            "title": "Baseline Burned Area Km2",
            "type": "number"
          },
          "intervention_burned_cells": {
            "maximum": 4096,
            "minimum": 0,
            "title": "Intervention Burned Cells",
            "type": "integer"
          },
          "intervention_burned_area_km2": {
            "maximum": 40.96,
            "minimum": 0.0,
            "title": "Intervention Burned Area Km2",
            "type": "number"
          },
          "burned_area_avoided_km2": {
            "title": "Burned Area Avoided Km2",
            "type": "number"
          },
          "burned_area_avoided_pct": {
            "title": "Burned Area Avoided Pct",
            "type": "number"
          },
          "containment_progress_pct": {
            "maximum": 100.0,
            "minimum": 0.0,
            "title": "Containment Progress Pct",
            "type": "number"
          },
          "water_utilization_pct": {
            "maximum": 100.0,
            "minimum": 0.0,
            "title": "Water Utilization Pct",
            "type": "number"
          },
          "retardant_utilization_pct": {
            "maximum": 100.0,
            "minimum": 0.0,
            "title": "Retardant Utilization Pct",
            "type": "number"
          },
          "line_utilization_pct": {
            "maximum": 100.0,
            "minimum": 0.0,
            "title": "Line Utilization Pct",
            "type": "number"
          },
          "resource_exhausted": {
            "default": false,
            "title": "Resource Exhausted",
            "type": "boolean"
          }
        },
        "required": [
          "horizon_steps",
          "horizon_hours",
          "baseline_burned_cells",
          "baseline_burned_area_km2",
          "intervention_burned_cells",
          "intervention_burned_area_km2",
          "burned_area_avoided_km2",
          "burned_area_avoided_pct",
          "containment_progress_pct",
          "water_utilization_pct",
          "retardant_utilization_pct",
          "line_utilization_pct"
        ],
        "title": "ContainComparisonMetrics",
        "type": "object"
      }
    },
    "required": [
      "step_index",
      "agents",
      "metrics"
    ],
    "additionalProperties": false
  },
  "$defs": {
    "AgentState": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Live state of a firefighting resource agent.",
      "properties": {
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "name": {
          "title": "Name",
          "type": "string"
        },
        "status": {
          "$ref": "#/$defs/AgentStatus"
        },
        "row": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Row",
          "type": "number"
        },
        "col": {
          "exclusiveMaximum": 64.0,
          "minimum": 0.0,
          "title": "Col",
          "type": "number"
        },
        "lon": {
          "anyOf": [
            {
              "maximum": 180.0,
              "minimum": -180.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lon"
        },
        "lat": {
          "anyOf": [
            {
              "maximum": 90.0,
              "minimum": -90.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Lat"
        },
        "speed_cells_per_step": {
          "minimum": 0.0,
          "title": "Speed Cells Per Step",
          "type": "number"
        },
        "capacity_water_l": {
          "minimum": 0.0,
          "title": "Capacity Water L",
          "type": "number"
        },
        "remaining_water_l": {
          "minimum": 0.0,
          "title": "Remaining Water L",
          "type": "number"
        },
        "capacity_retardant_l": {
          "minimum": 0.0,
          "title": "Capacity Retardant L",
          "type": "number"
        },
        "remaining_retardant_l": {
          "minimum": 0.0,
          "title": "Remaining Retardant L",
          "type": "number"
        },
        "capacity_line_cells": {
          "minimum": 0,
          "title": "Capacity Line Cells",
          "type": "integer"
        },
        "remaining_line_cells": {
          "minimum": 0,
          "title": "Remaining Line Cells",
          "type": "integer"
        },
        "cooldown_remaining_min": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Cooldown Remaining Min",
          "type": "number"
        },
        "task_progress": {
          "default": 0.0,
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Task Progress",
          "type": "number"
        },
        "active_task": {
          "anyOf": [
            {
              "$ref": "#/$defs/ContainTask"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "planned_route": {
          "description": "Sequence of (row, col) grid waypoints.",
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "number"
              },
              {
                "type": "number"
              }
            ],
            "type": "array"
          },
          "title": "Planned Route",
          "type": "array"
        },
        "planned_route_wgs84": {
          "anyOf": [
            {
              "items": {
                "maxItems": 2,
                "minItems": 2,
                "prefixItems": [
                  {
                    "type": "number"
                  },
                  {
                    "type": "number"
                  }
                ],
                "type": "array"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "description": "Sequence of [lon, lat] WGS84 waypoints.",
          "title": "Planned Route Wgs84"
        },
        "is_provisional": {
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "required": [
        "agent_id",
        "agent_type",
        "name",
        "status",
        "row",
        "col",
        "speed_cells_per_step",
        "capacity_water_l",
        "remaining_water_l",
        "capacity_retardant_l",
        "remaining_retardant_l",
        "capacity_line_cells",
        "remaining_line_cells"
      ],
      "title": "AgentState",
      "type": "object"
    },
    "AgentStatus": {
      "description": "[PROVISIONAL] Phase 4 agent operational states.",
      "enum": [
        "idle",
        "dispatched",
        "en_route",
        "working",
        "refilling",
        "cooldown",
        "exhausted",
        "out_of_service"
      ],
      "title": "AgentStatus",
      "type": "string"
    },
    "AgentType": {
      "description": "[PROVISIONAL] Phase 4 firefighting agent types.",
      "enum": [
        "hand_crew",
        "engine",
        "air_tanker",
        "helicopter",
        "dozer"
      ],
      "title": "AgentType",
      "type": "string"
    },
    "ContainComparisonMetrics": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Baseline (unmitigated) vs intervention comparison.",
      "properties": {
        "horizon_steps": {
          "minimum": 0,
          "title": "Horizon Steps",
          "type": "integer"
        },
        "horizon_hours": {
          "minimum": 0.0,
          "title": "Horizon Hours",
          "type": "number"
        },
        "baseline_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Baseline Burned Cells",
          "type": "integer"
        },
        "baseline_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Baseline Burned Area Km2",
          "type": "number"
        },
        "intervention_burned_cells": {
          "maximum": 4096,
          "minimum": 0,
          "title": "Intervention Burned Cells",
          "type": "integer"
        },
        "intervention_burned_area_km2": {
          "maximum": 40.96,
          "minimum": 0.0,
          "title": "Intervention Burned Area Km2",
          "type": "number"
        },
        "burned_area_avoided_km2": {
          "title": "Burned Area Avoided Km2",
          "type": "number"
        },
        "burned_area_avoided_pct": {
          "title": "Burned Area Avoided Pct",
          "type": "number"
        },
        "containment_progress_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Containment Progress Pct",
          "type": "number"
        },
        "water_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Water Utilization Pct",
          "type": "number"
        },
        "retardant_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Retardant Utilization Pct",
          "type": "number"
        },
        "line_utilization_pct": {
          "maximum": 100.0,
          "minimum": 0.0,
          "title": "Line Utilization Pct",
          "type": "number"
        },
        "resource_exhausted": {
          "default": false,
          "title": "Resource Exhausted",
          "type": "boolean"
        }
      },
      "required": [
        "horizon_steps",
        "horizon_hours",
        "baseline_burned_cells",
        "baseline_burned_area_km2",
        "intervention_burned_cells",
        "intervention_burned_area_km2",
        "burned_area_avoided_km2",
        "burned_area_avoided_pct",
        "containment_progress_pct",
        "water_utilization_pct",
        "retardant_utilization_pct",
        "line_utilization_pct"
      ],
      "title": "ContainComparisonMetrics",
      "type": "object"
    },
    "ContainConstraintViolation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Reports infeasible assignments or resource shortfalls.",
      "properties": {
        "code": {
          "title": "Code",
          "type": "string"
        },
        "severity": {
          "enum": [
            "warning",
            "error"
          ],
          "title": "Severity",
          "type": "string"
        },
        "message": {
          "title": "Message",
          "type": "string"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "task_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Task Id"
        },
        "shortfall_amount": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Amount"
        },
        "shortfall_unit": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Shortfall Unit"
        }
      },
      "required": [
        "code",
        "severity",
        "message"
      ],
      "title": "ContainConstraintViolation",
      "type": "object"
    },
    "ContainTask": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Assigned tactical task for a firefighting agent.",
      "properties": {
        "task_id": {
          "title": "Task Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "task_type": {
          "$ref": "#/$defs/ContainTaskType"
        },
        "status": {
          "$ref": "#/$defs/ContainTaskStatus"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "assigned_step": {
          "minimum": 0,
          "title": "Assigned Step",
          "type": "integer"
        },
        "estimated_duration_min": {
          "minimum": 0.0,
          "title": "Estimated Duration Min",
          "type": "number"
        },
        "progress": {
          "maximum": 1.0,
          "minimum": 0.0,
          "title": "Progress",
          "type": "number"
        },
        "priority": {
          "maximum": 5,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        },
        "rationale": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Rationale"
        }
      },
      "required": [
        "task_id",
        "agent_id",
        "task_type",
        "status",
        "assigned_step",
        "estimated_duration_min",
        "progress",
        "priority"
      ],
      "title": "ContainTask",
      "type": "object"
    },
    "ContainTaskStatus": {
      "enum": [
        "pending",
        "in_progress",
        "completed",
        "aborted",
        "infeasible"
      ],
      "title": "ContainTaskStatus",
      "type": "string"
    },
    "ContainTaskType": {
      "description": "[PROVISIONAL] Phase 4 tactical task types.",
      "enum": [
        "build_control_line",
        "drop_retardant",
        "drop_water",
        "patrol_hold",
        "refill",
        "reposition"
      ],
      "title": "ContainTaskType",
      "type": "string"
    },
    "GeoJsonFeature": {
      "additionalProperties": false,
      "properties": {
        "type": {
          "const": "Feature",
          "default": "Feature",
          "title": "Type",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "geometry": {
          "additionalProperties": true,
          "title": "Geometry",
          "type": "object"
        },
        "properties": {
          "type": "object",
          "additionalProperties": true,
          "title": "Properties"
        }
      },
      "required": [
        "geometry"
      ],
      "title": "GeoJsonFeature",
      "type": "object"
    },
    "GeoJsonFeatureCollection": {
      "additionalProperties": false,
      "description": "RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat]).",
      "properties": {
        "type": {
          "const": "FeatureCollection",
          "default": "FeatureCollection",
          "title": "Type",
          "type": "string"
        },
        "crs_standard": {
          "const": "EPSG:4326",
          "default": "EPSG:4326",
          "title": "Crs Standard",
          "type": "string"
        },
        "source_crs": {
          "default": "EPSG:5070",
          "title": "Source Crs",
          "type": "string"
        },
        "features": {
          "items": {
            "$ref": "#/$defs/GeoJsonFeature"
          },
          "title": "Features",
          "type": "array"
        }
      },
      "required": [
        "features"
      ],
      "title": "GeoJsonFeatureCollection",
      "type": "object"
    },
    "InterventionActionType": {
      "description": "Mirrors fireline.react.interventions.InterventionActionType.\n\nNOTE: 'burnout' currently raises NotImplementedError in WildfireSimEnv.",
      "enum": [
        "control_line",
        "retardant",
        "water",
        "burnout"
      ],
      "title": "InterventionActionType",
      "type": "string"
    },
    "InterventionRecordModel": {
      "additionalProperties": false,
      "description": "[IMPLEMENTED] Mirrors fireline.react.interventions.InterventionRecord.",
      "properties": {
        "step_index": {
          "minimum": 0,
          "title": "Step Index",
          "type": "integer"
        },
        "timestamp_utc": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Timestamp Utc"
        },
        "agent_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Agent Id"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "rows": {
          "items": {
            "type": "integer"
          },
          "title": "Rows",
          "type": "array"
        },
        "cols": {
          "items": {
            "type": "integer"
          },
          "title": "Cols",
          "type": "array"
        },
        "strength": {
          "minimum": 0.0,
          "title": "Strength",
          "type": "number"
        },
        "cells_modified": {
          "minimum": 0,
          "title": "Cells Modified",
          "type": "integer"
        }
      },
      "required": [
        "step_index",
        "action_type",
        "rows",
        "cols",
        "strength",
        "cells_modified"
      ],
      "title": "InterventionRecordModel",
      "type": "object"
    },
    "ModelAvailability": {
      "enum": [
        "available",
        "limited",
        "unavailable",
        "provisional"
      ],
      "title": "ModelAvailability",
      "type": "string"
    },
    "ResourceAllocationRecommendation": {
      "additionalProperties": false,
      "description": "[PROVISIONAL] Suggested Phase 4 resource dispatch assignment.",
      "properties": {
        "recommendation_id": {
          "title": "Recommendation Id",
          "type": "string"
        },
        "agent_id": {
          "title": "Agent Id",
          "type": "string"
        },
        "agent_type": {
          "$ref": "#/$defs/AgentType"
        },
        "action_type": {
          "$ref": "#/$defs/InterventionActionType"
        },
        "target_cells": {
          "items": {
            "maxItems": 2,
            "minItems": 2,
            "prefixItems": [
              {
                "type": "integer"
              },
              {
                "type": "integer"
              }
            ],
            "type": "array"
          },
          "title": "Target Cells",
          "type": "array"
        },
        "start_step": {
          "minimum": 0,
          "title": "Start Step",
          "type": "integer"
        },
        "estimated_cost_water_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Water L",
          "type": "number"
        },
        "estimated_cost_retardant_l": {
          "default": 0.0,
          "minimum": 0.0,
          "title": "Estimated Cost Retardant L",
          "type": "number"
        },
        "estimated_area_saved_km2": {
          "anyOf": [
            {
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Estimated Area Saved Km2"
        },
        "confidence": {
          "anyOf": [
            {
              "maximum": 1.0,
              "minimum": 0.0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Confidence"
        },
        "rationale": {
          "title": "Rationale",
          "type": "string"
        }
      },
      "required": [
        "recommendation_id",
        "agent_id",
        "agent_type",
        "action_type",
        "target_cells",
        "start_step",
        "rationale"
      ],
      "title": "ResourceAllocationRecommendation",
      "type": "object"
    }
  }
}
```

### Transition

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Transition",
  "additionalProperties": false,
  "properties": {
    "action": {
      "enum": [
        "start",
        "pause",
        "resume",
        "reset",
        "stop"
      ],
      "title": "Action",
      "type": "string"
    }
  },
  "required": [
    "action"
  ],
  "type": "object"
}
```

### Update

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Update",
  "$defs": {
    "Resources": {
      "additionalProperties": false,
      "properties": {
        "max_hand_crews": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Hand Crews",
          "type": "integer"
        },
        "max_dozers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Dozers",
          "type": "integer"
        },
        "max_engines": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Engines",
          "type": "integer"
        },
        "max_helicopters": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Helicopters",
          "type": "integer"
        },
        "max_air_tankers": {
          "default": 1,
          "maximum": 8,
          "minimum": 0,
          "title": "Max Air Tankers",
          "type": "integer"
        },
        "total_water_liters": {
          "default": 12600,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Water Liters",
          "type": "number"
        },
        "total_retardant_liters": {
          "default": 8000,
          "maximum": 100000000.0,
          "minimum": 0,
          "multipleOf": 1,
          "title": "Total Retardant Liters",
          "type": "number"
        },
        "max_control_line_cells": {
          "default": 28,
          "maximum": 4096,
          "minimum": 0,
          "title": "Max Control Line Cells",
          "type": "integer"
        },
        "is_provisional": {
          "const": true,
          "default": true,
          "title": "Is Provisional",
          "type": "boolean"
        }
      },
      "title": "Resources",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "resources": {
      "$ref": "#/$defs/Resources"
    },
    "bases": {
      "anyOf": [
        {
          "additionalProperties": {
            "items": {
              "items": {
                "exclusiveMaximum": 64,
                "minimum": 0,
                "type": "integer"
              },
              "maxItems": 2,
              "minItems": 2,
              "type": "array"
            },
            "type": "array"
          },
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Bases"
    }
  },
  "required": [
    "resources"
  ],
  "type": "object"
}
```

[workflow]: data:image/png;base64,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
