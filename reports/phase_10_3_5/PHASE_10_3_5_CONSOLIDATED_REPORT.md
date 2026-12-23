# FIRELINE — Phase 10.3.5 Consolidated Report

**Phase:** Sentinel-2 Wildfire Detection & Geographical REACT Integration  
**Date:** 2026-12-23  
**Branch:** `feat/phase-10.3.5-satellite-react` (branched from `feat/phase-10.3-interactive-react` at `cf42e1f`)  
**Final Verdict:** **`GO` (with documented research/exposure caveats)**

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
| **Verified Default Demo: Kelly Fire (Smith River Complex, CA, 2023)** | **PASS — ALL 4 ENGINES INCL. `logistic+guided_net` (`phase3_v1`)** (`S2B_10TDM_20230815_0_L2A`, `33 px`, `0.0%` local SCL cloud, `100.0%` in-window, `validated_conus_fbfm40`, `0.07→4.62 km²` @ 48 h in `177 ms`, `sho-6a01bf49e2fa418a`) | See §2.1 below & screenshots `11`–`15` |
| Indian E2E (`EVT_IND_2021_22b3878183_during_12km`, Uttarakhand) | **PASS** (`433 px`, `16` regions → live DEM/WC/ERA5 → `logistic+guided_net` blocked → `rothermel_travel_time` / `anisotropic_ca` → `sho-*` handover) | [`SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md`](SATELLITE_REACT_SCIENTIFIC_VERIFICATION.md) |

---

## 2.1 Verified Default Demonstration Scenario — Kelly Fire — Historical Satellite Replay

- **Incident:** Kelly Fire, Smith River Complex, Del Norte County, California, USA (started `2023-08-15`; PyroStack ID `CA4185912384020230815`).
- **References:**
  - CAL FIRE: https://www.fire.ca.gov/incidents/2023/8/15/smith-river-complex
  - Pergola (CNR-IMAA, page 12): https://www.asi.it/wp-content/uploads/2025/06/Pergola_CNR-IMAA.pdf
- **Persisted Config:** `fireline/react_satellite/default_scenario.json` (`bbox = [-123.8840, 41.8290, -123.8070, 41.8870]`, `6.48 × 6.52 km`, `EPSG:32610`, `default_date = "2023-08-15"`, `satellite_product_id = "S2B_10TDM_20230815_0_L2A"`, `2023-08-15T19:13:02.783Z`, PB `05.09`, PB04 `-1000` offset applied).
- **Exposure Status (Disclosed):**
  - **Detection model (`Pyro Gaurd SegFormer-B0 v1.1`):** **UNEXPOSED** (trained solely on August 2020 global scenes).
  - **Hybrid spread model (`logistic+guided_net` / `phase3_v1`):** **`val_2023_wildfire`** development validation split (**NOT** in 2019 training set, **NOT** locked 2024 holdout).
  - *Curated historical demonstration replay — NOT independent scientific validation.*
- **Caching Distinction:** Original raw Sentinel-2 L2A 6-band/SCL GeoTIFFs and raw Open-Meteo source JSON are cached locally in gitignored `artifacts/react_satellite_cache/` (`offline_only=true` verified). **Active-fire detection and REACT spread forecasting always execute genuine model inference live** (`prediction_is_cached: false`; zero hardcoded masks or outputs).

### All 6 Documented Sentinel-2 Acquisitions Verified (Primary BBOX)

