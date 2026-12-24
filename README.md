# PYROSENTINEL — Autonomous Wildfire Intelligence & Containment System

*Predict the risk. Detect the fire. Optimize the response.*

**Ooty Hacks 2026** (including Bonus Mission PS 01: *THE BLACKOUT*)  
Offline-capable, full-stack geospatial wildfire intelligence platform uniting **environmental risk assessment**, **real Sentinel-2 active-fire detection**, **hybrid spread forecasting**, **autonomous multi-agent containment simulation**, and **partial-observability reasoning**.

> **Status:** **Release Candidate Frozen** — Phase 11.0 modular backend on `main` (rebranded to **PYROSENTINEL** on `feat/rebrand-pyrosentinel`; internal `fireline/` Python package retained for compatibility).  
> **Verification:** Final 4-workspace navigation (`Risk analysis`, `Forecast`, `Containment`, `BLACKOUT`) · PREVENT (`#risk`) default landing page with dual-mode (`Current conditions` Mudumalai + `Historical replay` Kelly `2023-08-14`) · compact bottom-left API diagnostics popover · Phase 10.8.1 decoupled REACT→CONTAIN handover · `vite build` passed · `7/7` Playwright E2E passed · `8/8` protected SHA-256 exact matches · offline Kelly rehearsal passed (`57` blocked external requests, `0` errors) · Zero P0/P1 blockers.  
> **Disclaimer:** *Research simulation and decision-support prototype — **not** validated operational firefighting, dispatch, or life-safety software.*

---

## Core Modules

