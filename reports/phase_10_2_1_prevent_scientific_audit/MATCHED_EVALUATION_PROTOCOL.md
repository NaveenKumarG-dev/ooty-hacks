# Phase 10.2.1 — Fair Matched Evaluation Protocol

**Core Principle:** Historical metrics from **CONUS PyroStack 300 m active-fire cubes** (`within_grid_rank_v1`: `AUC 0.544`) and **Indian FIRMS 1 km landscape Case-Cohort/Uniform benchmarks** (`PREVENT v2.2`: `AUC 0.874–0.925`) **MUST NOT** be compared directly. Different geographies, different spatial units, different negative populations, different target definitions, and different prevalence rates invalidate any cross-dataset comparison.

---

## 1. Matched Evaluation Tracks

Every candidate (`within_grid_rank_v1`, `CFFDRS/FWI-only`, `FWI + slope/fuel/NDMI`, `PREVENT Stage 1A v2.2`, `PREVENT Stage 1B v2.2`, `Combined Stage 1 v2.2`, and any future `v3` model) must be evaluated on **identical eligible rows, identical target definitions, identical timestamps, and identical spatial/temporal splits** inside two separate tracks:

### Track A — Pan-India Representative Landscape Forecast (Primary PREVENT Objective)
- **Population:** Disjoint temporal (`2025` cal / `2026` test) **Uniform Clear-Sky** (`n ≈ 1,264`) and **Stratified `(macro_region, quarter)` Case-Cohort Horvitz-Thompson** (`n ≈ 2,049`, `N_eff_pos ≥ 300`, `max single-pos weight < 1%`) + **Spatially Disjoint Holdout (`test_geo` / `test_spatiotemporal_locked`, `0` block overlap)** — plus **separate `Nilgiris / Western Ghats` regional holdout** (`nilgiris_fresh_locked_v22`, `n=280`, plus a newly acquired unbiased clear-sky Nilgiris grid!).
- **Strict Split Hygiene:** `0` sample/event overlap; **≥ 20 km spatial buffer** between train and `test_geo` blocks; **causal cutoff enforcement** (`ERA5 ≤ D0 − 5.25 d`, single-cycle `GFS0P25` / `previous-runs-api`, `S2 ≤ D0 − 1 h`, `FIRMS history ≤ D0 − 14 d` where point-in-time verified).
- **Zero 2024 CONUS Holdout Access:** `d:\ooty-hacks` locked 2024 PyroStack remains strictly sealed.
- **Evaluated Tasks (Separately Reported!):**
  1. **Task A1 — Environmental Condition / Conditional Sustainment ($P(S=1 \mid I_{\text{det}}=1, X)$):** Evaluated identically on all `I_det = 1` events (`n=804` `CC26`, `n=570` `test_geo`, `n=120` `nilgiris_fresh`). *Within-grid rankers cannot be scored cell-by-cell unless evaluated inside multi-cell spatial BBOXes (Track B).*
  2. **Task A2 — Observed 96 h / 24 h Ignition Initiation ($P(I_{\text{det},H}=1 \mid X)$):** Evaluated on `CC26`, `U26`, `test_spatiotemporal_locked`, and `Nilgiris`. Only models emitting valid calibrated probabilities receive Brier/BSS/ECE; uncalibrated indices (`FWI`, `within_grid_rank_v1`) receive **ranking metrics only** (`ROC-AUC`, `PR-AUC`, `Top-k% capture`, `Recall @ fixed alert budget`).
  3. **Task A3 — Joint Sustained Fire ($P(S=1, I_{\text{det}}=1 \mid X)$):** Same HT/Uniform populations. Compare **FP per 1,000 cell-windows at matched Recall (`70%, 80%, 90%`)** AND **Recall at fixed alert budgets (`5%, 10%, 15%`)**.

