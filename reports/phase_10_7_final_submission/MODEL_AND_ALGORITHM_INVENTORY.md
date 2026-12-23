# FIRELINE — Consolidated Model & Algorithm Inventory

**Release Candidate:** `release/phase-10.6.3-final-verification` (`23bf740`)

Components are explicitly separated by category. Deterministic physics engines, statistical estimators, optimization heuristics, and simulation environments are **not** described as trained AI models.

---

## 1. Trained Machine-Learning Models (Deployed / Frozen)

| Name | Module | Architecture | Training Dataset | Train / Val Separation | Input Features | Output Format | Size (Bytes) | Params | Supported Domain | CPU/GPU | Key Eval Metrics | Known Limitations | Artifact Location | SHA-256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **`SegFormerWildfire` v1.1** (`v1_1_exp02_skipv2_smallobj_hn`) | `fireline/detection/` (`REACT Stage 1`) | `nvidia/mit-b0` SegFormer + 6-band stem + `highres_skip_v2` residual head (`1×1` + `3×3` fusion) | `sentinel2_manual_annotated_croped_and_scene` (`train_v1_1_hardneg_1099.csv`, 16 global Aug 2020 scenes) | `val` (5 scenes, 2,305 patches), `test_locked` (5 scenes, 2,330 patches); 0 scene/event/MD5 overlap | 6-band `20 m` S2 `[B02, B03, B04, B8A, B11, B12]` + 3 on-the-fly SWIR diffs (`9` ch head); `norm_stats.json` | Active-fire prob & mask (`T=1.0047`, confirmed `p≥0.60`, watch `[0.30, 0.60)`) | `14,983,495` (`best_checkpoint.pt`) + `466` (`norm_stats.json`) | `3,721,782` | Global Aug 2020-like 6-band S2 (L1C/L2A) | CPU (`~72–389 ms`, `weights_only=True`) | Locked test IoU `0.7361`, F1 `0.8480`, PR-AUC `0.9009` | L2A-like test IoU `0.2605`; 1-px val recall `18.6%`; no Indian pixel GT | `artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt` | `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` |
| **`guided_net`** (`phase3_v1`) | `fireline/predictive/` (`REACT Stage 2`) | Residual U-Net (`ProgressionNet(guided=True)`) added to physics `prior_logit` | PyroStack 2019 wildfires (`573` window-leads, `174` incidents) | 3-fold spatial CV on 2019; 2023 val (`178` WF); 2014 `D20` (`53` WF); 2024 locked | `28` ch (`23` DIRECT + `iso/aniso/roth` masks + `eta_aniso/eta_roth`) | `64×64` cumulative/new burn prob at `12/24/36/48 h`, Platt `[0.8454, -0.1756]`, thresh `0.20` | `288,610` | `69,613` | CONUS `64×64 @ 100 m` validated `FBFM40` | CPU (`229 ms` med full suite) / GPU train | 2023 `gated` AP `0.418`, Brier `0.080`; 2014 `D20` AP `0.494`, Brier `0.123` | Blocked outside CONUS; weaker on Eastern humid/prescribed fires | `artifacts/models/phase3_v1/guided_net.pt` (in `releases/phase3_v1.zip`) | `3828a8e65e9ca6203e9bce3af77519a1435a72137394505caa345e8d5b12e138` |
| **`logistic` Growth Gate** (`phase3_v1`) | `fireline/predictive/` (`REACT Stage 2`) | Regularized logistic regression classifier | PyroStack 2019 wildfires (`174` incidents) | Same 2019 3-fold spatial CV; 2023 val; 2014 `D20` | `23` regional summary features (`hours`, `area`, `frp`, near-front means, `log1p` physics growth) | Incident growth prob `P(grow)`, Platt `[0.4223, 0.5780]`, thresh `0.67` | `521` | `24` | CONUS `64×64 @ 100 m` | CPU (`<1 ms`) | 2019 OOF LL `0.5841`; 2023 AUC `0.649` / AP `0.845`; 2014 `D20` AUC `0.839` | Fails on prescribed fires (`D20` AUC `0.363`) | `artifacts/models/phase3_v1/logistic.json` | `59ce5bb4259d5d7ed2eb4d734195a25619b1d59e50fde2d07d63e1cad74c8291` |

