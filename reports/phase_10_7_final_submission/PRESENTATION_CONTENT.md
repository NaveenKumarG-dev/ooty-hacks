# FIRELINE — Judge Presentation Content (12-Slide Deck)

*(Adapt slide count if official Ooty Hacks presentation guidelines impose a cap — main-event slide-limit PDF is not present in the repository.)*  
**Design Principle:** Visual-first — use real verified screenshots (`screenshots/`) and editable Mermaid diagrams (`diagrams/`). Zero fabricated mockups.

---

### Slide 1 — Title
- **Title:** **FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence**
- **Subtitle:** Ooty Hacks 2026 · Including Bonus Mission PS 01: *THE BLACKOUT*
- **Visual:** `screenshots/01_overview_default_1920x1080.png` (clean full-bleed background crop or framed desktop view)
- **Footer:** `release/phase-10.6.3-final-verification` (`23bf740`) · Research Prototype · Offline-Verified

---

### Slide 2 — Problem & Motivation
- **Bullets:**
  - Wildfire response fragments detection, spread prediction, and suppression planning across disconnected tools.
  - Coarse satellite alerts lack terrain/fuel spread modeling and matched resource-impact testing.
  - Active fires degrade sensor networks — dropouts, delays, and conflicting reports blind decision-makers.
- **Visual:** Clean 3-column pain-point strip (Fragmented Tools → Blind Response → Degraded Sensors).

---

### Slide 3 — Solution & Complete Workflow
- **Title:** One Offline-Capable Intelligence Pipeline: `PREVENT → REACT → CONTAIN → BLACKOUT`
- **Visual:** Rendered Mermaid diagram `diagrams/01_overall_fireline_architecture.mmd`
- **Callout:** `330/330` pytest · `5/5` Playwright E2E · `159/159` protected manifest entries · `0` P0/P1 blockers

---

### Slide 4 — Data Sources & Scientific Foundations
- **Compact Table:**
  - **PyroStack v1:** `1,184` CONUS/AK incidents (`EPSG:5070`, `300 m` FEDS, `30 m` LANDFIRE, RTMA, ERA5-Land)
  - **BurnMD:** `616` SHPs (`243` incidents, audited read-only; overlaps isolated in `train`)
  - **Sentinel-2 L2A:** Element84 STAC 6-band `20 m` COGs + `SCL` (`rad=zbo1` zero-baseline fix)
  - **Open-Meteo + DEM + WorldCover:** `~9–25 km` weather, Copernicus GLO-30, ESA `10 m`
  - **BLACKOUT:** `64×64 @ 100 m`, `10-min` tick, 4 unreliable sensor sources, fixed `U1–U6`
- **Visual:** Rendered `diagrams/10_data_provenance_causal_flow.mmd` highlighting locked `2024` holdout.

---

