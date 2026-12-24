# Refactoring Plan — Phase 11.0 Backend Modularization

## Design Principle

Keep refactoring **lean, idiomatic, and strictly behaviour-preserving**. Do **not** create empty placeholder modules, duplicate existing `fireline/` routers/services, or modify any scientific engine.

## Target Module Layout

```text
backend/
├── __init__.py
├── app.py                   # Lightweight composition root (~58 lines): create_app() + app
├── core/
│   ├── config.py            # BackendSettings dataclass + load_settings()
│   ├── exceptions.py        # BackendError, utc_now(), error_response(), handlers
│   ├── logging.py           # get_logger(), resolve_request_id(), request middleware
│   ├── auth.py              # Shared is_local_peer(), HTTP & WebSocket auth
│   ├── dependencies.py      # FastAPI Depends helpers (get_runtime, get_settings, get_pipeline)
│   └── lifespan.py          # Startup/shutdown of Pipeline, executor, runtime, and fireline services
├── state/
│   └── runtime.py           # AppRuntime isolated container (sessions, jobs, sockets, forecast_cache)
├── schemas/
│   └── common.py            # Shared response envelope models (ErrorEnvelope, JobSummary, DeleteSessionResponse)
└── api/
    ├── router.py            # Registers v1 routers + 5 canonical fireline/*/api.py routers
    └── v1/
        ├── system.py        # /health, /capabilities, /jobs/{id}, /scenarios*
        ├── prevent.py       # /prevent/* (legacy pipeline)
        ├── react.py         # /react/forecast, /react/forecasts/{id} (legacy pipeline)
        ├── contain.py       # /contain/optimize, /contain/plans/*, /contain/diagnostics/*
        └── simulation.py    # /simulations* + /ws/simulations/{session_id}
```

## Preservation Checklist

- Exact startup compatibility: `py -3.11 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000` and `backend.app:create_app --factory`.
- All 103 HTTP + 4 WebSocket URL paths, methods, query parameters, status codes, and error envelopes unchanged.
- Zero edits to `fireline/` scientific engines, weights, thresholds, or protected artifacts.
- Independent `create_app()` instances maintain isolated `AppRuntime` state.
