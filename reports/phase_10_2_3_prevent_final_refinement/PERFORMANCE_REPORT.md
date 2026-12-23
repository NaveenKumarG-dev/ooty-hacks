# Phase 10.2.3 — Performance Report

- **Map Sizing & Resizing:** Replaced stretched flex-grid height (`1,370 px`) with fixed CSS `clamp()` height + `ResizeObserver` calling `map.invalidateSize({ animate: false })` (zero timeout-based resize hacks).
- **Zero Redundant Pipeline Execution:** Switching tabs (`Summary`, `Indices`, `Weather`, `Region`), toggling tooltips, expanding methodology, switching overlay layers, adjusting opacity, toggling native-cell boundaries, or resizing/fullscreening **NEVER** re-runs the backend analysis.
- **No Unnecessary DOM Nodes:** Raster overlays remain compact base64 PNGs (`L.imageOverlay`) and native weather-cell boundaries render via lightweight `L.polyline` edge segments.
- **Cached Offline Recompute:** `~54 ms` total (`CFFDRS` freshly recomputed from raw daily inputs in `<10 ms`).