### Slide 5 — PREVENT: Environmental Fire-Weather Risk
- **Visual:** `screenshots/04_prevent_after_1920x1080.png` (Mudumalai proposed BBOX)
- **Key Points:**
  - CFFDRS / FWI v3 + EFFIS/GWIS 2021 absolute thresholds (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`)
  - Exact area reconciliation (`41.1689 == 41.1689 km²`) & visible `~9–25 km` weather cells
  - **Scientific honesty:** `ignition_probability = null` (crop negative control `AUC = 0.926`)

---

### Slide 6 — REACT Stage 1: Real Satellite Active-Fire Detection
- **Visual:** `screenshots/15_react_sat_rgb_close_1920x1080.png` (side-by-side Kelly Fire RGB + overlay) + small inset of `34_react_sat_cloud_rejected_20230818_1440x900.png`
- **Key Metrics:**
  - `S2B_10TDM_20230815_0_L2A` · **`34 px (1.36 ha)`** · `0%` local SCL cloud · `100%` observable
  - **SegFormerWildfire v1.1** (`3.72M` params, CPU `~108 ms`, zero-dilation inner contour)
  - `2023-08-18` cloud scene cleanly rejected (`insufficient_usable_imagery`)
  - *Footnote:* Pre-event author model (`2026-12-18`, Aug 2020 scenes); cached raw source, live inference.

---

### Slide 7 — REACT Stage 2: Hybrid Spread Forecasting
- **Visual:** `screenshots/17_react_sat_forecast_48h_1920x1080.png` + diagram `diagrams/04_hybrid_spread_forecasting.mmd`
- **Key Points:**
  - Compatibility gate: **`validated_conus_fbfm40`** unlocks hybrid; non-CONUS blocked to physics-only
  - 3 physics engines (`iso`, `aniso`, `roth`) + **`logistic` (`24` params) + `guided_net` (`69.6k` params)**
  - Kelly Fire curated `+48h` replay: **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`**
  - Geodesic-corrected true-north wind arrows; all future frames marked **Simulated**

---

### Slide 8 — CONTAIN: Autonomous Multi-Agent Optimization
- **Visual:** `screenshots/22_contain_agents_1920x1080.png` + diagram `diagrams/06_multi_agent_containment_optimization.mmd`
- **Key Points:**
  - Ground-truth-free **`ho-*` / `sho-*` handovers** (`future_gt_included = false`)
  - 5 canonical types: `hand_crew`, `dozer`, `engine`, `helicopter`, `air_tanker`
  - Strict slope/capacity/dose/cooldown validation & FSM lifecycle (no silent repositioning)
  - Rolling-horizon & constrained dispatch planners (`0` violations, `15/15` conservation checks)

---

### Slide 9 — Matched Containment Simulation Results
- **Visual:** `screenshots/20_contain_after_overview_1920x1080.png` (side-by-side) & `screenshots/21_contain_diff_1920x1080.png` (diff overlay)
- **Table (Kelly Fire `t0` proxy, 12 h `aniso`, separate from 48 h hybrid forecast):**
  - `no_intervention`: `0.30` vs `0.30 km²` (`+0.00`, `0.0%`)
  - `limited`: `0.30` vs `0.22 km²` (`+0.08`, `34.8%`, `8` actions)
  - **`standard` (`rolling`)**: `0.30` vs **`0.17 km²`** (**`+0.13`, `56.5%`**, `18/18`, `0` violations)
  - `expanded`: `0.30` vs `0.15 km²` (`+0.15`, `65.2%`, `32` actions)
- **Warning Banner:** Strict 3-tick criterion: **`NOT declared contained`** · Simulated counterfactual only.

---

### Slide 10 — BLACKOUT: Intelligence Under Partial Observability
- **Visual:** `screenshots/27_blackout_cal01_1920x1080.png` (`CAL01`) + inset `screenshots/31_blackout_blind01_1920x1080.png` (`BLIND01`)
- **Key Points:**
  - Strict causality: `available_step <= cutoff_step` (`atol = 1e-12` perturbation test)
  - `F_full_uncertainty` Bayesian filter + empirical reliability + delayed-packet replay + robust wind
  - Official `+30 / +60 min` targets (distinct from `120 min` strategic planner)
  - Fixed **`U1–U6`** fleet (`0` replenishment) · `BLIND01/02` labels strictly isolated
  - Official submission intact: `40,960` rows, SHA-256 `a47446a4...1150a`

---

### Slide 11 — Evaluation & Scientific Credibility
- **Compact 3-Panel Evidence Matrix (Unrelated metrics kept strictly separate!):**
  - **Independent 2014 `D20` Spread (`n=53` WF, `≥20.49 km` gap):** `gated` AP **`0.494`** (`+0.166` vs `aniso`), Brier **`0.123`** (`-0.049`), gate AUC **`0.839`**
  - **BLACKOUT `CAL01` (`LOCO`, single-fire cal):** ROC-AUC **`0.9199`**, Brier **`0.0512`**, LL **`0.2017`** *(beats every ablation; zero blind accuracy claimed)*
  - **SegFormer v1.1 Source Test (`5` Aug 2020 scenes):** IoU **`0.7361`**, F1 **`0.8480`** *(porting equivalence `≤ 4.17e-7`)*
  - **Engineering Verification:** `330/330` pytest · `5/5` E2E · `OFFLINE_REHEARSAL_OK` (`114` blocked external requests)

---

### Slide 12 — Innovation, Limitations & Future Scope
- **Strengths:** End-to-end satellite→response integration · Physics-guided hybrid gating · Strict causality · Geographic compatibility gate · Matched counterfactual evaluation · Honest uncertainty & null controls · Offline CPU demo.
- **Known Limitations:** Research prototype (not operational) · `t0` weather persistence · `active_fire` ≠ burned scar · `L2A` bright-surface FP sensitivity & 1-px recall (`18.6%`) · Prescribed/Eastern spread weakness · No road layer · Pre-event `SegFormerWildfire` disclosure · In-memory handover stores.
- **Future Work:** Multi-sensor geostationary/VIIRS fusion · Dynamic NWP wind forcing · Real road routing & field calibration · Indian ground-truth collection · Persistent PostGIS backend.
