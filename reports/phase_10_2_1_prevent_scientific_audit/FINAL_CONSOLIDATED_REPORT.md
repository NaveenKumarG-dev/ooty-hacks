# FIRELINE — Phase 10.2.1 Final Consolidated Scientific Audit Report
## PREVENT Scientific Capability Audit & Original Model Recovery Assessment

**Audit Date:** `2026-12-23`  
**Current Repository:** `d:\ooty-hacks` (branch `feat/prevent-geospatial-bbox-integration`, HEAD `7bc0254`)  
**Previous Repository:** `D:\Pyro Gaurd` (**read-only**, branch `feature/multi-incident-validation`, HEAD `bcdca0c`, v2.2 freeze `c8b6f84`)  
**Locked 2024 Holdout (CONUS PyroStack):** **STRICTLY UNOPENED / ZERO ACCESS**  
**Production Code / Frontend / REACT / CONTAIN / BLACKOUT:** **100% UNMODIFIED**

> [!IMPORTANT]
> **Overall Audit Verdict:** **`NO-GO` for presenting `within_grid_rank_v1` as absolute danger or calibrated risk; `CONDITIONAL GO` for recovering/rebuilding `PREVENT` via staged physics (`CFFDRS/FWI`) → calibrated ignition (`~1–5 km`, `24–96 h`).** Do **not** replace the production model or initiate retraining until this audit is reviewed and **official Ooty Hacks 2026 rules on pre-existing work (`D:\Pyro Gaurd`)** are verified.

---

## 1. Explicit Answers to All Seven Core Audit Questions

