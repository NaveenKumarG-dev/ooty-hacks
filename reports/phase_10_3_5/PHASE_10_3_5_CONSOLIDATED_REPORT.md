# FIRELINE — Phase 10.3.5 Consolidated Report

**Phase:** Sentinel-2 Wildfire Detection & Geographical REACT Integration  
**Date:** 2026-12-23  
**Branch:** `feat/phase-10.3.5-satellite-react` (branched from `feat/phase-10.3-interactive-react` at `cf42e1f`)  
**Final Verdict:** **`CONDITIONAL GO`**

---

## 1. Executive Summary

Phase 10.3.5 extends FIRELINE's REACT Forecast workspace into a complete satellite-driven active-fire detection and spread forecasting pipeline while preserving every existing Phase 10.3 historical capability, protected release artifact, and `D:\Pyro Gaurd` source file untouched.

The authoritative trained active-fire detector from `D:\Pyro Gaurd` (`SegFormerWildfire` v1.1 / `v1_1_exp02_skipv2_smallobj_hn`, `3,721,782` parameters, SHA-256 `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483`) was extracted cleanly into `fireline/detection/` (weights stored in gitignored `artifacts/models/detection/`, loaded safely with `weights_only=True`), bridged deterministically across `transformers 5.27.1 ↔ 5.5.4` (`208/208` keys), and verified numerically equivalent (`fire_mask_exact = true`, max `|Δp| ≤ 4.17e-7`). Users can draw/edit any WGS84 BBOX, select a date, query Element84 Earth Search STAC causally (`<= requested_date`), run actual 6-band + SCL active-fire detection, inspect georeferenced `20 m` detections and `6.4×6.4 km` computation-window clipping, acquire Copernicus DEM GLO-30 + ESA WorldCover 10 m + causal Open-Meteo weather, pass strict engine compatibility checks, execute spread forecasting (`rothermel_travel_time`, `anisotropic_ca`, `isotropic_ca`, and CONUS-validated `logistic+guided_net`), scrub discrete forecast frames with dynamic legends, and transfer validated ground-truth-free handovers (`sho-*`) to CONTAIN.

---

## 2. Verification Summary

| Check | Result | Evidence |
|---|---|---|
| Pyro Gaurd source repo (`D:\Pyro Gaurd`) | **Clean, read-only** | `git status --short` empty; zero files moved/modified |
| Extracted model equivalence (cross-env `5.27.1` vs `5.5.4`) | **4/4 exact binary masks** (`max |Δp| ≤ 4.17e-7`) | [`MODEL_EXTRACTION_VERIFICATION.md`](MODEL_EXTRACTION_VERIFICATION.md) |
| Protected artifacts integrity | **9/9 verified exact SHA-256** (incl. `phase52_v4.zip`, `blackout_submission.csv`, `phase3_v1.zip`, `fireline_phase6_integration.zip`) | Direct SHA-256 check |
| Imported detection checkpoint integrity | **Exact SHA-256 match** | `4c295bae16a3e97d...` (`14,983,495` bytes) |
| Full Python regression suite (`py -3.11 -m pytest -ra -q`) | **`314 / 314` PASSED** (`3m25s`, exit `0`) | Baseline `306` + `8` new Phase 10.3.5 tests |
| Frontend production build (`vite build`) | **PASS** (`5.08 s`, `index.js 560.48 kB`, `index.css 69.08 kB`) | Zero syntax/bundle errors |
| Live Chrome Playwright E2E (`frontend/test/e2e_phase10_3_5.mjs`) | **`12 / 12` PASSED** (`0` page/console/API errors) | [`REACT_UI_VERIFICATION.md`](REACT_UI_VERIFICATION.md), 10 screenshots |
| Live CONUS E2E (`S2A_12RVV_20230703_0_L2A`, AZ 2023) | **PASS** (STAC → COG → PB04 → SCL → `4 px` fire → `rothermel_travel_time` `0.04→0.17 km²` & `anisotropic_ca` `0.04→2.34 km²`) | [`SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md`](SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md) |
| Indian E2E (`EVT_IND_2021_22b3878183_during_12km`, Uttarakhand) | **PASS** (`433 px`, `16` regions → live DEM/WC/ERA5 → `logistic+guided_net` blocked → `rothermel_travel_time` / `anisotropic_ca` → `sho-*` handover) | [`SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md`](SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md) |

---

## 3. Why `CONDITIONAL GO` (Honest Conditions & Limitations)

1. **Hybrid engine on live satellite fire:** `logistic+guided_net` remained properly **blocked** on both verified test runs because Uttarakhand is outside CONUS `EPSG:5070` and the live AZ 2023 `6.4×6.4 km` tile was not completely enclosed by a static PyroStack `FBFM40` cube. Only Phase 2.1 physics engines (`rothermel_travel_time`, `anisotropic_ca`, `isotropic_ca`) executed end-to-end on satellite detections in this phase.
2. **Provisional fuel crosswalk outside CONUS:** Global/Indian runs rely on the unvalidated `ESA WorldCover 10 m → USDA FBFM40` crosswalk (requires explicit user acknowledgement). **No Indian wildfire accuracy claim is made.**
3. **L2A radiometric domain shift:** Element84 `sentinel-2-l1c` uses requester-pays `s3://` JP2; live automated streaming therefore uses `sentinel-2-l2a` COGs (+ PB04 `-1000` DN correction), where the source repo's audit documented lower precision on bright non-fire surfaces compared to L1C-like scenes.
4. **Active-fire vs cumulative burned area:** Every satellite handover is an experimental `active_fire_lower_bound_proxy` — cool interior burn scars may be absent, `no_fire_detected` is never proof that no wildfire exists, and `100 m` any-hit grid cells are not fully burning `1 ha` patches.
5. **No custom-scenario ground truth:** Ground-truth evaluation metrics are deliberately disabled (`ground_truth_evaluation_available: false`) for custom satellite runs.
6. **Single-worker in-memory job/handover stores:** Restarting the server clears in-memory job metadata and handover records (satellite COG downloads persist in gitignored `artifacts/react_satellite_cache/`).

---

## 4. Deliverable Index (`reports/phase_10_3_5/`)

- [`PYRO_GUARD_MODEL_AUDIT.md`](PYRO_GUARD_MODEL_AUDIT.md)
- [`DETECTION_MODEL_CARD.md`](DETECTION_MODEL_CARD.md)
- [`MODEL_EXTRACTION_VERIFICATION.md`](MODEL_EXTRACTION_VERIFICATION.md)
- [`SENTINEL2_ACQUISITION_ARCHITECTURE.md`](SENTINEL2_ACQUISITION_ARCHITECTURE.md)
- [`DETECTION_REACT_COMPATIBILITY.md`](DETECTION_REACT_COMPATIBILITY.md)
- [`SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md`](SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md)
- [`SATELLITE_REACT_API_CONTRACT.md`](SATELLITE_REACT_API_CONTRACT.md)
- [`REACT_UI_VERIFICATION.md`](REACT_UI_VERIFICATION.md)
- [`REACT_CONTAIN_HANDOVER.md`](REACT_CONTAIN_HANDOVER.md)
- [`browser_verification.json`](browser_verification.json) & `screenshots/` (10 PNGs)

*(No push, no merge, and Phase 10.4 not started — awaiting user review.)*
