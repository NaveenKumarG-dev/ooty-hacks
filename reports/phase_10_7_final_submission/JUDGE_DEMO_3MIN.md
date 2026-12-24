# FIRELINE — 3-Minute Rapid Judge Demonstration Script

**Goal:** High-impact end-to-end walkthrough prioritizing **REACT** (satellite detection + hybrid forecast) and **CONTAIN** (matched autonomous simulation), with rapid framing of **PREVENT** and **BLACKOUT**.  
**Browser:** Chrome fullscreen (`F11`) at `1920×1080` (`http://127.0.0.1:5173/`). Verify green `API connected` before starting.  
**Scenario:** Default **Kelly Fire** (`2023-08-15`, `S2B_10TDM_20230815_0_L2A`, BBOX `[-123.8840, 41.8290, -123.8070, 41.8870]`).

---

## Timeline & Exact Execution

### `0:00 – 0:20` | Stage A — Hook & Overview (`#overview`)
- **Action:** Open **Overview** (already loaded). Briefly point at the sidebar modules: `Risk analysis`, `Forecast`, `Containment`, `Blackout`.
- **Narration:** *"FIRELINE connects real satellite active-fire detection, hybrid spread forecasting, autonomous multi-agent containment simulation, and partial-observability reasoning in one offline-capable platform: PREVENT, REACT, CONTAIN, and BLACKOUT."*
- **Backup:** Use screenshot `screenshots/01_overview_default_1920x1080.png`.

### `0:20 – 1:25` | Stage C & D — REACT Satellite Detection & Hybrid Forecast (`#forecast`)
- **Action:**
  1. Click **`Forecast`** → click **`Satellite wildfire detection`** tab (Kelly Fire `2023-08-15` is pre-loaded).
  2. Click **`Run detection`** → wait ~1 s.
  3. Click **`View RGB comparison ↓`** to show the side-by-side natural-colour RGB and zero-dilation `#ff451c` active-fire overlay.
  4. Scroll back up → click **`Inspect env & compatibility`** → click **`Run spread forecast`** (default `logistic+guided_net`).
  5. Click **`+48h`** on the timeline or scrub briefly.
- **Expected Output:**
  - Detection: **`34 px · 1.36 ha`**, `100.0%` observable, `0.0%` local SCL cloud, `3` regions (`Cached raw source · Live inference`).
  - Forecast (`logistic+guided_net`, `phase3_v1`): **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**.
- **Narration:** *"Cached raw Sentinel-2 L2A bands feed genuine CPU inference from SegFormerWildfire v1.1 — 34 active 20 m pixels, 1.36 ha, zero cloud, zero mask dilation. Because Kelly Fire lies in validated US FBFM40 terrain, our compatibility gate unlocks the hybrid logistic+guided_net model: 0.07 to 4.62 km² over 48 simulated hours. All future frames are predictions, not observed ground truth."*
- **Backup:** Show `screenshots/15_react_sat_rgb_close_1920x1080.png` and `screenshots/17_react_sat_forecast_48h_1920x1080.png`.

### `1:25 – 2:30` | Stage E — CONTAIN Matched Simulation (`#contain`)
- **Action:**
  1. Before handing over, select **`T0`** (the original observation-time frame `0.07 km²`) in the Forecast timeline — *do not accidentally hand over `+48h`*.
  2. Click **`Open in CONTAIN`**.
  3. Confirm **Anisotropic CA (Phase 2.1, default)**, **Rolling-Horizon** policy, **Standard fleet**, **12 h (72 steps)** → click **`Run simulation`**.
  4. Show **`Side-by-side`**, click **`Diff overlay`**, then scrub to `+12.0h`.
- **Expected Output:**
  - Initial proxy: **`0.07 km²`**
  - Uncontrolled: **`0.30 km²`** vs Controlled: **`0.17 km²`**
  - Net simulated avoided area: **`+0.13 km²`** (**`56.5%`** new-growth reduction)
  - Interventions: **`18 / 18`**, Constraint violations: **`0`**
  - Strict containment warning visible: **`NOT declared contained`** (3-tick settled criterion not satisfied).
- **Narration:** *"From the exact T0 satellite seed — with zero future ground truth passed — CONTAIN runs matched uncontrolled and controlled 12-hour simulations on identical physics and weather. Our five-type fleet executes 18 constraint-clean interventions, reducing simulated new growth by 56.5% (+0.13 km² avoided). We explicitly retain our strict warning: this is simulated counterfactual evidence, not proven real-world firefighting effectiveness, and not declared strictly contained."*
- **Backup:** Show `screenshots/20_contain_after_overview_1920x1080.png` and `screenshots/21_contain_diff_1920x1080.png`.

### `2:30 – 3:00` | Stage F — BLACKOUT Snapshot & Close (`#blackout`)
- **Action:** Click **`Blackout`** → ensure **`CAL01 (cal)`** at **`ck42 (420m)`** is visible → briefly click **`Unobserved`** tab → click **`BLIND01 (blind)`** (to show hidden-label isolation).
- **Expected Output:** `CAL01 ck42`: `E[burning] 248.7`, `E[affected] 1007.6`, `16` wind arrows, `ROC-AUC 0.9199` (labeled historical reference only). `BLIND01`: evaluation state honestly says **`unavailable / hidden ground-truth labels`**.
- **Narration:** *"For Bonus Mission PS 01 — THE BLACKOUT — our causal Bayesian filter reconstructs evolving fire state from incomplete, conflicting packets (`available_step ≤ cutoff_step`), outputs official +30 and +60 minute probabilities with uncertainty, and plans the fixed U1–U6 fleet with zero replenishment. On blind scenarios we never display fake accuracy. Thank you — happy to take questions."*
- **Backup:** Show `screenshots/27_blackout_cal01_1920x1080.png` and `screenshots/31_blackout_blind01_1920x1080.png`.
