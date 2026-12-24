# Mission Control Architecture — Phase 10.8.2

**Component:** `frontend/src/MissionControl.jsx` (replacing legacy synthetic `Overview` in `frontend/src/main.jsx`)  
**Default Route:** `#mission-control` (`""` and `#overview` redirect via `history.replaceState` to `#mission-control`)

## 1. Design Principles

- **Zero synthetic data:** completely removed `SYNTHETIC_MOCK_GENERATOR_V1` auto-execution (`load(id, online)` in `main.jsx`). Fresh sessions display empty result cards until the user actually executes an analysis.
- **No fabricated monitoring claims:** live status tiles reflect backend health/capabilities API responses only, with explicit subtitle *"does not indicate continuous real-world monitoring."*
- **Session-only result state:** no new persistent backend result store was added. Results live cleanly in React app state for the active browser session.
- **Existing design system:** preserves dark navy, charcoal, and orange palette (`.mc-*` classes appended to `frontend/src/style.css`).

## 2. Sections & Live Data Sources

| Section | Data Source | Behavior |
|---|---|---|
| **Primary launch cards** | Static navigation actions | `Start current assessment` → `#risk` (`current` mode, Mudumalai); `Launch Kelly Fire replay` → `#risk` (`historical` mode, Kelly `2023-08-14`) |
| **System availability (6 tiles)** | `GET /api/v1/health`, `/prevent/region/default`, `/react/satellite/capabilities`, `/contain/interactive/capabilities`, `/blackout/release-profiles` | Reports Backend API, PREVENT (plus Mudumalai/Kelly cache flags), Satellite Detector (loaded + Kelly S2 cache flag), REACT Forecast, CONTAIN Planner, and BLACKOUT (independent benchmark) |
| **Kelly Fire lifecycle progress (4 steps)** | `kellyProgress` updated strictly by completion callbacks (`onResultChange`, `onDetectionComplete`, `onForecastComplete`, `onRunComplete`) | Turns green **only** when matching Kelly Fire computation finishes — never from simply visiting a page |
| **Latest session results (3 cards)** | `sessionResults.{prevent, reactDetection, reactForecast, contain}` | Displays exact returned metrics (e.g., `57.82 · Extreme`, `34 px · 1.36 ha`, `4.62 km²`, `0.30 vs 0.17 km²`, `56.5%`, `0 · Not declared`) or clean empty states with workspace links |
| **Offline demonstration readiness** | `kellyPreventCached && kellySatCached` | Distinguishes cached raw inputs (live CPU inference offline with `Grid` basemap) from current-day internet requirements |
| **BLACKOUT bonus mission card** | Independent route link (`#blackout`) | Kept visibly separated from live and Kelly Fire results |

## 3. Visual Evidence

- Before (legacy synthetic Overview): `screenshots/before_01_overview_1920x1080.png`
- After (empty fresh session): `screenshots/after_01_mission_control_empty_1920x1080.png`
- After (populated 4/4 Kelly session): `screenshots/after_05_mission_control_populated_1920x1080.png`
- After (`1440×900` populated): `screenshots/after_06_mission_control_1440x900.png`
