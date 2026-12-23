# FIRELINE — Phase 10.2 Final Consolidated Report

## Separate Verdicts

| Component | Verdict | Rationale |
|---|---|---|
| **Actual geographical map** | **`GO`** | Real Leaflet map with Satellite (Esri), Terrain (OpenTopoMap), Street (OSM), and Offline Grid basemaps + attribution + metric scale + live coords. |
| **Default Mudumalai BBOX** | **`GO`** | `[76.5407, 11.5512, 76.5993, 11.6088]` (`EPSG:32643`, `100.41×100.10 m`, `41.17 km²`), clearly labeled proposed selection (not official boundary), honest empty state before first run. |
| **Custom BBOX selection** | **`GO`** | Click-drag Draw BBOX, 4 draggable corner resize handles, draggable center move handle, editable numeric inputs, Clear/Restore, strict frontend+backend validation. |
| **Environmental acquisition** | **`GO`** | Live zero-auth reads from Copernicus DEM GLO-30 (30 m), ESA WorldCover 10 m v200, Open-Meteo (~10 km + 24h precip), and optional Sentinel-2 L2A NDVI. |
| **India-domain compatibility** | **`CONDITIONAL GO`** | Real terrain & weather work cleanly; **fuel uses provisional WorldCover→FBFM40 crosswalk** and **1-h FM uses Simard (1968) EMC proxy** — prominently labeled *Experimental · Unvalidated for India*. |
| **PREVENT pipeline integration** | **`GO`** | Executes untouched existing `within_grid_rank_v1` (`environmental_vulnerability()`) via async jobs with real progress stages (`7.6–11.4 ms` inference). |
| **Georeferenced susceptibility visualization** | **`GO`** | Crisp pixelated PNG `L.imageOverlay` aligned pixel-exact to WGS84 BBOX, opacity slider, layer switcher (Susceptibility, Elevation, Slope, Land cover, NDVI), click-to-inspect cell details. |
| **Dynamic weather panel** | **`GO`** | Live Open-Meteo T, RH, wind speed/dir, 24h precip, Simard EMC proxy, timestamp, and ~10 km interpolation disclosure. |
| **Dynamic susceptibility bands** | **`GO`** | Exact counts, %, `km²`, valid/masked counts (`4,092/4` Mudumalai, `3,537/559` Ooty) + explicit non-probability percentile notice. |
| **Offline execution** | **`GO`** | Cached real Mudumalai bundle re-executes PREVENT freshly in **`54.0 ms`** (`acquisition=0 ms`, `inference=7.6 ms`) with `Offline Grid` basemap; uncached offline BBOX returns honest `404`. |
| **Browser verification** | **`GO`** | Real Chrome Playwright Tests A–E pass, `page_errors = []`, `responsive_overflow = false` at `320/768/1440 px`, 7 visual screenshots inspected. |
| **Scientific integrity** | **`GO`** | **`15 / 15` frozen artifact SHA-256 hashes exact match**, `ignition_probability = null`, zero fabricated/synthetic fallback, zero 2024 holdout access. |

## Reproducible Startup Commands

```powershell
# Backend (from repo root)
py -3.11 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000

# Frontend (from frontend/)
npm run build
npm run preview -- --host 127.0.0.1 --port 5173 --strictPort

# Verification
py -3.11 -m pytest -ra -q tests/test_prevent_geospatial.py
node frontend/test/e2e_phase10_2.mjs
```

Open **`http://127.0.0.1:5173/#risk`** → View real Mudumalai satellite map → Select default or custom BBOX → Click **Run simulation** → Inspect real georeferenced susceptibility, bands, weather, and cells.
