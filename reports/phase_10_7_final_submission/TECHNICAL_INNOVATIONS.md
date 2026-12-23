# FIRELINE — Technical Innovations & Differentiation

**Release Candidate:** `release/phase-10.6.3-final-verification` (`23bf740`)

Every contribution below is grounded strictly in implemented, verified code. We make **no** claims of "world-first", "industry-first", or superiority over operational commercial wildfire systems.

---

## 1. End-to-End Integration from Raw Satellite Imagery to Response Evaluation
- **Implemented:** A single cohesive pipeline links Element84 STAC Sentinel-2 L2A acquisition → `SegFormerWildfire` v1.1 `20 m` active-fire detection → `20 m → 100 m` seed aggregation → terrain/fuel compatibility gating → 3 physics + hybrid spread forecasting → ground-truth-free `ho-*`/`sho-*` handover → autonomous 5-type multi-agent containment simulation → interactive synchronized Leaflet visualization.
- **Evidence:** Verified live end-to-end on Kelly Fire (`2023-08-15`) in `e2e_kelly_default.mjs` and `e2e_phase10_4.mjs`.

## 2. Physics-Guided Residual Hybrid Forecasting with Growth Gating
- **Implemented:** `phase3_v1` separates the *decision to grow* (`logistic`, `24` params) from *spatial progression* (`guided_net`, `69,613` params predicting a residual over an explicit physics `prior_logit` combining `isotropic_ca`, `anisotropic_ca`, and `rothermel_travel_time`), enforcing monotonicity and history safety (`np.maximum.accumulate`).
- **Evidence:** On 2023 dev validation (`n=178` WF), cuts false-growth alarms by **`-39.3 pp`** (`93.8% → 54.4%`) vs. `aniso`; on strict independent 2014 `D20` wildfires (`n=53`), improves Pixel AP by **`+0.166`** (`0.328 → 0.494`) and Brier by **`-0.049`**.

## 3. Radiometrically Faithful Sentinel-2 Pipeline & Cross-Version Key Bridge
- **Implemented:** Caught and resolved Element84 Earth Search PB `>= 04.00` double-offset subtraction via `earthsearch:boa_offset_applied` checking + versioned cache keys (`|rad=zbo1|`). Built a bijective `208/208`-key remapper bridging `transformers 5.27.1 ↔ 5.5.4` with safe `weights_only=True` SHA-256-verified loading.
- **Evidence:** Exact binary masks on `4/4` real inputs (`max |Δp| ≤ 4.17e-7`); authentic conifer vegetation BOA reflectance (`NDVI ≈ 0.83`) instead of clamped dark pixels.

## 4. Strict Causality & Anti-Leakage Engineering
- **Implemented:** Enforced across every module:
  - Satellite STAC queries strictly enforce `acquisition_date <= target_date`.
  - Spread forecasting defaults to `issue_persistence` (`t0` weather only).
  - `ho-*`/`sho-*` handovers strip future ground truth (`future_gt_included = false`).
  - BLACKOUT packet store strictly gates `available_step <= cutoff_step` (delayed packets enter only after arrival).
  - Locked `2024` PyroStack holdout remains strictly untouched.
- **Evidence:** Perturbation test `atol=1e-12` (`tests/test_blackout_phase10_5.py`), `15/15` causality checks (Phase 9.2), and `CROSS_MODULE_FAILURE_CHECKS_OK` (Phase 10.6.3).

## 5. Geographically Aware Model Compatibility Gating
- **Implemented:** `fireline/react_satellite/compatibility.py` distinguishes validated US LANDFIRE `FBFM40` domains (`validated_conus_fbfm40`) from global regions requiring the provisional `ESA WorldCover 10 m → FBFM40` crosswalk, **blocking** CONUS-trained `logistic+guided_net` outside its validated geography instead of silently outputting misleading predictions.
- **Evidence:** Verified on Uttarakhand India (`EVT_IND_2021_22b3878183_during_12km`) vs. CONUS Kelly Fire (`phase_10_3_5`).

## 6. Matched Counterfactual Containment Simulation & Honest Metrics
- **Implemented:** Executes paired uncontrolled and controlled simulations on bit-identical physics engines, weather persistence, grid, valid mask, and seed, reporting avoided area alongside resource expenditure, agent lifecycles, zero-violation checks, and a strict 3-tick settled containment criterion that refuses to over-claim "contained" (e.g., Kelly Fire `+0.13 km²` is explicitly labeled **`NOT declared contained`**).
- **Evidence:** `15/15` conservation-verified matrix scenarios (`phase_10_4`).

## 7. Partial-Observability Reasoning & Release-Profile Isolation
- **Implemented:** Combines Bayesian age-structured filtering, empirical sensor reliability, conflict flagging, delayed-packet replay, robust vector wind reconstruction, and entropy visualization, while isolating the `CAL01`-calibrated submission profile from the zero-BLACKOUT-fitting Phase 9.2 `regime_adaptive` archive.
- **Evidence:** Every ablation in `CAL01_EVALUATION.md` strictly degrades all 4 aggregate metrics relative to `F_full_uncertainty`; `BLIND01/02` UIs strictly suppress `CAL01` metrics.

## 8. Negative-Control Scientific Honesty & Uncertainty Transparency
- **Implemented:** Explicitly publishes `ignition_probability = null` after demonstrating that a geometric crop-distance negative control achieves `0.926` AUC in PyroStack; renders `Unobserved / stale` cells and Shannon entropy (bits); refuses to mask cloud-obscured scenes (`2023-08-18` → `insufficient_usable_imagery`); displays exact `34 px (1.36 ha)` zero-dilation overlays rather than smoothed blobs.

## 9. True Offline Demonstration Reliability
- **Implemented:** Live CPU inference runs over locally cached raw satellite/weather inputs (`X-Prediction-Cached: false`), paired with a zero-tile-dependency **`Grid`** basemap fallback and zero-API-call client-side playback/RGB controls.
- **Evidence:** Verified with Playwright aborting `114` non-localhost requests (`OFFLINE_REHEARSAL_OK`, `0` page errors).
