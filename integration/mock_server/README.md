# FIRELINE Standalone Mock API Server

Lightweight FastAPI server serving the shared **v1.0.0** JSON fixtures, Swagger docs, and WebSocket event stream **without** PyTorch, CUDA, trained model checkpoints, or raw datasets.

## Install

```bash
pip install -r integration/mock_server/requirements.txt
```

## Run (PowerShell)

```powershell
# Using the repository Python 3.11 environment (FastAPI & Uvicorn already installed)
C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m uvicorn integration.mock_server.main:app --reload --port 8000
```

## Run (Linux / macOS)

```bash
uvicorn integration.mock_server.main:app --reload --port 8000
```

## Key URLs

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health: `http://localhost:8000/api/v1/health`
- Capabilities: `http://localhost:8000/api/v1/capabilities`
- Scenarios: `http://localhost:8000/api/v1/scenarios`
- Real `phase3_v1` REACT output: `http://localhost:8000/api/v1/react/forecasts/ar35846_2019?source=model_generated`
- WebSocket stream: `ws://localhost:8000/api/v1/ws/simulations/sim-firefighting_intervention-001?playback_speed=2.0`

## Environment Variables

- `FIRELINE_MOCK_PLAYBACK_SPEED` (default `1.0`) — default WebSocket playback multiplier.
- `FIRELINE_MOCK_CORS_ORIGINS` (default `*`) — comma-separated CORS allowed origins.

> **Disclaimer:** Every response includes `X-Fireline-Mock: true` and `data_origin` (`synthetic_mock`, `provisional_synthetic`, or `model_generated`). No live ML inference runs in this server.
