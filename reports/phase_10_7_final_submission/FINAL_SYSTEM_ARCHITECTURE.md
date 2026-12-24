# FIRELINE — Consolidated System Architecture

**Release Candidate:** `release/phase-10.6.3-final-verification` (`23bf740`)  
**Source of Truth:** Actual implemented code in `fireline/`, `backend/`, and `frontend/src/`.  
**Editable Mermaid Files:** [`diagrams/`](diagrams/) (`01_*.mmd` – `10_*.mmd`).

---

## 1. Overall System Architecture

FIRELINE is a modular, offline-capable geospatial wildfire intelligence platform built with a **Python 3.11** scientific core (`fireline/`), a **FastAPI** REST/WebSocket transport layer (`backend/app.py`), and a **React 19 / Vite 6 / Leaflet** desktop-first web application (`frontend/src/`).

```mermaid
flowchart TB
  subgraph Sources["Data Sources & Caches"]
    direction LR
    PS["PyroStack v1<br/>(1,184 CONUS/AK incidents, EPSG:5070)"]
    BM["BurnMD<br/>(616 SHPs, 243 incidents, read-only)"]
    S2["Sentinel-2 L2A COGs<br/>(Element84 STAC, 6 bands + SCL)"]
    ENV["Terrain, Fuels & Weather<br/>(Copernicus DEM, WorldCover, FBFM40, Open-Meteo)"]
    BO_RAW["BLACKOUT Sensor Packets<br/>(DRONE_A, DRONE_B, SAT_A, GROUND_A, weather)"]
  end

  subgraph Core["FIRELINE Python Core (fireline/)"]
    direction TB
    PRE["PREVENT<br/>prevent_geospatial/ + prevent/<br/>CFFDRS/FWI v3 & within_grid_rank_v1"]
    DET["REACT Stage 1 — Detection<br/>detection/ + react_satellite/<br/>SegFormerWildfire v1.1 (3.72M params)"]
    SPR["REACT Stage 2 — Spread<br/>react/ + predictive/ + react_historical/<br/>Iso / Aniso / Rothermel + logistic+guided_net"]
    CON["CONTAIN<br/>contain/ + contain_interactive/<br/>5 agent types, A*/Dijkstra, Rolling & Constrained"]
    BLK["BLACKOUT<br/>blackout/ + observability/<br/>F_full_uncertainty Bayesian Filter + U1-U6"]
  end

  subgraph API["FastAPI Transport (backend/app.py)"]
    REST["REST JSON + PNG Overlays + WebSocket<br/>(/api/v1/*)"]
  end

  subgraph UI["React 19 / Vite 6 Frontend (frontend/src/)"]
    VIEWS["Overview | Risk Analysis | Forecast (Hist & Sat)<br/>Containment | Simulation | Blackout"]
  end

  PS --> SPR
  PS --> PRE
  BM -.->|"Cross-dataset audit only"| PRE
  S2 --> DET
  ENV --> PRE
  ENV --> SPR
  DET -->|"20 m active-fire mask → 100 m seed"| SPR
  SPR -->|"ho-* / sho-* handover<br/>(no future GT)"| CON
  BO_RAW --> BLK

  PRE --> REST
  DET --> REST
  SPR --> REST
  CON --> REST
  BLK --> REST
  REST <--> VIEWS
```

---

## 2. Data Acquisition & Canonical Storage

All raw datasets remain **read-only** under gitignored `datasets/` and runtime caches under gitignored `artifacts/*_cache/`:

