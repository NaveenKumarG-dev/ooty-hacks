# FIRELINE — Phase 10.1 Screenshots & Demo Manifest

All **12 screenshots** below were captured live in real headless Chrome via Playwright against the running FastAPI backend (`127.0.0.1:8000`) + Vite production build (`127.0.0.1:5173`), with zero mocked responses for live workflows and all external/API traffic aborted for the offline capture.

| # | Screenshot | Workflow / Evidence Verified |
|---|---|---|
| 01 | [`01_overview_live.png`](screenshots/01_overview_live.png) | Core Overview connected live (`API connected`, `model_ar35846_2019`, 48h forecast) |
| 02 | [`02_prevent_risk_analysis.png`](screenshots/02_prevent_risk_analysis.png) | PREVENT 5 susceptibility bands + honest `ignition_probability` unavailable notice |
| 03 | [`03_react_forecast.png`](screenshots/03_react_forecast.png) | REACT 12/24/36/48 h table + interactive `+24h` selection |
| 04 | [`04_contain_heterogeneous.png`](screenshots/04_contain_heterogeneous.png) | Core CONTAIN optimization (5 units rendered, `Area avoided 0.14 km² (9.40%)`) |
| 05 | [`05_simulation_playback.png`](screenshots/05_simulation_playback.png) | Simulation session playback (`start` → `step` → `rewind` to `Step 0 / 72`) |
| 06 | [`06_blackout_blind01_ck42_affected.png`](screenshots/06_blackout_blind01_ck42_affected.png) | BLACKOUT `BLIND01 ck42`: Phase 10 badges, `E[affected]=963.3` (**exact API parity**), wind shift @ step 26 |
| 07 | [`07_blackout_conflicts_layer.png`](screenshots/07_blackout_conflicts_layer.png) | BLACKOUT sensor conflicts layer (`124 flags`, `7,375` delayed packets used causally) |
| 08 | [`08_blackout_forecast_60m.png`](screenshots/08_blackout_forecast_60m.png) | BLACKOUT `+60 min` forecast layer (`new_affected_6`) |
| 09 | [`09_blackout_fast_v2_fixed6.png`](screenshots/09_blackout_fast_v2_fixed6.png) | BLACKOUT fast containment: `v2_candidate_gen_only` (`h=6`, `0` violations, `60.7 ms`, 6 targets plotted) |
| 10 | [`10_blackout_strategic_12tick.png`](screenshots/10_blackout_strategic_12tick.png) | BLACKOUT optional strategic `v2_marginal_expected` (`h=12`, labeled 120-min experiment, `0` violations) |
| 11 | [`11_blackout_blind02_ck66_coverage.png`](screenshots/11_blackout_blind02_ck66_coverage.png) | BLACKOUT `BLIND02 ck66` sensor coverage, 2 wind shifts (steps 20 & 44), corner-aligned `U1–U6` |
| 12 | [`12_offline_recorded_mode.png`](screenshots/12_offline_recorded_mode.png) | Offline mode (`Recorded data`, `0` external requests, honest BLACKOUT backend-required fallback) |

**Machine-readable results:** [`browser_e2e_results.json`](browser_e2e_results.json).