*(Note: `norm_stats.json` exact SHA-256: `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659`; `releases/phase3_v1.zip` SHA-256: `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf`; `releases/phase52_v4.zip` SHA-256: `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`.)*

---

## 2. Deterministic Physics & Fire-Weather Engines

| Name | Module | Algorithm | Inputs | Outputs | Domain | CPU Runtime | Limitations |
|---|---|---|---|---|---|---|---|
| **`CFFDRS / FWI v3`** | `fireline/prevent_geospatial/cffdrs.py` | Canadian Forest Fire Weather Index System equations (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`) + EFFIS/GWIS 2021 absolute thresholds | Hourly/daily temp, RH, wind, rain (`Open-Meteo`) | Per-cell indices, severity classes, exact class areas, `DFMC` estimate | Global WGS84 BBOX | `<50 ms` | Not locally calibrated for India; coarse `~9–25 km` weather grid; **not** ignition probability |
| **`anisotropic_ca`** (`aniso`) | `fireline/react/environment.py` | 16-neighbor continuous travel-time wavefront (`Δt=10 min`), elliptical wind+slope vector `m`, empirical head rate `min(3, 0.005 exp(-0.04 M1 + min(m,4)))` | `64×64 @ 100 m` seed, slope/aspect, wind `(u,v)`, `M1` moisture, fuel mask, lines/retardant | Arrival times, cumulative/burning masks | General `64×64` grid | `~50–80 ms` (48 h) | Empirical rate; no crown fire, spotting, or plume feedback |
| **`rothermel_travel_time`** (`roth`) | `fireline/react/rothermel.py` | Grouped surface-fuel Rothermel comparator (`scale=0.2`, wind adj `0.7`, grass `0.25`, woody `2.0`) | `64×64 @ 100 m` seed, fuels, canopy, slope, wind, moisture | Arrival times, cumulative/burning masks | General `64×64` grid | `~27–54 ms` (48 h) | Simplified grouped fuel treatment; unvalidated outside CONUS `FBFM40` |
| **`isotropic_ca`** (`iso`) | `fireline/react/environment.py` | 16-neighbor isotropic travel-time baseline (`rate=0.004 m/s`) | Seed, burnability mask | Arrival times, masks | General `64×64` grid | `~18–23 ms` (48 h) | Ignores wind/slope directionality; baseline comparator only |

---

## 3. Statistical Estimators & Bayesian Assimilation

| Name | Module | Algorithm / Formulation | Calibration Data | Output | CPU Runtime | Key Metrics | Limitations |
|---|---|---|---|---|---|---|---|
| **`within_grid_rank_v1`** | `fireline/prevent/model.py` | Within-grid relative susceptibility ranking | PyroStack static/weather features | Relative rank (`ignition_probability=null`) | `<10 ms` | 2014 `D20` AUC `0.544` (300 m) / `0.569` (100 m) | Cannot calibrate absolute ignition odds; crop negative control hits `0.926` AUC |
| **`F_full_uncertainty`** (`mission_calibrated_blackout`) | `fireline/blackout/` | 8-neighbor noisy-OR logistic-linear transition + age-structured Bayesian filter (`burn_duration=5`, `rate_scale=0.50`, `obs_weight=1.80`, `max_step_llr=4.0`) + LOCO sensor reliability + robust vector wind + `M=256` ensemble | `CAL01` (`LOCO` across 5 checkpoints) | `burning_now`, `affected_now`, `new_affected_3`, `new_affected_6`, ensemble std, entropy | `~0.9–1.4 s` per ck | `CAL01` mean AUC `0.9199`, Brier `0.0512`, LL `0.2017` | Single-fire calibration; abrupt wind shifts hurt longer horizons |
| **`regime_adaptive`** (Phase 9.2 zero-BLACKOUT-fit archive) | `fireline/observability/regime_adaptive.py` | Overflow-safe `logsumexp`, exact-once `RegimeCheckpoint`, semantic dedup, Kish effective-source grouping, `tridiagonal_markov` switching | Zero BLACKOUT fitting (5 synthetic untouched scenarios) | Same 4 target columns (archived separately: `B6E56D88...`) | `<2 s` | Untouched val Brier `0.0351`, AUC `0.9455`; `CAL01` AUC `0.6869` | Not used for live default UI submission profile |

---

## 4. Optimization Algorithms

| Name | Module | Method | Constraints Enforced | Horizon / Runtime |
|---|---|---|---|---|
| **Rolling-Horizon Dispatch (`rolling` / `both`)** | `fireline/contain/planning.py`, `predictive.py` | Periodic greedy/rolling assignment using threatened front priority, travel time, and action efficacy | Capacities, doses, cooldowns, slope limits, passability, `0` violations | 72 ticks (`12 h`), `~197–399 ms` on Kelly Fire |
| **Constrained Dispatch (`constrained`)** | `fireline/contain/planning.py`, `fireline/selection/` | Resource-budgeted rolling variant reducing water/retardant usage | Same + soft expenditure limits | 72 ticks (`12 h`) |
| **Terrain-Aware Navigation** | `fireline/contain/navigation.py` | Ground slope-penalized shortest-path graph routing; direct Euclidean aerial routing | Slope limits (`hand_crew 42°`, `dozer 25°`, `engine 20°`) | Real-time per dispatch |
| **BLACKOUT Tactical (`v2_candidate_gen_only`)** | `fireline/blackout/containment_v2.py` | Uncertainty-aware candidate target generation & assignment on fixed `U1–U6` fleet | Exact `U1–U6` caps `[8,10,12,6,14,9]`, `0` replenishment | `6` ticks (`60 min`), `48.5 ms` |
| **BLACKOUT Strategic (`v2_marginal_expected`)** | `fireline/blackout/containment_v2.py` | Marginal expected spread-reduction rollout on fixed `U1–U6` fleet | Same fixed `U1–U6`, `0` replenishment | `12` ticks (`120 min`), `3,582.9 ms` |

---

## 5. Simulation Environments

- **`WildfireSimEnv` (`fireline/contain/simulation.py`, `fireline/react/environment.py`):** Deterministic discrete-tick (`Δt = 10 min`) `64×64 @ 100 m` simulation harness coupling fire spread engines (`aniso`/`roth`/`iso`) with discrete agent lifecycle FSM (`IDLE → DISPATCHED → EN_ROUTE → WORKING → RETURNING → REFILLING → COOLDOWN`) and physical interventions (`control_line`, `water`, `retardant`). Verified mass-balance `conservation_ok = True` across `15/15` Phase 10.4 matrix runs.
- **BLACKOUT Replay Harness (`fireline/blackout/`):** Causal `64×64 @ 100 m`, `10-min` tick, `row 0 = SOUTH` replay environment enforcing `available_step <= cutoff_step`.

---

## 6. Experimental / Archived Models (Not Primary Defaults)

Preserved intact under `artifacts/models/` and `releases/` for reproducibility and ablation comparisons (exact hashes in Phase 10.6.3 manifest and `Get-FileHash` output):
- `phase3_v1`: `direct_net.pt` (`286,434 B`, `69,073` params), `guided_tree.txt` (`137,984 B`), `direct_tree.txt` (`137,774 B`), `lightgbm.txt` (`56,470 B`), `xgboost.ubj` (`74,886 B`), `prevent_lightgbm.txt`, `prevent_xgboost.ubj`, `prevent.json`.
- `phase5_v2`: `current_bce.pt`, `current_fusion.pt`, `expanded_bce.pt`, `expanded_boundary.pt`, `expanded_dice.pt`, `expanded_fixed.pt`, `expanded_focal.pt`, `expanded_fusion.pt`, `expanded_hard.pt`, `hazard.pt`, `odf.*` (Oregon recorded-start study only).
- `phase51_v3`: `heads.json`, `sites.json`.
- `phase52_v4`: `augment.pt`, `native.pt`, `context.pt` (2-level U-Nets; did not beat frozen `phase3_v1` selection criterion).
- `releases/phase61_prevent_v1.zip` (`2,432,906 B`, SHA-256 `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d`).
- Archived BLACKOUT submissions: `outputs/blackout_generalized/blackout_submission.csv` (`5BEA649E...`), `outputs/blackout_phase_9_1/blackout_submission.csv` (`51B04E10...`), `outputs/blackout_phase_9_2/blackout_submission.csv` (`B6E56D88...`).
