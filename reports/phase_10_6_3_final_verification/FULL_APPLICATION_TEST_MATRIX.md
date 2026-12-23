# FIRELINE — Full Application Test Matrix (Phase 10.6.3)

| Workflow | Key Scenario | Verification Evidence | Result |
|---|---|---|---|
| **1. Overview** | `model_ar35846_2019` | `visual_audit_phase10_6_1.mjs` (`1080px` single-screen at `1920×1080`, `0` errors) | **PASS** |
| **2. PREVENT** | Mudumalai BBOX (`CFFDRS/FWI v3`) | Live + cached run, stepped coarse weather boundary preserved, `ignition_prob = null`, invalid BBOX rejected (`HTTP 422`) | **PASS** |
| **3. Historical REACT** | `KELLY` (`120×90 @ 300 m`) + `BEEHIVE` | Frozen model inference (`+48h = 4.63 km²`), `16` directional wind arrows (`0` circle tips), `Fit window` / `Fit incident`, `ho-*` T0 & `+48h` handovers (`gt=False`) | **PASS** |
| **4. Satellite REACT** | Kelly Fire `2023-08-15` (`S2B_10TDM_20230815_0_L2A`) | `e2e_kelly_default.mjs` + `e2e_phase10_3_7.mjs`: **`34 px (1.36 ha)`**, RGB panels `[551, 554]` = `[551, 554]` matching `[324, 326]`, hybrid **`+48h = 4.62 km²`**, `2023-08-18` cloud scene rejected (`insufficient_usable_imagery`, `obs=0.0`) | **PASS** |
| **5. CONTAIN** | Kelly Fire `sho-*` handover + `synthetic_wind` | `e2e_phase10_4.mjs`: Standard **`0.07 → 0.30 vs 0.17 (+0.13 km², 56.5%, 18/18, 0 violations)`**; Limited **`0.22 (+0.08 km², 34.8%, 8/8, 0 violations)`**; `Grid` fallback; zero-JSON playback | **PASS** |
| **6. Simulation** | `model_ar35846_2019` | `visual_audit_phase10_6_1.mjs`: Step `6/72`, truthful `Rewind computed: 6 / 6` + `Horizon: 6 / 72 (8.3%)` progress bar | **PASS** |
| **7. BLACKOUT** | `CAL01`, `BLIND01`, `BLIND02` | `e2e_phase10_5.mjs`: `16` wind arrows, `6/6` tactical targets & routes, `120m` strategic planner, `9` single-row layer tabs, blind-label isolation (`BLIND01`/`BLIND02` never show `0.9199`) | **PASS** |