- **Historical PyroStack v1 (`datasets/PyroStack/`):** `1,184` incidents (`30,672` GeoTIFFs, `11.44 GB`, `EPSG:5070`) containing FEDS `300 m` 12-hourly fire masks, LANDFIRE `30 m` topography/fuels (`fbfm13`, `fbfm40`, `evt`), RTMA `600 m` high-res weather (`100% NaN` in all 119 Alaska incidents — masked via `conus_weather_ready`), and ERA5-Land `9 km` low-res weather (corrupt sentinel values filtered by `configs/feature_registry.yaml`).
- **BurnMD (`datasets/BurnMD/`):** `616` shapefiles (`243` unique incidents, `1.11 GB`). Audited read-only (`125` missing `.prj`, `270` invalid geometries, `37` 2019 overlaps with PyroStack isolated strictly in `train`). Not used to fabricate operational agent trajectories or capacities.
- **Sentinel-2 L2A Imagery (Element84 Earth Search STAC):** Live causal streaming (`acquisition_date <= target_date`) of 6-band `20 m` COGs (`[B02, B03, B04, B8A, B11, B12]`) plus `SCL` scene classification mask. Cached locally under `artifacts/react_satellite_cache/scenes/` with radiometric version key `rad=zbo1` (`36` cached files, `7.47 MB` total across scenes, RGB composites, and weather).
- **Weather Data:** Open-Meteo historical/forecast API (`~9–25 km` native resolution) cached under `artifacts/prevent_geospatial_cache/` and `artifacts/react_satellite_cache/weather/`.
- **Terrain & Fuel/Vegetation Layers:** Copernicus DEM GLO-30 (`30 m`), ESA WorldCover `10 m` (used as provisional FBFM40 crosswalk outside CONUS), and validated US LANDFIRE `FBFM40` inside CONUS (`validated_conus_fbfm40`).
- **BLACKOUT Sensor Packets (`datasets/blackout/raw/`):** Synthetic `64×64` local Cartesian mission packets (`thermal_packets.csv`, `weather_packets.csv`, `sensor_sources.csv`, `checkpoints.csv`, `scenario_catalog.csv`, `core_reference/resources.csv`, and `calibration_truth.csv` for `CAL01` only).

---

## 3. PREVENT — Environmental Risk Assessment

Implemented in `fireline/prevent_geospatial/` (`acquisition.py`, `cffdrs.py`, `weather_v3.py`, `landscape.py`, `pipeline.py`, `api.py`) and legacy `fireline/prevent/` (`model.py`, `features.py`, `spatial_net.py`).

```mermaid
flowchart LR
  IN["User BBOX (WGS84)<br/>Default: Mudumalai proposed box"] --> VAL["Validate Geometry<br/>(POST /api/v1/prevent/geo/validate)"]
  VAL -->|"Invalid"| ERR["HTTP 422<br/>Honest error message"]
  VAL -->|"Valid"| WX["Causal Weather Acquisition<br/>Open-Meteo (~9-25 km native cells)<br/>Local cache: prevent_geospatial_cache/"]
  VAL --> DEM["Landscape Layers<br/>Copernicus DEM GLO-30 +<br/>ESA WorldCover 10 m"]
  WX --> FWI["CFFDRS / FWI v3 Engine<br/>(fireline/prevent_geospatial/cffdrs.py)<br/>FFMC, DMC, DC, ISI, BUI, FWI"]
  FWI --> SEV["EFFIS / GWIS 2021<br/>Absolute Severity Thresholds<br/>(Very Low .. Extreme)"]
  DEM --> OUT
  SEV --> OUT["Aggregated Output<br/>Mean/Min/Max/Center FWI,<br/>Mixed-class indicator, exact area sum,<br/>DFMC estimate (from FFMC)"]
  OUT --> NULLP["ignition_probability = null<br/>(Explicitly uncalibrated)"]
  OUT --> UI["Leaflet Map + Cell Boundary<br/>Overlay + Tabbed Inspector<br/>(Summary, Indices, Weather, Region)"]
```

