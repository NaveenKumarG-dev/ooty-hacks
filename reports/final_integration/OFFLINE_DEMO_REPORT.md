# FIRELINE — Phase 10.1 Offline Demonstration Report

- **Backend & AI Engine Offline Status:** **VERIFIED** (zero outbound runtime network dependencies)
- **Frontend Production Bundle Offline Status:** **VERIFIED** (zero external fonts, tiles, scripts, icons, or APIs fetched)

---

## 1. Production Bundle External URL Audit (`frontend/dist/`)

Scanned `dist/index.html`, `dist/assets/*.css`, and `dist/assets/*.js`:
- **Total non-spec/non-React URLs:** **`1`**
  - `https://zenodo.org/records/20434804` (plain clickable footer `<a href>` citation link — **not** fetched at runtime).
- **Fonts bundled locally:** `Manrope Variable` & `JetBrains Mono Variable` (`.woff2` files under `dist/assets/`).
- **Icons bundled locally:** `lucide-react` inline SVGs.
- **Map basemap:** Procedural local canvas relief from `elevation_m` / `canopy_cover_pct` (Core) and local `64×64` terrain SVG (BLACKOUT) — **no external map tile server**.
- **Favicon:** Inline SVG data URI in `index.html`.
- **Offline Phase 6 recordings bundled:** `model_ar35846_2019` and `firefighting_intervention` (`react`, `history`, `initial`, `prevent`, `contain`, environment).

---

## 2. Headless Chrome Offline Test Verification

Verified via Playwright (`frontend/test/e2e_phase10_1.mjs`) with **all `/api/*` and all non-loopback HTTP/HTTPS requests aborted**:
- Connection badge displays **`Recorded data`** cleanly.
- Core workspace (`Overview`, `Risk analysis`, `Forecast`, `Containment`, `Simulation`) renders and replays fully offline from bundled Phase 6 recordings.
- Navigating to **`Blackout`** displays an explicit, honest fallback message (*"BLACKOUT live backend required ... No mock blind predictions are substituted."*).
- **`external_requests_attempted`: `0`**
- **`page_errors`: `[]`**
- Screenshot: [`12_offline_recorded_mode.png`](screenshots/12_offline_recorded_mode.png).

---

## 3. Optional External Features / Unavailable Services

| Service | Offline Behavior |
|---|---|
| `POST /api/v1/prevent/ignition-probability` | Always `501 UNAVAILABLE`; UI renders *"Absolute ignition probability is unavailable."* |
| BLACKOUT live inference when backend is stopped | Explicit honest fallback panel instructing user to start local offline `uvicorn backend.app:app`. |
| External LLM explanation APIs | None used or required. |
