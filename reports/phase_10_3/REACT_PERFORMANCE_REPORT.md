# FIRELINE — Phase 10.3: Performance Report

**Date:** 2026-12-23  
**Hardware / Runtime:** Windows 10 · Python `3.11.9` · CPU inference (`torch 2.5.1+cu121`, `threads=2`, Numba wavefront JIT warmed)

## 1. Measured Backend Latencies & Memory

| Operation | Measured Latency | Notes |
|---|---:|---|
| Catalogue cold build (850 incidents) | **857.25 ms** | First run only; writes JSON index |
| Catalogue warm load (JSON cache) | **25.30 ms** | Subsequent restarts |
| Catalogue filtered search (`q="CREEK", year=2023`) | **0.20 ms** | In-memory filter + paginate |
| `Pipeline` init (`releases/phase52_v4.zip` SHA-256 + load) | **336.34 ms** | Single shared instance |
| Environment payload (`1` incident, causal rasters + 5 PNGs + GeoJSON) | **163.91 – 356.86 ms** | Payload `45.2 – 91.7 KB` |
| End-to-end forecast (`logistic+guided_net`, 48 h, live) | **403.80 – 557.91 ms** | Inference `164.68 – 207.12 ms` warm; frames payload `113.2 – 182.8 KB` |
| End-to-end forecast (cache hit, verified key) | **< 1 ms (`0.0 ms` reported)** | Sets `is_cached: true` |
| Process RSS (before init → after init → end after 13 runs) | **554.5 → 556.3 → 682.2 MB** | Bounded LRU stores (`32` jobs/cache/handovers, `16` env) |

### Per-Model 48 h Forecast Benchmark (`AZ3150111115820230701`, ck 0, CPU)

| Model ID | Inference (ms) | Total w/ I/O + PNGs (ms) | Predicted +48h Area (km²) |
|---|---:|---:|---:|
| `logistic+guided_net` *(default, cached)* | 357.53 | 0.0 (hit) | 8.17 |
| `phase5_v2` | 195.55 | 415.61 | 13.71 |
| `adaptive` | 206.49 | 434.43 | 5.27 |
| `native_rank` *(experimental)* | 61.79 | 365.31 | 7.96 |
| `anisotropic_ca` *(physics-only)* | 105.32 | 313.07 | 7.55 |
| `isotropic_ca` *(physics-only)* | 33.97 | 246.67 | 5.28 |
| `rothermel_travel_time` *(physics-only)* | 57.82 | 265.83 | 5.67 |

## 2. Frontend Build & Runtime Responsiveness

- **Vite production build:** `3.62 s` (`index.js` `520.17 kB`, gzip `160.17 kB`; `index.css` `64.42 kB`, gzip `20.98 kB`).
- **Map & timeline:** Pure client-side Leaflet `L.imageOverlay` reuse (only replaces DOM layer when `data_url` changes); discrete frame scrubbing and playback execute with zero backend inference calls.
- **Optimizations applied:** Persistent catalogue JSON cache (`34×` faster warm load), lazy per-incident raster loading, single shared `Pipeline` instance (`+1.8 MB` RSS overhead), stdlib RGBA PNG compression (`~113–183 KB` per 5-frame forecast), bounded LRU caches, `ResizeObserver` sizing (zero timeout hacks).

## 3. Remaining Limitations

- First cold `logistic+guided_net` call after process start includes Numba/PyTorch warmup (`~357–670 ms` vs `~165–207 ms` warm).
- In-memory job/cache/handover stores reset on server restart (single-worker assumption inherited from `backend/app.py`).
- Large `120×90` native grids produce slightly larger `env` GeoJSON payloads (`91.7 KB`), still well under `100 KB`.