- **Absolute severity thresholds (EFFIS/GWIS 2021):** `FWI` breakpoints at `11.2, 21.3, 38.0, 50.0, 70.0` (with dedicated breakpoints for `FFMC`, `DMC`, `DC`, `ISI`, `BUI`).
- **Regional aggregation integrity:** Reports `fwi_mean`, `fwi_min`, `fwi_max`, `fwi_median`, and `center_native_cell`, switching the badge to `Mixed classes` when more than one severity class occupies the BBOX. Cell area is derived as `area_km2 / cell_count` so class areas sum exactly (`41.1689 == 41.1689 km²` on Mudumalai).
- **Relative susceptibility (`within_grid_rank_v1`):** Available for historical PyroStack grids alongside `site_weather` Oregon study scores (research-only).
- **Scientific limitations:** Weather cells (`~9–25 km`) are coarser than the display grid (explicitly drawn with dashed native-cell boundaries — zero artificial smoothing). `DFMC` is an estimate derived from `FFMC`. **`ignition_probability` is intentionally `null`** because PyroStack's outcome-derived cropping gives a geometric distance negative control `AUC = 0.926`.

---

## 4. REACT Stage 1 — Satellite Acquisition & Active-Fire Detection

Implemented in `fireline/detection/` (`manifest.py`, `model.py`, `predictor.py`) and `fireline/react_satellite/` (`acquisition.py`, `overlays.py`, `service.py`, `api.py`, `default_scenario.json`).

```mermaid
flowchart LR
  Q["BBOX + Target Date<br/>(Default: Kelly Fire 2023-08-15)"] --> STAC["Element84 Earth Search STAC<br/>Causal query: acq_date <= target_date"]
  STAC --> PICK["Select Sentinel-2 L2A Item<br/>(S2B_10TDM_20230815_0_L2A)"]
  PICK --> COG["Acquire 6-Band COG + SCL<br/>[B02, B03, B04, B8A, B11, B12] @ 20 m<br/>Check earthsearch:boa_offset_applied"]
  COG --> CACHE["Raw Source Cache<br/>(artifacts/react_satellite_cache/scenes/)<br/>Key versioned with rad=zbo1"]
  CACHE --> MASK["SCL Masking & Quality Gate<br/>Mask cloud / shadow / snow / NoData<br/>Compute local cloud % & observable %"]
  MASK -->|"< min observable<br/>(e.g. 2023-08-18: 0%)"| REJ["insufficient_usable_imagery<br/>Zero markings"]
  MASK -->|"Sufficient"| PREP["Radiometric Preprocessing<br/>clip_max=25000, train norm_stats.json<br/>256x256 Hann-blended tiling (stride=192)"]
  PREP --> MOD["SegFormerWildfire v1.1 (CPU)<br/>nvidia/mit-b0 + 6-band stem + highres_skip_v2<br/>3,721,782 params | weights_only=True<br/>T=1.0047 | confirmed p >= 0.60 | watch [0.30, 0.60)"]
  MOD --> OUT1["Native 20 m Active-Fire Mask<br/>34 px (1.36 ha), 3 regions<br/>EPSG:32610, 8-connected components"]
  COG --> RGB["Display-Only Natural RGB<br/>B04/B03/B02 (0-2500 DN, gamma 1/2.2)<br/>Exact 1:1 grid (324x326 px)"]
  OUT1 --> COMP["Side-by-Side Comparison<br/>Zero-dilation inner-boundary overlay<br/>X-Prediction-Cached: false"]
  RGB --> COMP
```

- **Radiometric fix (Phase 10.3.7):** Checks `earthsearch:boa_offset_applied is True` before subtracting `-1000` DN, eliminating a double-subtraction defect on Element84 PB `>= 04.00` COGs. Cache keys include `|rad=zbo1|`.
- **Safe offline model loading:** SHA-256 verified before `torch.load(..., weights_only=True)`. Bijective `208/208`-key remapping bridges `transformers 5.27.1 ↔ 5.5.4` deterministically (`max |Δp| ≤ 4.17e-7`).
- **RGB comparison visualization (`SatelliteComparison.jsx`):** Both panels render the exact same natural-colour `B04/B03/B02` image (`324×326 px`, `EPSG:32610`). The right panel adds a 1-px inner-boundary `#ff451c` overlay (`mask & ~binary_erosion(mask)` — zero dilation). Opacity, zoom (`100–1000%`), pan, and fullscreen modal execute client-side with zero extra API calls.

