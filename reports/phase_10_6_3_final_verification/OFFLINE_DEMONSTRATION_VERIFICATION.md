# FIRELINE — Offline Demonstration Verification (Phase 10.6.3)

## Test Configuration
- **Method:** Strict Playwright route interceptor aborting **every** non-`127.0.0.1` HTTP/HTTPS/WS request (`114` external requests blocked, primarily Esri ArcGIS basemap tiles).
- **Local services:** FastAPI (`127.0.0.1:8000`) + Vite (`127.0.0.1:5173`).
- **Page errors:** **`0`**.

## Verified Offline Pipeline (Genuine Live Inference)
1. **Satellite REACT (`Kelly Fire 2023-08-15`):** Loaded cached source Sentinel-2 COG and executed **live** SegFormerWildfire inference → **`34 px · 1.36 ha`**.
2. **Environment & Spread Forecast:** Loaded cached US FBFM40 terrain/fuel/weather and executed **live** hybrid spread forecasting.
3. **Handover → CONTAIN (`Grid` offline basemap):** Transferred `sho-*` handover and executed matched uncontrolled/controlled simulation (`+12h` simulated frame test: `2.24 km² → 3.56 vs 3.52 km²`, `+0.04 km²`, `3.0%` honest weak-outcome check).
4. **BLACKOUT (`CAL01`):** Loaded causal state/forecast and ran tactical `U1–U6` containment planning completely offline.

## Remaining External Dependencies (Gracefully Degraded)
- External basemap tiles (Esri Satellite / OpenTopoMap / OpenStreetMap) require internet; the built-in **`Grid`** basemap works 100% offline.
- Fetching **new uncached** Sentinel-2 scenes (STAC/Planetary Computer) or **new uncached** Open-Meteo regions requires internet.
- All local caches (`artifacts/react_satellite_cache/`, `artifacts/prevent_geospatial_cache/`, `artifacts/react_historical_cache/`) remain intact on the demo laptop and gitignored.
