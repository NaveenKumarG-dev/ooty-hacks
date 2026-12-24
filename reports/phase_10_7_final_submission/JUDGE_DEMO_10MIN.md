# FIRELINE — 10-Minute Detailed Technical Demonstration Script

**Goal:** Deep engineering and scientific walkthrough for technical judges, covering architecture, radiometric quality control, model compatibility, cross-module causality, multi-agent constraints, and partial-observability Bayesian inference.  
**Browser:** Chrome fullscreen (`F11`) at `1920×1080`. Keep `diagrams/` or `FINAL_SYSTEM_ARCHITECTURE.md` open in a secondary tab if requested.

---

## Timeline & Exact Execution

### `0:00 – 0:45` | Stage A — System Framing & Verification Baseline (`#overview`)
- **Action:** Show **Overview** (`model_ar35846_2019`). Briefly describe the stack: Python 3.11 scientific core, FastAPI REST/WebSocket transport, React 19 / Vite 6 / Leaflet client.
- **Key Points:** `330/330` pytest, `5/5` Playwright E2E, `159/159` protected manifest entries, `OFFLINE_REHEARSAL_OK` (`114` blocked external requests), locked `2024` PyroStack holdout strictly untouched.
- **Backup:** `screenshots/01_overview_default_1920x1080.png`.

### `0:45 – 1:45` | Stage B — PREVENT: CFFDRS/FWI v3 & Honest Null Ignition (`#risk`)
- **Action:** Click **`Risk analysis`** → **`Run risk analysis`** (Mudumalai proposed BBOX). Inspect **`Summary`**, **`Indices`**, **`Weather`**, and **`Region`** tabs. Toggle native weather-cell boundary overlay if visible.
- **Expected Output:** Area exact match (`41.17 km²`), EFFIS/GWIS 2021 thresholds, `fwi_mean`/`min`/`max` range, `DFMC` estimate, **`ignition_probability = null`**.
- **Scientific Explanation:** Explain why `within_grid_rank_v1` refuses to output fake ignition probability: in PyroStack, outcome-derived cropping gives a geometric distance-to-center negative control **`AUC = 0.926`**, proving absolute ignition odds cannot be validly calibrated from fire-only archives.
- **Limitations:** Coarse `~9–25 km` weather grid; thresholds not locally calibrated for India.
- **Backup:** `screenshots/04_prevent_after_1920x1080.png`.

### `1:45 – 3:30` | Stage C — REACT Stage 1: Real Sentinel-2 Detection & Radiometry (`#forecast`)
- **Action:**
  1. Click **`Forecast`** → **`Satellite wildfire detection`** tab (Kelly Fire `2023-08-15`, `S2B_10TDM_20230815_0_L2A`, `[-123.8840, 41.8290, -123.8070, 41.8870]`).
  2. Click **`Run detection`**.
  3. Click **`View RGB comparison ↓`**. Zoom in synchronously (`200%+` pixelated `20 m` pixels), drag opacity slider, toggle mask off/on, and point at the 13-field provenance footer (`Cached raw source · Live inference`, SHA-256 prefix `4c295bae`).
  4. *(Optional 20 s contrast)* Show/mention `2023-08-18` (`screenshots/34_react_sat_cloud_rejected_20230818_1440x900.png`) — `100%` local SCL cloud → **`insufficient_usable_imagery`** with zero markings.
- **Scientific & Engineering Depth:**
  - Explain the **Phase 10.3.7 radiometric fix**: Element84 PB `>= 04.00` COGs already have `earthsearch:boa_offset_applied: true`; fixing double-subtraction restored authentic conifer BOA reflectance (`NDVI ≈ 0.83`) and shifted live Day 0 output from stale `33 px` to authentic **`34 px (1.36 ha)`**.
  - Explain the **cross-version bridge**: `208/208` keys remapped deterministically between `transformers 5.27.1 ↔ 5.5.4` (`max |Δp| ≤ 4.17e-7`, `weights_only=True`).
  - Explain **pre-event provenance honestly**: `SegFormerWildfire` v1.1 (`3,721,782` params) was trained by the project author on `2026-12-18` on Aug 2020 global scenes — unexposed to 2023 Kelly Fire.
  - **Active-fire ≠ burned scar:** `no_fire_detected` never proves absence of wildfire; 1-px val recall is `18.6%`.
- **Backup:** `screenshots/13_react_sat_after_detect_1920x1080.png`, `15_react_sat_rgb_close_1920x1080.png`, `34_react_sat_cloud_rejected_20230818_1440x900.png`.

### `3:30 – 5:00` | Stage D — REACT Stage 2: Compatibility Gating & Hybrid Forecasting (`#forecast`)
- **Action:**
  1. Click **`Inspect env & compatibility`** → point out `validated_conus_fbfm40`, static terrain/fuel layers, and causal `t0` weather (`issue_persistence`).
  2. Click **`Run spread forecast`** with **`logistic+guided_net` (`phase3_v1`)**.
  3. Step across `T0 → +12h → +24h → +36h → +48h`, noting geodesic-corrected true-north wind arrows.
