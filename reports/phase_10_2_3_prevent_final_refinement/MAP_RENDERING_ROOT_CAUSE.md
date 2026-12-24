# Phase 10.2.3 — Map Rendering Root Cause

**Primary Root Cause (proven by computed DOM styles in [`before_audit.json`](before_audit.json)):**
1. `.layout` used CSS Grid with default `align-items: stretch` (`normal`).
2. Right-hand `.stack` reached `1,618 px` height (`1,702 px` at `1280×720`).
3. Left-hand `.mapCard` used `display: flex; flex-direction: column;` and stretched to match `.stack` (`1,618 px`).
4. `.pg-map` used `flex: 1 1 0%`, causing `.pg-leaflet` to grow to **`1,370 px` tall**, leaving ~`1,000 px` of empty dark grid canvas surrounding the `341×343 px` Mudumalai BBOX.

**Secondary Contributing Factors:**
- Multi-row map toolbar (`Basemaps` + `7 Layer buttons` + `5 Horizon buttons`) pushed the map further below the fold at `1280×720`.
- Missing `ResizeObserver` calling `map.invalidateSize({ animate: false })` on container transitions.
- Silent tile errors without an honest provider-unavailable banner.

**Fix Applied:**
- Replaced stretched `.layout` with `.pg-workspace { display: grid; grid-template-columns: minmax(0, 1fr) 340px; align-items: start; }`.
- Locked `.pg-map-shell` to viewport-aware independent height: `height: clamp(410px, calc(100vh - 285px), 560px); flex: none;`.
- Added `ResizeObserver` + `requestAnimationFrame` on fullscreen transitions.
- Added honest `tileerror` banner with one-click `Switch to Grid`.
