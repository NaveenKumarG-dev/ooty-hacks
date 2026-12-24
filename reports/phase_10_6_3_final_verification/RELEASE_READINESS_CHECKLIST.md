# FIRELINE — Release Readiness Checklist (Phase 10.6.3)

- [x] Dedicated branch `release/phase-10.6.3-final-verification` from `857bd97`
- [x] Duplicate `.gitignore` cleaned; runtime caches and local zips ignored; working tree spotless
- [x] All 159 protected manifest entries verified (`0` missing, `0` unexpected diffs)
- [x] `outputs/blackout/blackout_submission.csv` verified (`40,960` rows, exact SHA-256, `0` dups, `0` invalid probs)
- [x] Secret scan passed (`0` hits)
- [x] Clean backend (`HTTP 200`, `models_loaded: true`) and frontend startup verified
- [x] All 7 application workflows verified end-to-end
- [x] Both `ho-*` (T0 & `+48h`) and `sho-*` handovers verified (`gt=False`, `EPSG:5070`)
- [x] Cloud-obscured scene (`2023-08-18`) and invalid inputs (`HTTP 422`) handled honestly
- [x] External-network-blocked offline rehearsal passed (`114` blocked requests, `0` errors)
- [x] All 5 Playwright E2E scripts passed (`verify_wind_arrows`, `e2e_phase10_4`, `e2e_phase10_5`, `e2e_phase10_3_7`, `e2e_kelly_default`)
- [x] Frontend production build passed (`vite build`, `4.57 s`)
- [x] Full Python regression suite (`pytest`) — **`330 / 330` passed (`2m 42s`, exit code `0`)**
- [x] No push, merge, submission, or Phase 10.7 initiated
