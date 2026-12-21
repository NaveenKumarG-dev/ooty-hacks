# FIRELINE Data Quality Report — Phase 1

**Audit Scope:** Full local inventory of PyroStack (`1,184` incidents, `30,672` GeoTIFFs, `11.44 GB`) and BurnMD (`616` shapefiles, `243` unique incidents, `1.11 GB`). All raw files remained read-only and unmodified.

## 1. Executive Summary of Quality Findings

| Dimension | PyroStack | BurnMD |
| --- | --- | --- |
| Readability / corrupt files | **0 corrupt** / 30,672 TIFs | **0 read failures** / 616 SHPs |
| Metadata linkage | 1,184 / 1,184 in `manifest.csv` | 511 incident SHPs + 105 state summaries |
| CRS health | 1,184 / 1,184 decode as `EPSG:5070` *(requires GDAL bundled `proj_data`)* | 395 `EPSG:4326`, 96 `EPSG:3857`, **125 missing `.prj`** |
| Geometry / spatial alignment | 1,183 / 1,184 aligned `<1 m`; 1 sub-box mismatch (`AZ3338011031820240727`, 3,300 m) | **270 invalid geometries**, 0 empty |
| Temporal alignment | 1,184 / 1,184 monotonic, 0 gaps > 1 h, exact band-count match | Irregular GIS update timestamps (`2018-04-02` to `2022-08-30`) |
| Missing operational inputs | No firefighting agent/resource records | Control lines & infrastructure present; **no agent trajectories, capacities, or cooldowns** |

## 2. Critical Verified Defects & Mitigations

### 2.1 Windows `PROJ_LIB` Environment Mismatch (Resolved)
- **Finding:** System `PROJ_LIB` pointed to `pyproj`'s older PROJ database (`DATABASE.LAYOUT.VERSION.MINOR = 4`), causing `rasterio`/GDAL `3.10.3` (expects minor ≥ 5) to misreport valid `EPSG:5070` GeoTIFFs as `LOCAL_CS["NAD83 / Conus Albers", ...]` and slow file opens by >20×.
- **Mitigation:** Implemented `configure_proj_env()` in `fireline/core/config.py`, invoked automatically on `fireline.data` import. Restored exact `EPSG:5070` decoding and accelerated full-dataset audit to ~2 min.

### 2.2 Alaska `high_res_climate` (RTMA) Completely Empty (`100% NaN`)
- **Finding:** Stratified pixel audit showed `27.2%` NaN across all 7 RTMA layers (`lh`, `lw`, `m1`, `m10`, `m100`, `wd`, `ws`). Direct verification confirmed:
  - **10 / 10 sampled Alaska incidents:** `ws.tif` band 1 = **`100% NaN`**.
  - **10 / 10 sampled CONUS incidents:** `ws.tif` band 1 = **`0% NaN`**.
  - All 3 Alaska incidents in the 24-sample processed subset had `wind_speed_ms valid_fraction = 0.0`.
- **Impact:** All **119 Alaska incidents** also lack `roads` layers.
- **Mitigation:** Added `conus_weather_ready` flag in `reports/split_assignments.csv` (**750** ready incidents). Do **not** use Alaska incidents for wind-driven `REACT` training/calibration without sourcing an external reanalysis dataset.

### 2.3 Unmarked Sentinel / Physically Impossible Values
- **Finding (`low_res_climate`, ERA5-Land 9 km):** Extreme corrupt values detected in stratified sample and processed subset:
  - `t2m`: min `-6060.89` (e.g., `AK5711415852620190818` constant `-1464.772` across all 312 timesteps; `AK6063115043820190605` min `-7931.62`).
  - `d2m`: min `-6062.21`.
  - `tp`: min `-6175.70 m/hr`.
  - `sp`: min `0.0 Pa`.
  - On processed sample `AK6636914261120230803`, **884,736 cells** in `temperature_c` and **884,736 cells** in `dewpoint_c` (100% of grid × time) exceeded physical bounds.
- **Finding (`fuel_structure`, LANDFIRE 30 m):** Mixed dtypes (`525 int16` with NoData `32767`/`255`/`127` vs. `659 float32` with NoData `NaN`) and unmarked `-10000.0` sentinel values (e.g., `TX2742709732520240511`).
- **Mitigation:** `PyroStackAdapter` enforces physical validity ranges from `configs/feature_registry.yaml`, masking impossible entries to `NaN` with `valid_mask = False` and logging exact masked counts in metadata sidecar notes.