### Track B — Spatial Within-BBOX Ranking & Cross-Region Consistency (Maps Directly to Phase 10.2 UI!)
- **Goal:** Directly evaluate the user-drawn BBOX map experience across **non-outcome-selected landscape tiles** (NOT PyroStack perimeter-centered crops!).
- **Design:** Sample `≥ 100` fixed `6.4 × 6.4 km` tiles (stratified across Mudumalai/Nilgiris, Central India, Himalayas, NE India, Deccan, and humid coastal Kerala) across **all 4 seasons** (`Winter JF`, `Pre-Monsoon MAM`, `Monsoon JJAS`, `Post-Monsoon OND`) — pairing fire-occurrence tiles with randomly sampled non-fire background tiles and matching each tile to `VIIRS 375 m` detections in `[t0, t0+96 h]`.
- **Mandatory Consistency & Anti-Artifact Tests:**
  1. **Monsoon vs Heatwave Invariance Test:** Same Mudumalai tile under real JJAS soaked day vs real MAM dry-hot peak — verify `Extreme %` drops to **`0%`** in soaked monsoon and rises appropriately in peak dry season!
  2. **Crop-Shift Stability Test:** Compute scores on full `64 × 64` tile and `32 × 32` quadrants (`NW/NE/SW/SE`) — require **`MAE |Δscore| = 0.0` (exact crop invariance!)** for absolute condition indices and **0% band flips** on identical cells!
  3. **Weather Micro-Noise Sensitivity Test:** Perturb weather by `±0.5 °C`, `±3% RH`, `±0.3 m/s` (NWP noise floor) — verify zero rank-inversion of 30° terrain slope.
  4. **Geometry Negative Controls:** Report `ctrl_dist_to_center`, `ctrl_dist_to_edge`, and `ctrl_random_perm` alongside every model.
  5. **Single-Feature Physics Baselines:** Always compare against `slope_only`, `FWI_only`, `FFMC_only`, `VPD_only`, `persistence_only`, and `regional_seasonal_climatology`.

---

## 2. Exact Statistical Reporting Standards

1. **Uncertainty:** Paired incident-/block-clustered bootstrap **`B = 5,000`** 95% CIs for all headline deltas (`ΔAUC`, `ΔPR-AUC`, `ΔBSS`, `ΔFP/1000`).
2. **Exact Calibration & Decomposition Diagnostics:**
   - Weighted **Brier Score**, **Brier Skill Score (BSS)** vs sample climatology, **Log-Loss**, **Calibration Slope & Intercept**, **Adaptive Quantile ECE** (8–10 bins), and **Tail Calibration** (`top-decile mean pred vs observed rate`).
   - **Fixed Murphy Decomposition Bug Prevention:** Report **exact 4-term decomposition** (`BS = REL − RES + UNC + WBV`) using **probability-spaced** bins (not HT-weight-quantile bins that merge all positives into 1 bin!), verifying `|BS − (REL − RES + UNC + WBV)| < 1e-6`.
3. **Mandatory Baselines for Every Metric Claim:** Never report `BSS` or `PR-AUC` without the same-split climatology, persistence, and `FWI-only` scores.
4. **Abstention Reporting:** Always report `n_total`, `n_valid`, `n_abstained (UNKNOWN)`, and effective sample size `N_eff_pos` / `max_single_weight_pct` for any HT-weighted metric.
5. **Pre-Registration & Zero Retuning:** Freeze model weights, crosswalks, thresholds, and evaluation script SHA-256 before scoring locked test splits. Separate `dev`, `temporal`, `spatial`, and `spatiotemporal` splits explicitly.

---

## 3. Minimal Effort Plan to Run Track A + Track B
- **Track A matched comparison (`within_grid_rank_v1` vs `FWI-only` vs `v2.2`):** Requires building a deterministic `within_grid_rank_v1` proxy adapter (note: point-level `within_grid_rank_v1` degrades to `50.0` everywhere unless scored across spatial batches/days!) — **better:** score `within_grid_rank_v1`, `CFFDRS/FWI`, and `v2.2` together on **Track B** spatial `6.4 × 6.4 km` Indian tiles (`~1–2 days` engineering once authorized!).