---

## 5. REACT Stage 2 — Hybrid Spread Forecasting & Handover

Implemented in `fireline/react/` (`environment.py`, `rothermel.py`, `fuel_models.py`, `interventions.py`), `fireline/predictive/` (`forecast.py`, `inputs.py`, `network.py`), `fireline/react_satellite/` (`compatibility.py`, `env_provider.py`), and `fireline/react_historical/`.

```mermaid
flowchart TB
  SEED["Initial Fire State (64x64 @ 100 m)<br/>Any-hit aggregation from 20 m mask<br/>(34 px → 7 cells = 0.07 km²)"]
  ENV["Static Terrain & Fuel<br/>CONUS: validated FBFM40 (EPSG:5070)<br/>Non-CONUS: provisional WorldCover crosswalk"]
  WX["Causal Issue Weather (t0 persistence)<br/>Temp, RH, wind (u, v), 1h/10h/100h moisture"]
  COMPAT{"Environment<br/>Compatibility Gate"}

  SEED --> COMPAT
  ENV --> COMPAT
  WX --> COMPAT

  COMPAT -->|"CONUS validated"| PHY["Physics Priors (T0 → +48h, Δt=10 min)<br/>16-neighbor continuous travel-time solver<br/>1. isotropic_ca<br/>2. anisotropic_ca<br/>3. rothermel_travel_time"]
  COMPAT -->|"Non-CONUS provisional<br/>(user opt-in required)"| PHY_ONLY["Physics Engines Only<br/>(logistic+guided_net blocked)"]

  PHY --> FEAT["28 Spatial Channels (23 DIRECT + 5 priors)<br/>23 Regional Summary Features"]
  FEAT --> GATE["Growth Gate: logistic (24 params)<br/>Platt [0.4223, 0.5780], threshold=0.67"]
  FEAT --> UNET["Spatial Head: guided_net (69,613 params)<br/>Residual U-Net + physics prior_logit<br/>Platt [0.8454, -0.1756], threshold=0.20"]
  GATE --> FUSE["Monotonic History-Safe Fusion<br/>np.maximum.accumulate across 12/24/36/48 h<br/>Binary entropy uncertainty (bits)"]
  UNET --> FUSE
  FUSE --> OUT["Forecast Timeline<br/>Kelly Fire: 0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²<br/>True-north wind arrows (geodesic corrected)"]
```

### REACT-to-CONTAIN Handover

```mermaid
sequenceDiagram
  participant UI as Frontend (REACT)
  participant SAT as react_satellite / react_historical API
  participant STORE as In-Memory Handover Store
  participant CAPI as contain_interactive API
  participant SIM as fireline.contain Engine

  UI->>SAT: POST .../contain-handover (frame_index=0 or +12h..+48h)
  SAT->>SAT: Extract 64x64 EPSG:5070 grid, masks, terrain, fuel, t0 weather
  SAT->>SAT: Strip all future ground truth (future_gt_included = false)
  SAT->>STORE: Persist handover record (ho-* or sho-*)
  SAT-->>UI: { handover_id, state_semantics, crs, initial_area_km2 }
  UI->>CAPI: Navigate to #contain & POST /scenarios/import-handover
  CAPI->>STORE: Fetch via read-only get_handover_context(handover_id)
  alt Invalid / Expired ID
    CAPI-->>UI: HTTP 422 (recoverable by re-running REACT)
  else Valid Handover
    CAPI->>SIM: Construct terrain, fuels, valid mask, t0 weather persistence
    CAPI-->>UI: { scenario_ref, bounds, compatibility, semantics badge }
  end
```

---

## 6. CONTAIN — Autonomous Multi-Agent Optimization

Implemented in `fireline/contain/` (`units.py`, `capabilities.py`, `navigation.py`, `planning.py`, `predictive.py`, `simulation.py`, `feasibility.py`, `logistics.py`) and `fireline/contain_interactive/`.

