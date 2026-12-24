# Backend Architecture Audit (Pre-Refactor) — Phase 11.0

**Base Commit:** `507f64a` (`main`, post Phases 10.3–10.8.4 merge)  
**Refactor Branch:** `refactor/backend-modularization`

## 1. Pre-Refactor Inventory

| File | Lines | Responsibility Before Refactor |
|---|---|---|
| `backend/app.py` | **`726`** | Monolith mixing env config, `BackendError` + 4 exception handlers, request-ID middleware, HTTP/WS auth, `ThreadPoolExecutor` + `Pipeline` + 3 `fireline` services lifespan, in-memory `sessions`/`jobs`/`sockets`/`forecast_cache`, async worker helpers, 30+ legacy HTTP/WS routes, and mounting 5 domain routers. |
| `backend/__init__.py` | `1` | Package docstring. |
| `fireline/blackout/api.py` | `363` | Existing canonical `APIRouter` (reused untouched). |
| `fireline/prevent_geospatial/api.py` | `273` | Existing canonical `APIRouter` (reused untouched). |
| `fireline/react_historical/api.py` | `298` | Existing canonical `APIRouter` (reused untouched). |
| `fireline/react_satellite/api.py` | `313` | Existing canonical `APIRouter` (reused untouched). |
| `fireline/contain_interactive/api.py` | `337` | Existing canonical `APIRouter` (reused untouched). |

## 2. Key Structural Issues Found

1. **Mixed Responsibilities:** Configuration, auth, error envelopes, lifespan, state storage, job queue, and 30+ route handlers all lived inside one `create_app()` closure in `backend/app.py`.
2. **Duplicate Auth Logic:** Loopback host checks (`{"127.0.0.1", "::1", "localhost", "testclient"}`) and bearer/cookie parsing were duplicated between HTTP `authenticated_owner` and WebSocket `simulation_socket`.
3. **Closure Coupling:** Routes referenced closure-captured variables (`job_limit`, `session_limit`, `in_worker`, `submit_job`, `get_session`, `publish`) instead of typed app-scoped runtime state and FastAPI dependencies.
4. **No Reusable App-State Container:** Runtime dictionaries (`sessions`, `jobs`, `sockets`, `forecast_cache`) and locks were attached ad-hoc onto `app.state`.
5. **Compatibility Constraint:** All 9 existing backend test files import `from backend.app import create_app`, and all 5 `fireline/*/api.py` routers read `request.app.state.{react_historical, react_satellite, contain_interactive}`. Zero edits to `fireline/` are required if those attributes are preserved cleanly in `lifespan.py`.

## 3. Baseline Contract Captured

- **HTTP routes:** `103`
- **WebSocket routes:** `4`
- **OpenAPI snapshot:** `reports/backend_modularization/openapi_before.json`
- **Full route/perf/science snapshot:** `reports/backend_modularization/baseline_before.json`