- **Expected Output:** **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**.
- **Scientific Depth:**
  - Contrast deterministic physics priors (`isotropic_ca`, `anisotropic_ca`, `rothermel_travel_time`, 16-neighbor continuous travel-time solver, `Δt = 10 min`) against **`logistic` (`24` params)** + **`guided_net` (`69,613` params residual U-Net over `prior_logit`)**.
  - Quote **independent 2014 `D20`** (`n=53` WF, `≥ 20.49 km` gap): Pixel AP `0.494` (`+0.166` vs `aniso`), Brier `0.123` (`-0.049`), growth gate AUC `0.839`.
  - Disclose weaknesses: prescribed fires fail (`D20` AUC `0.363`), humid Eastern fires lag `aniso` (`0.387` vs `0.519`), and outside CONUS `logistic+guided_net` is **blocked** rather than extrapolated over provisional WorldCover fuels.
- **Backup:** `screenshots/16_react_sat_env_compat_1920x1080.png`, `17_react_sat_forecast_48h_1920x1080.png`.

### `5:00 – 7:15` | Stage E — CONTAIN: Handover, Constraints & Matched Simulation (`#contain`)
- **Action:**
  1. Return timeline strictly to **`T0` (`0.07 km²`)** and click **`Open in CONTAIN`**. Point out the handover badge (`sho-*`, `active_fire_lower_bound_proxy`, `future_gt_included = false`).
  2. Configure **`Anisotropic CA (Phase 2.1, default)`**, **`Rolling-Horizon`**, **Standard fleet** (briefly show the 5 canonical types: `hand_crew`, `dozer`, `engine`, `helicopter`, `air_tanker`), **`12 h (72 steps)`**.
  3. Click **`Run simulation`**.
  4. Scrub playback smoothly (mention **zero API JSON requests during playback**).
  5. Toggle **`Side-by-side`** → **`Diff overlay`** → **`Avoided area`**.
  6. Open **`Agents`**, **`Assign`**, and **`Effect.`** tabs to show trajectories, intervention log, mass-balance verification, and matched charts.
- **Expected Output:** `0.07 km²` → Uncontrolled **`0.30 km²`** vs Controlled **`0.17 km²`** → **`+0.13 km²`** avoided (**`56.5%`** new-growth reduction), **`18/18`** interventions, **`0`** constraint violations, **`NOT declared contained`**.
- **Scientific Honesty:** Explicitly separate the **48-hour hybrid spread forecast** (`4.62 km²`) from this **12-hour physics-based matched containment run** (`0.30 vs 0.17 km²`). Also mention the honest weak-outcome test from the `+12h` simulated frame (`2.24 km²` start → `3.56 vs 3.52 km²`, `+0.04 km²`, `3.0%`, flagged `resource_constrained`).
- **Backup:** `screenshots/20_contain_after_overview_1920x1080.png`, `21_contain_diff_1920x1080.png`, `22_contain_agents_1920x1080.png`, `23_contain_effect_1920x1080.png`.

### `7:15 – 9:30` | Stage F — BLACKOUT: Causal Assimilation & Fixed `U1–U6` Planning (`#blackout`)
- **Action:**
  1. Click **`Blackout`** → **`CAL01 (cal)`**, **`ck42 (420m)`**.
  2. Walk through the 9 layer tabs: `Affected`, `Burning`, `New +30m`, `New +60m`, `Uncertainty`, `Entropy`, `Observed`, `Unobserved`, `Conflicts`.
  3. Point to the causal diagnostics (`7,333` delayed packets used, `93` conflicts, wind `7.9 m/s` from `211°`, shift at step 23).
  4. Click **`Run simulated plan`** with **`Tactical · 60 min` (`v2_candidate_gen_only`, `~48 ms`)**, then **`Strategic · 120 min` (`v2_marginal_expected`, `~3.6 s`)** if time allows — pointing out how `120 min` planning is distinct from the official `+30/+60 min` forecast targets.
  5. Switch to **`BLIND01 (blind)`** (`2,660 / 3,890` burnable observed) — show zero `CAL01` metric leakage.
- **Technical Depth:**
  - Explain `available_step <= cutoff_step` perturbation proof (`atol = 1e-12`).
  - Explain **`CAL01` ablation proof** (`F_full_uncertainty` Brier `0.0512`, AUC `0.9199` beats every ablation).
  - Explain **release-profile isolation**: `mission_calibrated_blackout` (`A47446A4...`, `CAL01`-calibrated) vs. archived Phase 9.2 zero-BLACKOUT-fitting `regime_adaptive` (`B6E56D88...`).
  - Mention exact `U1–U6` capacities `[8, 10, 12, 6, 14, 9]`, `0` replenishment, `row 0 = SOUTH` orientation.
- **Backup:** `screenshots/27_blackout_cal01_1920x1080.png`, `29_blackout_tactical_1920x1080.png`, `30_blackout_unobserved_1920x1080.png`, `31_blackout_blind01_1920x1080.png`.

### `9:30 – 10:00` | Summary & Open Technical Defense
- **Closing line:** *"FIRELINE is an honest, thoroughly verified research prototype: every metric is traced to its exact split, every unvalidated assumption is surfaced in the UI, and our official 40,960-row BLACKOUT submission and locked 2024 holdout remain untouched. Which part would you like to drill into?"*