- **Five canonical resource types (`fireline/contain/units.py`):** `hand_crew` (`control_line`, speed `2`, cap `6`, slope `42°`), `dozer` (`control_line`, speed `3`, cap `10`, slope `25°`), `engine` (`water`, speed `4`, cap `3000 L`, dose `1000 L`, slope `20°`), `helicopter` (`water`, aerial, speed `12`, cap `1600 L`, dose `800 L`), `air_tanker` (`retardant`, aerial, speed `20`, cap `4000 L`, dose `2000 L`, damping `0.91`).

```mermaid
flowchart TB
  CFG["Fleet Configuration<br/>Presets: limited / standard / expanded / no_intervention / custom<br/>5 Canonical Types: hand_crew, dozer, engine, helicopter, air_tanker"]
  DEP["Strict Placement & Terrain Validation<br/>Slope limit, burnable/passable cell check<br/>(No silent repositioning)"]
  NAV["Terrain-Aware Navigation<br/>Ground: slope-penalized off-road pathing<br/>Aerial: direct flight pathing"]
  PLAN["Rolling-Horizon Optimization<br/>(or Constrained / Predictive policy)<br/>Prioritize high-threat active front targets"]
  EXEC["Agent Lifecycle FSM<br/>IDLE → DISPATCHED → EN_ROUTE → WORKING<br/>→ RETURNING → REFILLING → COOLDOWN"]
  INT["Intervention Application<br/>control_line (obstruct spread)<br/>water (thermal suppression)<br/>retardant (rate damping)"]
  CHK["Constraint & Conservation Checks<br/>Capacity, dose, cooldown, slope limits,<br/>mass-balance conservation_ok = true,<br/>0 violations"]

  CFG --> DEP
  DEP --> NAV
  NAV --> PLAN
  PLAN --> EXEC
  EXEC --> INT
  INT -->|"Next 10-min tick<br/>(72 ticks = 12 h)"| PLAN
  EXEC --> CHK
  INT --> CHK
```

### Matched Uncontrolled vs. Controlled Evaluation

```mermaid
flowchart LR
  BASE["Identical Initial Conditions<br/>Same 64x64 grid, valid mask, fuel,<br/>DEM slope, t0 weather persistence,<br/>physics engine (aniso or roth), seed"]
  BASE --> UNC["Uncontrolled Branch<br/>WildfireSimEnv (0 agents)<br/>72 ticks (12 h, Δt = 10 min)"]
  BASE --> CTRL["Controlled Branch<br/>WildfireSimEnv + CONTAIN Fleet<br/>72 ticks (12 h, Δt = 10 min)"]
  UNC --> U_OUT["Uncontrolled Affected Area<br/>Kelly Fire std: 0.30 km²"]
  CTRL --> C_OUT["Controlled Affected Area<br/>Kelly Fire std: 0.17 km²"]
  U_OUT --> DIFF["Matched Comparison & Metrics<br/>Net avoided: +0.13 km²<br/>New-growth red.: 56.5%<br/>Strict 3-tick settled check: NOT declared contained"]
  C_OUT --> DIFF
  DIFF --> VIZ["Synchronized Visualization<br/>Side-by-side / Diff overlay / Avoided area<br/>Zero-JSON frame playback (18/18 actions)"]
```

---

## 7. BLACKOUT — Partial-Observability Architecture

Implemented in `fireline/blackout/` (`config.py`, `packet_store.py`, `quality_control.py`, `sensor_fusion.py`, `weather.py`, `transition_model.py`, `assimilation.py`, `forecasting.py`, `containment_v2.py`, `api.py`) and `fireline/release_profiles.py`.