| Date | Scene ID | Acq. UTC | Scene Cloud | Local SCL Cloud | Observable | Status | Fire px (ha) | Regions | Acq. / Det. (ms) | Post-Hoc FEDS Cross-Check |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|
| **`2023-08-15` (Default)** | **`S2B_10TDM_20230815_0_L2A`** | `19:13:02Z` | `0.35%` | **`0.0%`** | **`100.0%`** | **`fire_detected`** | **`33 (1.32)`** | `3` | `35,688 / 168` | **`31/33 (93.9%)` exact, `33/33 (100%)` ≤600 m** (`12` FEDS cells, `Δt=1.78 h`) |
| `2023-08-18` *(initial candidate)* | `S2B_10TDM_20230818_0_L2A` | `19:22:58Z` | `81.21%` | `100.0%` | `0.0%` | `insufficient_usable_imagery` | `0` | `0` | `23,548 / 2.6` | Rejected (100% cloud/smoke locally) |
| `2023-08-23` | `S2A_10TDM_20230823_0_L2A` | `19:22:59Z` | `4.06%` | `12.53%` | `84.28%` | `fire_detected` | `127 (5.08)` | `14` | `20,936 / 193` | `127/127 (100%)` exact (`3,054` FEDS cells; `54.3%` in 6.4 km tile) |
| `2023-08-25` | `S2B_10TDM_20230825_0_L2A` | `19:13:01Z` | `11.29%` | `56.40%` | `30.09%` | `no_fire_detected` | `0` | `0` | `27,522 / 127` | Cloud/smoke obstruction warning |
| `2023-08-28` | `S2B_10TDM_20230828_0_L2A` | `19:22:57Z` | `16.47%` | `92.15%` | `3.22%` | `insufficient_usable_imagery` | `0` | `0` | `25,122 / 2.1` | Rejected (92.2% cloud locally) |
| `2023-08-30` | `S2A_10TDM_20230830_0_L2A` | `19:13:02Z` | `0.10%` | `0.86%` | `99.14%` | `fire_detected` | `520 (20.80)` | `44` | `21,502 / 168` | `520/520 (100%)` exact (`4,153` FEDS cells; `98.85%` in 6.4 km tile) |

**Selection Rationale:** `2023-08-18` (initial candidate) was `100%` locally clouded/smoke-obscured. Day 0 (`2023-08-15`, `S2B_10TDM_20230815_0_L2A`) was selected over Days 8 and 15 because it provides `0.0%` local cloud, `100.0%` in-window coverage (`0` clipped pixels), the tightest scientific match between active-fire detection and cumulative affected area (before large cooled interior burn scars form), and validated static US `FBFM40` coverage (`CA4185912384020230815`, zero fire labels read during inference).

### Verified 48 h Forecast Progression on Default Day 0 (`2023-08-15`, `issue_persistence`: `34.9 °C`, `16.4% RH`, `10.0 km/h` NW, `3.45%` 1h EMC)

| Engine | Version | Runtime (ms) | T0 (km²) | +12h (km²) | +24h (km²) | +36h (km²) | +48h (km²) | P(grow) Range |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **`logistic+guided_net`** | `phase3_v1` | `177–672` | `0.07` | `2.24` | `2.86` | `3.60` | **`4.62`** | `0.675 → 0.793` |
| `rothermel_travel_time` | `phase2_1` | `53.5` | `0.07` | `0.22` | `0.56` | `1.03` | `1.63` | — |
| `anisotropic_ca` | `phase2_1` | `80.1` | `0.07` | `0.30` | `0.95` | `1.92` | `3.22` | — |
| `isotropic_ca` | `phase2_1` | `23.3` | `0.07` | `0.23` | `0.63` | `1.21` | `1.93` | — |

Real Chrome E2E (`frontend/test/e2e_kelly_default.mjs`) verified default loading, live Day 0 detection (`383.7 ms`), `validated_conus_fbfm40`, and live `logistic+guided_net` `+48h` forecast (`177 ms`) with zero errors (screenshots `11_kelly_default_loaded_1440x900.png` through `15_kelly_hybrid_plus48h_map_1440x900.png`).

---

## 3. Known Conditions & Limitations (Honest Scope)

1. **Curated demonstration vs independent validation:** Kelly Fire (`2023-08-15`) is in PyroStack's `val_2023_wildfire` development validation split and was selected after screening documented dates for cloud-free Day 0 imagery; do not cite it as blind/independent accuracy.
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