### 2.4 Missing Layers & Variant Filenames (PyroStack)
- `roads`: missing in all **119 Alaska** incidents (present in 100% of 1,065 CONUS incidents).
- `wd`, `ws`: missing file in **1 incident** (`NY4117507430420241108`).
- `fbfm13`, `fbfm40`, `evt`: variant filenames (`220f13_22.tif`, `220f40_22.tif`, `ak_220f13_22.tif`, `ak_220f40_22.tif`, `240evt.tif`, `230evt.tif`) initially missed by regex — **fixed** in `fireline/data/discovery.py` and covered by unit tests.

### 2.5 Undefined Aspect on Flat Terrain
- **Finding:** `asp` exhibits `51.48%` NaN in the stratified sample. Verified on `FL2528808064020191216`: `slope == 0°` on 100% of pixels and `asp == NaN` on 100% of pixels.
- **Mitigation:** Keep flat-terrain incidents valid in preprocessing (`min_valid_fraction` enforced on `elevation_m` and `slope_deg`, not `aspect_deg`). Encode aspect as `(sin, cos)` with explicit mask in Phase 2 models.

### 2.6 Spatial Bounds Mismatch (1 Incident)
- `AZ3338011031820240727` stores `fire_spread` (8×10 @ 300 m), `fuel_structure` (80×100 @ 30 m), and `high_res_climate` (4×5 @ 600 m) inside a `2.4 × 3.0 km` sub-box while `veg_fm_topo` (300×300 @ 30 m) and `low_res_climate` (1×1 @ 9 km) span `9 × 9 km`.
- **Mitigation:** Reprojection aligns all layers onto the common target grid; out-of-footprint cells carry `NaN` + `valid_mask = False`.

### 2.7 BurnMD Missing `.prj` Files & Invalid Geometries
- **125 / 616** shapefiles lack `.prj` sidecars (CRS = `MISSING`).
- **270** invalid geometries and **16 Polygon** features inside `points` shapefiles.
- **Mitigation:** Raw files untouched; future BurnMD vector ingestion must require explicit CRS confirmation and apply `make_valid()` in derived products only, plus filter `DeleteThis` flags.

## 3. Resolution, Class Imbalance & Domain-Shift Risks

- **Spatial resolution gap vs. 100 m grid:** `fire_spread` (300 m, **3×** upsampled), `high_res_climate` (600 m, **6×** upsampled), `low_res_climate` (9,000 m, **90×** upsampled). Upsampling does not add true physical detail.
- **Temporal resolution gap vs. 10 min step:** FEDS fire observations are **12-hourly** (72× coarser than 10 min). Weather is **hourly** (6× coarser). Do not treat interpolated fire masks as 10-minute ground truth.
- **Short incidents:** **315 / 1,184** incidents have `< 2` FEDS bands (median = `5` bands; median duration = `119 h`).
- **Severe class imbalance:** Global `farea` positive rate = **15.13%**; stratified sample `fline` = **0.88%**, `nfp` = **0.44%**, nonzero `frp` = **0.36%**. Use IoU / Dice / PR-AUC / Brier / calibration metrics rather than raw pixel accuracy.
- **Wildfire vs. Prescribed Fire mix:** `536 / 1,184` (**45.3%**) are `Prescribed Fire`. In 2024 specifically, `213 / 334` (**63.8%**) are prescribed fires (`99 / 204` in eligible test split). Report evaluation metrics separately for Wildfires vs. Prescribed Fires.
- **2024 geographic shift:** `fires_2024` has **0 Alaska** incidents, only **2 California** incidents, and **97 `east_other`** incidents. Pair chronological holdout with the secondary geographic macro-region holdout.
- **Cross-dataset overlap:** **37** PyroStack-2019 ↔ BurnMD-2019 overlap matches detected (**34** exact state+year+name + **3** spatial bbox: AZ *Castle* ↔ *MOQUITCH RX 2019*, CA *Red_Bank* ↔ *RANCH*, CA *Saddle_Ridge* ↔ *SADDLERIDGE* `CA3432611848120191010`). All 37 are isolated strictly inside `train` in the primary chronological split.
