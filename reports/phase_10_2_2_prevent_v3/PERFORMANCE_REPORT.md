# Phase 10.2.2 — Performance Report

**Environment:** Windows 11, Python `3.11.9` (`numpy 2.4.4`, `rasterio 1.4.4`), Vite `6.4.6` production build.

---

## 1. End-to-End Runtime Measurements (`64×64` Display Grid)

| Region | Cold Live Total (ms) | Warm Offline Recompute (ms) | `validate_ms` | `acquisition_ms` (cache read) | `inference_ms` (CFFDRS + landscape + legacy) | `overlay_ms` (11 PNGs) | Total Raster PNG Data (bytes) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Mudumalai** (`2` wx cells) | `83,401.5` (`83.4 s`) | `76.5–389.5` | `5.4` | `11.7` | `35.3` | `24.0` | `30,458` |
| **Ooty** (`1` wx cell) | `112,081.2` (`112.1 s`) | `42.0–173.9` | `0.7` | `4.6` | `20.7` | `16.0` | `37,262` |
| **Gadchiroli** (`4` wx cells) | `62,594.2` (`62.6 s`) | `74.5–247.3` | `1.7` | `10.9` | `52.2` | `9.6` | `30,446` |

*Why cold acquisition takes `62–112 s`:* Primarily remote AWS S3 `/vsicurl/` COG reads for Copernicus DEM GLO-30 + ESA WorldCover 10 m + 4 Sentinel-2 L2A bands (`B04`, `B08`, `B11`, `SCL`) plus 3 batched Open-Meteo endpoints over variable internet bandwidth. Once cached, **full local CFFDRS recomputation across 125 daily steps + landscape + legacy + 11 RGBA PNG overlays finishes in `42–390 ms` (`215–1,900×` faster!)**.

---

## 2. Frontend Build Bundle

- `npm run build --prefix frontend`: **`7.35 s`**
- Main JS bundle: `dist/assets/index-OPaFMeTf.js` (`466.22 kB` raw / `144.83 kB` gzip)
- Main CSS bundle: `dist/assets/index-BsAoK1Ve.css` (`48.70 kB` raw / `18.23 kB` gzip)
- Zero new runtime npm dependencies added.

**Verdict: `GO`** (offline/cached performance sub-400 ms; cold live acquisition acceptable for async background jobs with progress stages, though AWS COG latency varies).
