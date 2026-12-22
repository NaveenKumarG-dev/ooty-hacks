# FIRELINE Phase 8.1 — Preregistered Frozen Evaluation Protocol

**Protocol ID:** `fireline_phase_8_1_v1`  
**Status:** Frozen BEFORE running fresh 2014 evaluations  
**Base Commit:** `df6af3143138209d5715c2621a734ce77b8a11e7` (`feat/phase-8.1-independent-evaluation`)  
**Mode:** Strict evaluation only — **no retraining, no threshold tuning, no physics recalibration, no backend/frontend edits, no 2024 holdout access.**

---

## 1. Frozen System Configuration Under Evaluation

| Module | Identifier / Release | SHA-256 Digest | Notes |
|---|---|---|---|
| Model archive | `releases/phase52_v4.zip` | `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` | Primary application release |
| PREVENT (default) | `within_grid_rank_v1` | Implemented in `fireline/predictive/prevent.py` | Relative within-grid percentile ranking; `ignition_probability = None` |
| REACT (default) | `phase3_v1` (`logistic+guided_net`) | `config.json`: `32a78df8...`, `logistic.json`: `59ce5bb4...`, `guided_net.pt`: `3828a8e6...` | Platt cal & thresholds frozen from Phase 3 |
| Physics (default) | `aniso` (Phase 2.1 frozen) | `rate=0.005, wind=0.08` (`iso`: `0.004`; `grouped`: `0.2, waf=0.7, grass=0.25, woody=2.0`) | `canopy_waf=True`, `burn_duration_min=120` |
| Weather forcing | `issue_persistence` | N/A | Issue-time weather held constant across forecast horizon |
| CONTAIN (default) | Rolling MILP + combined AI (`both`) | Settings frozen from `model_selection.json` (`horizon=72, interval=6, preview=18, budget=220, timeout=0.3s, confirm=3`) | Strict 3-tick settled containment |
| Quarantined comparator | `releases/phase61_prevent_v1.zip` | `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d` | **Research comparator ONLY** — never enabled in app |

Exact frozen REACT calibration `[a, b]` and decision thresholds are mirrored verbatim in `reports/phase_8_1/protocol.json`.

---

## 2. Prior-Use Audit & Evaluation Dataset Decision

Audited source: `artifacts/phase5/2014.zip` (`1,164,380,710` bytes, SHA-256 `484cffd1d1a9585f4b9e3104bd758505ee90026e4b963c3e5a28ee7885826711`) indexed by `datasets/PyroStack/manifest.csv` (`f9819155...`).

Verified prior exposure across all 410 manifest 2014 incidents (`403` CONUS, `7` Alaska):
- Phase 2.1 physics calibration inputs: **0**
- Phase 3 REACT train/val samples: **0**
- Phase 5.2 progression samples: **0**
- BurnMD 2019 starts: **0**
- Exact ID match in 2019 or 2023: **0**
- Phase 5 REACT touched union (`expanded.csv=71`, `cubes=80`, `windows=71`): **80**
- Phase 6.1 reconciliation on 178 evaluated 2014 wildfires: **62 Phase 5-touched + 116 Phase 5-untouched** (matching Phase 6.1 independent verification exactly); among those 116 untouched, **16 directly overlap 2019 footprints** and **49 lie within 20 km of 2019**.

**Decision on additional PyroStack year downloads:** **No extra years downloaded** for Phase 8.1. `D_strict_indep_20km` already provides **53 dynamic wildfires** (`42` with 48 h step across 7 CONUS macro-regions) and **16 dynamic prescribed fires** (`11` with 48 h step) locally, avoiding multi-GB downloads/extractions against `34.13 GB` free on `D:` and the December 24, 2026 deadline. Limitations of this sample size and regional skew (`CA: 16, PNW: 14, Great Basin: 10, Northern Rockies: 9, SW: 2, Plains/South: 1, East: 1` for WF; `East: 9` for RX) will be reported explicitly.

**Locked 2024 Holdout:** Completely untouched. No file, incident, or metadata for 2024 is inspected, extracted, or evaluated.

---

## 3. Cohort Definitions (A / B / C / D)

