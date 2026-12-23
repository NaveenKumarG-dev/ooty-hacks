# FIRELINE — Demonstration Laptop Startup Checklist

**Verified On:** Windows, `py -3.11`, `Node v24.11.0`, Google Chrome  
**Release Candidate:** `release/phase-10.6.3-final-verification` (`23bf740`)

---

## 1. Pre-Demo Hardware & System Prep
- [ ] **Connect laptop power supply** (prevent CPU throttling during live SegFormer/hybrid inference).
- [ ] **Confirm free disk space** (at least 5 GB free; verified **`30.79 GB` free** on `D:\`).
- [ ] **Disable distracting notifications** (Windows Focus Assist / Do Not Disturb; mute Slack/Discord/Teams).
- [ ] **Close unnecessary heavy browser tabs / apps** to keep memory clean for Chrome + Python + Vite.

## 2. Verify Required Local Runtime Artifacts Exist (Gitignored)
- [ ] **Model weights:** `artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt` (`14,983,495` B, SHA-256 `4c295bae...`) & `norm_stats.json` (`466` B), plus `artifacts/models/phase3_v1/`.
- [ ] **Release archives:** `releases/phase3_v1.zip`, `releases/phase52_v4.zip`, `releases/phase61_prevent_v1.zip`.
- [ ] **Kelly Fire source cache:** `artifacts/react_satellite_cache/` (`36` files, `7.47 MB` — scenes, RGB composites, weather).
- [ ] **PREVENT weather cache:** `artifacts/prevent_geospatial_cache/`.
- [ ] **Historical REACT catalogue cache:** `artifacts/react_historical_cache/incident_catalogue_v1.json`.
- [ ] **BLACKOUT raw inputs:** `datasets/blackout/raw/` (`thermal_packets.csv`, `weather_packets.csv`, `core_reference/resources.csv`, etc.).
- [ ] **Official BLACKOUT submission (read-only):** `outputs/blackout/blackout_submission.csv` (`1,755,302` B, SHA-256 `a47446a4...1150a`).

Quick read-only check in PowerShell from `D:\ooty-hacks`:
```powershell
Get-FileHash outputs/blackout/blackout_submission.csv -Algorithm SHA256
Get-FileHash artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt -Algorithm SHA256
Test-Path artifacts/react_satellite_cache/scenes, artifacts/prevent_geospatial_cache, datasets/blackout/raw/thermal_packets.csv
```

## 3. Clean Startup Commands (Two Terminals)
```powershell
# Terminal 1 — FastAPI backend (port 8000)
py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000

# Terminal 2 — Vite frontend (port 5173)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

## 4. Health & Connectivity Verification
- [ ] Backend health check: open `http://127.0.0.1:8000/api/v1/health` → expect `HTTP 200`, `"status":"ok"`, `"models_loaded":true`.
- [ ] Frontend check: open `http://127.0.0.1:5173/` → expect green **`API connected`** indicator in bottom-left sidebar footer.
- [ ] Enable Chrome **Fullscreen (`F11`)** at `1920×1080` (verified also at `1440×900` and `1366×768`).

## 5. Full Rehearsal Before Judges Arrive
- [ ] **PREVENT (`#risk`):** Mudumalai default → `Run risk analysis` → verify map + `41.17 km²` + `Ignition prob.: Unavailable (null)`.
- [ ] **REACT Satellite (`#forecast`):** Kelly Fire `2023-08-15` → `Run detection` (`34 px · 1.36 ha`) → `View RGB comparison ↓` → `Inspect env & compatibility` → `Run spread forecast` (`+48h = 4.62 km²`).
- [ ] **CONTAIN (`#contain`):** Switch REACT timeline back to **`T0` (`0.07 km²`)** → `Open in CONTAIN` → `Run simulation` (`0.30 vs 0.17 km²`, `+0.13 km²`, `56.5%`, `18/18`, `0` violations).
- [ ] **BLACKOUT (`#blackout`):** `CAL01 ck42` → `Tactical · 60 min` → switch to `BLIND01` (verify hidden-label message).
- [ ] **Offline fallback check:** Click **`Grid`** basemap once to confirm it works instantly without Wi-Fi.
- [ ] **Backup ready:** Open `reports/phase_10_7_final_submission/screenshots/` in a separate window (clearly labeled as *recorded verified demonstration evidence from Phase 10.6.2, not live inference*).
