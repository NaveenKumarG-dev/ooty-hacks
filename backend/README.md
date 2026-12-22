# FIRELINE Backend

The backend exposes the Phase 6 FastAPI transport over `fireline.integration.Pipeline`. It loads `releases/phase52_v4.zip` and registers the trusted JSON environments in `integration/phase6/inputs` during application startup. No model or simulation work runs during module import.

## Install and run

From the repository root with Python 3.11, install the CPU Torch wheel and Phase 6 model runtime before the editable package:

```powershell
python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements.txt
python -m pip install --no-deps -e .
$env:FIRELINE_API_TOKEN = "replace-with-a-private-token"
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Set `FIRELINE_API_TOKEN` to a private token before exposing the service beyond localhost. The local development default only accepts loopback clients when no token is configured. Send the configured value as `Authorization: Bearer <token>` for protected REST routes. WebSocket clients can use an Authorization header or a same-site `fireline_token` cookie.

Optional settings are `FIRELINE_ARCHIVE`, `FIRELINE_INPUTS_DIR`, `FIRELINE_TORCH_THREADS`, and comma-separated `FIRELINE_CORS_ORIGINS`. The API keeps simulation sessions in process memory; run one worker or use sticky routing so each session stays with its creating worker. Process restarts discard sessions and checkpoints.

## API

The service implements the `/api/v1` system, scenario, PREVENT, REACT, simulation, checkpoint, resource, containment, and WebSocket routes described by [`../integration/phase6/INTERFACE.md`](../integration/phase6/INTERFACE.md). OpenAPI is available at `/docs`. `GET /api/v1/react/forecasts/{scenario_id}?source=mock` reads only a server-owned fixture. `POST /api/v1/contain/optimize?async_job=true` submits a bounded background job and returns `202`; poll its owner-scoped result at `/api/v1/jobs/{job_id}`. The HTTP and WebSocket transport delegates domain validation and model operations to `fireline.integration`; unknown remote file paths and arbitrary scenario uploads are not accepted.

After installing the runtime dependencies above, run the transport tests with:

```powershell
python -m pytest -q tests/test_backend_api.py
```