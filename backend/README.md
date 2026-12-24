# PYROSENTINEL Backend

*Autonomous Wildfire Intelligence & Containment System*

Modular FastAPI transport over `fireline.integration.Pipeline` and the canonical `fireline/*` domain routers. Loads `releases/phase52_v4.zip` and registers `integration/phase6/inputs` during application lifespan — no model or simulation work runs on module import. *(Internal package name `fireline` and `FIRELINE_*` environment variables are retained for compatibility.)*

## Architecture

```text
backend/
├── app.py                # Composition root (58 lines): create_app() + ASGI app
├── core/
│   ├── config.py         # BackendSettings dataclass + load_settings()
│   ├── exceptions.py     # BackendError, error_response(), exception handlers
│   ├── logging.py        # Request-ID middleware & structured logger helper
│   ├── auth.py           # Shared HTTP & WebSocket auth (loopback + bearer/cookie)
│   ├── dependencies.py   # FastAPI Depends helpers (get_runtime, get_settings, get_pipeline)
│   └── lifespan.py       # Executor, single Pipeline, runtime, & domain service lifecycle
├── state/
│   └── runtime.py        # Instance-scoped AppRuntime (sessions, jobs, sockets, cache)
├── schemas/
│   └── common.py         # Shared Pydantic error & job/session envelope schemas
└── api/
    ├── router.py         # Registers v1 routers + 5 canonical fireline/*/api.py routers
    └── v1/
        ├── system.py     # /health, /capabilities, /jobs/{job_id}, /scenarios*
        ├── prevent.py    # /prevent/* (legacy pipeline)
        ├── react.py      # /react/forecast, /react/forecasts/{scenario_id} (legacy pipeline)
        ├── contain.py    # /contain/optimize, /contain/plans/*, /contain/diagnostics/*
        └── simulation.py # /simulations* + /ws/simulations/{session_id}
```

Domain routers implemented directly inside `fireline/` (`prevent_geospatial`, `react_historical`, `react_satellite`, `contain_interactive`, `blackout`) are mounted unchanged by `backend/api/router.py` to avoid duplication.

## Install and Run

```powershell
py -3.11 -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
py -3.11 -m pip install -r backend/requirements.txt
py -3.11 -m pip install --no-deps -e .
py -3.11 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Both `backend.app:app` and `backend.app:create_app --factory` are supported. OpenAPI documentation is served at `/docs`.

## Configuration (Environment Variables)

| Variable | Default | Purpose |
|---|---|---|
| `FIRELINE_ARCHIVE` | `releases/phase52_v4.zip` | Frozen model archive path |
| `FIRELINE_INPUTS_DIR` | `integration/phase6/inputs` | Trusted scenario JSON directory |
| `FIRELINE_API_TOKEN` | *(unset; loopback only)* | Bearer/cookie token for remote access |
| `FIRELINE_MAX_SESSIONS` | `64` | Active simulation session cap |
| `FIRELINE_MAX_JOBS` | `128` | Background job queue cap |
| `FIRELINE_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated CORS allowlist |
| `FIRELINE_TORCH_THREADS` | `2` | CPU PyTorch thread count |
| `FIRELINE_DETECTION_DEVICE` | `cpu` | Device for `SegFormerWildfire` v1.1 |

## Adding a New Endpoint

1. Add a route module under `backend/api/v1/` (or a domain `api.py` under `fireline/<domain>/` when tightly coupled to a scientific engine).
2. Resolve dependencies via `authenticated_owner` and `get_runtime` — avoid module-level mutable globals.
3. Register the router inside `backend/api/router.py`.
4. Add contract tests under `tests/test_backend_modularization.py`.

## Verification

```powershell
py -3.11 -m pytest -q tests/test_backend_modularization.py tests/test_backend_api.py
```

See [`../reports/backend_modularization/BACKEND_MODULARIZATION_CONSOLIDATED_REPORT.md`](../reports/backend_modularization/BACKEND_MODULARIZATION_CONSOLIDATED_REPORT.md) for full Phase 11.0 audit, OpenAPI diff, performance, and scientific equivalence evidence.
