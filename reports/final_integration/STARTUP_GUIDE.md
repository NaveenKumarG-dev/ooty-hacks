# FIRELINE — Phase 10.1 Reproducible Startup Guide

## Prerequisites

- **OS:** Windows (verified on Windows + Python 3.11)
- **Python:** `3.11` (`py -3.11` — verified with `fastapi 0.135.1`, `torch 2.5.1+cu121`, `uvicorn`, `pydantic`, `httpx`, `pytest`)
- **Required local artifacts (already in repo):**
  - `releases/phase52_v4.zip`
  - `integration/phase6/inputs/*.json`
  - `artifacts/blackout/frozen_inference_config.json`, `transition_model.pkl`, `sensor_model.pkl`
  - `datasets/blackout/raw/*.csv` and `core_reference/*.csv`
  - `outputs/blackout/blackout_submission.csv`

*(Note: Frontend setup steps will be appended once teammates deliver the React source code under `frontend/`.)*

---

## 1. Fresh Environment Installation (Backend)

```powershell
# From repository root (d:\ooty-hacks)
py -3.11 -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
py -3.11 -m pip install -r backend/requirements.txt
py -3.11 -m pip install --no-deps -e .
```

## 2. Start the FastAPI Backend (Offline Local Demo)

```powershell
# Leave FIRELINE_API_TOKEN unset for localhost-only loopback demo
$env:FIRELINE_TORCH_THREADS = "2"
$env:FIRELINE_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
py -3.11 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Startup completes in **~6.6 seconds**. Verify readiness:

```powershell
curl.exe -s http://127.0.0.1:8000/api/v1/health
curl.exe -s http://127.0.0.1:8000/api/v1/blackout/release-profiles
```

Interactive OpenAPI docs (local, no internet needed except Swagger CDN if browser loads external assets): `http://127.0.0.1:8000/docs`.

## 3. Recommended Demo Requests (BLACKOUT Phase 2 Selected Planners)

```powershell
# Fast 6-tick demo planner (selected submission profile)
curl.exe -s -X POST http://127.0.0.1:8000/api/v1/blackout/contain/plan `
  -H "Content-Type: application/json" `
  -d '{"scenario_id":"CAL01","cutoff_step":18,"policy":"v2_candidate_gen_only","horizon_ticks":6,"allow_multiperiod":false}'

# Optional strategic 12-tick (120-min) multi-period planner (~3.8-8.7 s)
curl.exe -s -X POST http://127.0.0.1:8000/api/v1/blackout/contain/plan `
  -H "Content-Type: application/json" `
  -d '{"scenario_id":"CAL01","cutoff_step":18,"policy":"v2_marginal_expected","horizon_ticks":12,"allow_multiperiod":true}'
```

## 4. Run Automated Tests

```powershell
py -3.11 -m pytest -ra -q
```

## 5. Frontend Startup & Verification

```powershell
# In a second terminal from frontend/ (Node >= 22.12; verified on Node v24.11.0)
cd frontend
npm ci
npm run build
npm run preview -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Both `npm run dev` and `npm run preview` proxy `/api` to `http://127.0.0.1:8000` (override with `FIRELINE_BACKEND`).

Run browser E2E checks (requires Chrome and both servers running):

```powershell
cd frontend
node test/smoke.mjs --live
node test/e2e_phase10_1.mjs
```
