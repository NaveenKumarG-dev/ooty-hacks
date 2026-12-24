# FIRELINE — Updated Judge Demonstration Script (Unified Kelly Fire Lifecycle)

**Phase 10.8.2 Final 5-Workspace Workflow (~5 minutes):**  
**`Mission Control` → `PREVENT` (`Historical replay`, `2023-08-14`) → `REACT` Detection (`S2B 2023-08-15`) & Spread (`+48h`) → `CONTAIN` (`T0` matched sim) → `BLACKOUT` (`CAL01`).**

---

## Startup (Before Judges Arrive)
```powershell
# Terminal 1
py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
# Terminal 2
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```
Open Chrome fullscreen (`F11`) at `http://127.0.0.1:5173/` (`#mission-control`, `1920×1080` recommended; green `API connected`). Offline backup: click **`Grid`** basemap on any map view.

---

## Unified Live Demo Sequence

### `0:00 – 0:20` | 0. Mission Control (`#mission-control`)
- **Action:** Show live backend/model/cache status tiles and empty session result cards (zero synthetic placeholders). Click **`Launch Kelly Fire replay`**.
- **Note:** Point out that **`Start current assessment`** opens **PREVENT → Current conditions** (Mudumalai, Tamil Nadu, `0–96 h` live/cached operational horizons), while the standalone legacy `Simulation` page has been retired (`#simulation` redirects to `#contain`).

### `0:20 – 1:05` | 1. PREVENT — Pre-Fire Environmental Danger (`#risk`, Historical replay)
- **Action:** Confirm **`Historical replay`** tab is active with Kelly Fire BBOX (`[-123.8840, 41.8290, -123.8070, 41.8870]`) and **`2023-08-14 (T−1d, default)`**. Click **`Run risk analysis`** → glance at **`Indices`** tab if helpful.
- **Expected Output:** **`FWI 57.82 Extreme`** (`35.8 °C`, `21% RH`, `12.6 km/h`, `0.0 mm` rain, `FFMC 95.72`, `DC 761.74`, `DFMC est. 5.0%`), **`41.97 km²`**, `Retrospective ERA5`, **`Ignition prob.: Unavailable (null)`**.
- **Narration:** *"Starting on August 14, 2023 — 23 hours before the satellite fire observation — FIRELINE computes genuine CFFDRS fire-weather indices over Kelly Fire from retrospective ERA5 reanalysis with 120-day spin-up (verified identical through 365 days). Conditions reach FWI 57.82 Extreme. Crucially, we leave ignition probability explicitly null — extreme weather reflects conditions favorable to fire, not guaranteed ignition."*

### `0:55 – 2:25` | 2. REACT — Continuous Handover, Detection & Hybrid Spread (`#forecast`)
- **Action:**
  1. Click **`Continue to satellite detection →`** (switches seamlessly to `#forecast → Satellite wildfire detection` with the exact same BBOX and lifecycle notice banner).
  2. Click **`Run detection`** → scroll briefly to **`Satellite imagery & fire detection`** RGB comparison.
  3. Scroll up → click **`Inspect env & compatibility`** → select **`+48h`** → click **`Run spread forecast`** (`logistic+guided_net`).
  4. Click **`+48h`** on the timeline chart to show progression & wind arrows.
- **Expected Output:**
  - Lifecycle banner distinguishes **`2023-08-14 20:00 UTC`** (pre-fire ERA5) vs **`2023-08-15 19:13 UTC`** (`S2B_10TDM_20230815_0_L2A`, curated historical replay — *"PREVENT did not predict exact ignition timing"*).
  - Live SegFormerWildfire v1.1 detection: **`34 px (1.36 ha)`**, `100.0%` observable, `0.0%` local SCL cloud, zero-dilation overlay.
  - `validated_conus_fbfm40` unlocks **`logistic+guided_net` (`phase3_v1`)**: **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**.
- **Narration:** *"One click carries the exact Kelly BBOX forward to the curated August 15 Sentinel-2 overpass. Cached raw bands feed genuine CPU inference from SegFormerWildfire v1.1 — 34 active 20 m pixels, 1.36 ha, zero cloud. Our compatibility gate validates US FBFM40 fuels and unlocks the hybrid model projecting 0.07 to 4.62 km² over 48 simulated hours. All future frames are simulated predictions."*

### `2:25 – 3:55` | 3. CONTAIN — Early-Intervention Matched Simulation (`#contain`)
- **Action:**
  1. Confirm **`T0 observed (0.07 km²)`** radio button is selected (default even while viewing `+48h`!).
  2. Click **`Open in CONTAIN`** → confirm `Anisotropic CA`, `Rolling-Horizon`, `12 h (72 steps)` → click **`Run simulation`**.
  3. Toggle **`Side-by-side`** → **`Diff overlay`** → briefly show **`Effect.`** tab.
- **Expected Output:** `0.07 km²` → **`0.30 km²` (uncontrolled)** vs **`0.17 km²` (controlled)** = **`+0.13 km²` avoided (`56.5%` new-growth reduction, `18/18` interventions, `0` violations)**; warning retained: **`NOT declared contained`**.
- **Narration:** *"Separate from the 48-hour hybrid forecast, CONTAIN runs a matched 12-hour physics-based counterfactual from the exact T0 satellite seed with zero future ground truth. Our 5-type fleet cuts simulated new growth by 56.5% with zero violations — while honestly flagging that it is not declared strictly contained and does not prove real-world suppression efficacy."*

### `3:55 – 4:50` | 4. BLACKOUT — Partial Observability Bonus Mission (`#blackout`)
- **Action:** Click **`Blackout`** → `CAL01 ck42` (`16` wind arrows, `Unobserved`/`Entropy` tabs) → run **`Tactical · 60 min`** → click **`BLIND01`** (verify honest hidden-label state).
- **Narration:** *"For Bonus Mission PS 01 — THE BLACKOUT — our causal Bayesian filter handles dropped, delayed, and conflicting sensor packets (`available_step <= cutoff_step`), outputs official +30/+60 min probabilities, and plans the fixed U1–U6 fleet with zero replenishment. Blind views never report unverified accuracy."*

### `4:50 – 5:00` | Close & Return to Mission Control
- Click **`Mission Control`** to show **`4/4`** Kelly lifecycle progress steps green and the live session summary cards populated solely from the run you just executed.
- Mention **Current conditions** mode (Mudumalai) transfers BBOX only with `searchLatest` (never fabricating future dates), offline rehearsal (`Grid` basemap, `42` blocked external requests, `0` errors), locked `2024` holdout untouched, and official `40,960`-row BLACKOUT CSV intact.
- Backup recorded screenshots: [`screenshots/`](screenshots/) and [`Phase 10.8.2 screenshots`](../phase_10_8_2_workspace_refinement/screenshots/) *(clearly labeled as recorded verified captures, not live inference)*.
