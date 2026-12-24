# Backend Architecture — Phase 11.0 (Modular)

## Request Flow Diagram

```mermaid
flowchart TD
  Client["React / Vite Frontend (:5173) or TestClient"] --> MW["Request-ID Middleware<br/>(backend/core/logging.py)"]
  MW --> CORS["CORSMiddleware & Exception Handlers<br/>(backend/core/exceptions.py)"]
  CORS --> Auth["Shared Auth<br/>(backend/core/auth.py)"]
  Auth --> Router["Central Router Registry<br/>(backend/api/router.py)"]

  subgraph V1["Modular v1 Routers (backend/api/v1/)"]
    SYS["system.py"]
    PRE["prevent.py"]
    REA["react.py"]
    CON["contain.py"]
    SIM["simulation.py (+ WS)"]
  end

  subgraph DOM["Canonical Domain Routers (fireline/*/api.py — unchanged)"]
    PGEO["prevent_geospatial"]
    RHIST["react_historical"]
    RSAT["react_satellite"]
    CINT["contain_interactive"]
    BLK["blackout"]
  end

  Router --> V1
  Router --> DOM

  V1 --> DEP["Dependencies (get_runtime)"]
  DEP --> RT["AppRuntime<br/>(backend/state/runtime.py)<br/>sessions · jobs · sockets · cache · ThreadPoolExecutor"]
  RT --> PIPE["fireline.integration.Pipeline<br/>(single loaded model instance)"]

  DOM --> SVCS["Lifespan-managed Services<br/>(backend/core/lifespan.py)"]
  SVCS --> PIPE
  SVCS --> ENG["Scientific Engines (unchanged)<br/>CFFDRS v3 · SegFormer v1.1 · phase3_v1 · WildfireSimEnv · F_full_uncertainty"]
```

## Key Architectural Properties

1. **Composition Root Only:** `backend/app.py` wires settings, middleware, handlers, lifespan, and routers in `58` lines.
2. **Strict Instance Isolation:** Every `create_app()` call constructs its own `BackendSettings` and `AppRuntime` (no module-level mutable dicts or locks).
3. **Single Model Initialization:** `lifespan.py` loads `Pipeline` once per app instance inside the executor and shares it across legacy routes, `HistoricalReactService`, and `SatelliteReactService`.
4. **Deterministic Teardown:** `finally:` closes `contain_interactive`, `react_satellite`, `react_historical`, clears `runtime` maps/sockets, shuts down `ThreadPoolExecutor(wait=True)`, and closes `Pipeline`.
5. **Reused Domain Routers:** All 5 existing `fireline/*/api.py` routers remain untouched, avoiding duplicate orchestration code.
