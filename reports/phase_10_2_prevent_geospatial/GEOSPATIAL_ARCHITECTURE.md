# Phase 10.2 — Geospatial Architecture

```mermaid
flowchart LR
    UI["Risk Analysis (Leaflet + PreventRegion.jsx)"] -- "POST /api/v1/prevent/region/validate" --> API["fireline/prevent_geospatial/api.py"]
    UI -- "POST /api/v1/prevent/region/analyze (202 job)" --> API
    UI -- "GET /jobs/{id} -> /results/{id} + /layers" --> API
    API --> SPEC["spec.py (WGS84 validation + UTM grid)"]
    API --> CACHE["cache.py (SHA-256 disk NPZ/JSON cache)"]
    API --> ACQ["acquisition.py (strict host allowlist)"]
    ACQ --> DEM["Copernicus DEM GLO-30 (30 m AWS COG)"]
    ACQ --> WC["ESA WorldCover 10 m v200 (2021 AWS COG)"]
    ACQ --> WX["Open-Meteo API (~10 km, 5 pts + 24h precip)"]
    ACQ --> S2["Sentinel-2 L2A STAC (optional NDVI context)"]
    API --> PIPE["pipeline.py"]
    PIPE --> PREV["EXISTING fireline.predictive.prevent.environmental_vulnerability()"]
    PIPE --> PNG["Zero-dep RGBA PNG encoder (Leaflet imageOverlay)"]
```

- **Isolation:** Mounted additively via `app.include_router(prevent_geo_router)` in [`backend/app.py`](../../backend/app.py). Zero modifications to REACT, CONTAIN, or BLACKOUT logic.
- **Security:** Strict `ALLOWED_HOSTS` allowlist (prevents SSRF), no client-supplied URLs or file paths, bounded BBOX area (`<= 2,500 km²`), bounded grid (`16..128`), bounded cache (`64` entries), background `ThreadPoolExecutor(max_workers=2)`.