### Q1. What does the current PREVENT model predict?
It does **not** predict ignition probability, fire likelihood, burn area, or absolute danger. The production scorer `within_grid_rank_v1` ([`environmental_vulnerability()`](file:///d:/ooty-hacks/fireline/predictive/prevent.py#L24-L81)) is a **100% deterministic, unsupervised, equal-weight within-grid midrank percentile** over six factors (`+T`, `−rain_24h`, `ws·WAF`, `+slope`, `−EMC/mx_dead`, `+fine_load`). It outputs strictly relative `[0, 100]` cell rankings **valid only within the single selected BBOX at that instant**, with `ignition_probability = None`.

### Q2. Why does every geographical region contain extreme susceptibility cells?
Two lines force it mathematically: `rankdata(total) → [0.01, 99.99]` followed by `np.digitize(q, [20, 40, 60, 80]) + 1`. Across **all 5 real cached Indian BBOXes** — including Ooty (`19.16 °C, 50.4% RH, 1.32 m/s`) vs Mudumalai (`27.57 °C, 38.4% RH, 3.08 m/s`) vs Nilambur (`57.5% RH`) — **every single region gets `19.96%–20.05%` per band (`~20% Extreme`)**. Controlled stress tests confirm a **soaked `5 °C / 40 mm` monsoon storm** yields the **exact same `818` Extreme cells (`19.99%`)** as a **`44 °C / 2% FM1 / 15 m/s` extreme heatwave**! Worse, `rankdata()` amplifies tiny `~10 km` IDW² weather ripples (e.g., `0.033%` FM1 range in Ooty; `0.44 m/s` wind in Mudumalai) to full `std = 28.87` weight, **inverting actual 30.7° Mudumalai terrain slope (`ρ = −0.1302`)**.

### Q3. How reliable is the current model?
- **Algorithmic reproducibility:** High (`max |Δ| = 4e-6` across 244 eligible 2014 cubes).
- **Predictive ranking on CONUS PyroStack:** Very weak — `AUC = 0.5458` (direct 2014 repro, `n=244`), `0.5443` (`D20` native 300 m, `n=48`), `0.5685` (`D20` 100 m window), `0.5238` (2023 100 m, `n=167`). On native 300 m, **simple `slope_only` (`0.559–0.582`) outperforms the 6-factor model**, and `neg_dist_to_center` leakage control hits `0.926–0.928`.
- **Reliability on India:** **Unvalidated (`0` Indian events)**, provisional global `WorldCover → FBFM40` crosswalk (`89.3%` of Mudumalai collapsed to one US class `TU1`), Simard instant EMC proxy only, **`74.44%` band-flip instability** when cropping Mudumalai's SE quadrant (`20 → 204` Extreme cells, `10.2×` jump!).

### Q4. Can the original PREVENT v2.2 be recovered and reproduced?
**Yes — completely and bit-accurately.** `[VERIFIED]`
- **`18 / 18` SHA-256 hashes** in `D:\Pyro Gaurd\reports\prevent_v2_2\release_freeze_manifest.json` match identically (`3.94 MB` total v2.2 models + `30.98 MB` parquets).
- **Reproduced metrics:** Stage 1A v2.2 **`max |Δ| = 0.0000`** (`test_temporal = 0.8900`, `test_geo = 0.8801`, `locked = 0.8531`, `nilgiris_fresh = 0.6594`); Stage 1B v2.2 **`max |Δ| ≤ 4e-6`** (`CC26 AUC = 0.8737, BSS = +0.12003`; `U26 BSS = +0.00544`; **`nilgiris_fresh BSS = −0.30474`**); Combined v2.2 **`max |Δ| = 0.0`** (`CC26 AUC = 0.9254, BSS = +0.1211 / +0.1497`).
- **Audit correction discovered:** The "18.5% Murphy Brier discrepancy" flagged in `D:\Pyro Gaurd`'s prior qualification audit is **NOT a weighting bug** — it is the **exact omitted continuous within-bin term (`WBV = −0.001086`)** caused by HT quantile binning compressing all 775 high-risk rows into 1 bin (`0.006962 − 0.001086 = 0.005876` exact!).
- **Major caveats blocking blind copy:** (1) `D:\Pyro Gaurd` commits are dated `2026-12-14–19` vs `d:\ooty-hacks` `2026-12-21+` with **no main-hackathon rules doc verifying pre-existing model reuse**; (2) `sklearn 1.10.0 → 1.8.0` / `xgb 3.4.1 → 3.2.0` unpickle warnings (verified 6-dp identical outputs, still fragile); (3) **MODIS IGBP vs ESA WorldCover** schema shift; (4) **Stage 1B v2.2 misses roads/pop/lightning and fails calibration on Nilgiris (`Mudumalai/Ooty`!)**; (5) Model Card says `0.40/0.40/0.20` while actual bundle has **`0.40 LGBM + 0.35 XGB + 0.15 HGB + 0.10 LR`**.

### Q5. Can environmental condition severity be classified consistently across regions?
**Yes — immediately and without training**, using established **Van Wagner (1987) CFFDRS (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`)** (reference verified `passed_reference: True`, `max err ≤ 0.24`), **Tetens VPD**, optional **KBDI** (with 5-year MAP climatology), and **fixed non-percentile EFFIS/GWIS thresholds**, driven by **120-day Open-Meteo ERA5 + 5-day `previous-runs` bridge + 96 h GFS peak (`T_max`, `RH_min`)**. Overlay `100 m` non-burnable masks, terrain slope, and Sentinel-2 `NDMI`/`NDVI` as a clearly separated local landscape modifier. (Absolute severity **cannot** be recovered from existing `relative_percentile` or `total` rank sums!)

### Q6. Can genuine ignition probability be restored?
**Partially — with strict resolution honesty.** True *unconditional 100 m cell ignition probability* remains scientifically unsupported (no open Indian 100 m fire-start registry; VIIRS native footprint is `375 m`; weather is `~9–11 km`). However, **calibrated *satellite-detected* active-fire initiation probability $P(I_{\text{det},24\text{–}96\text{h}} = 1 \mid X)$ at `~1–5 km` scale IS feasible** using NASA FIRMS + CFFDRS/FWI + Sentinel-2 `NDMI` + **open human-accessibility/population layers** (roads, settlements, WUI). It should **NOT** be enabled for Nilgiris/Mudumalai until out-of-sample regional calibration achieves `BSS > 0` (currently `−0.305` in Stage 1B v2.2).

### Q7. Which approach should we implement next?
Follow the **staged `PREVENT v3` architecture** ([`PROPOSED_PREVENT_ARCHITECTURE.md`](PROPOSED_PREVENT_ARCHITECTURE.md)):
1. **First (`Option A`, 1–2 days, zero rules risk, zero training):** Replace primary `within_grid_rank_v1` quintile bands with **120-day spun-up CFFDRS/FWI** (`EFFIS` fixed classes) + **absolute 100 m non-burnable/slope/S2-NDMI modifier**; keep `ignition_probability = null` until cleared/retrained; retain `within_grid_rank_v1` only as an opt-in legacy toggle.
2. **Governance Gate:** Verify official Ooty Hacks 2026 rules regarding `D:\Pyro Gaurd` prior work before importing any trained artifacts or `170 MB` archives.
3. **Second (`Option C` preferred over `Option B`, 5–10 days if scoped):** Train a clean **WorldCover-native + Kontur/HOTOSM roads/pop + CFFDRS/FWI + S2 NDMI + causal FIRMS** initiation model in `py -3.11` (native `.txt`/`.ubj` exports, exact 4-term Murphy decomposition, validated on **both** Pan-India and **Nilgiris** via the preregistered **Track A + Track B** matched protocol!).

---

## 2. Detailed Component Recovery & Compatibility Matrix

| Component | Source Repo & Location | Size / Status | Verified Performance | Dependencies & Schema Gap | Rules Risk | Reuse Mode & Effort | Verdict |
|---|---|---|---|---|---|---|---|
| **`within_grid_rank_v1`** | `ooty-hacks`: `fireline/predictive/prevent.py` | Active prod | 2014 `D20` AUC `0.544` (300 m) / `0.569` (100 m); 0 India | None; forced 20% bands, IDW ripple noise | None | Keep as legacy fallback toggle | **DEMOTE** |
| **Phase 10.2 Geospatial Pipeline** | `ooty-hacks`: `fireline/prevent_geospatial/` | Active prod | Live 200 OK (DEM/WC/OM/S2), offline `54 ms` | Add `archive-api` + `previous-runs` + S2 B11/B02 | None | **Reuse & extend** (`1–2 d`) | **KEEP & UPGRADE** |
| **Phase 6.1 Learned Suite** | `ooty-hacks`: `releases/phase61_prevent_v1.zip` | Quarantined | CONUS 300 m `0.62–0.64`, 100 m `0.591` | HRRR/LANDFIRE 48–75 feats; schema mismatch; box bias | None | Keep quarantined (CONUS only) | **DO NOT USE (India)** |
| **`FireDayProxy` (UCI #547)** | `ooty-hacks`: `prevent.py` | Diagnostic | Platt XGB flipped `0.887 → 0.113` | Algeria 2012 only | None | Keep as negative audit finding | **DO NOT USE** |
| **CFFDRS Engine (`Van Wagner 1987`)** | `Pyro Gaurd`: `fireline_dataset/processing/fire_weather.py` | Verified (`passed=True`, `err≤0.24`) | `FWI-72h` alone hit **`0.8272`** on fresh Nilgiris! | Pure stdlib `math`/`numpy`; needs 120 d Open-Meteo | Low (public algorithm — re-implement cleanly) | **Re-implement cleanly in `ooty-hacks`** (`0.5–1 d`) | **PRIORITY 1 (`GO`)** |
| **Stage 1A v2.2 Bundle** | `Pyro Gaurd`: `models/prevent_v2_2/stage1a/` | `1.66 MB`, SHA OK | `0.890` temp / `0.880` geo / `0.853` locked / `0.659` Nilgiris | `99` feats; **MODIS IGBP** ≠ WC; S2 seasonal anoms; `sklearn 1.10→1.8` | **High (check rules!)** | Native export + WC bridge (`2–3 d`) | **CONDITIONAL (`Option B`)** |
| **Stage 1B v2.2 Bundle** | `Pyro Gaurd`: `models/prevent_v2_2/stage1b/` | `2.28 MB`, SHA OK | `CC26` `0.874 / +0.120`; **`Nilgiris BSS −0.305`** | `58` feats (`21` causal FIRMS); no roads/pop/lightning; IGBP | **High (check rules!)** | Requires FIRMS + Nilgiris fix (`3–5 d` / retrain `Option C`) | **CONDITIONAL / FIX NILGIRIS** |
| **Combined Stage 1 v2.2 Calibrator** | `Pyro Gaurd`: `models/prevent_v2_2/stage1_risk_v22_cal.joblib` | `1.04 KB`, SHA OK | `CC26` `0.925 / +0.150`; `U26 BSS +0.0086` | Couples 1A + 1B; fixed non-percentile thresholds | **High (check rules!)** | Adopt exact chain-rule & 2×2 design pattern | **ADOPT DESIGN** |
| **Stage 1 v2.0 & v2.1 Bundles** | `Pyro Gaurd`: `models/prevent{,_v2_1}/` | `41.9 / 22.9 MB` | Superseded (NaN bug, HT bug, Nilgiris `0.518`) | Legacy | High | Do not recover | **REJECT** |
| **FIRMS Archives & Event Catalog** | `Pyro Gaurd`: `dataset/{raw/firms,intermediate}/` | `336.5 + 170.5 MB` | India `2021-01` → `2026-12` (`396,864` clusters) | Whole-archive ag/ind tag lacks pub timestamp | **Medium-High** | Re-fetch public NASA FIRMS or clear w/ organizers | **CONDITIONAL** |
| **Open Exposure v2.1** | `Pyro Gaurd`: `dataset/cache/exposure_v2_1/` | `1.77 GB` | Kontur Pop, HOTOSM Roads/Places/POIs, MS Bldgs, WDPA | `225` corridors only for Roads/Bldgs/WDPA | Medium (public ODbL/CC-BY) | Excellent covariates for `Option C` Stage 1B | **USEFUL (`Option C`)** |
| **Stage 2 Impact v2.1 & Stage 3 Gemini v1.1** | `Pyro Gaurd`: `src/fireline_prevent/stage{2,3}*/` | `16/16` SHA OK | Out of Stage 1 scope; negative exceedance BSS on fresh | `3.06 GB` RSS; Gemini API key required | High | Out of scope for Phase 10.2.1; revisit post-v3 | **DEFER** |
| **Live Open-Meteo Gap-Bridge Pattern** | `Pyro Gaurd`: `v2_2/forecast_integrity.py` | Verified live | Monotonic 24–96 h MAE (`1.14 → 1.38 °C`) | `archive-api` + `previous-runs-api` + `forecast` | Low (public API) | **Port clean pattern directly** (`0.5–1 d`) | **PRIORITY 1 (`GO`)** |

---

## 3. Audit Deliverables Index (`reports/phase_10_2_1_prevent_scientific_audit/`)

1. [CURRENT_PREVENT_ARCHITECTURE.md](CURRENT_PREVENT_ARCHITECTURE.md) — Exact code trace, formula, weighting, thresholds, non-ML classification.
2. [ENVIRONMENTAL_INPUT_PROVENANCE.md](ENVIRONMENTAL_INPUT_PROVENANCE.md) — Variable-by-variable provenance, proxies, IDW artifacts, missing variables.
3. [CURRENT_MODEL_PERFORMANCE.md](CURRENT_MODEL_PERFORMANCE.md) — Verified 2014 cube direct repro, Phase 8.1 `D20`, Phase 6.1, crop bias, `FireDayProxy`.
4. [PERCENTILE_CLASSIFICATION_DIAGNOSIS.md](PERCENTILE_CLASSIFICATION_DIAGNOSIS.md) — Mathematical tautology, 5 real caches, monsoon/heatwave invariance, slope inversion, Mudumalai crop-flip table.
5. [ORIGINAL_PREVENT_V22_RECOVERY.md](ORIGINAL_PREVENT_V22_RECOVERY.md) — `D:\Pyro Gaurd` recovery inventory, 18/18 SHA-256, architecture, exact coefficients, Model Card discrepancy, hackathon rules blocker.
6. [ORIGINAL_MODEL_REPRODUCIBILITY.md](ORIGINAL_MODEL_REPRODUCIBILITY.md) — Exact reproduction deltas (`0.0` / `≤4e-6`), Murphy `WBV` resolution, leakage/calibration checks, cross-version `sklearn 1.10 → 1.8` check.
7. [FIRE_DANGER_INDEX_FEASIBILITY.md](FIRE_DANGER_INDEX_FEASIBILITY.md) — FWI/FFMC/DMC/DC/ISI/BUI/KBDI/FBP/NFDRS/McArthur, spin-up table, EFFIS fixed thresholds.
8. [INDIA_DOMAIN_COMPATIBILITY.md](INDIA_DOMAIN_COMPATIBILITY.md) — Pan-India & Nilgiris matrix, empirical lapse-rate slopes, FSI alignment, IGBP↔WorldCover mismatch.
9. [IGNITION_PROBABILITY_FEASIBILITY.md](IGNITION_PROBABILITY_FEASIBILITY.md) — True vs observed initiation probability, spatial/temporal ceilings, chain-rule combination & `UNKNOWN` policy.
10. [MATCHED_EVALUATION_PROTOCOL.md](MATCHED_EVALUATION_PROTOCOL.md) — Track A (landscape HT/Uniform) & Track B (spatial BBOX consistency/invariance), 4-term Murphy, `B=5,000` CIs.
11. [PROPOSED_PREVENT_ARCHITECTURE.md](PROPOSED_PREVENT_ARCHITECTURE.md) — `PREVENT v3` modular design, Options A/B/C comparison, staged roadmap, effort & retraining justification.
12. [FINAL_CONSOLIDATED_REPORT.md](FINAL_CONSOLIDATED_REPORT.md) — Executive summary, 7 explicit answers, full component recovery & compatibility matrix (this report).

---

## 4. Constraints & Verification Checklist

- Production model `within_grid_rank_v1` replaced? **NO** (untouched).
- Frontend, backend, REACT, CONTAIN, BLACKOUT modified? **NO** (untouched).
- `D:\Pyro Gaurd` modified or Git history imported? **NO** (strictly read-only).
- Locked 2024 CONUS holdout accessed? **NO** (`0` files opened).
- Model retraining initiated? **NO**.
- Environmental variables or ignition probabilities fabricated? **NO**.
- Frozen release archives verified? **YES** (`4/4` `ooty-hacks` zips + `18/18` `Pyro Gaurd` v2.2 SHA-256 exact match).
- Unrelated pre-existing working-tree cache files (`artifacts/prevent_geospatial_cache/`) touched? **NO** (left untouched & unstaged).
