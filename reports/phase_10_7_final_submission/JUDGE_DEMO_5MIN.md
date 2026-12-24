# FIRELINE — 5-Minute Standard Judge Demonstration Script

**Goal:** Balanced, scientifically transparent live walkthrough across all four intelligence modules (`PREVENT`, `REACT`, `CONTAIN`, `BLACKOUT`), keeping primary time on **REACT** and **CONTAIN**.  
**Browser:** Chrome fullscreen (`F11`) at `1920×1080` (`http://127.0.0.1:5173/`). Verify green `API connected`.  
**Offline Tip:** If Wi-Fi drops, click the **`Grid`** basemap button on PREVENT, REACT, or CONTAIN.

---

## Timeline & Exact Execution

### `0:00 – 0:30` | Stage A — Introduction & Architecture (`#overview`)
- **Action:** Start on **Overview** (`model_ar35846_2019`). Briefly highlight the 4-module workflow (`Risk analysis` → `Forecast` → `Containment` → `Blackout`).
- **Narration:** *"Wildfire response breaks down when detection, forecasting, suppression planning, and unreliable sensor data live in disconnected tools. FIRELINE unifies all four in an offline-capable research platform tested end-to-end with 330 passing regression tests and 5 Playwright E2E suites."*
- **Backup:** `screenshots/01_overview_default_1920x1080.png`.

### `0:30 – 1:05` | Stage B — PREVENT Risk Assessment (`#risk`)
- **Action:** Click **`Risk analysis`** → default **Mudumalai (proposed BBOX)** is loaded → click **`Run risk analysis`** → click **`Indices`** tab briefly.
- **Expected Output:** CFFDRS/FWI v3 raster (`41.17 km²`, `4,096` valid cells), EFFIS/GWIS severity classes, coarse `~9–25 km` native weather note, **`DFMC est.`**, **`Ignition prob.: Unavailable (null)`**.
- **Narration:** *"PREVENT computes CFFDRS fire-weather indices and EFFIS absolute severity thresholds over real cached Open-Meteo data. Notice two honest engineering choices: we show the coarse ~9–25 km native weather resolution instead of fabricating smoothness, and we leave ignition probability explicitly null because environmental fire weather is not calibrated ignition probability."*
- **Limitations to state:** EFFIS/GWIS thresholds are not locally calibrated for India; proposed Mudumalai BBOX is not an official park boundary.
- **Backup:** `screenshots/04_prevent_after_1920x1080.png`.

### `1:05 – 2:30` | Stage C & D — REACT Satellite Detection & Spread Forecast (`#forecast`)
- **Action:**
  1. Click **`Forecast`** → select **`Satellite wildfire detection`** tab.
  2. Verify default **Kelly Fire — `2023-08-15` (`S2B_10TDM_20230815_0_L2A`)**, BBOX `[-123.8840, 41.8290, -123.8070, 41.8870]`.
  3. Click **`Run detection`** → observe **`34 px · 1.36 ha`** (`100%` observable, `0%` local SCL cloud).
  4. Click **`View RGB comparison ↓`**, toggle **`Mask on`**, drag opacity briefly (zero server requests), show exact product/model provenance metadata.
  5. Scroll up → click **`Inspect env & compatibility`** → point out `validated_conus_fbfm40` (vs. blocked hybrid outside CONUS).
  6. Click **`Run spread forecast`** (`logistic+guided_net`) → step across `T0 → +12h → +24h → +36h → +48h`.
- **Expected Output:**
  - Detection: `34` 20 m pixels (`1.36 ha`), `3` regions, `Cached raw source · Live inference`.
  - Spread (`logistic+guided_net`, `phase3_v1`): **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**.
  - True-north directional cyan wind arrows rendered on the map.
