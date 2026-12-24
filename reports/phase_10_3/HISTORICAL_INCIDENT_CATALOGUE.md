# FIRELINE — Phase 10.3: Historical Incident Catalogue

**Date:** 2026-12-23  
**Allowlisted Sources:** `datasets/PyroStack/fires_2019/cubes` and `datasets/PyroStack/fires_2023/cubes`  
**Locked 2024 Holdout Accessed:** **`false`** (strictly excluded by `allowlist.py`)

## 1. Catalogue Summary Counts

Measured directly from `HistoricalIncidentCatalogue` (`artifacts/react_historical_cache/incident_catalogue_v1.json`, gitignored):

| Metric | Count | Notes |
|---|---:|---|
| **Total catalogued** | **850** | `501` (2019) + `349` (2023) |
| **Eligible for inference** | **727** | Valid CONUS `EPSG:5070`, `fire_times.csv`, required terrain/fuel/weather rasters |
| **Eligible for inference + evaluation** | **543** | `≥2` FEDS timesteps with complete `fbfm40` & weather |
| **Inference-only (single observation)** | **184** | Exactly `1` FEDS observation; no future ground-truth labels exist |
| **Unavailable** | **123** | `119` Alaska (RTMA weather unavailable) + `4` CONUS missing `fbfm40` |
| **Showcase demonstration examples** | **6** | Selected for structural diversity (not model score) |

### Breakdown by Fire Type
- Wildfire: `526`
- Prescribed Fire: `323`
- Unknown: `1`

### Breakdown by Model Exposure Status
| Exposure Class | Count | Meaning |
|---|---:|---|
| `train_2019_wildfire` | 174 | Used to fit frozen Phase 3 / 5 / 5.1 / 5.2 models (**in-sample**, flagged in UI) |
| `val_2023_wildfire` | 178 | 2023 wildfire development validation cohort (used for model comparison) |
| `val_2023_prescribed` | 85 | 2023 prescribed-fire zero-refit transfer validation cohort |
| `unexposed_2019_prescribed` | 204 | 2019 prescribed fires outside Phase 3 wildfire training |
| `unexposed_single_obs` | 90 | Single-observation CONUS incidents (not in `phase3_v1` multi-step cohort) |
| `excluded_unusable` | 119 | Alaska incidents outside CONUS domain / missing RTMA weather |

*Note on 4 CONUS missing-fuel exclusions:* `AZ3422210975320230601`, `AZ3536611191520231006`, `NM3152910871320230703`, and `TX2989409348220230208` appeared in the legacy `phase3_v1` manifest (where missing `fbfm40` defaulted to non-burnable `99`), but Phase 10.3 strictly marks them **`eligible_for_inference = False`** with reason `"Missing required environmental raster(s): fbfm40."`

### Eligible Incidents by Macro-Region
| Macro-Region | Eligible Count |
|---|---:|
| `east_other` | 189 |
| `southwest` | 187 |
| `plains_south` | 116 |
| `northern_rockies` | 65 |
| `california` | 57 |
| `pacific_nw` | 56 |
| `great_basin` | 34 |
| `rockies_sw` | 23 |

## 2. Filters, Naming & Checkpoint Rules

- **Search & filters:** Free-text `q` (ID, display name, state, region), `year` (`2019`/`2023`; `2024` rejected HTTP `403`), `fire_type` (`Wildfire` / `Prescribed Fire`), `macro_region`, `exposure`, `eligible_only`, `has_eval_only`, `showcase_only`, pagination (`page`, `page_size <= 100`).
- **Honest naming:** Incidents marked `UNNAMED`, `UNKNOWN`, or blank in the manifest display their actual PyroStack identifier instead of an invented name.
- **Checkpoint discovery:** Reads `fire_times.csv` ONLY (never opens future fire rasters). Each checkpoint reports `eligible_for_inference`, `weather_ready_24h` (25 consecutive hourly steps ending at origin), `prev_12h_available` (gates the `history` head), `retrospective_weather_horizons_h`, and `evaluation_horizons_h` (exact `+12/+24/+36/+48 h` matches).

## 3. Curated Demonstration Examples (Not Representative Performance Claims)

Selected strictly for diversity in year, fire type, native raster shape, region, and honest behavior modes (underprediction, overprediction, megafire clipping, false growth, prescribed-fire transfer, and in-sample training):

| Incident ID | Name | Year | Type | Region | Native Grid | FEDS | Exposure | Behavior Observed (`logistic+guided_net`, ck 0, +48h) |
|---|---|---|---|---|---:|---:|---|---|
| `AZ3150111115820230701` | `BEEHIVE` | 2023 | Wildfire | `southwest` | `60×30` | 14 | `val_2023_wildfire` | Underprediction (`pred 8.10` vs `obs 24.12 km²`, IoU `0.283`, gIoU `0.245`) |
| `CA4185912384020230815` | `KELLY` | 2023 | Wildfire | `california` | `120×90` | 77 | `val_2023_wildfire` | Large-fire clipping (`58.3%` in-tile origin, IoU `0.198`, gIoU `0.177`) |
| `CO3939110807420230624` | `SPRING CREEK` | 2023 | Wildfire | `rockies_sw` | `30×30` | 44 | `val_2023_wildfire` | Overprediction (`pred 16.11` vs `obs 6.21 km²`, IoU `0.378`, gIoU `0.282`) |
| `TX3481010118720230823` | `CHURCHILL` | 2023 | Wildfire | `plains_south` | `30×30` | 45 | `val_2023_wildfire` | False growth (`obs 0.63`, `pred 6.12 km²`, gIoU `null`) |
| `AR3462309335020190316` | `RX - AVANT BLOCKS 2 3 4 6` | 2019 | Prescribed Fire | `east_other` | `30×30` | 23 | `unexposed_2019_prescribed` | Rx transfer false growth (`obs 0.54`, `pred 4.95 km²`, gIoU `null`) |
| `AZ3338911013820190715` | `BRONCO GULCH` | 2019 | Wildfire | `southwest` | `60×60` | 8 | `train_2019_wildfire` | In-sample training (`pred 11.61` vs `obs 17.10 km²`, IoU `0.450`, gIoU `0.301`) |