All cohorts exclude Alaska (`7` incidents, non-CONUS CRS), preserve incident-type separation (`Wildfire`, `Prescribed Fire`, `Unknown`), and require raster/CRS/metadata validity:

| Cohort | Definition | 2014 WF (All / ≥2 steps) | 2014 RX (All / ≥2 steps) | Role |
|---|---|---:|---:|---|
| **A** (`temporal_all_ok`) | All valid CONUS 2014 incidents | 204 / 191 | 175 / 70 | Temporal shift baseline |
| **B** (`p5_untouched`) | Cohort A excluding 80 Phase 5-touched IDs | 125 / 120 | 175 / 70 | Zero REACT Phase 5 exposure |
| **C** (`geo20km_19_23`) | Cohort A with ≥20 km EPSG:5070 box gap from all 2019 & 2023 incidents | 91 / 85 | 31 / 16 | Geographic separation sensitivity |
| **D10** (`strict_indep_10km`) | Cohort B with ≥10 km box gap from all 2019 & 2023 incidents | 74 / 71 | 43 / 23 | Tighter buffer sensitivity |
| **D20** (`strict_indep_20km`) | **Cohort B with ≥20 km box gap from all 2019 & 2023 incidents** | **56 / 53 (42 @ 48 h)** | **31 / 16 (11 @ 48 h)** | **PRIMARY INDEPENDENT COHORT** |

*Caveat:* Satisfying a 20 km box gap removes direct raster/perimeter overlap and local neighborhood sharing with 2019/2023 incidents, but does **not** prove independence from broad CONUS synoptic or biome-level autocorrelation.

---

## 4. Module Evaluation Protocols

### 4.1 PREVENT (`within_grid_rank_v1`)
- Evaluated on both **native 300 m incident rasters** and **canonical 64×64@100 m issue windows** (exposure-restricted: unburned burnable cells at `t=0` vs newly burned at final observed step; plus full-grid final burned reference).
- Metrics: within-incident ROC-AUC, Average Precision (PR-AUC), Top-10% / Top-20% / Top-30% burned-area capture, Spearman correlation.
- Simple baselines: `fine_load_only`, `slope_only`, `dryness_only`, `wind_waf_only`, `rothermel_ros_head`, `rothermel_ir`.
- Negative controls: `dist_to_center` (exposes outcome-derived crop-centering bias), `dist_to_init_fire` (exposes fire-exposure bias), `random_perm` (seed `2026`).
- **Explicit non-claims:** `ignition_probability = None`. Probability calibration (Brier/ECE) is **prohibited** on relative percentile ranks. Quarantined Phase 6.1 learned PREVENT models (`releases/phase61_prevent_v1.zip`), if summarized, appear strictly in a separate quarantined research subsection.

### 4.2 REACT (`phase3_v1`)
- Exact Phase 3 canonical `64×64@100 m` tiling covering all 8-connected initial FEDS components (`scripts/build_phase3.py:anchors`), scored **strictly on native 300 m FEDS interior cells fully covered by 100 m tiles** (`overlap` / `project` >= 0.5).
- Horizons: **12, 24, 36, 48 h** on consecutive 12 h FEDS steps with valid issue-time weather (`<1 h` lag).
- Primary model: `gated` (`logistic+guided_net`).
- Frozen comparators: `persistence`, `iso`, `aniso`, `roth`, `direct_tree`, `guided_tree`, `direct_net`, `guided_net`, `gated_ca`; growth classifiers `logistic`, `lightgbm`, `xgboost`.
- Retrospective-only diagnostic: `replay_aniso`, `replay_roth` (uses future historical weather — **never** reported as operational forecast).
- Metrics: cumulative IoU, growth IoU, Dice/F1, growth F1, precision, recall, false-growth rate, pixel AP, pixel Brier, burned-area MAE & bias (km²), centroid spread-direction error (°), event-level AP / AUC / Brier / ECE.

