# Phase 10.2 — Backend Integration Report

Additive router [`fireline/prevent_geospatial/api.py`](../../fireline/prevent_geospatial/api.py) mounted in [`backend/app.py`](../../backend/app.py) (`prefix="/api/v1/prevent/region"`):

| Method & Path | Purpose | Status Codes |
|---|---|---|
| `GET /api/v1/prevent/region/default` | Proposed Mudumalai config, BBOX, limits, cache status, compatibility matrix (no fabricated scores) | `200` |
| `POST /api/v1/prevent/region/validate` | Strict Pydantic BBOX validation + UTM metric grid geometry | `200`, `422` |
| `POST /api/v1/prevent/region/analyze` | Async job (`202` + `job_id`), or `?sync=true` (`200`), supporting `offline_only` & `force_recompute_inference` | `202`, `200`, `404`, `422`, `429`, `502` |
| `GET /api/v1/prevent/region/jobs/{job_id}` | Real execution stages (`validating` → `acquiring_terrain` → `acquiring_landcover` → `acquiring_weather` → `acquiring_vegetation` → `preparing_grid` → `executing_prevent` → `building_overlay` → `succeeded` / `failed`) | `200`, `404` |
| `GET /api/v1/prevent/region/results/{analysis_id}` | Full metadata, band counts/areas, weather summary, sources, compatibility matrix, warnings, compact `64×64` cell arrays | `200`, `404` |
| `GET /api/v1/prevent/region/results/{analysis_id}/layers` | Georeferenced base64 PNG data URLs (`susceptibility`, `elevation`, `slope`, `land_cover`, optional `ndvi`) + `bounds_wgs84` | `200`, `404` |

All existing PREVENT, REACT, CONTAIN, WebSocket, and BLACKOUT routes remain **100% unchanged**.
