# CONTAIN Performance Report

**Milestone 10.4.7** · Hardware: local Windows CPU runtime (`Python 3.11.9`, `max_workers=2`)

## 1. End-to-End Measured Timings

Source: [science_verification_results.json](file:///D:/ooty-hacks/reports/phase_10_4/science_verification_results.json) and live Playwright logs (`contain_browser_verification.json`).

| Stage | Measured Time |
|---|---:|
| Kelly Fire offline Sentinel-2 SegFormer detection (`S2B_10TDM_20230815_0_L2A`) | **556.1 ms** |
| Kelly Fire offline `logistic+guided_net` `+48h` spread forecast | **3,100.0 ms** |
| Validated `sho-*` handover import + warp LUT + static overlays | **71.4 ms** |
| Matched 12 h `aniso` `none` baseline (`kelly_no_intervention`) | **106.8 ms** |
| Matched 12 h `aniso` `limited` (`kelly_limited`, 8 actions) | **331.3 ms** |
| Matched 12 h `aniso` `rolling` MILP (`kelly_standard`, 18 actions) | **375.2 ms** (browser round-trip `396 ms`, optimizer `243 ms`) |
| Matched 12 h `aniso` `expanded` (`kelly_expanded`, 32 actions) | **424.9 ms** |
| Matched 12 h `aniso` `hungarian` (`kelly_standard_hungarian`, 18 actions) | **267.5 ms** |
| Matched 12 h `grouped` Rothermel `rolling` (`kelly_standard_grouped`) | **1,018.6 ms** |
| Historical PyroStack `AZ3150111115820230701` (`1.26 km²` start, 12 h `aniso`) | **632.5 ms** |
| Synthetic `wind` (12 h `aniso`, 34 actions) | **377.7 ms** (browser round-trip `490 ms`) |
| Frame overlay PNG rendering (`GridGeoContext` precomputed warp LUT) | **< 1 ms / frame** (cached in bounded LRU `400` entries) |
| Timeline playback JSON API requests | **`0` requests** |

## 2. Optimizations Implemented Without Relaxing Constraints

1. **Precomputed warp index lookup:** Replaced per-frame `rasterio.warp.reproject` calls with one scenario-level `lookup_r`/`lookup_c` nearest-neighbor index map.
2. **Bounded server-side LRU caches:** Scenarios (`24`), runs/results (`16`), rendered PNGs (`400`).
3. **Zero-refetch timeline playback:** Compact `timeline_agents` and `frames_metrics` ship inside `/result`; next 3 PNG frames are preloaded client-side.
4. **Non-blocking event loop:** All simulation/optimization executes on a dedicated `ThreadPoolExecutor(max_workers=2)` with cooperative cancellation.
5. **No constraint simplification:** Full `Simulation` safety margins, 4-connected Dijkstra routing, HiGHS MILP (`0.3 s` cap), and mass-balance invariants execute verbatim.
