# FIRELINE — Phase 10.3: REACT Existing Architecture & Scientific Capability Audit

**Date:** 2026-12-23  
**Branch:** `feat/phase-10.3-interactive-react` (branched from `main` at `11cfc49`, Phase 10.2.3 PREVENT v3 UI refinement)  
**Locked 2024 Holdout Status:** **Strictly untouched / unopened** (allowlist restricted to `datasets/PyroStack/fires_2019` and `datasets/PyroStack/fires_2023`)

---

## 1. Canonical Production Pipeline Authority

Authoritative production engine selection is established strictly from [`fireline/release_profiles.py`](../../fireline/release_profiles.py), [`releases/phase52_v4.zip`](../../releases/phase52_v4.zip) (`model_selection.json`), [`reports/phase_3/PHASE_3_CONSOLIDATED_REPORT.md`](../phase_3/PHASE_3_CONSOLIDATED_REPORT.md), [`reports/phase_5_1/PHASE_5_1_CONSOLIDATED_REPORT.md`](../phase_5_1/PHASE_5_1_CONSOLIDATED_REPORT.md), and [`reports/phase_5_2/spread.md`](../phase_5_2/spread.md) — **not** by newest timestamp:

| Authority Item | Value | Verified SHA-256 |
|---|---|---|
| Release Profile | `production_core_fireline` | Registry in `fireline/release_profiles.py` |
| Bundled Archive | `releases/phase52_v4.zip` (4,127,873 B, 33 files, `locked_test_authorized: false`) | `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` |
| Legacy Phase 3 Archive | `releases/phase3_v1.zip` | `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf` |
| Phase 6 Integration Archive | `releases/fireline_phase6_integration.zip` | `50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8` |
| Official BLACKOUT Submission | `outputs/blackout/blackout_submission.csv` (40,960 rows) | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` |
| **Canonical Production REACT Model** | **`logistic+guided_net` (`phase3_v1`)** | Verified inside `releases/phase52_v4.zip` |
| **Canonical Physics Engines** | **Phase 2.1 `anisotropic_ca` (default), `isotropic_ca`, `rothermel_travel_time`** | Params embedded in `model_selection.json["physics"]` |

**Why `logistic+guided_net` (`phase3_v1`) remains the production default:**
- Phase 5.1 tested `adaptive`, `fusion`, `joint`, `direct_cal`, `single`, and `history` heads; the decision retained `phase3_v1` (`logistic+guided_net`) because `adaptive` dropped 12 h recall to 16.5% (`−9.04 pp` overall) while reducing false growth.
- Phase 5.2 tested `augment_rank`, `native_rank`, and `context_rank` U-Nets trained without simulated arrival channels; `native_rank` reduced false growth by `9.90 pp` vs `v1` but lost `7.57 pp` recall, added `0.607 km²` MAE, and failed to improve growth IoU (`−0.0096`). Decision explicitly kept `v1` (`logistic+guided_net`).

**Embedded Phase 2.1 physics parameters (`model_selection.json`):**
- `isotropic_ca`: `rate = 0.004` m/s
- `anisotropic_ca`: `rate = 0.005` m/s, `wind = 0.08`
- `rothermel_travel_time` (`grouped`): `rate = 0.2`, `waf = 0.7`, `grass = 0.25`, `woody = 2.0`, `use_canopy_waf = True`
- `burn_duration_min`: `120.0`

---

## 2. Component Inventory & Classification

| Component / File | Role | Classification | Notes / Phase 10.3 Action |
|---|---|---|---|
| `releases/phase52_v4.zip` | Frozen production model bundle (33 files) | **Frozen and protected** | Reuse read-only via `Pipeline`; verify SHA-256 on startup. Never modify. |
| `releases/phase3_v1.zip`, `releases/fireline_phase6_integration.zip` | Archived frozen release bundles | **Frozen and protected** | Never modify; verify SHA-256 in regression audit. |
| `outputs/blackout/blackout_submission.csv` | Official BLACKOUT competition submission | **Frozen and protected** | Never modify; verify SHA-256 unchanged. |
| `fireline/release_profiles.py` | Authoritative release profile registry & compatibility guards | **Reusable without modification** | Read-only reference for `production_core_fireline`. |
| `fireline/react/environment.py` (`WildfireSimEnv`, `SimulationScenario`, `WeatherState`) | 64×64 @ 100 m, 10-min simulation env | **Reusable without modification** | Used internally by `simulate()` and physics-only forecasts. |
| `fireline/react/models.py` (`IsotropicCAModel`, `AnisotropicCAModel`, `RothermelTravelTimeModel`) | 16-neighbor Dijkstra / travel-time wavefront solver (Numba-accelerated) | **Reusable without modification** | Core physics engines invoked via `fireline.predictive.inputs.engines()`. |
| `fireline/react/rothermel.py` & `fuel_models.py` | Rothermel (1972) + Scott & Burgan (2005) FBFM40 table | **Reusable without modification** | Fuel validation & physics spread. |
| `fireline/predictive/network.py` (`ProgressionNet`) | Compact 2-level U-Net (69,073 / 69,613 params) | **Frozen and protected** | Loaded strictly from `releases/phase52_v4.zip`. |
| `fireline/predictive/inputs.py` (`HOURS`, `DIRECT`, `CHANNELS`, `simulate`, `features`, `summaries`, `overlap`, `project`) | Feature builder, physics rollout wrapper, exact 300 m overlap projection | **Reusable without modification** | Reuse `overlap()` & `project()` for native 300 m evaluation and `simulate()` for physics-only / retrospective weather modes. |
| `fireline/predictive/forecast.py` (`Predictor`, `Prediction`, `from_canonical`) | Phase 3 `logistic+guided_net` inference | **Reusable without modification** | Called via `Pipeline._predict` (and `from_canonical` semantics). |
| `fireline/refinement/spatial.py` (`Refined`) | Phase 5 `phase5_v2` (`expanded_fusion`) candidate loader | **Reusable with an adapter** | Candidate/alternative mode exposed as non-default with clear label. |
| `fireline/selection/forecast.py` (`Candidate`, `MODES`, `LATER`) | Phase 5.1 calibrated & second-issue (`history`) heads | **Reusable with an adapter** | `adaptive` / `history` exposed only when eligible (`history` requires `t_k - t_{k-1} == 12 h`). |
| `fireline/selection/forcing.py` (`Sequence`, `forecast`) | Strict causal hourly forecast weather adapter | **Reusable with an adapter** | Rejects non-forecast weather for operational mode; retrospective historical weather uses separate explicitly labeled adapter path. |
| `fireline/research/spread.py` (`Spread`) | Phase 5.2 research U-Nets (`augment_*`, `native_*`, `context_*`) | **Experimental and unsuitable for production integration** *(opt-in experimental)* | `native_rank` exposed strictly as labeled experimental comparison; `context_*` requires extra observed context layers (`fline` often all-NaN). |
| `fireline/integration/pipeline.py` (`Pipeline`) | Thread-safe CPU boundary wrapping `releases/phase52_v4.zip` | **Reusable with an adapter** | Reuse single `app.state.pipeline` instance (RLock-protected, zero duplicate weight loads). |
| `fireline/integration/contracts.py` (`Environment`, `Forecast`, `Spatial`, `Weather`) | Pydantic v1.1 wire contracts & locked-holdout guards | **Reusable without modification** | Preserve existing `/api/v1/react/forecast` contract intact. |
| `fireline/integration/scenario.py` (`Scene`, `development_input`) | North-up `64×64 @ 100 m` translator & WGS84 GeoJSON converter | **Reusable with an adapter** | `development_input()` hardcodes `fire_timestamps_utc[0]`; new adapter generalizes checkpoint selection `t_k` with strict causal band reads. |
| `fireline/data/adapters/pyrostack.py` (`PyroStackAdapter`, `_resolve_src_crs`, `_reproject_layer_to_grid`) | PyroStack GeoTIFF ingestion & mask-aware reprojection | **Reusable with an adapter** | Note: Windows Python 3.11 GDAL/PROJ reads PyroStack CRS as `LOCAL_CS["NAD83 / Conus Albers", ...]`; adapter supplies explicit `known_local_cs_crs_override="EPSG:5070"` and reads ONLY bands `<= t_k` during inference. |
| `fireline/data/discovery.py` (`resolve_pyrostack_layers`, `discover_pyrostack_incidents`) | File discovery (`discover_pyrostack_incidents` scans ALL `fires_*` dirs!) | **Requires extension** *(do NOT call `discover_pyrostack_incidents`)* | Reuse `resolve_pyrostack_layers()` per allowlisted incident only; **never** call `discover_pyrostack_incidents()` because it enumerates every `fires_*` directory including locked 2024. |
| `fireline/data/splits_v2.py` | Split metadata (2019/2023/2024) | **Frozen and protected** | Read only pre-generated `reports/phase_1_1/split_assignments_v2.csv` filtered immediately to `year in (2019, 2023)`. Note: `conus_weather_ready` did NOT exclude 4 CONUS incidents missing `fbfm40`; new validator checks `fbfm40` explicitly. |
| `fireline/evaluation/metrics.py` | IoU, Dice, Precision, Recall, growth IoU, MAE/bias, Chamfer, Hausdorff p95, direction error | **Reusable without modification** | Reused directly by the isolated retrospective evaluation service. |
| `fireline/react_historical/` *(new package)* | Allowlisted catalogue, causal checkpoint loader, forecast job manager, EPSG:3857 raster overlay generator, isolated retrospective evaluator, CONTAIN handover store | **Missing** | Build in Milestones 10.3.2–10.3.3. |
| `backend/app.py` | FastAPI server, lifespan `Pipeline`, ThreadPoolExecutor, auth dependency `authenticated_owner`, WebSockets | **Requires extension** | Mount additive `fireline.react_historical.api` router (`/api/v1/react/historical/*` + WS) sharing `app.state.pipeline` and `authenticated_owner`. Zero breaking changes to existing routes. |
| `fireline/prevent_geospatial/api.py` & `frontend/src/PreventRegion.jsx` | Phase 10.2.3 Leaflet map workspace, basemaps, layer controls, compact KPI strip, tabbed side panel, CSS design system | **Reusable with an adapter** | Reuse visual conventions, basemaps (`Sat`/`Topo`/`Street`/`Grid`), `ResizeObserver` sizing, compact CSS variables, and error/tile-failure patterns. |
| `frontend/src/main.jsx` (`Dashboard` Forecast view) | Static 2-scenario SVG `Terrain` forecast page | **Requires extension** | Replace `page === "forecast"` body with new `frontend/src/ReactForecast.jsx` component; preserve Overview, Risk, Contain (add handover banner), Simulation, Blackout untouched. |
| `frontend/src/Terrain.jsx` | Non-georeferenced canvas SVG map (Overview/Simulation/Contain) | **Reusable without modification** | Keep untouched for Overview, Simulation, and legacy Contain so zero regression occurs. |
| `frontend/src/data.js` | Fetch wrapper & offline fallback helper | **Reusable with an adapter** | Reuse `api()` helper (handles bearer token & abort timeouts cleanly). |
| CONTAIN interactive optimizer handover | Reference-based transfer from validated REACT forecast to Phase 10.4 CONTAIN | **Missing** | Implement server-side handover store + "Open in CONTAIN" transfer context banner in `Contain` (full interactive CONTAIN optimizer belongs to Phase 10.4). |

---

## 3. Scientific Capability Matrix

Capabilities verified strictly from frozen artifacts (`releases/phase52_v4.zip`), `Pipeline`, `PyroStack` 2019/2023 raw structure, and Phase 3/5.1/5.2 validation reports:

| Capability | Status / Exact Value | Source / Evidence |
|---|---|---|
| Supported input datasets (Phase 10.3) | `datasets/PyroStack/fires_2019/cubes` (501 dirs), `datasets/PyroStack/fires_2023/cubes` (349 dirs) — **850 total** (`547` CONUS w/ ≥2 FEDS, minus `4` missing `fbfm40` = **`543` eval+infer ready**; `184` CONUS w/ 1 FEDS = infer-only; `119` AK = unavailable due to 100% NaN RTMA) | `reports/archive_phase1/pyrostack_inventory.csv` (filtered to 2019/2023), `reports/phase_1_1/split_assignments_v2.csv` |
| Input formats | GeoTIFF stacks (`farea`, `fline`, `nfp`, `frp`, `elev`, `slpd`, `asp`, `cc`, `fbfm40`, `ws`, `wd`, `m1`, `m10`, `m100`, `lh`, `lw`, `t2m`, `d2m`, `sp`, `tp`) + `fire_times.csv` | `configs/adapters/pyrostack.yaml`, `fireline/data/discovery.py` |
| Required environmental variables | `elevation_m`, `slope_deg`, `aspect_deg`, `fuel_model_40` (FBFM40), `wind_speed_ms`, `wind_dir_deg`, `dead_fm_1h_pct`, `dead_fm_10h_pct`, `dead_fm_100h_pct`, `live_herb_fm_pct`, `live_woody_fm_pct`, `temperature_c`, `precip_cum_daily_mm` (24 h prior for PREVENT/Scene) | `fireline/integration/scenario.py`, `fireline/predictive/forecast.py` |
| Optional environmental variables | `canopy_cover_pct`, `frp_w_m2` (frozen predictor uses 0 when absent), `roads_mask`, `dewpoint_c`, `surface_pressure_hpa`, `fuel_model_13`, `existing_veg_type`, `fline` (frequently all-NaN) | `fireline/integration/contracts.py`, raw cube audit |
| Native spatial resolution (PyroStack) | `farea`/`frp`/`fline`: **`300 m`** (`30×30` to `150×120+`); LANDFIRE terrain/fuel: `30 m`; RTMA weather: `600 m`; ERA5-Land `t2m`/`d2m`/`sp`/`tp`: `9,000 m` | `configs/adapters/pyrostack.yaml`, inventory audit |
| Model input spatial grid | North-up **`64 × 64 @ 100 m` (`6.4 × 6.4 km`)**, `EPSG:5070` (Albers Equal Area Conic). Reprojected to `EPSG:3857` strictly for Leaflet rendering. | `fireline/core/constants.py`, `fireline/integration/scenario.py` |
| Native observation cadence | FEDS fire: **`12 h`** (mode = 12.0 h across all 665 multi-step 2019/2023 cubes; occasional gaps handled explicitly); weather: **`1 h`** | Inventory audit |
| Supported forecast horizons | First-issue models (`logistic+guided_net`, `phase5_v2`, `adaptive`, `native_rank`, physics-only): **`[12, 24, 36, 48] h`**. Second-issue `history`: **`[12, 24, 36] h`**. | `model_selection.json`, `fireline/selection/forecast.py` |
| Minimum required historical observations | First-issue / physics-only: **`1`** nonempty `farea` observation at `t_k` + **`≥24 h`** prior hourly weather (or ≥1 h for `ws..lw`). `history`: **`2`** observations separated by exactly `12 h`. | `development_input()`, `Candidate.predict()` |
| Supported initial fire state | **Cumulative affected-area mask (`farea > 0`)**. Active-burning perimeter is **NOT** reliably available (`fline` often NaN/empty). | Raw cube audit |
| Physics-only forecasting | **Supported** via Phase 2.1 `anisotropic_ca`, `isotropic_ca`, `rothermel_travel_time` (`simulate()` + 10-min arrival rasters; discrete horizons `[12, 24, 36, 48] h`). | `fireline/predictive/inputs.py` |
| Hybrid forecasting | **Supported** — canonical default **`logistic+guided_net` (`phase3_v1`)**; optional candidate `phase5_v2` & `adaptive`; experimental `native_rank`. | `releases/phase52_v4.zip` |
| Active-burning prediction | **Unsupported / Unavailable** — frozen REACT predicts cumulative and newly affected area only. | `fireline/predictive/forecast.py` |
| Cumulative affected-area prediction | **Supported** (`cumulative_mask`, `cumulative_burned_cells`, `cumulative_burned_area_km2` at `100 m` model tile & projected `300 m` native overlap). | `fireline/selection/offline.py` |
| Newly affected-area prediction | **Supported** (`new_burn_mask`, `new_burned_cells`, `new_burned_area_km2`, `new_burn_probability`). | `fireline/selection/offline.py` |
| Supported probability outputs | Per-cell `new_burn_probability ∈ [0, 1]` (Platt-calibrated on 2019 OOF, cumulative max across horizons) + event-level `growth_probability ∈ [0, 1]`. **Not empirically guaranteed confidence.** | `fireline/predictive/forecast.py`, `reports/phase_5_2/spread.md` |
| Available uncertainty outputs | Per-cell **binary Shannon entropy (bits)** `H(p) ∈ [0, 1]`. **Measures pixel ambiguity only; calibrated confidence intervals are UNAVAILABLE.** | `fireline/selection/offline.py` |
| Forecast weather requirements | **`issue_persistence`** (causal operational-style replay; default): weather `<= t_k` held constant. **`retrospective_historical_weather`**: hourly observed/reanalysis PyroStack weather `[t_k, t_k+H]` (non-causal hindcast, supported by `logistic+guided_net`, `phase5_v2`, `adaptive`, and physics-only engines). Archived operational NWP forecasts (HRRR/GFS) are **unavailable**. | `fireline/selection/forcing.py`, `fireline/predictive/inputs.py` |
| Hardware requirements | **CPU default** (NumPy + PyTorch CPU threads=2 + optional Numba JIT). RTX 4050 CUDA exists locally (`torch 2.5.1+cu121`) but CPU inference is already ~60–400 ms and matches frozen archive verification exactly. | `reports/phase_3/runtime.json`, `reports/phase_5_2/verification.md` |
| Expected inference latency (CPU) | `logistic+guided_net`: ~`229 ms` median / `285 ms` p95 (`428 ms` warmup); `native_rank`: ~`59 ms` (excludes raster I/O & PNG rendering). | `reports/phase_3/runtime.json`, `reports/phase_5_2/verification.md` |
| Historical evaluation compatibility | **Supported** on native `300 m` FEDS grid via exact `overlap()`/`project()` weights when future `farea` bands exist at exact target timestamps `t_k + h`. Separate from inference eligibility. | `fireline/predictive/inputs.py`, `fireline/evaluation/metrics.py` |
| Offline inference compatibility | **Fully offline** — reads local `datasets/PyroStack/fires_{2019,2023}` + local `releases/phase52_v4.zip`. Basemap tiles have explicit `Grid` offline fallback. | `backend/app.py`, `PreventRegion.jsx` |

---

## 4. Dependency Map

```mermaid
flowchart LR
    subgraph Raw["Allowed Datasets (Read-Only)"]
        P19["PyroStack fires_2019/cubes"]
        P23["PyroStack fires_2023/cubes"]
        INV["pyrostack_inventory.csv + split_assignments_v2.csv (2019/2023 filter)"]
    end

    subgraph Frozen["Frozen Production Artifacts"]
        ZIP["releases/phase52_v4.zip (SHA-256 verified)"]
        PIPE["fireline.integration.Pipeline (app.state.pipeline, RLock)"]
    end

    subgraph NewPkg["fireline/react_historical/ (Additive)"]
        CAT["catalogue.py (allowlist + metadata index)"]
        LOAD["loader.py (causal band I/O + EPSG:5070->100m window)"]
        GEO["geospatial.py (EPSG:5070->3857 warp + PNG + GeoJSON)"]
        SVC["service.py (job manager + cache + cancel + handover)"]
        EVAL["evaluator.py (isolated future FEDS loader + metrics.py)"]
        API["api.py (/api/v1/react/historical/* + WS)"]
    end

    subgraph UI["Frontend (React + Vite + Leaflet)"]
        RF["ReactForecast.jsx (Forecast page)"]
        CONTAIN["Contain handover banner (Phase 10.4 ready)"]
    end

    P19 --> CAT
    P23 --> CAT
    INV --> CAT
    P19 --> LOAD
    P23 --> LOAD
    ZIP --> PIPE
    LOAD --> SVC
    PIPE --> SVC
    GEO --> SVC
    P19 -.->|"strictly post-forecast"| EVAL
    P23 -.->|"strictly post-forecast"| EVAL
    EVAL --> API
    CAT --> API
    SVC --> API
    API --> RF
    RF -->|"Open in CONTAIN (handover_id)"| CONTAIN
```

---

## 5. Phased Implementation Plan

1. **Milestone 10.3.2 — Catalogue, Causal Loader, Production Adapter & API:**
   - `fireline/react_historical/allowlist.py`: Hard dataset allowlist (`2019`, `2023`), regex ID guard, path-traversal guard, zero 2024 access.
   - `fireline/react_historical/catalogue.py`: Fast persistent JSON metadata index (gitignored runtime cache under `artifacts/react_historical_cache/`) built from allowlisted 2019/2023 inventory + split exposure metadata + per-incident validation (checks `fbfm40`, `ws`/`wd`, `farea`, `n_feds_steps`, `crs`, `CONUS` bounds, `j >= 24`). Separates `inference_eligible` from `evaluation_eligible`. Curated small demonstration set covering varied years, fire types, grid shapes, and regions.
   - `fireline/react_historical/loader.py`: Strict causal PyroStack GeoTIFF loader (`LOCAL_CS -> EPSG:5070` explicit override), reads ONLY fire band `<= t_k` (never future bands), builds exact north-up `64×64 @ 100 m` window anchored at `t_k` centroid (and captures native `300 m` `t_k` metadata & coverage fraction), prepares `issue_persistence` OR `retrospective_historical_weather` forcing.
   - `fireline/react_historical/geospatial.py`: Reprojects `EPSG:5070` rasters cleanly into north-up `EPSG:3857` PNG data URLs with exact `EPSG:4326` overlay bounds (no 4-corner skew!), generates crisp nearest-neighbor masks/categorical overlays and GeoJSON vector boundaries (`EPSG:4326`), computes all scientific areas strictly from native projected cell dimensions (`300 m -> 0.09 km²`, `100 m -> 0.01 km²`).
   - `fireline/react_historical/evaluator.py`: Architecturally separated post-forecast evaluator reading future FEDS `farea` bands strictly after inference finishes, projecting predictions onto the native `300 m` grid with `fireline.predictive.inputs.overlap()`/`project()`, and reusing `fireline.evaluation.metrics`.
   - `fireline/react_historical/service.py`: Bounded thread-pool job manager reusing `app.state.pipeline`, stage-based real progress, LRU result cache with provenance-complete keys, cooperative cancellation, WebSocket/polling notifications, and validated Phase 10.4 CONTAIN handover store (zero future labels).
   - `fireline/react_historical/api.py`: Additive FastAPI router + WS mounted in `backend/app.py`.
2. **Milestone 10.3.3 — Interactive React Forecast Workspace:**
   - `frontend/src/ReactForecast.jsx`: Compact viewport-bounded workspace matching Phase 10.2.3 aesthetics (`Sat`/`Topo`/`Street`/`Grid` Leaflet basemaps, searchable/filterable incident browser, checkpoint selector, capability-driven model/horizon/weather configuration, real execution status, synchronized frame timeline with play/pause/step/scrub/speed/restart, layer toggles/opacity/legends/native-resolution notice, compact KPI strip, tabbed `Summary` / `Environment` / `Model` / `Evaluation` analysis panel, area growth SVG chart, and "Open in CONTAIN" transfer button).
   - Minimal handover context receiver in `frontend/src/main.jsx` `Contain` view so transferred forecast context renders clearly without modifying existing Phase 6/10 containment behavior.
3. **Milestone 10.3.4 — Verification, Regression, Real Chrome E2E & Reports:**
   - Automated unit/integration/causality/geospatial/API tests (`tests/test_react_historical.py`).
   - Direct engine equivalence check vs `Pipeline.forecast()` & `Predictor.predict()` on real 2019/2023 incidents.
   - Full regression suite (`py -3.11 -m pytest`).
   - Live FastAPI + React real Chrome Playwright E2E test (`frontend/test/e2e_phase10_3.mjs`) capturing real screenshots across multiple incidents, years, grid shapes, evaluation comparison, CONTAIN handover, invalid config, and offline mode.
   - Write all 10 required reports in `reports/phase_10_3/` and deliver final verdict.