```mermaid
flowchart TB
  PKT["Incoming Sensor & Weather Packets<br/>event_step (measurement) | available_step (arrival)<br/>Sources: DRONE_A, DRONE_B, SAT_A, GROUND_A"]
  GATE["Causal Packet Store<br/>(fireline/blackout/packet_store.py)<br/>Strict filter: available_step <= cutoff_step"]
  QC["Quality Control & Conflict Flagging<br/>Unit normalization, delayed-packet replay,<br/>contradiction detection"]
  REL["Empirical Sensor Reliability<br/>CAL01 LOCO confusion weights<br/>(Release profile isolated)"]
  WX["Robust Vector Wind Reconstruction<br/>(causal persistence; wind shifts flagged)"]
  BAYES["Bayesian State Assimilation<br/>F_full_uncertainty (age-structured filter)<br/>burn_duration=5, rate_scale=0.50, obs_weight=1.80"]
  TRANS["8-Neighbor Noisy-OR Transition<br/>64x64 local Cartesian grid, row 0 = SOUTH"]
  ENS["Paired Stochastic Forecast (M=256, seed=2026)<br/>Official Targets: burning_now, affected_now,<br/>new_affected_3 (+30m), new_affected_6 (+60m)<br/>Uncertainty: ensemble std + entropy (bits)"]
  CON["Fixed U1-U6 Containment Planner<br/>0 replenishment | capacities [8,10,12,6,14,9]<br/>Tactical: v2_candidate_gen_only (60 min)<br/>Strategic: v2_marginal_expected (120 min)"]

  PKT --> GATE
  GATE --> QC
  QC --> REL
  GATE --> WX
  REL --> BAYES
  WX --> TRANS
  TRANS --> BAYES
  BAYES --> ENS
  ENS --> CON
```

- **Official `U1–U6` fleet (`datasets/blackout/raw/core_reference/resources.csv`):**
  - `U1`: start `C0000`, `90 m/min`, cap `8`, cooldown `30 min`
  - `U2`: start `C0063`, `80 m/min`, cap `10`, cooldown `40 min`
  - `U3`: start `C4032`, `70 m/min`, cap `12`, cooldown `45 min`
  - `U4`: start `C4095`, `100 m/min`, cap `6`, cooldown `25 min`
  - `U5`: start `C0032`, `60 m/min`, cap `14`, cooldown `50 min`
  - `U6`: start `C2048`, `85 m/min`, cap `9`, cooldown `35 min`
- **Release-profile isolation:** `fireline/release_profiles.py` enforces strict separation between the `CAL01`-calibrated `mission_calibrated_blackout` profile (`outputs/blackout/blackout_submission.csv`, SHA-256 `a47446a4...1150a`) and zero-BLACKOUT-fitting Phase 9.2 `regime_adaptive` (`outputs/blackout_phase_9_2/blackout_submission.csv`, SHA-256 `b6e56d88...`).

---

## 8. Application Infrastructure & API Contracts

```mermaid
flowchart LR
  subgraph Browser["Chrome Client — React 19 / Vite 6 (:5173)"]
    PAGES["Overview | PreventRegion | ReactForecast<br/>SatelliteReact + SatelliteComparison<br/>ContainWorkspace + ContainMaps | Blackout"]
    PLAY["Client-Side Playback & Controls<br/>(Zero API calls for RGB opacity/zoom,<br/>CONTAIN scrubbing, or Grid basemap)"]
  end

  subgraph Server["FastAPI Backend (:8000, backend/app.py)"]
    CORE_API["Core API & WebSocket<br/>/api/v1/health, /capabilities, /jobs,<br/>/scenarios, /prevent/*, /react/*, /simulations, /ws"]
    ROUTERS["Mounted Module Routers<br/>prevent_geospatial | react_historical<br/>react_satellite | contain_interactive | blackout"]
    ASYNC["Background Job Execution<br/>+ In-Memory LRU / Handover Stores"]
    MODELS["Lazy / Startup Model Loader<br/>phase3_v1 | SegFormerWildfire v1.1 (CPU)<br/>F_full_uncertainty"]
  end

  subgraph Disk["Local Storage (Read-Only / Gitignored)"]
    ARTIF["artifacts/models/ & releases/"]
    CACHES["artifacts/react_satellite_cache/<br/>artifacts/prevent_geospatial_cache/<br/>artifacts/react_historical_cache/"]
    BO_OUT["outputs/blackout/blackout_submission.csv<br/>(Read-only protected artifact)"]
  end

  PAGES <-->|"JSON / PNG Blobs / WS"| CORE_API
  PAGES <-->|"JSON / PNG Blobs"| ROUTERS
  PLAY -.->|"Offline fallback: Grid"| PAGES
  ROUTERS --> ASYNC
  CORE_API --> MODELS
  ROUTERS --> MODELS
  MODELS --> ARTIF
  ROUTERS --> CACHES
  ROUTERS --> BO_OUT
```

