# FIRELINE — Demo Startup Checklist (Phase 10.6.3)

## 1. Environments
- **Python:** `py -3.11` (all scientific & FastAPI dependencies installed).
- **Node:** `Node v24.11.0`, dependencies installed under `frontend/node_modules/`.
- **Browser:** Google Chrome at `1920×1080` (recommended `F11` fullscreen; also verified at `1440×900` and `1366×768`).

## 2. Clean Startup Commands (Two Terminals)
```powershell
# Terminal 1 — FastAPI backend (port 8000)
py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000

# Terminal 2 — Vite frontend (port 5173)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

## 3. Health Checks
- Backend: `http://127.0.0.1:8000/api/v1/health` → expect `HTTP 200`, `"status":"ok"`, `"models_loaded":true`.
- Frontend: `http://127.0.0.1:5173/` → expect `HTTP 200`, green `API connected` indicator in sidebar footer.

## 4. Recommended Live Demo Flow (All Verified Offline-Ready)
1. **Overview (`#overview`):** Show KPIs, spread preview, weather, and quick links.
2. **Risk Analysis (`#risk`):** Mudumalai default BBOX → `Run risk analysis` (cached real weather/FWI).
3. **Forecast → Satellite (`#forecast`):** Default Kelly Fire `2023-08-15` → `Run detection` (`34 px / 1.36 ha`) → click **`View RGB comparison ↓`** → `Inspect env & compatibility` → `Run spread forecast` (`+48h ≈ 4.62 km²`) → **`Open in CONTAIN`**.
4. **Containment (`#contain`):** Click `Run simulation` (switch `Side-by-side` / `Diff overlay` / `Avoided area`, scrub timeline, inspect `Overview`/`Agents`/`Effect.` tabs).
5. **Blackout (`#blackout`):** Show `CAL01 ck42` (`16` wind arrows, `9` layer tabs) → run `Tactical · 60 min` → switch to `BLIND01` (show honest hidden-label state) → run `Strategic · 120 min` on `CAL01 ck30`.

## 5. Recovery Procedures
- **Backend stopped / port busy:** Close stale Python process on port `8000`, restart Terminal 1 command, refresh browser.
- **Handover expired after backend restart:** Handovers (`ho-*`, `sho-*`) live in server memory; re-run REACT forecast and click `Open in CONTAIN`.
- **No Wi-Fi / tiles blank:** Click **`Grid`** basemap button on PREVENT, REACT, or CONTAIN.