- **Narration:** *"Cached raw Sentinel-2 L2A bands feed genuine CPU inference from SegFormerWildfire v1.1 (3.72M parameters, SHA-256 pinned, trained Aug 2020 — unexposed to 2023 Kelly Fire). Our RGB comparison uses the identical B04/B03/B02 image with a zero-dilation 1-px inner contour. Next, the environment gate validates US FBFM40 fuels and unlocks our physics-guided hybrid model, projecting 0.07 to 4.62 km² over 48 hours. All future frames are simulated predictions under issue-time weather persistence — Kelly Fire is a curated val_2023 demonstration replay, not blind validation."*
- **Backup:** `screenshots/13_react_sat_after_detect_1920x1080.png`, `15_react_sat_rgb_close_1920x1080.png`, `16_react_sat_env_compat_1920x1080.png`, `17_react_sat_forecast_48h_1920x1080.png`.

### `2:30 – 3:55` | Stage E — CONTAIN Autonomous Multi-Agent Optimization (`#contain`)
- **Action:**
  1. Select **`T0`** (observation-time frame `0.07 km²`) in REACT Forecast — **not** the `+48h` frame.
  2. Click **`Open in CONTAIN`**.
  3. Confirm **`Anisotropic CA (Phase 2.1, default)`**, **`Rolling-Horizon`**, **Standard fleet**, **`12 h (72 steps)`** → click **`Run simulation`**.
  4. Play/scrub timeline slightly; toggle **`Side-by-side`** → **`Diff overlay`**.
  5. Click **`Agents`** and **`Effect.`** tabs briefly to show trajectories, constraints, and matched area charts.
- **Expected Output:**
  - Initial proxy: `0.07 km²` | Uncontrolled: **`0.30 km²`** | Controlled: **`0.17 km²`**
  - Net simulated avoided area: **`+0.13 km²`** (**`56.5%`** new-growth reduction)
  - Executed interventions: **`18 / 18`** | Constraint violations: **`0`**
  - Warning retained: **`NOT declared contained`** (strict 3-tick settled criterion).
- **Narration:** *"Note the distinction: REACT showed a separate 48-hour hybrid forecast; CONTAIN runs a matched 12-hour physics-based counterfactual from the exact T0 seed with zero future ground truth. Both uncontrolled and controlled branches share identical grid, fuels, weather persistence, and seed. Five canonical agent types obey slope, capacity, dose, and cooldown constraints with zero violations, cutting simulated new growth by 56.5% — though we explicitly flag that this does not prove real-world suppression efficacy."*
- **Backup:** `screenshots/20_contain_after_overview_1920x1080.png`, `21_contain_diff_1920x1080.png`, `22_contain_agents_1920x1080.png`, `23_contain_effect_1920x1080.png`.

### `3:55 – 4:50` | Stage F — BLACKOUT Partial Observability (`#blackout`)
- **Action:**
  1. Click **`Blackout`** → **`CAL01 (cal)`**, **`ck42 (420m)`**.
  2. Highlight the causal packet counters (`7,333` delayed packets used, `93` conflicts) and `16` wind arrows.
  3. Toggle **`Unobserved`** and **`Entropy`** tabs briefly.
  4. Click **`Run simulated plan`** (`Tactical · 60 min`) to display `U1–U6` routes.
  5. Switch to **`BLIND01 (blind)`** → show that `CAL01` benchmark metrics (`0.9199`) disappear and evaluation reads **`unavailable`**.
- **Narration:** *"In Bonus Mission PS 01 — THE BLACKOUT — sensors drop out, delay, and contradict each other. Our causal filter admits only packets with `available_step <= cutoff_step`, weights each source empirically, and runs M=256 stochastic forecasts for the official +30 and +60 minute targets, distinct from our 120-minute strategic planner. The official U1–U6 fleet runs with zero replenishment. On blind scenarios we never report unverified accuracy."*
- **Backup:** `screenshots/27_blackout_cal01_1920x1080.png`, `29_blackout_tactical_1920x1080.png`, `30_blackout_unobserved_1920x1080.png`, `31_blackout_blind01_1920x1080.png`.

### `4:50 – 5:00` | Close
- **Narration:** *"Everything you just saw ran live on local CPU inference — including verified offline operation with 114 external requests blocked. Our official 40,960-row BLACKOUT submission and locked 2024 holdout remain untouched. Ready for your questions."*
