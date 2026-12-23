# FIRELINE — Final Browser Verification (Phase 10.6.3)

| Suite | Command | Result | Key Metrics |
|---|---|---|---|
| Wind Arrows | `node frontend/test/verify_wind_arrows.mjs` | **PASS** | Historical: `16` arrows / `0` circle tips; Satellite: `16` arrows / `0` circle tips; hover tooltip `"Wind 2.78 m/s · FROM 300° → TO 120°"` |
| CONTAIN Interactive | `node frontend/test/e2e_phase10_4.mjs` | **PASS** | Standard `+0.13 km²` (`56.5%`, `18/18`, `0` viol.); Limited `+0.08 km²` (`34.8%`, `8/8`, `0` viol.); `Grid` offline fallback; `0` errors |
| BLACKOUT Final | `node frontend/test/e2e_phase10_5.mjs` | **PASS** | `16` arrows, `6/6` tactical targets & routes, `120m` strategic plan, `BLIND01` hidden-label isolation, `0` errors |
| Satellite RGB Comparison | `node frontend/test/e2e_phase10_3_7.mjs` | **PASS** | `34 px (1.36 ha)`, `origSize [551, 554]` = `annSize [551, 554]` matching native `[324, 326]`, `858 ms` |
| Kelly Default Replay | `node frontend/test/e2e_kelly_default.mjs` | **PASS** | Live detection `34 (1.36 ha)`, `validated_conus_fbfm40`, hybrid `+48h` forecast |
| Phase 10.6.2 Desktop Visual Audit | `visual_audit_phase10_6_1.mjs` | **PASS** | `66/66` PNGs (`1920×1080`, `1440×900`, `1366×768`), `0` overflows, `0` page/console/API errors |

Historical screenshot files accidentally rewritten by E2E runs were restored via `git checkout -- reports/phase_10_3_5 reports/phase_10_3_7 reports/phase_10_4 reports/phase_10_5`.