### Mounted API Surface Summary

| Group | Prefix / Key Endpoints | Notes |
|---|---|---|
| Core & Legacy Sim | `/api/v1/health`, `/capabilities`, `/jobs/{job_id}`, `/scenarios*`, `/prevent/*`, `/react/*`, `/simulations*`, `/contain/*`, `WS /api/v1/ws/simulations/{session_id}` | `backend/app.py` |
| PREVENT Geospatial | `/default`, `/validate`, `/analyze`, `/jobs/{job_id}`, `/results/{analysis_id}`, `/results/{analysis_id}/layers` | `fireline/prevent_geospatial/api.py` |
| REACT Historical | `/api/v1/react/historical/incidents*`, `/forecasts*`, `/contain-handover`, `/handovers/{handover_id}` | `fireline/react_historical/api.py` |
| REACT Satellite | `/api/v1/react/satellite/scenes/search`, `/detections*`, `/comparison`, `/images/*.png`, `/compatibility`, `/forecasts*`, `/contain-handover`, `/handovers/{handover_id}` | `fireline/react_satellite/api.py` |
| CONTAIN Interactive | `/api/v1/contain/interactive/capabilities`, `/scenarios/*`, `/runs*` (`202` async + `/status`, `/frames`, `/agents`, `/interventions`, `/assignments`, `/comparison`) | `fireline/contain_interactive/api.py` |
| BLACKOUT | `/release-profiles`, `/scenarios`, `/terrain`, `/resources`, `/checkpoints/{scenario_id}`, `/state/{s}/{ck}`, `/forecast/{s}/{ck}`, `/diagnostics/{s}/{ck}`, `POST /contain/plan` | `fireline/blackout/api.py` |

---

## 9. Data Provenance & Causal Information Flow

```mermaid
flowchart TB
  subgraph Train["Historical Training & Selection (Frozen)"]
    T1["PyroStack 2019 (174 WF incidents)<br/>3-fold spatial CV"] --> M1["phase3_v1<br/>logistic + guided_net"]
    T2["Aug 2020 Global S2 Dataset<br/>(Pyro Gaurd, 2026-12-18)"] --> M2["SegFormerWildfire v1.1<br/>(SHA-256 pinned)"]
    T3["BLACKOUT CAL01<br/>(LOCO cross-checkpoint)"] --> M3["F_full_uncertainty<br/>(mission_calibrated_blackout)"]
  end

  subgraph Eval["Evaluation & Holdout Separation"]
    E1["PyroStack 2023 Dev Val<br/>(178 WF incl. Kelly Fire)"]
    E2["PyroStack 2014 D20<br/>(53 WF, >= 20.49 km gap)"]
    E3["BLACKOUT BLIND01 / BLIND02<br/>(Labels hidden; CSV protected)"]
    E4["PyroStack 2024 Holdout<br/>STRICTLY LOCKED & UNTOUCHED"]
  end

  subgraph Causal["Runtime Causal Guards"]
    C1["Satellite: acq_date <= target_date"]
    C2["Forecast: t0 weather persistence only"]
    C3["Handover: future_gt_included = false"]
    C4["BLACKOUT: available_step <= cutoff_step"]
  end

  M1 --> E1
  M1 --> E2
  M2 -->|"Unexposed to 2023"| E1
  M3 -->|"Zero label access"| E3
  E4 -.->|"BLOCKED BY GUARD"| C2
  C1 --> C2 --> C3
  C4 --> E3
```