### 4.3 Physics Engines & Physical Invariants
- Evaluates `iso`, `aniso`, `roth` under issue-time persistence (forecast) and `replay_aniso`, `replay_roth` (retrospective replay) on identical native 300 m grids.
- Invariant suite across synthetic controls and 10 deterministic `D_strict_indep_20km` wildfire starts:
  1. Zero burn reversal over 72 ticks.
  2. Control-line barrier blocking and non-burnable (`98`/`99`) exclusion.
  3. Non-negative finite arrival times & monotonic progression on uniform terrain.
  4. Bounded `cell_progress` (`[0, 1]`) with zero NaN/Inf.
  5. Bit-for-bit deterministic replay.
  6. Physically monotonic perturbation response (wind speed ×0.5/×1.0/×2.0, slope 0°/15°/35°, dead 1 h moisture 3%/8%/20%, wind azimuth rotation).

### 4.4 CONTAIN (Matched Counterfactual Panel)
- **Deterministic predeclared panel:** `24` `D_strict_indep_20km` dynamic Wildfire tile-0 windows, sorted by `(macro_region, initial_cells_100m, event_id)` and selected via `np.linspace(0, N-1, 24, dtype=int)` — zero outcome peeking.
- Matched `72`-tick (`12 h`) simulations holding initial fire state, terrain, issue-time persistence weather, fleet (1 of each unit kind), depot (`control_line=12, water=8000 L, retardant=4000 L`), and planner settings identical across policies:
  `none`, `static`, `greedy`, `hungarian`, `milp`, `rolling_no_ai`, `physics_only`, `both` (default rolling MILP + AI `pred` + `prevent`).
- Metrics: burned km², avoided km², reduction %, strict confirmed containment (3 settled ticks, no boundary contact), escape rate, water/retardant/line consumed, travel km, violations, aborts, unreachable, fallbacks, planner CPU time, budget used.
- **Sensitivity panel:** 6 evenly spaced incidents from the 24 under `depot_half`, `depot_double`, `wind_plus_50pct`, and `engine_grouped`.
- **Caveat:** Historical starts supply realistic environmental inputs only — **not** historical suppression truth or operational safety guarantees.

---

## 5. Statistical Analysis & Case Selection

- **Unit of independence:** `event_id` (incident-level macro average; tiles and horizons averaged within incident before bootstrapping).
- **Paired comparisons:** Incident-clustered bootstrap (`B = 5,000`, `np.random.default_rng(2026)`, 95% percentile CI) computed on identical eligible `(event_id, tile, h)` records.
- **Rare/zero binary events:** Wilson 95% score intervals for containment and escape proportions.
- **Subgroups:** Cohort, incident type, macro-region, dominant fuel group, slope/wind/1 h-moisture tertiles, season, initial fire size tertile, growth vs no-growth, forecast horizon, missing-data bin, and distance-to-training bin (`<10`, `10-20`, `20-50`, `>=50 km`). Subgroups with `n < 10` incidents are explicitly flagged `LOW POWER (n<10)`.
- **Failure-case selection (predetermined):** Within `D_strict_indep_20km` Wildfire, rank incidents by paired `gated - aniso` cumulative IoU delta and visualize `p90` (success), `p50` (median), `p10` (poor), `min` (worst), plus `max_observed_growth`, `worst_no_growth_false_positive`, and `max_gap_box_19_23`.

---

## 6. Verification & Backend Consistency

1. **Backend consistency:** Boot `backend.app.create_app()` (`TestClient`) against `releases/phase52_v4.zip` without modifying `backend/` or `frontend/`. Register 3 representative `D_strict_indep_20km` 2014 scenarios and assert HTTP `/prevent/analyze`, `/react/forecast`, and `/simulations` outputs match direct Python `Pipeline` outputs exactly (including `ignition_probability = null`, metadata, GeoJSON coordinates, and matched comparisons).
2. **Independent self-verification:** Separate script verifying frozen hashes, zero train/eval overlap, recomputed bounding-box gaps, recomputed metrics and bootstrap CIs from saved per-incident files, native-grid alignment, issue-time cutoff, deterministic replay, negative controls, and table-figure consistency.
3. **Regression suite:** Run full `pytest -q` preserving all 218 passing tests.

---

## 7. Interpretation Boundaries & Deviations Policy

Any unavoidable deviation from this frozen protocol after observing evaluation outputs will be logged in a separate **Protocol Amendments** section of the consolidated report rather than overwriting this file.
