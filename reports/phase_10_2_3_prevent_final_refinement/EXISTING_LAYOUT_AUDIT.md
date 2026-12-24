# Phase 10.2.3 — Existing Layout Audit

Audited live on Chrome at `1440×900` and `1280×720` ([`before_audit.json`](before_audit.json)):

- **Page scroll height:** `2,122 px` (`1440×900`), `2,236 px` (`1280×720`) — over 2.3–3.1 screens tall.
- **`.layout`:** `display: grid`, `align-items: normal` (default `stretch`), height **`1,618 px`** (`1,702 px` at `1280×720`).
- **`.stack` (right column):** `1,618 px` tall (3 tall stacked cards displaying Region, 6 indices, 6 EFFIS rows, ignition box, landscape note, yellow warning box, Weather, and afternoon peak simultaneously).
- **`.mapCard`:** Stretched vertically to **`1,618 px`** to match `.stack`.
- **`.pg-map` / `.pg-leaflet`:** `flex: 1 1 0%` expanded to **`1,370 px` tall** (`1,405 px` at `1280×720`) while the Mudumalai overlay occupied **`341 × 343 px`**, leaving huge dark empty grid bands above and below the satellite tiles.
- **Before screenshots:** [`before_1440x900_full.png`](screenshots/before_1440x900_full.png), [`before_1280x720_fold.png`](screenshots/before_1280x720_fold.png).
