# FIRELINE Frontend Integration Guide (Vite + React + TypeScript)

Develop the full UI independently using either **static JSON fixtures** or the **standalone FastAPI mock server** — zero Python or ML dependencies needed.

## 1. Setup & Types

Copy or import `integration/schemas/typescript/` (`models.ts`, `websocket.ts`, `geo.ts`, `index.ts`) into your React project (e.g., `src/contracts/`).

Configure environment variables in `.env.local`:
```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_WS_BASE_URL=ws://localhost:8000/api/v1
VITE_USE_STATIC_MOCKS=false
```

To switch from the mock server to the real FastAPI backend later, update only `VITE_API_BASE_URL` and `VITE_WS_BASE_URL`.

## 2. Loading Data

- **Option A (Mock Server):** Start `uvicorn integration.mock_server.main:app --reload --port 8000` and use [`../examples/frontend/apiClient.ts`](../examples/frontend/apiClient.ts).
- **Option B (Static JSON, no server):** Serve `integration/mocks/` from `public/mocks/` and fetch `/mocks/scenarios/active_slow_fire/environment.json`, `prevent.json`, `react.json`, `simulation.json`, and `history.json`.

## 3. Rendering 64 × 64 Grid Layers & Heatmaps

All grids are row-major `64 × 64` (`row 0` = top/north, `col 0` = left/west). Use [`../examples/frontend/gridRendering.ts`](../examples/frontend/gridRendering.ts) to draw directly to an offscreen `<canvas>` and overlay onto Leaflet/MapLibre using `spatial.bounds_wgs84` (`[minLon, minLat, maxLon, maxLat]`):

- **Fire state codes:** `0` unburned (transparent), `1` burning (`#ef4444`), `2` burned (`#374151`), `3` non-burnable (`#9ca3af`), `4` invalid (transparent/hatched).
- **REACT probability heatmap:** `new_burn_probability[r][c]` in `[0, 1]`. Always show a badge if `growth_gate_open === false` (e.g., `"Growth gate closed (< 0.67) — persistence forecast"`).
- **Uncertainty:** Render `uncertainty_entropy_bits` (`[0, 1]` bits) as a toggleable overlay alongside probabilities.
- **Null / missing values:** Treat `null` cells (e.g., `missing_env_data` scenario or unreached `arrival_time_min`) as transparent — never coerce `null` to `0`!

## 4. Displaying Model Availability, Provenance & Warnings

Always surface these UI indicators:
- If `response.data_origin === "synthetic_mock"` or `is_provisional === true`, show a subtle `"MOCK"` / `"PROVISIONAL CONTAIN"` badge.
- For `PREVENT`: **NEVER** label `relative_percentile` as `"Ignition Probability"`! Label it `"Relative Susceptibility (Within-Grid Percentile)"`, and show `"Ignition probability unavailable in v1"` when `ignition_probability === null`.
- Keep **AI Forecast Horizon** (`12 / 24 / 36 / 48 h`) visually distinct from the **10-min Simulation Playback Clock** (`simulation_time_min`).

## 5. Animating Simulations & Real-Time WebSockets

- Use [`../examples/frontend/useSimulationSocket.ts`](../examples/frontend/useSimulationSocket.ts) for streaming updates with monotonic `seq` deduplication and automatic reconnection (`?last_seq=`).
- Apply sparse `delta.changed_cells` (`[row, col, stateCode, arrivalMin]`) directly onto your in-memory `Uint8Array(4096)` grid — static terrain/fuel grids are cached once and never re-fetched on each step.
- Render **agents**, **planned routes**, **intervention lines**, and **water sources** directly from `*_geojson` fields (already WGS84 `EPSG:4326` `[lon, lat]`). Do not plot raw `EPSG:5070` meters on a web map!
