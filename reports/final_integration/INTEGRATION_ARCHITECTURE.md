# FIRELINE — Phase 10.1 Integration Architecture & Dependency Map

- **Branch:** `integration/phase-10.1-frontend-integration` (branched from `main` @ `5c742ea`, which merged PR #4 `origin/frontend` @ `00bd686`)
- **Date:** 2026-12-23
- **Status:** Backend, AI Engine, AND Actual React Frontend **INTEGRATED & VERIFIED LIVE + OFFLINE**

---

## 1. Repository Audit Summary

| Layer | Location | Status | Notes |
|---|---|---|---|
| **React Frontend** | [`frontend/`](../../frontend/) | **PRESENT, INTEGRATED & VERIFIED** | React 19.3 + Vite 6.4 (`src/main.jsx`, `src/Terrain.jsx`, `src/data.js`, `src/style.css`, plus added `src/Blackout.jsx`). Offline-first with bundled fonts, icons, and Phase 6 recordings. |
| **FastAPI Transport** | [`backend/app.py`](../../backend/app.py) | **PRESENT & VERIFIED** | 673 lines, contract `1.1.0`, **38 OpenAPI routes** + 1 WebSocket route (`/api/v1/ws/simulations/{session_id}`). Boots in ~`6.6 s` on Python 3.11 CPU. |
| **BLACKOUT FastAPI Router** | [`fireline/blackout/api.py`](../../fireline/blackout/api.py) | **PRESENT & VERIFIED** | Additive `/api/v1/blackout/*` router (**9 routes**: 7 Phase 10 + additive read-only `/terrain` and `/resources` + `@lru_cache(maxsize=32)` memoization on `_run_checkpoint`). |
| **Release Profile Registry** | [`fireline/release_profiles.py`](../../fireline/release_profiles.py) | **PRESENT & VERIFIED** | Authoritative registry separating `mission_calibrated_blackout`, `generalized_observability`, `production_core_fireline`, and `experimental_and_archived`. |
| **Core Integration Pipeline** | [`fireline/integration/`](../../fireline/integration/) | **PRESENT & VERIFIED** | `pipeline.py`, `session.py`, `contracts.py`, `scenario.py`. Loads SHA-256-verified `releases/phase52_v4.zip`. |
| **Frozen AI Artifacts** | `releases/`, `artifacts/blackout/`, `outputs/blackout/` | **INTACT (15/15 SHA-256)** | All Phase 1, Phase 3/5.2/6, and Phase 9–9.2 artifacts verified unchanged. |
| **Integration Contracts & Mocks** | `integration/docs/`, `integration/phase6/`, `integration/phase7_1/` | **PRESENT (docs/mocks only)** | NOT treated as completed frontend integration. |

---

## 2. Verified Dependency Map (Backend & AI Runtime)

```mermaid
flowchart LR
    UI["React Frontend (frontend/src/main.jsx + Blackout.jsx)"] -- "HTTP /api/v1 (Vite proxy)" --> API["FastAPI Transport (backend/app.py)"]
    API --> PIPE["fireline.integration.Pipeline"]
    API --> SESS["fireline.integration.Session (in-memory)"]
    API --> BO_API["fireline.blackout.api (APIRouter /api/v1/blackout)"]
    API --> WS["WebSocket /api/v1/ws/simulations/{id}"]

    PIPE --> ARCH["releases/phase52_v4.zip (SHA-256 verified)"]
    PIPE --> SCEN["integration/phase6/inputs/*.json (5 scenarios)"]
    PIPE --> PREV["fireline.predictive.prevent (within_grid_rank_v1)"]
    PIPE --> REACT["fireline.selection / research.spread (REACT)"]
    SESS --> CONT["fireline.contain (rolling MILP / predictive)"]

    BO_API --> PROF["fireline.release_profiles (Single Source of Truth)"]
    BO_API --> ASSIM["fireline.blackout.assimilation (Phase 1 F_full_uncertainty)"]
    BO_API --> FC["fireline.blackout.forecasting (M=256, seed=2026)"]
    BO_API --> CV1["fireline.blackout.containment_adapter (Phase 1 / default compat)"]
    BO_API --> CV2["fireline.blackout.containment_v2 (v2_candidate_gen_only / v2_marginal_expected)"]
    BO_API --> STORE["fireline.blackout.packet_store (CausalPacketStore)"]
    BO_API --> RAW["datasets/blackout/raw/*.csv (CAL01, BLIND01, BLIND02)"]
    BO_API --> BO_ART["artifacts/blackout/frozen_inference_config.json + *.pkl"]

    PROF -. "strictly separated" .-> GEN["fireline.observability.regime_adaptive (Phase 9.2)"]
```

---

## 3. Application Entry Points & Environment Configuration

| Component | Entry Point / File | Notes |
|---|---|---|
| **FastAPI App** | `backend.app:app` (`create_app()`) | Starts cleanly with `py -3.11 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`. |
| **Environment Template** | [`.env.example`](../../.env.example) | `FIRELINE_ARCHIVE`, `FIRELINE_INPUTS_DIR`, `FIRELINE_TORCH_THREADS`, `FIRELINE_CORS_ORIGINS`, `FIRELINE_API_TOKEN` (optional on loopback). |
| **Auth Policy** | `authenticated_owner` in `backend/app.py` | Loopback (`127.0.0.1`, `::1`, `localhost`) allowed without token; non-loopback requires `FIRELINE_API_TOKEN` bearer token or `fireline_token` cookie. |
| **CORS Origins** | `FIRELINE_CORS_ORIGINS` | Default: `http://localhost:5173,http://127.0.0.1:5173` (verified via preflight `OPTIONS`). |
| **Frontend Entry Point** | [`frontend/src/main.jsx`](../../frontend/src/main.jsx) | `npm run dev` (5173) / `npm run build` + `npm run preview` (5173), proxies `/api` → `http://127.0.0.1:8000`. |

---

## 4. CRITICAL Coordinate & Grid Orientation Divergence

> [!WARNING]
> **Cross-profile Y-axis inversion discovered during Phase 10.1 audit.** A shared grid renderer that draws `[row][col]` top-to-bottom for both Core FIRELINE and THE BLACKOUT will render THE BLACKOUT **upside-down (North ↔ South flipped)**.

| Property | Core FIRELINE (`production_core_fireline`) | THE BLACKOUT (`mission_calibrated_blackout`) |
|---|---|---|
| **Grid shape** | `64 × 64` | `64 × 64` |
| **Resolution** | `100 m` (`40.96 km²`) | `100 m` (`40.96 km²`) |
| **Time step** | `10 min` | `10 min` |
| **Row `0` orientation** | **NORTH edge** (top-down raster, per `integration/phase7_1/FRONTEND_HANDOVER.md`) | **SOUTH edge** (`y_m = row * 100`, `+v` North, per `fireline/blackout/config.py` & `terrain.py`) |
| **Column `0` orientation** | West edge | West edge (`x_m = col * 100`, `+u` East) |
| **CRS / coords** | `EPSG:5070` (+ WGS84 GeoJSON overlays) | Local Cartesian grid (`x_m`, `y_m` in meters; `C0000`..`C4095`) |
| **Required UI behavior** | Render `row 0` at top | **Flip vertical axis** (`row 63` at top, `row 0` at bottom) or plot directly by `(x_m, y_m)` |
| **Official units** | Configurable heterogeneous fleet (`hand_crew`, `dozer`, `engine`, `helicopter`, `air_tanker`) | Fixed `U1..U6` (`datasets/blackout/raw/core_reference/resources.csv`), zero replenishment |

---

## 5. Module Dependency Inventory

- **Shared Data Schemas:** [`fireline/integration/contracts.py`](../../fireline/integration/contracts.py) (`Wire` strict Pydantic v2 models with `extra="forbid"`), `BlackoutContainRequest` in [`fireline/blackout/api.py`](../../fireline/blackout/api.py), [`integration/docs/phase10_frontend_handover.json`](../../integration/docs/phase10_frontend_handover.json).
- **In-memory State Management:** `app.state.sessions`, `app.state.jobs`, `app.state.sockets`, `app.state.forecast_cache` inside `backend/app.py`. Single-worker deployment required (process restarts discard sessions).
- **AI Modules Used by Backend:**
  - `fireline.predictive.prevent` (`environmental_vulnerability`, `FireDayProxy`)
  - `fireline.selection.offline` / `fireline.selection.forcing` / `fireline.research.spread` (`phase3_v1`, `phase51_v3`, `phase52_v4`)
  - `fireline.contain.*` (`Simulation`, `PredictiveSimulation`, `assess_feasibility`)
  - `fireline.blackout.*` (`CausalPacketStore`, `assimilate_state`, `generate_paired_forecast`, `plan_blackout_containment`, `plan_blackout_containment_v2`)
- **Explicitly Separated (Not Mounted on BLACKOUT Endpoints):** `fireline.observability.regime_adaptive` (Phase 9.2 `generalized_observability`).
