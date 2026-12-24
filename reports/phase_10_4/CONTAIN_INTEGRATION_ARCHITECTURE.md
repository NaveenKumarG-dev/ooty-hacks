# CONTAIN Integration Architecture

**Milestone 10.4** · Branch: `feat/phase-10.4-interactive-contain`

## 1. Thin Integration Architecture

Phase 10.4 integrates the canonical existing CONTAIN scientific engine into FIRELINE via a thin, non-duplicating orchestration package (`fireline/contain_interactive/`) and a dedicated React/Leaflet workspace (`frontend/src/ContainWorkspace.jsx`, `frontend/src/ContainMaps.jsx`), reusing the shared directional wind renderer (`frontend/src/windVectors.jsx`).

```mermaid
flowchart LR
  subgraph REACT["Frozen REACT Services"]
    H["HistoricalReactService\n(ho-* public context)"]
    S["SatelliteReactService\n(sho-* public context)"]
    L["load_causal_checkpoint()\n(zero future bands)"]
  end

  subgraph CI["fireline/contain_interactive"]
    SL["scenario_loader.py"]
    RES["resources.py"]
    GEO["geospatial.py\n(O(1) warp LUT)"]
    SVC["service.py\n(InteractiveContainService)"]
    API["api.py\n(/api/v1/contain/interactive/*)"]
  end

  subgraph CORE["Canonical Unmodified Scientific Engine"]
    SIM["fireline.contain.simulation.Simulation"]
    PLAN["fireline.contain.planning.POLICIES"]
    NAV["fireline.contain.navigation.routes"]
    FEAS["fireline.contain.feasibility.assess_feasibility"]
    ENV["fireline.react.environment.WildfireSimEnv"]
  end

  subgraph UI["Frontend Workspace"]
    WS["ContainWorkspace.jsx"]
    MAPS["ContainMaps.jsx\n(Dual synced Leaflet)"]
    WV["windVectors.jsx"]
  end

  H & S & L --> SL --> SVC
  RES --> SVC
  GEO --> SVC
  SVC --> SIM
  SIM --> PLAN & NAV & ENV
  SVC --> FEAS
  SVC <--> API <--> WS --> MAPS --> WV
```

## 2. Key Design Decisions

1. **Zero engine duplication:** Both uncontrolled (`policy="none"`) and controlled branches call `fireline.contain.simulation.Simulation` over unmodified `WildfireSimEnv` and `fireline.predictive.inputs.engines` (`aniso` or `grouped`).
2. **Deepcopy safety fix:** `Simulation.__init__` deep-copies its input `env`; `InteractiveContainService._execute_run` explicitly reads `sim_unc.env` and `sim_ctrl.env` (never the untouched input copies).
3. **Public handover boundaries:** Added minimal read-only `HistoricalContainHandoverContext` + `get_handover_context()` to `HistoricalReactService` matching `SatelliteReactService.get_handover_context()`, avoiding private dictionary coupling.
4. **Precomputed warp lookup table:** `GridGeoContext` computes ONE `rasterio.warp.reproject` nearest-neighbor index map (`64×64` source CRS → north-up `EPSG:3857`) per scenario so PNG overlay generation takes `< 1 ms` per frame.
5. **Non-blocking execution:** Runs on a bounded `ThreadPoolExecutor(max_workers=2)` with cooperative `threading.Event` cancellation and WebSocket stage updates (`/api/v1/ws/contain/runs/{run_id}`).
6. **Zero-API timeline playback:** Compact `timeline_agents` and `frames_metrics` are returned inside `/result`; playback scrubs discrete recorded frames client-side while preloading nearby PNG overlays.
7. **Stacking context isolation:** `.ct-map-card` sets `isolation: isolate; z-index: 1` so Leaflet panes never overlay mobile navigation bars, and both comparison map panes remain permanently mounted to prevent detach/`NaN` errors when toggling `Diff overlay` ↔ `Side-by-side`.
