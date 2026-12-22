# FIRELINE — Frontend Developer Handover (Phase 7.1)

**Backend Base URL:** `http://127.0.0.1:8000` (API prefix: `/api/v1`)  
**WebSocket URL:** `ws://127.0.0.1:8000/api/v1/ws/simulations/{session_id}`  
**OpenAPI Spec:** `integration/phase7_1/openapi.json` (live at `/docs`)  
**Postman Collection:** `integration/phase7_1/fireline_phase7_1.postman_collection.json`  
**Real Inference Examples:** `integration/phase7_1/examples/`

---

## 1. Startup Command (Windows, Python 3.11)

```powershell
# Localhost development (no token required on loopback)
$env:PYTHONPATH = "."
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

For non-localhost access, set `$env:FIRELINE_API_TOKEN = "<secret>"` and send `Authorization: Bearer <secret>` on HTTP requests (and either `Authorization` header or `fireline_token` cookie on WebSocket connections).

**Frozen scientific defaults (active):**
- **PREVENT:** `within_grid_rank_v1` (`ignition_probability` is always `null` — unavailable)
- **REACT:** `phase3_v1` (`logistic+guided_net`)
- **Physics:** `anisotropic_ca` (frozen Phase 2.1 parameters)
- **CONTAIN:** `both` (rolling MILP with combined AI dispatch)
- **Weather:** `issue_persistence`
- **Archive:** `releases/phase52_v4.zip` (CPU-only, offline)

---

## 2. Key Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service readiness & `models_loaded` |
| `GET` | `/api/v1/capabilities` | Active model defaults, grid metadata, policies |
| `GET` | `/api/v1/scenarios` | List all registered scenarios |
| `GET` | `/api/v1/scenarios/{id}/environment` | Static terrain/fuel & issue weather |
| `POST` | `/api/v1/prevent/analyze` | Relative susceptibility (`within_grid_rank_v1`) |
| `POST` | `/api/v1/prevent/ignition-probability` | Always `501 UNAVAILABLE` |
| `POST` | `/api/v1/react/forecast` | 12/24/36/48 h progression + optional GeoJSON |
| `POST` | `/api/v1/simulations` | Create isolated session (`201`, returns `session_id`) |
| `DELETE` | `/api/v1/simulations/{sid}` | Delete session & free memory |
| `POST` | `/api/v1/simulations/{sid}/start\|pause\|resume\|reset\|stop` | Lifecycle transitions |
| `POST` | `/api/v1/simulations/{sid}/step` | Advance `1..288` 10-min ticks |
| `GET` | `/api/v1/simulations/{sid}/state` | Current state grid & arrival times |
| `GET` | `/api/v1/simulations/{sid}/history` | Step history (`from_step`, `to_step`) |
| `GET` | `/api/v1/simulations/{sid}/resources` | Inventory & agent states |
| `GET` | `/api/v1/simulations/{sid}/layers` | GeoJSON layers (treatments, fronts, agents) |
| `GET` | `/api/v1/simulations/compare?session_id={sid}` | Matched no-action vs treated comparison |
| `POST` | `/api/v1/simulations/{sid}/checkpoints` | Save checkpoint (max 8 per session) |
| `POST` | `/api/v1/simulations/{sid}/restore` | Restore checkpoint |
| `DELETE` | `/api/v1/simulations/{sid}/checkpoints/{cid}` | Discard checkpoint |
| `POST` | `/api/v1/contain/optimize` | Fresh rollout optimization (`?async_job=true` returns `202`) |
| `WS` | `/api/v1/ws/simulations/{sid}` | Real-time full snapshot & delta frames |

---

## 3. Coordinate & Scientific Conventions

- **Grid:** `64 × 64` row-major (`[row][col]`), `100 m` resolution (`40.96 km²`), row `0` = north edge.
- **GeoJSON:** WGS84 `[longitude, latitude]`.
- **`null` handling:** Always render `null` as unavailable (never silently convert to `0`).
- **Timestamps:** All output timestamps are UTC ISO-8601 (`Z`).
- **Clocks:** Simulation ticks are **10 minutes** each; REACT forecast horizons are **12, 24, 36, 48 hours**.

---

## 4. Minimal TypeScript / JavaScript Examples

```ts
const BASE = "http://127.0.0.1:8000/api/v1";

// 1. Run PREVENT susceptibility
const preventRes = await fetch(`${BASE}/prevent/analyze`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ scenario_id: "firefighting_intervention", include_factors: true }),
});
const prevent = await preventRes.json();
// Note: prevent.ignition_probability === null

// 2. Run REACT 48 h forecast with GeoJSON perimeters
const fcRes = await fetch(`${BASE}/react/forecast`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    scenario_id: "model_ar35846_2019",
    max_horizon_hours: 48,
    include_geojson_perimeters: true,
  }),
});
const forecast = await fcRes.json();

// 3. Create simulation & subscribe via WebSocket
const sim = await fetch(`${BASE}/simulations`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ scenario_id: "firefighting_intervention", max_steps: 72 }),
}).then((r) => r.json());

const ws = new WebSocket(`ws://127.0.0.1:8000/api/v1/ws/simulations/${sim.session_id}?playback_speed=2`);
ws.onmessage = (evt) => {
  const frame = JSON.parse(evt.data);
  if (frame.event_type === "fire.state_updated") {
    // Use frame.seq for deduplication; request snapshot on sequence gaps
    console.log("seq", frame.seq, "mode", frame.payload.update_mode);
  }
};
ws.onopen = () => ws.send(JSON.stringify({ type: "ping" }));
```

**Supported WebSocket client commands:** `ping`, `request_snapshot`, `resume_from_seq`, `set_playback_speed` (`0.25..60`), `pause`, `resume`, `stop`, `reset`.
