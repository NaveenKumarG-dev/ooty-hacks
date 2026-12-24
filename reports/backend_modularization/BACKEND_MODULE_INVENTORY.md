# Backend Module Inventory — Phase 11.0

| Module | Purpose | Key Exports |
|---|---|---|
| `backend/app.py` (`58` lines) | FastAPI composition root | `create_app()`, `app`, `CONTRACT_VERSION`, `ROOT`, `BackendError`, `authenticated_owner` |
| `backend/core/config.py` | Immutable env/override config | `ROOT`, `CONTRACT_VERSION`, `BackendSettings`, `load_settings()` |
| `backend/core/exceptions.py` | Standard error envelope & handlers | `utc_now()`, `BackendError`, `error_response()`, `register_exception_handlers()` |
| `backend/core/logging.py` | Structured logging & request-ID middleware | `get_logger()`, `resolve_request_id()`, `install_request_context_middleware()` |
| `backend/core/auth.py` | Shared HTTP & WebSocket auth | `is_local_peer()`, `authenticated_owner()`, `authenticate_websocket()` |
| `backend/core/dependencies.py` | FastAPI dependency helpers | `get_runtime()`, `get_settings()`, `get_pipeline()` |
| `backend/core/lifespan.py` | Startup/shutdown lifecycle | `build_lifespan()` (loads single `Pipeline`, creates `AppRuntime`, starts & closes `HistoricalReactService`, `SatelliteReactService`, `InteractiveContainService`) |
| `backend/state/runtime.py` | Instance-scoped mutable runtime | `AppRuntime` (worker pool runner, bounded job queue, session CRUD, WebSocket registry/broadcast, forecast cache) |
| `backend/schemas/common.py` | Shared Pydantic response models | `ErrorDetail`, `ErrorEnvelope`, `JobSummary`, `DeleteSessionResponse` |
| `backend/api/router.py` | Central router assembly | `register_routers()` (5 modular v1 + 5 canonical `fireline/*/api.py` routers) |
| `backend/api/v1/system.py` | System & scenario endpoints | `/health`, `/capabilities`, `/jobs/{job_id}`, `/scenarios*` |
| `backend/api/v1/prevent.py` | Legacy PREVENT endpoints | `/prevent/analyze`, `/prevent/scenarios/{id}`, `/ignition-probability`, `/proxy/fire-day`, `/recorded-start` |
| `backend/api/v1/react.py` | Legacy REACT endpoints | `/react/forecast`, `/react/forecasts/{scenario_id}` |
| `backend/api/v1/contain.py` | Legacy CONTAIN endpoints | `/contain/optimize`, `/contain/plans/{id}`, `/contain/diagnostics/{id}` |
| `backend/api/v1/simulation.py` | Legacy simulation & WebSocket | `/simulations*`, `/api/v1/ws/simulations/{session_id}` |

**Before vs After:** `backend/app.py` reduced from **`726` lines → `58` lines** (`-92.0%`), with zero circular imports and zero duplicated service instances.
