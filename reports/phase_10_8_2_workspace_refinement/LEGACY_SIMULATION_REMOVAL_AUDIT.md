# Legacy Simulation Removal Audit — Phase 10.8.2

## 1. Final 5-Item Sidebar Navigation

1. `Mission Control` (`#mission-control`, default)
2. `Risk analysis` (`#risk`, PREVENT)
3. `Forecast` (`#forecast`, REACT)
4. `Containment` (`#contain`, CONTAIN)
5. `BLACKOUT` (`#blackout`, independent bonus mission)

## 2. Removed From Frontend Navigation & Routes

- Removed `Simulation` sidebar link and standalone `Simulation(...)` view from `frontend/src/main.jsx`.
- Removed obsolete legacy `Dashboard`, `Chart`, `Weather`, `Metric`, `Risk`, and `Contain` helper components from `frontend/src/main.jsx` (and removed automatic `load(id, online)` synthetic scenario fetch).
- Added compatibility redirects in `resolveRoute` / `syncHash` (`frontend/src/main.jsx`):
  - `""` and `#overview` → `#mission-control` (`history.replaceState`)
  - `#simulation` → `#contain` (`history.replaceState`)
- Verified via Playwright E2E (`legacy_redirects`) that both `#simulation` and `#overview` resolve cleanly to `#contain` and `#mission-control`.

## 3. Preserved Scientific & Shared Assets (Intentionally NOT Deleted)

| Asset | Path | Status |
|---|---|---|
| `WildfireSimEnv` class | `fireline/react/environment.py:69` | Intact |
| Canonical `Simulation` class | `fireline/contain/simulation.py:49` | Intact |
| Fire propagation engines & physics | `fireline/react/`, `fireline/predictive/` | Intact |
| Interactive CONTAIN backend & endpoints | `fireline/contain_interactive/`, `backend/app.py` | Intact |
| Legacy `Terrain.jsx` component | `frontend/src/Terrain.jsx` (`11,511` bytes) | Intact |
| Shared API & fixture module `data.js` | `frontend/src/data.js` (`2,749` bytes) | Intact |
| Historical research reports & tests | `reports/`, `tests/` | Intact |

**Visual Evidence:** `screenshots/before_03_simulation_1920x1080.png` (retired standalone page).