| Module | Capability | Primary Implementation |
|---|---|---|
| **PREVENT** | CFFDRS / FWI v3 fire-weather indices (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`), EFFIS/GWIS 2021 absolute thresholds, coarse native-cell visualization, and `within_grid_rank_v1` relative susceptibility (`ignition_probability = null`). | `fireline/prevent_geospatial/`, `fireline/prevent/` |
| **REACT (Stage 1)** | Causal Element84 STAC Sentinel-2 L2A ingestion (`rad=zbo1`), SCL cloud masking, live CPU **SegFormerWildfire v1.1** (`3.72M` params, `weights_only=True`), and zero-dilation side-by-side natural-RGB comparison. | `fireline/detection/`, `fireline/react_satellite/` |
| **REACT (Stage 2)** | Geographic compatibility gating (`validated_conus_fbfm40`), 3 deterministic physics engines (`isotropic_ca`, `anisotropic_ca`, `rothermel_travel_time`), and CONUS-validated **`logistic + guided_net`** hybrid spread forecasting (`+12/+24/+36/+48 h`). | `fireline/react/`, `fireline/predictive/`, `fireline/react_historical/` |
| **CONTAIN** | Ground-truth-free `ho-*` / `sho-*` handovers, 5 canonical resource types (`hand_crew`, `dozer`, `engine`, `helicopter`, `air_tanker`), strict terrain validation, rolling-horizon & constrained planners, and matched uncontrolled vs. controlled simulations. | `fireline/contain/`, `fireline/contain_interactive/` |
| **BLACKOUT (PS 01)** | Causal packet gating (`available_step <= cutoff_step`), empirical multi-source reliability (`DRONE_A`, `DRONE_B`, `SAT_A`, `GROUND_A`), `F_full_uncertainty` Bayesian assimilation, `M=256` paired forecasts (`+30/+60 min`), and fixed official **`U1–U6`** fleet planning (`0` replenishment). | `fireline/blackout/`, `fireline/observability/` |

---

## Application Workspaces (Final 4-Item Navigation)

1. **Risk analysis (PREVENT)** (`#risk`, default landing page) — Dual-mode workspace: **`Current conditions`** (default Mudumalai, live/cached `0–96 h` horizons) and **`Historical replay`** (Kelly Fire `2023-08-14`, retrospective ERA5 `FWI 57.82 Extreme`), strictly isolated state + async race guards.
2. **Forecast (REACT)** (`#forecast`) — Historical PyroStack incidents and **Satellite wildfire detection** (`SegFormerWildfire v1.1`, `validated_conus_fbfm40`, `logistic+guided_net`), with decoupled `T0` / `+12h` / `+24h` / `+36h` / `+48h` CONTAIN checkpoint selector.
3. **Containment (CONTAIN)** (`#contain`) — Matched uncontrolled vs. controlled multi-agent simulation (legacy `#simulation` redirects here; `""`, `#overview`, and `#mission-control` redirect to `#risk`).
4. **BLACKOUT** (`#blackout`) — Independent synthetic partial-observability bonus mission (`U1–U6` fixed fleet).

Live backend, engine, model, and offline-cache availability are accessible via the bottom-left **`API connected`** diagnostics popover.

## Application Screenshots (Verified Phase 10.8.3 / 10.8.2 / 10.6.2 Captures)

| PREVENT Default Landing (Mudumalai Current Conditions) | System Diagnostics Popover (API Status) |
|---|---|
| ![PREVENT Default](reports/phase_10_8_3_navigation_simplification/screenshots/01_prevent_default_mudumalai_1920x1080.png) | ![Diagnostics Popover](reports/phase_10_8_3_navigation_simplification/screenshots/02_api_diagnostics_popover_1920x1080.png) |

| PREVENT Historical Replay (Kelly 2023-08-14) | CONTAIN Matched Comparison (T0 Proxy) |
|---|---|
| ![PREVENT Kelly](reports/phase_10_8_3_navigation_simplification/screenshots/04_prevent_historical_kelly_1920x1080.png) | ![CONTAIN T0](reports/phase_10_8_4_contain_visualization/screenshots/after/08_kelly_T0_split_1920x1080.png) |

| REACT Satellite RGB & Active-Fire Comparison | BLACKOUT Partial Observability (`CAL01 ck42`) |
|---|---|
| ![RGB Comparison](reports/phase_10_7_final_submission/screenshots/15_react_sat_rgb_close_1920x1080.png) | ![BLACKOUT CAL01](reports/phase_10_7_final_submission/screenshots/27_blackout_cal01_1920x1080.png) |

---

## System Architecture

Editable Mermaid source diagrams (`01`–`10`) are available in [`reports/phase_10_7_final_submission/diagrams/`](reports/phase_10_7_final_submission/diagrams/) and embedded in [`FINAL_SYSTEM_ARCHITECTURE.md`](reports/phase_10_7_final_submission/FINAL_SYSTEM_ARCHITECTURE.md).

```mermaid
flowchart LR
  S2["Sentinel-2 L2A / PyroStack / Weather"] --> DET["REACT Stage 1<br/>SegFormerWildfire v1.1"]
  ENV["DEM / WorldCover / FBFM40 / Open-Meteo"] --> PRE["PREVENT<br/>CFFDRS / FWI v3"]
  DET -->|"20 m → 100 m seed"| SPR["REACT Stage 2<br/>Physics + logistic+guided_net"]
  SPR -->|"ho-* / sho-* (no future GT)"| CON["CONTAIN<br/>5-type Matched Sim"]
  PKT["BLACKOUT Packets<br/>(available ≤ cutoff)"] --> BLK["BLACKOUT<br/>F_full_uncertainty + U1-U6"]
  PRE & DET & SPR & CON & BLK --> API["FastAPI (:8000)"] <--> UI["React 19 / Vite 6 / Leaflet (:5173)"]
```

---

## Verified Scientific Highlights

*(Unrelated metrics are intentionally kept separate; see [`CONSOLIDATED_SCIENTIFIC_RESULTS.md`](reports/phase_10_7_final_submission/CONSOLIDATED_SCIENTIFIC_RESULTS.md).)*

- **Independent 2014 `D20` Spread (`n=53` wildfires, `≥ 20.49 km` gap, zero retraining):** `gated` Pixel AP **`0.494`** (`+0.166` vs `aniso`), Brier **`0.123`** (`-0.049`), growth gate ROC-AUC **`0.839`**.
- **Kelly Fire Curated Replay (`S2B_10TDM_20230815_0_L2A`, `val_2023_wildfire`):**
  - Live detection: **`34` 20 m pixels (`1.36 ha`)**, `100%` observable, `0%` local SCL cloud (`2023-08-18` cloud scene rejected cleanly).
  - Hybrid `+48h` spread forecast: **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**.
  - Matched `12 h` `aniso` containment from `t0` proxy: **`0.30 km²` (uncontrolled) vs `0.17 km²` (controlled)** = **`+0.13 km²` avoided (`56.5%` new-growth reduction, `18/18` actions, `0` violations)** — *strict 3-tick criterion: `NOT declared contained`*.
- **BLACKOUT `CAL01` (`LOCO`, single-fire calibration):** `F_full_uncertainty` ROC-AUC **`0.9199`**, Brier **`0.0512`**, Log Loss **`0.2017`**, AP **`0.5227`** *(beats every ablation; zero blind accuracy claimed on `BLIND01`/`BLIND02`)*.
- **Official BLACKOUT Submission:** `outputs/blackout/blackout_submission.csv` — `40,960` rows, `1,755,302` bytes, SHA-256 `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a` (unchanged).

---

## Technology Stack

- **Backend & Scientific Core:** Python `3.11`, FastAPI, Uvicorn, PyTorch (`2.5.1+cu121`, CPU inference supported), Transformers (`5.5.4`), `rasterio`, `geopandas`, `pyproj`, `shapely`, `scipy`, `numpy`, `pandas`, `scikit-learn`, `lightgbm`, `xgboost`, `pydantic`.
- **Frontend:** React `19.3`, Vite `6.4`, Leaflet `1.9.4`, `d3-contour`, `lucide-react`, Playwright (`e2e`).

---

## Prerequisites & External Runtime Artifacts

> [!WARNING]
> **A fresh Git clone is NOT independently runnable by itself.** The following large datasets, model checkpoints, and runtime caches are intentionally **gitignored** and must be present locally on the host machine:

- `datasets/PyroStack/` (`11.44 GB`, Zenodo `20434804`, CC BY 4.0) & `datasets/BurnMD/` (`1.11 GB`, read-only audit)
- `datasets/blackout/raw/` (supplied PS 01 organizer bundle)
- `artifacts/models/detection/pyro_guard_react_stage1_v1_1/` (`best_checkpoint.pt`, `norm_stats.json`)
- `artifacts/models/phase3_v1/` (and `releases/phase3_v1.zip`, `releases/phase52_v4.zip`, `releases/phase61_prevent_v1.zip`)
- `artifacts/react_satellite_cache/` (`7.47 MB`, cached raw Kelly Fire Sentinel-2 COGs + weather for offline demo)
- `artifacts/prevent_geospatial_cache/` & `artifacts/react_historical_cache/`
- `outputs/blackout/blackout_submission.csv` (verified official submission CSV)

---

## Quick Start (Verified Offline-Ready Demo)

```powershell
# Terminal 1 — FastAPI backend (port 8000)
py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000

# Terminal 2 — Vite frontend (port 5173)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

1. Verify backend health: `http://127.0.0.1:8000/api/v1/health` → `{"status":"ok","models_loaded":true}`.
2. Open `http://127.0.0.1:5173/` in Chrome (`F11` fullscreen) → confirm green **`API connected`** indicator.
3. Default demo scenario: **Kelly Fire (`2023-08-15`, `S2B_10TDM_20230815_0_L2A`, BBOX `[-123.8840, 41.8290, -123.8070, 41.8870]`)**.
4. Offline basemap tip: click **`Grid`** on PREVENT, REACT, or CONTAIN if external Esri/OSM tiles are unavailable.

---

## Repository Structure

```text
ooty-hacks/
├── backend/                   # FastAPI REST/WebSocket server (app.py)
├── frontend/                  # React 19 / Vite 6 / Leaflet UI + Playwright E2E tests
├── fireline/
│   ├── core/                  # Constants, config loader, PROJ env fix, logging
│   ├── data/                  # Discovery, audits, schema, adapters, splits
│   ├── prevent/               # within_grid_rank_v1 susceptibility
│   ├── prevent_geospatial/    # CFFDRS / FWI v3 & geospatial BBOX pipeline
│   ├── detection/             # SegFormerWildfire v1.1 wrapper & key remapper
│   ├── react/                 # Physics spread engines (Iso, Aniso, Rothermel)
│   ├── predictive/            # phase3_v1 logistic + guided_net hybrid suite
│   ├── react_historical/      # Historical PyroStack REACT API & handover
│   ├── react_satellite/       # STAC acquisition, RGB comparison, compatibility gate
│   ├── contain/               # 5-type agents, navigation, planning, WildfireSimEnv
│   ├── contain_interactive/   # Interactive matched-simulation API & handover import
│   ├── blackout/              # Causal packet store, F_full_uncertainty, U1-U6 planner
│   ├── observability/         # Regime-adaptive Bayesian archive (Phase 9.2)
│   └── release_profiles.py    # Strict isolation between submission profiles
├── configs/                   # YAML configs & feature registry
├── docs/                      # Schema, dataset cards, model cards
├── outputs/                   # Protected BLACKOUT submission CSVs
├── releases/                  # Frozen release archives (phase3_v1 .. phase61)
├── reports/                   # Phase 1–10.7 audits, verification, & judge pack
├── scripts/ & tests/          # Verification scripts & 330 pytest tests
├── datasets/                  # Gitignored raw datasets (read-only)
└── artifacts/                 # Gitignored models & runtime caches
```

---

## Provenance, Limitations & Documentation Pack

- **Phase 11.0 Backend Modularization Report:** [`reports/backend_modularization/BACKEND_MODULARIZATION_CONSOLIDATED_REPORT.md`](reports/backend_modularization/BACKEND_MODULARIZATION_CONSOLIDATED_REPORT.md) · [`Backend README`](backend/README.md)
- **Phase 10.8.4 CONTAIN Visualization Refinement Report:** [`reports/phase_10_8_4_contain_visualization/PHASE_10_8_4_CONSOLIDATED_REPORT.md`](reports/phase_10_8_4_contain_visualization/PHASE_10_8_4_CONSOLIDATED_REPORT.md)
- **Phase 10.8.3 Final Navigation Simplification Report:** [`reports/phase_10_8_3_navigation_simplification/PHASE_10_8_3_REPORT.md`](reports/phase_10_8_3_navigation_simplification/PHASE_10_8_3_REPORT.md)
- **Phase 10.8.2 Workspace Refinement Report:** [`reports/phase_10_8_2_workspace_refinement/PHASE_10_8_2_CONSOLIDATED_REPORT.md`](reports/phase_10_8_2_workspace_refinement/PHASE_10_8_2_CONSOLIDATED_REPORT.md)
- **Phase 10.8.1 CONTAIN Handover Audit:** [`reports/phase_10_8_1_contain_verification/PHASE_10_8_1_CONSOLIDATED_REPORT.md`](reports/phase_10_8_1_contain_verification/PHASE_10_8_1_CONSOLIDATED_REPORT.md)
- **Phase 10.8 Unified Kelly Lifecycle Report & Script:** [`reports/phase_10_8_unified_demo/PHASE_10_8_CONSOLIDATED_REPORT.md`](reports/phase_10_8_unified_demo/PHASE_10_8_CONSOLIDATED_REPORT.md) · [`Updated Judge Demo Script`](reports/phase_10_8_unified_demo/UPDATED_JUDGE_DEMO_SCRIPT.md)
- **Full Phase 10.7 Final Judge & Submission Pack:** [`reports/phase_10_7_final_submission/PHASE_10_7_CONSOLIDATED_REPORT.md`](reports/phase_10_7_final_submission/PHASE_10_7_CONSOLIDATED_REPORT.md)
- **Model & Data Provenance:** [`DATA_AND_MODEL_PROVENANCE.md`](reports/phase_10_7_final_submission/DATA_AND_MODEL_PROVENANCE.md) *(includes honest disclosure of author-trained pre-event `SegFormerWildfire` v1.1 dated `2026-12-18`)*
- **Known Limitations:** [`KNOWN_LIMITATIONS.md`](reports/phase_10_7_final_submission/KNOWN_LIMITATIONS.md)
- **Judge Demo Scripts:** [`3-min`](reports/phase_10_7_final_submission/JUDGE_DEMO_3MIN.md) · [`5-min`](reports/phase_10_7_final_submission/JUDGE_DEMO_5MIN.md) · [`10-min`](reports/phase_10_7_final_submission/JUDGE_DEMO_10MIN.md) · [`Technical Q&A`](reports/phase_10_7_final_submission/JUDGE_TECHNICAL_QA.md)
- **Evaluation Limitations:** Active-fire detection ≠ cumulative burned area; `ignition_probability` intentionally `null`; `t0` weather persistence; synthetic counterfactual CONTAIN; single-fire `CAL01` calibration (no blind accuracy claimed); `2024` PyroStack holdout strictly locked and untouched.
