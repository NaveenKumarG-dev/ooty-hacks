# FIRELINE — Phase 1 Consolidated Technical Report

**Project:** FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence (Ooty Hacks 2026)  
**Phase:** Phase 1 — Foundation, Dataset Audit, Exploratory Data Analysis, Canonical Schema, Preprocessing & Leakage-Safe Partitioning  
**Report Date:** 2026-12-21  
**Repository Root:** `D:\ooty-hacks` (branch `main`, 7 Phase 1 commits: `572f6e4` → `6f43ef8`)  
**Evidence Status Legend:**
- **[VERIFIED]:** Measured directly on local disk/runtime and reproducible from repository code and manifests.
- **[SIMULATED]:** Synthetic test fixtures used solely inside unit tests (no wildfire physics rollouts exist in Phase 1).
- **[ASSUMPTION / UNVERIFIED]:** Explicitly labeled design assumptions, external upstream claims, or unresolved items.

---

## 1. Phase Objectives and Completion Status

| # | Objective | Status | Verified Outcome |
| --- | --- | --- | --- |
| 1 | Establish clean, scalable repo structure (`backend/`, `frontend/` placeholders only; no FastAPI/UI) | **Complete** [VERIFIED] | All required directories created; `backend/` and `frontend/` contain only `.gitkeep`. |
| 2 | Reproducible Python & config foundation with pinned deps, relative paths, structured logging | **Complete** [VERIFIED] | `pyproject.toml`, `configs/default.yaml`, `fireline/core/{config,constants,logging}.py`. |
| 3 | Full read-only automated audit of local PyroStack and BurnMD datasets | **Complete** [VERIFIED] | `1,184` PyroStack incidents (`30,672` GeoTIFFs, `0` corrupt) & `616` BurnMD shapefiles (`243` unique incidents, `0` read failures) audited. |
| 4 | Scientific EDA & meaningful visualisations | **Complete** [VERIFIED] | 6 PNG figures + `experiments/eda/eda_summary.json` generated and visually inspected. |
| 5 | Versioned canonical data schema (`64 × 64`, `100 m`, `10 min`) & feature registry | **Complete** [VERIFIED] | Schema `v1.0.0`, 26-feature registry, explicit `SampleOrigin`/`TemporalOrigin` provenance, `InterventionEvent` slot. |
| 6 | Reusable preprocessing pipeline & representative subset export | **Complete** [VERIFIED] | `24 / 24` stratified incidents preprocessed to `artifacts/processed/historical/` (`499.87 MB`). |
| 7 | Hidden organizer dataset readiness (decoupled adapters, fail-fast validation) | **Complete** [VERIFIED] | `GenericGeoAdapter` + `configs/adapters/organizer_template.yaml`; missing required fields raise `SchemaValidationError`. |
| 8 | Leakage-safe dataset partitioning (chronological, geographic, cross-dataset overlap check) | **Complete** [VERIFIED] | Primary chronological (`2019/2023/2024`) + secondary geographic macro-region splits; `37` BurnMD-2019 overlaps isolated in `train`. |
| 9 | Automated tests & CLI entry points | **Complete** [VERIFIED] | `9 / 9` pytest tests passed (`0.76 s`); 4 CLI entry points in `fireline/data/cli.py` and `pyproject.toml`. |
| 10 | Frequent, meaningful Conventional Commits | **Complete** [VERIFIED] | 7 atomic commits on `main` (`572f6e4`..`6f43ef8`), raw/processed data excluded from Git. |
| 11 | Scope restrictions honored (no AI training, no simulator, no MARL, no FastAPI/frontend, no fabricated benchmarks) | **Complete** [VERIFIED] | `fireline/{prevent,react,contain,evaluation}/` contain only package docstrings. |

---

## 2. Implementation Details and Architectural Decisions

### 2.1 Layered Architecture

1. **`fireline/core/` (Shared Runtime Foundation):**
   - `constants.py`: Official competition constraints (`GRID_HEIGHT=64`, `GRID_WIDTH=64`, `SPATIAL_RESOLUTION_M=100.0`, `TIME_STEP_MINUTES=10`, `SIMULATION_AREA_KM2=40.96`), `CANONICAL_CRS="EPSG:5070"`, physical conversion constants, ignored OS names (`__MACOSX`, `.DS_Store`, `Thumbs.db`, `desktop.ini`), and `CANONICAL_SCHEMA_VERSION="1.0.0"`.
   - `config.py`: Pydantic-validated YAML config (`FirelineConfig`), portable `resolve_repo_root()` (zero hardcoded absolute paths), and `configure_proj_env()` to resolve Windows `PROJ_LIB` mismatch.
   - `logging.py`: Consistent timestamped stdout logging controlled by `FIRELINE_LOG_LEVEL`.
2. **`fireline/data/` (Ingestion, Audit, Schema, Preprocessing & Splits):**
   - `discovery.py`: Enumerates PyroStack incident cubes and BurnMD shapefiles while ignoring macOS extraction artifacts (`__MACOSX/`, `._*`, `.DS_Store`). Normalizes variable LANDFIRE filenames (`*asp*`, `*elev*`, `*slpd*`, `*evt*`, `*fbfm13*`/`*f13*`, `*fbfm40*`/`*f40*`, `*roads*`).
   - `audit_pyrostack.py`: Streaming, 8-thread `ThreadPoolExecutor` audit of all `1,184` incidents (headers for all `30,672` GeoTIFFs, full `farea` class balance across all incidents, and stratified pixel statistics across `120` incidents = 40/year across size quantiles).
   - `audit_burnmd.py`: Streaming audit of all `616` BurnMD shapefiles, sidecar completeness (`.dbf`, `.shx`, `.cpg`, `.prj`), geometry validity, `FeatureCat`/`MapMethod` distributions, operational keyword detection, and PyroStack-2019 ↔ BurnMD-2019 cross-dataset overlap checking.
   - `schema.py`: Versioned Pydantic + NumPy array validator enforcing strict provenance separation (`SampleOrigin`: `historical_observation`, `simulation_generated`, `hybrid_forecast`; `TemporalOrigin`: `observed_native`, `interpolated_non_ground_truth`, `simulated_step`).
   - `feature_registry.py` + `configs/feature_registry.yaml`: 26 canonical variable definitions, units, resampling policies, valid physical ranges, and native resolutions.
   - `adapters/`: Clean separation between source-specific ingestion and canonical schema (`BaseDatasetAdapter`, `PyroStackAdapter`, `GenericGeoAdapter`), configured declaratively via YAML (`configs/adapters/pyrostack.yaml`, `configs/adapters/organizer_template.yaml`).
   - `preprocess.py`: Exports compressed `.npz` + `.json` sidecar pairs strictly segregated into `artifacts/processed/historical/` vs. `artifacts/processed/simulated/`.
   - `splits.py`: Incident-level chronological and geographic partitioning with programmatic disjointness verification (`verify_no_leakage`).
   - `eda.py`: Reproducible 6-figure scientific EDA generator.
   - `cli.py`: Reproducible entry points (`fireline-audit`, `fireline-eda`, `fireline-preprocess`, `fireline-split`).

### 2.2 Key Architectural Decisions

- **No redundant PyTorch reinstall [VERIFIED]:** On Windows, three interpreters exist: Miniconda base Python `3.14.6` (no geospatial/CUDA libs), Python `3.12.10` (no geospatial/CUDA libs), and Python `3.11.9` (already hosting CUDA-verified `torch 2.5.1+cu121`, `rasterio 1.4.4`, `geopandas 1.1.2`, etc.). With ~`37.7 GB` free on `D:`, Phase 1 executes on Python `3.11.9` and pins `requires-python = ">=3.11,<3.14"` in `pyproject.toml`.
- **Vectorized multi-band chunked GDAL reprojection [VERIFIED]:** Reprojecting 1,000+ hourly climate bands individually in Python caused a single megafire to stall >60 s. Reading band stacks and calling `rasterio.warp.reproject` in chunks of `64` bands reduced the entire 24-incident subset (including `CA4185912384020230815` with `984` hourly bands) to **38 s total**.
- **Strict origin segregation:** Historical observations (`historical/`) and future simulation rollouts (`simulated/`) never share a directory or `SampleOrigin` tag.
- **Explicit resolution & temporal honesty:** Upsampling `600 m` RTMA or `9,000 m` ERA5-Land to `100 m` sets `is_upsampled = True` while storing `native_spatial_res_m`. Native 12-hour FEDS and 1-hour weather timestamps are preserved verbatim — zero synthetic 10-minute ground truth is fabricated.
- **Decoupled hidden-dataset ingestion:** Unseen organizer datasets plug in solely through a new YAML adapter config + `GenericGeoAdapter`. Missing required fields trigger `SchemaValidationError` rather than inventing zeros.

---

## 3. Algorithms, Mathematical Formulations and Configurations

### 3.1 Official Competition Spatial/Temporal Grid

$$A = (H \cdot \Delta x) \times (W \cdot \Delta y) = (64 \times 100\text{ m}) \times (64 \times 100\text{ m}) = 40.96\text{ km}^2, \qquad \Delta t = 10\text{ min}$$

Window origin snapping around an initial-ignition anchor $(x_a, y_a)$ in target CRS (`EPSG:5070`):

$$x_{\text{left}} = \left\lfloor \frac{x_a - \frac{1}{2} W \Delta x}{\Delta x} \right\rfloor \Delta x, \qquad y_{\text{top}} = \left\lceil \frac{y_a + \frac{1}{2} H \Delta y}{\Delta y} \right\rceil \Delta y$$

### 3.2 Physical Unit Conversions (`fireline/data/feature_registry.py`)

| Conversion Name | Formula | Variables Applied (PyroStack → Canonical) |
| --- | --- | --- |
| `kelvin_to_celsius` | $T_{\text{C}} = T_{\text{K}} - 273.15$ | `t2m` → `temperature_c`, `d2m` → `dewpoint_c` |
| `mph_to_ms` | $v_{\text{m/s}} = 0.44704 \cdot v_{\text{mph}}$ | `ws` → `wind_speed_ms` |
| `m_to_mm` | $P_{\text{mm/hr}} = 1000 \cdot P_{\text{m/hr}}$ | `tp` → `precip_mm_hr` |
| `pa_to_hpa` | $p_{\text{hPa}} = 0.01 \cdot p_{\text{Pa}}$ | `sp` → `surface_pressure_hpa` |
| `tenths_m_to_m` | $h_{\text{m}} = 0.1 \cdot h_{\text{LANDFIRE}}$ | `ch` → `canopy_height_m`, `cbh` → `canopy_base_height_m` |
| `landfire_cbd_to_kg_m3` | $\rho_{\text{kg/m}^3} = 0.01 \cdot \rho_{\text{LANDFIRE}}$ | `cbd` → `canopy_bulk_density_kg_m3` |
| `binary_gt_zero` | $b = \mathbb{I}(x > 0)$ | `farea`, `fline`, `nfp` |
| `identity` | $y = x$ | `elev`, `slpd`, `asp`, `cc`, `fbfm13`, `fbfm40`, `evt`, `roads`, `wd`, `m1`, `m10`, `m100`, `lh`, `lw`, `frp` |

### 3.3 Resampling & Physical Range Guardrails

- **Resampling:** `bilinear` for continuous scalar fields (`elev`, `slpd`, `cc`, `ch`, `cbh`, `cbd`, `t2m`, `d2m`, `sp`, `tp`, `ws`, `m1/m10/m100`, `lh`, `lw`, `frp`); `nearest` for categorical, binary, and circular angular fields (`fbfm13`, `fbfm40`, `evt`, `roads`, `farea`, `fline`, `nfp`, `asp`, `wd`) to prevent artificial class IDs or wrap-around averaging across `0°/360°`.
- **Physical range masking:** Every valid pixel outside `[valid_min, valid_max]` defined in `configs/feature_registry.yaml` is set to `NaN` with `valid_mask = False`:
  - `temperature_c`: `[-60, 65]`, `dewpoint_c`: `[-70, 45]`, `surface_pressure_hpa`: `[500, 1100]`, `precip_mm_hr`: `[0, 500]`
  - `wind_speed_ms`: `[0, 80]`, `wind_dir_deg`: `[0, 360]`, `dead_fm_*`: `[0, 100]`, `live_*`: `[0, 400]`
  - `elevation_m`: `[-500, 9000]`, `slope_deg`: `[0, 90]`, `aspect_deg`: `[-1, 360]`
  - `canopy_cover_pct`: `[0, 100]`, `canopy_height_m`: `[0, 150]`, `canopy_base_height_m`: `[0, 100]`, `canopy_bulk_density_kg_m3`: `[0, 5.0]`
  - `fire_area`, `fire_line`, `new_fire_pixels`: `[0, 1]`, `frp_w_m2`: `[0, +∞)`

### 3.4 Key Configuration (`configs/default.yaml`)

```yaml
competition:
  grid_height: 64
  grid_width: 64
  resolution_m: 100.0
  time_step_minutes: 10
  area_km2: 40.96
audit:
  ignore_names: ["__MACOSX", ".DS_Store", "Thumbs.db"]
  pixel_stats_sample_per_year: 40
  random_seed: 2026
preprocess:
  target_crs: "EPSG:5070"
  subset_size: 24
  min_valid_fraction: 0.70
  window_anchor_strategy: "initial_ignition"
  output_format: "npz"
splits:
  random_seed: 2026
  strategy: "chronological_with_spatial_audit"
  train_years: [2019]
  val_years: [2023]
  test_years: [2024]
```

### 3.5 Cross-Dataset Matching Criteria (PyroStack 2019 ↔ BurnMD 2019)

1. **Normalized name match (`state_year_name`):** Lowercase alphanumeric normalization stripping trailing `fire`/`complex`, matching `(state_abbr, normalized_name)` within `year == 2019`.
2. **Spatial bounding-box overlap (`spatial_bbox_overlap_2019`):** WGS84 bounding-box intersection between BurnMD incident geometry (when `.prj` exists) and PyroStack `manifest.csv` `lon0/lon1/lat0/lat1` in the same state and year.

---

## 4. Dataset Statistics, Quality Findings and Preprocessing Methodologies

### 4.1 PyroStack Audit Summary (`datasets/PyroStack/`, `11.44 GB`) [VERIFIED]

- **Full published `manifest.csv`:** `6,994` rows (`2012–2024`), `0` duplicate `Event_ID`s (`4,495` Wildfire, `2,414` Prescribed Fire, `85` Unknown).
- **Local subset:** `1,184` incidents, `30,672` GeoTIFFs, **`0` corrupt files**, **`1,184 / 1,184`** linked in `manifest.csv`, **`1,184 / 1,184`** monotonic `fire_times.csv` with `0` gaps > 1 h, **`1,184 / 1,184`** CRS = `EPSG:5070`, **`1,060 / 1,184`** complete across all **26** expected layers.
- **Temporal & size statistics:**
  - Duration (hours): `min=71.0`, `p25=71.0`, `median=119.0`, `p75=269.0`, `p95=811.4`, `max=2,207.0`.
  - FEDS 12-hour steps: `min=1`, `median=5.0`, `p95=62.7`, `max=180`; **`315` incidents have `< 2` FEDS steps**.
  - Global `farea` class balance (all `1,184` incidents × all bands): **`7,875,224` burned / `52,034,640` valid = `15.13%` positive** (`0` zero-fire incidents).

#### Incident Distribution by Year × Region & Incident Type [VERIFIED]

| Year | CONUS | AK | Total | Wildfire | Prescribed Fire | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019 | 406 | 95 | **501** | 296 | 204 | 1 |
| 2023 | 325 | 24 | **349** | 230 | 119 | 0 |
| 2024 | 334 | 0 | **334** | 120 | 213 | 1 |
| **Total** | **1,065** | **119** | **1,184** | **646 (54.6%)** | **536 (45.3%)** | **2 (0.2%)** |

Top states: `AZ (154)`, `AK (119)`, `FL (111)`, `AR (91)`, `TX (90)`, `OK (71)`, `CA (59)`, `NM (59)`, `OR (39)`, `MT (36)`, `AL (34)`, `LA (33)`, `ID (31)`, `CO (28)`, `WA (26)`.

#### Complete Layer-by-Layer Audit (All 26 Layers; Pixel Stats on 120-Incident Stratified Sample) [VERIFIED]

| Layer | Present (%) | Native Res (m) | Dtype Counts | NoData Values | Sample NaN% | Min | Median | Mean | Max |
| --- | ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `farea` | 1184 (100.0%) | 300×300 | float32: 1184 | nan: 1184 | 0.00% | 0.0 | 0.0 | 0.0972 | 1.0 |
| `fline` | 1184 (100.0%) | 300×300 | float32: 1184 | nan: 1184 | 23.66% | 0.0 | 0.0 | 0.0088 | 1.0 |
| `nfp` | 1184 (100.0%) | 300×300 | float32: 1184 | nan: 1184 | 18.95% | 0.0 | 0.0 | 0.0044 | 1.0 |
| `frp` | 1184 (100.0%) | 300×300 | float32: 1184 | nan: 1184 | 0.00% | 0.0 | 0.0 | 0.3543 | 2040.1726 |
| `d2m` | 1184 (100.0%) | 9000×9000 | float32: 1184 | nan: 1184 | 0.00% | **-6062.21** | 273.8434 | 235.5391 | 299.5016 |
| `sp` | 1184 (100.0%) | 9000×9000 | float32: 1184 | nan: 1184 | 0.00% | **0.0** | 92104.60 | 90568.37 | 102629.15 |
| `t2m` | 1184 (100.0%) | 9000×9000 | float32: 1184 | nan: 1184 | 0.00% | **-6060.89** | 292.4480 | 252.5641 | 313.2930 |
| `tp` | 1184 (100.0%) | 9000×9000 | float32: 1184 | nan: 1184 | 0.00% | **-6175.70** | 0.0 | -32.2306 | 0.0418 |
| `lh` | 1184 (100.0%) | 600×600 | float32: 1184 | nan: 1184 | **27.20%** | 30.0 | 30.0 | 44.1174 | 250.0 |
| `lw` | 1184 (100.0%) | 600×600 | float32: 1184 | nan: 1184 | **27.20%** | 60.0 | 60.0 | 68.9838 | 200.0 |
| `m1` | 1184 (100.0%) | 600×600 | float32: 1184 | nan: 1184 | **27.20%** | 1.7639 | 8.3100 | 8.2277 | 60.0 |
| `m10` | 1184 (100.0%) | 600×600 | float32: 1184 | nan: 1184 | **27.20%** | 2.9545 | 10.7593 | 9.5248 | 55.4194 |
| `m100` | 1184 (100.0%) | 600×600 | float32: 1184 | nan: 1184 | **27.20%** | 3.1509 | 13.4107 | 10.8638 | 32.4087 |
| `wd` | 1183 (99.9%) | 600×600 | float32: 1183 | nan: 1183 | **27.20%** | 0.0 | 197.6156 | 198.4759 | 360.0 |
| `ws` | 1183 (99.9%) | 600×600 | float32: 1183 | nan: 1183 | **27.20%** | 0.0 | 5.1708 | 8.4380 | 41.1210 |
| `cbd` | 1184 (100.0%) | 30×30 | int16: 525, float32: 659 | 32767: 501, 255: 24, nan: 659 | 0.00% | **-10000.0** | 1.0 | 3.0080 | 45.0 |
| `cbh` | 1184 (100.0%) | 30×30 | int16: 525, float32: 659 | 32767: 501, 127: 24, nan: 659 | 0.00% | **-10000.0** | 4.0 | 13.2000 | 100.0 |
| `cc` | 1184 (100.0%) | 30×30 | int16: 525, float32: 659 | 32767: 501, 255: 24, nan: 659 | 0.00% | **-10000.0** | 30.0 | 18.6282 | 95.0 |
| `ch` | 1184 (100.0%) | 30×30 | int16: 525, float32: 659 | 32767: 525, nan: 659 | 0.00% | **-10000.0** | 93.0 | 54.4246 | 510.0 |
| `asp` | 1184 (100.0%) | 30×30 | float32: 1184 | nan: 1184 | **51.48%** | 0.0 | 181.0 | 180.2694 | 359.0 |
| `elev` | 1184 (100.0%) | 30×30 | float32: 1184 | nan: 1184 | 0.07% | 0.0 | 397.5 | 680.5184 | 3639.0 |
| `slpd` | 1184 (100.0%) | 30×30 | float32: 1184 | nan: 1184 | 0.00% | 0.0 | 4.0 | 4.8158 | 70.0 |
| `evt` | 1184 (100.0%) | 30×30 | int16: 501, float32: 683 | 32767: 501, nan: 683 | 0.00% | 4404.0 | 7303.0 | 6719.5936 | 9994.0 |
| `fbfm13` | 1179 (99.6%)* | 30×30 | int16: 501, float32: 678 | 32767: 95, -32768: 406, nan: 678 | 0.00% | 1.0 | 8.0 | 10.9110 | 99.0 |
| `fbfm40` | 1179 (99.6%)* | 30×30 | int16: 501, float32: 678 | 32767: 501, nan: 678 | 0.00% | 91.0 | 144.0 | 131.9416 | 203.0 |
| `roads` | 1065 (89.9%) | 30×30 | float32: 1065 | nan: 1065 | 0.00% | 0.0 | 0.0 | 0.5111 | 23.0 |

\*The 5 missing `fbfm13`/`fbfm40` entries in the audit snapshot used variant names (`220f13_22.tif`, `220f40_22.tif`), which were subsequently fixed in `fireline/data/discovery.py` and verified by unit tests.

- **Direct check — Alaska RTMA `ws.tif`:** `10 / 10` sampled AK incidents had `100% NaN` in band 1; `10 / 10` sampled CONUS incidents had `0% NaN`. All 3 AK incidents in the processed subset also had `wind_speed_ms valid_fraction = 0.0`.
- **Direct check — Flat terrain `asp` NaN:** `FL2528808064020191216` had `slope == 0°` on `100%` of pixels and `asp == NaN` on `100%` of pixels.
- **Spatial bounds mismatch:** `1,183 / 1,184` agree to `p95 = 9.31e-10 m`; `AZ3338011031820240727` has `3,300 m` mismatch (`fire_spread`, `fuel_structure`, `high_res_climate` cover a `2.4 × 3.0 km` sub-box inside the `9 × 9 km` `veg_fm_topo`/`low_res_climate` box).
- **Manifest bbox projection check (`50 m` corner tolerance in `EPSG:5070`):** `923` pass / `261` fail (`AK`: 65 pass / 54 fail; `CONUS`: 858 pass / 207 fail; reflecting high-latitude Conus Albers curvature and 300 m rounding).
- **Unmarked sentinel checks:** `AK5711415852620190818` `t2m = -1464.772` constant across all 312 bands; `AK5974915518020190708` `t2m min = 78.71 K`; `AK6063115043820190605` `t2m min = -7931.62`; `TX2742709732520240511` `cbd min = -10000.0`.
- **Burned vs. unburned pixel covariate medians (30 stratified incidents, `experiments/eda/eda_summary.json`):**
  - `elev` (m): burned `417.0` (n=`3,828`) vs. unburned `306.0` (n=`6,000`)
  - `slpd` (°): burned `7.0` vs. unburned `5.0`
  - `cc` (%): burned `32.0` vs. unburned `18.0`
  - `ws` (mph, CONUS valid only): burned `4.76` (n=`2,704`) vs. unburned `5.19` (n=`4,400`)
  - `m1` (%, CONUS valid only): burned `10.16` vs. unburned `10.11`
  - `t2m` (K, 9 km): burned `289.02` vs. unburned `288.60`

### 4.2 BurnMD Audit Summary (`datasets/BurnMD/BurnMD/`, `1.11 GB`) [VERIFIED]

- **Files & integrity:** `616` shapefiles (`105` state summaries + `511` incident-level), `0` missing `.dbf`/`.shx`/`.cpg`, **`125` missing `.prj`**, **`0` read failures**, **`270` invalid geometries**, `0` empty geometries.
- **CRS counts:** `EPSG:4326`: `395`, `MISSING`: `125`, `EPSG:3857`: `96`.
- **Geometry counts:** `lines` (`152` shps): `76,268` LineString; `points` (`199` shps): `158,170` Point + `16` Polygon; `polygons` (`265` shps): `35,926` Polygon.
- **Parsed date span:** `2018-04-02T00:00:00` to `2022-08-30T07:23:07`.
- **Unique incidents by State × Year (`243` total):**

| State | 2018 | 2019 | 2020 | 2021 | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Arizona | 4 | 9 | 17 | 9 | 39 |
| California | 12 | 7 | 22 | 8 | 49 |
| Colorado | 7 | 1 | 4 | 2 | 14 |
| Idaho | 16 | 6 | 4 | 9 | 35 |
| Montana | 2 | 1 | 4 | 14 | 21 |
| Nevada | 3 | 3 | 11 | 2 | 19 |
| New Mexico | 1 | 2 | 4 | 1 | 8 |
| Oregon | 6 | 2 | 5 | 7 | 20 |
| Utah | 0 | 3 | 5 | 3 | 11 |
| Washington | 0 | 2 | 8 | 12 | 22 |
| Wyoming | 0 | 2 | 2 | 1 | 5 |
| **Total** | **51** | **38** | **86** | **68** | **243** |

- **Top operational `FeatureCat` records:**
  - Lines: `Uncontrolled Fire Edge (32,235)`, `Completed Dozer Line (18,278)`, `Contained Line (6,358)`, `Completed Line (4,395)`, `Completed Hand Line (3,976)`, `Road as Completed Line (2,911)`, `Proposed Dozer Line (827)`, `Aerial Retardant Drop (690)`, `Completed Burnout (348)`, `Air Tanker Retardant (116)`, `Retardant Drop (94)`.
  - Points: `IR Isolated Heat Source (41,337)`, `Drop Point (20,972)`, `Dozer Push (11,737)`, `Helispot (11,093)`, `Hot Spot (8,115)`, `Division Break (8,108)`, `Dip Site (5,500)`, `Water Source (4,786)`, `Staging Area (2,074)`, `Safety Zone (1,518)`.
  - Polygons: `Wildfire Daily Fire Perimeter (32,623)`, `IR Intense Heat (1,513)`, `IR Scattered Heat (1,012)`, `Completed Burnout (176)`, `IR Heat Perimeter (129)`, `Wildfire Final Fire Perimeter (100)`.
- **Operational completeness verdict:** Perimeters & control lines = **Yes**; Retardant/infrastructure = **Partial**; Agent trajectories / fleet sizes / capacities / cooldown histories = **No**.

---

## 5. Methodologies for Preventing Temporal, Spatial and Incident-Level Data Leakage

1. **Incident-level partitioning (`event_id`):** All timestamps and patches of a given wildfire reside strictly in one partition. `verify_no_leakage()` asserts empty pairwise intersections (`train ∩ val = ∅`, `train ∩ test = ∅`, `val ∩ test = ∅`).
2. **Primary chronological holdout:** `train = [2019]`, `val = [2023]`, locked `test = [2024]`, preventing temporal leakage across shared synoptic weather regimes and matching operational forecasting.
3. **Cross-dataset isolation (PyroStack-2019 ↔ BurnMD-2019):** Detected **`37` overlap matches** (`34` `state_year_name` + `3` `spatial_bbox_overlap_2019`: AZ *Castle* ↔ *MOQUITCH RX 2019*, CA *Red_Bank* ↔ *RANCH*, CA *Saddle_Ridge* ↔ *SADDLERIDGE* `CA3432611848120191010`). Verified **`burnmd_overlap_in_val_or_test = 0`** in the chronological split.
4. **Secondary geographic macro-region holdout:** Holds out entire US macro-regions (`val = pacific_nw`, `test = southwest + great_basin`) to detect spatial overfitting and assess transfer to unseen organizer regions.
5. **No future-boundary window leakage:** `PyroStackAdapter` uses `window_anchor_strategy = "initial_ignition"`, centering the `64 × 64` grid strictly on the centroid of `farea` **band 1** (earliest observation) — never on the final accumulated burn perimeter. Any other strategy string raises `SchemaValidationError`.
6. **Origin segregation:** Historical observations (`historical/`) and future simulated rollouts (`simulated/`) cannot mix silently.

#### Verified Split Counts (`reports/split_manifest.json` & `reports/split_assignments.csv`) [VERIFIED]

| Split Strategy | Partition | Eligible (`≥2` FEDS) | `conus_weather_ready` | Excluded (`<2` FEDS) | BurnMD-2019 Overlaps |
| --- | --- | ---: | ---: | ---: | ---: |
| **Chronological** | `train` (2019) | 379 (284 CONUS, 95 AK) | **284** | — | 37 (flagged) |
| **Chronological** | `val` (2023) | 286 (263 CONUS, 23 AK) | **263** | — | **0** |
| **Chronological** | `test` (2024, locked) | 204 (204 CONUS, 0 AK) | **203**\* | — | **0** |
| **Chronological** | `excluded` | — | — | 315 | 0 |
| **Geographic** | `train` (AK/CA/NR/RSW/PS/East) | 581 | **462** | — | — |
| **Geographic** | `val` (`pacific_nw`) | 59 | **59** | — | — |
| **Geographic** | `test` (`southwest`+`great_basin`) | 229 | **229** | — | — |

\*The 1 excluded 2024 CONUS test incident is `NY4117507430420241108` (missing `wd`/`ws`).  
**2024 Test Set Incident-Type Mix (`conus_weather_ready`):** `train`: 269 Wildfire / 110 Prescribed; `val`: 200 Wildfire / 86 Prescribed; `test`: 105 Wildfire / 99 Prescribed (note: total eligible `test` includes `99 / 204 = 48.5%` prescribed fires).

---

## 6. Complete Experimental Results and Evaluation Metrics

> **Scope note:** No predictive ML model training or wildfire propagation simulation benchmarks were executed in Phase 1. All results below are **data engineering, audit, and preprocessing validation outputs** [VERIFIED].

### 6.1 Representative Canonical Preprocessing Subset (`24 / 24` Succeeded, `38 s`, `499.87 MB` NPZ, `617.9 KB` JSON) [VERIFIED]

Summary: `min = 0.14 MB`, `median = 9.77 MB`, `max = 126.71 MB` (`CA4185912384020230815`, 984 hourly bands). Years: `2019` (8), `2023` (8), `2024` (8). Regions: `CONUS` (21), `AK` (3).

| Event ID | Year | State | Region | `T_weather` | `T_fire` | Final Burned px (64×64) | Min Static Valid Frac | NPZ (MB) |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `AR3584609352320190422` | 2019 | AR | CONUS | 96 | 3 | 99 | 0.960 | 7.58 |
| `FL2528808064020191216` | 2019 | FL | CONUS | 120 | 5 | 387 | 0.000\* | 5.71 |
| `NM3620010559520190902` | 2019 | NM | CONUS | 432 | 32 | 666 | 0.969 | 34.64 |
| `UT3828311251320190618` | 2019 | UT | CONUS | 360 | 25 | 990 | 0.981 | 30.45 |
| `OR4359512099520190923` | 2019 | OR | CONUS | 312 | 21 | 864 | 0.428 | 18.41 |
| `AK6540814259720190626` | 2019 | AK | AK | 648 | 50 | 1152 | 0.471 | 0.43 |
| `CA3433711905320191031` | 2019 | CA | CONUS | 72 | 2 | 2970 | 0.794 | 4.16 |
| `AK6657114321520190709` | 2019 | AK | AK | 840 | 66 | 3529 | 0.287 | 29.35 |
| `TN3514008438820230311` | 2023 | TN | CONUS | 96 | 3 | 36 | 0.861 | 6.67 |
| `NM3393210761320230526` | 2023 | NM | CONUS | 168 | 9 | 513 | 0.930 | 13.49 |
| `TN3514908444920230329` | 2023 | TN | CONUS | 96 | 3 | 729 | 0.986 | 7.01 |
| `CO3872010707620230726` | 2023 | CO | CONUS | 672 | 52 | 963 | 0.969 | 55.34 |
| `AK6636914261120230803` | 2023 | AK | AK | 216 | 14 | 1296 | 0.320 | 0.14 |
| `MT4836711395520230730` | 2023 | MT | CONUS | 552 | 41 | 1752 | 0.938 | 37.09 |
| `MT4714211396720230724` | 2023 | MT | CONUS | 672 | 52 | 2446 | 0.958 | 52.92 |
| `CA4185912384020230815` | 2023 | CA | CONUS | 984 | 77 | 4096 | 0.991 | 126.71 |
| `WY4454010604020240803` | 2024 | WY | CONUS | 72 | 2 | 72 | 0.867 | 3.74 |
| `FL2771108196420240220` | 2024 | FL | CONUS | 72 | 2 | 360 | 0.097\* | 3.78 |
| `AR3544209278820240319` | 2024 | AR | CONUS | 96 | 3 | 504 | 0.830 | 7.78 |
| `OK3496809511920240225` | 2024 | OK | CONUS | 264 | 17 | 459 | 0.826 | 12.68 |
| `AR3443809385620240219` | 2024 | AR | CONUS | 216 | 13 | 1017 | 0.954 | 11.75 |
| `AR3569309287620240328` | 2024 | AR | CONUS | 96 | 3 | 1602 | 0.938 | 7.39 |
| `AZ3382111178820240518` | 2024 | AZ | CONUS | 96 | 3 | 1653 | 0.822 | 7.14 |
| `TX3584810143320240226` | 2024 | TX | CONUS | 192 | 11 | 1293 | 0.409 | 15.49 |

\*Flat Florida terrain (`slope == 0°`) yields legitimate `NaN` in `aspect_deg`.

Spot-checked physical ranges inside processed `.npz` tensors [VERIFIED]:
- `CA3433711905320191031` (Maria Fire, Santa Ana winds): `ws = (0.03, 16.26 m/s)`, `temp = (8.06, 26.63 °C)`, `ws valid_frac = 1.000`.
- `TX3584810143320240226`: `ws = (0.01, 12.46 m/s)`, `temp = (-2.62, 26.17 °C)`, `ws valid_frac = 1.000`.
- `AK6636914261120230803`: `ws valid_frac = 0.000`, physical guardrail masked `884,736` corrupt `temperature_c` and `884,736` corrupt `dewpoint_c` cells (100% of `216 × 64 × 64`).

---

## 7. Baseline Comparisons and Ablation Studies

Not applicable to Phase 1 (modeling, propagation simulation, and containment baselines begin in Phase 2).  
**Engineering optimization comparison recorded [VERIFIED]:**
- Fixing Windows `PROJ_LIB` mismatch reduced PyroStack `rasterio.open` latency from ~`1.1–2.2 s/incident` to ~`0.042 s/incident` (**>20× speedup**; full 1,184-incident + 616-shapefile audit completed in **2 min 07 s**).
- Switching `_reproject_layer_to_grid` from per-band Python `reproject()` loops to chunked multi-band `reproject()` (chunk=`64`) reduced 24-incident preprocessing from `>60 s` for just 7 incidents (stalled on incident #8) to **38 s for all 24 incidents**.

---

## 8. Test Coverage, Test Results and Failure Cases

Command: `pytest -v` (Python `3.11.9`, pytest `9.0.2`, Windows) — **`9 passed in 0.76 s`** [VERIFIED]:

| Test File | Test Case | Status |
| --- | --- | --- |
| `tests/test_discovery.py` | `test_ignored_macos_metadata` | PASS |
| `tests/test_discovery.py` | `test_veg_fm_topo_layer_matching` (19 filename variants incl. `220f13_22.tif`, `ak_220f40_22.tif`, `240evt.tif`) | PASS |
| `tests/test_schema_and_adapters.py` | `test_unit_conversions` (7 conversions) | PASS |
| `tests/test_schema_and_adapters.py` | `test_feature_registry_loads` | PASS |
| `tests/test_schema_and_adapters.py` | `test_schema_rejects_nan_inside_valid_mask` | PASS |
| `tests/test_schema_and_adapters.py` | `test_generic_adapter_fails_on_missing_required_fields` [SIMULATED] | PASS |
| `tests/test_schema_and_adapters.py` | `test_generic_adapter_ingests_valid_synthetic_bundle` [SIMULATED] | PASS |
| `tests/test_splits.py` | `test_chronological_and_geographic_splits_disjoint` [SIMULATED] | PASS |
| `tests/test_splits.py` | `test_verify_no_leakage_catches_overlap` [SIMULATED] | PASS |

**Initial failure caught & fixed during Phase 1:** First run failed 2/9 tests (`test_generic_adapter_*`) with `CRSError: proj.db contains DATABASE.LAYOUT.VERSION.MINOR = 4 whereas a number >= 5 is expected`. Resolved by `configure_proj_env()`.  
**Coverage gaps for Phase 2:** Add direct integration test exercising `PyroStackAdapter.load_sample()` on a real fixture cube, a test for `GenericGeoAdapter` with CRS reprojection (`EPSG:4326` → `EPSG:5070`) + band-count mismatch error, and a test verifying `_apply_physical_bounds_mask`.

---

## 9. Computational Performance, GPU, CPU, RAM and Storage Usage

| Resource | Measured Value [VERIFIED] |
| --- | --- |
| OS | `Windows-10-10.0.26300-SP0` |
| CPU | 16 logical cores |
| RAM | `16.87 GB` total (`4.92 GB` available at snapshot time) |
| GPU | `NVIDIA GeForce RTX 4050 Laptop GPU`, `6,439 MB` VRAM, Compute Capability `8.9`, CUDA available (`torch 2.5.1+cu121`) |
| Disk `C:\` | `301.1 GB` total, `260.2 GB` used, `40.9 GB` free |
| Disk `D:\` | `209.4 GB` total, `171.7 GB` used, `37.7 GB` free |
| Raw Datasets | PyroStack `11.44 GB` (`30,672` TIFs) + BurnMD `1.11 GB` (`616` SHPs) = **`12.55 GB`** |
| Processed Subset | `24` `.npz` files = **`499.87 MB`** (`20.8 MB/inc` mean) + `24` `.json` sidecars = `617.9 KB` |
| Audit Wall Time | **`127 s`** (`1,184` PyroStack incs + `616` BurnMD shps, 8 threads) |
| EDA Wall Time | **`~4 s`** (6 PNG figures + JSON summary) |
| Preprocessing Wall Time | **`38 s`** (24 stratified incidents, single process, chunked multi-band reproject) |
| Test Suite Wall Time | **`0.76 s`** (`9/9` passed) |

**Storage scaling projection [ASSUMPTION]:** At `20.8 MB/inc` mean, naively writing full `64 × 64` upsampled float32 hourly weather arrays for `750` `conus_weather_ready` incidents would require ~`15.6 GB`. Storing `600 m` / `9 km` weather at native grid resolution (or `float16`) reduces this by >90%.

---

## 10. Important Source Code Excerpts

### 10.1 Windows `PROJ_LIB` Fix (`fireline/core/config.py`)

```python
def configure_proj_env() -> str | None:
    try:
        import rasterio
        proj_dir = Path(rasterio.__file__).resolve().parent / "proj_data"
        if proj_dir.is_dir() and (proj_dir / "proj.db").is_file():
            proj_str = str(proj_dir)
            os.environ["PROJ_DATA"] = proj_str
            os.environ["PROJ_LIB"] = proj_str
            return proj_str
    except ImportError:
        return None
    return None
```

### 10.2 Physical Range Sentinel Masking (`fireline/data/adapters/pyrostack.py`)

```python
def _apply_physical_bounds_mask(
    arr: np.ndarray, valid_mask: np.ndarray,
    valid_min: float | None, valid_max: float | None,
) -> tuple[np.ndarray, np.ndarray, int]:
    out_of_range = np.zeros_like(valid_mask, dtype=bool)
    if valid_min is not None:
        out_of_range |= valid_mask & (arr < np.float32(valid_min))
    if valid_max is not None:
        out_of_range |= valid_mask & (arr > np.float32(valid_max))
    n_masked = int(out_of_range.sum())
    if n_masked > 0:
        arr = arr.copy(); valid_mask = valid_mask.copy()
        arr[out_of_range] = np.nan; valid_mask[out_of_range] = False
    return arr, valid_mask, n_masked
```

### 10.3 Leakage-Safe Disjointness Guard (`fireline/data/splits.py`)

```python
def verify_no_leakage(df: pd.DataFrame, split_col: str) -> dict[str, Any]:
    train_ids = set(df.loc[df[split_col] == "train", "event_id"])
    val_ids = set(df.loc[df[split_col] == "val", "event_id"])
    test_ids = set(df.loc[df[split_col] == "test", "event_id"])
    tv, tt, vt = train_ids & val_ids, train_ids & test_ids, val_ids & test_ids
    if tv or tt or vt:
        raise ValueError(
            f"Data leakage detected in '{split_col}': "
            f"train∩val={len(tv)}, train∩test={len(tt)}, val∩test={len(vt)}"
        )
    return {"disjoint_incidents": True, "train_count": len(train_ids),
            "val_count": len(val_ids), "test_count": len(test_ids),
            "excluded_count": int((df[split_col] == "excluded").sum())}
```

---

## 11. Identified Issues, Fixes and Remaining Limitations

| Issue | Resolution / Status |
| --- | --- |
| Windows `PROJ_LIB` minor v4 vs. GDAL v5 mismatch | **Fixed** (`configure_proj_env()`). |
| Variant `veg_fm_topo` names (`220f13_22.tif`, `240evt.tif`, etc.) | **Fixed** regex in `discovery.py` + unit-tested. *(Re-running full audit updates 5 rows from `24→26` layers.)* |
| Unmarked `-10000` LANDFIRE & `-6000` ERA5 sentinels | **Fixed** via `_apply_physical_bounds_mask()` in `PyroStackAdapter`. |
| Slow band-by-band reprojection on long fires | **Fixed** via chunked multi-band `reproject()`. |
| Alaska RTMA `100% NaN` & missing `roads` (119/119) | **Open dataset limitation**; mitigated by `conus_weather_ready` flag (`750` incidents). |
| `NY4117507430420241108` missing `wd`/`ws` | **Open dataset limitation**; excluded from `conus_weather_ready` and raises `SchemaValidationError`. |
| `AZ3338011031820240727` `3.3 km` sub-box mismatch | **Mitigated** via common-grid reprojection + `valid_mask=False`. |
| BurnMD `125` missing `.prj` & `270` invalid geometries | **Open dataset limitation**; raw files preserved; future adapter must require CRS and run `make_valid()`. |
| Duplicate block in unstaged `.gitignore` (open editor buffer) | **Uncommitted**; clean up in editor before next commit. |
| No standalone `LICENSE` files inside `datasets/` | **Unresolved**; confirm upstream terms before redistribution. |

---

## 12. Assumptions, Scientific Uncertainties and Unverified Claims

- **[UNVERIFIED UPSTREAM CLAIM]:** Exact license/redistribution rights for PyroStack and BurnMD (no bundled `LICENSE` file locally; provenance cited in PyroStack `Dataset_README.md`).
- **[ASSUMPTION]:** `Event_ID` first two characters reliably encode US state postal code (consistent across inspected records and `manifest.csv` coordinates).
- **[ASSUMPTION]:** Exact reason why `AK` RTMA `high_res_climate` is `100% NaN` is presumed to be CONUS-only RTMA coverage in the upstream CloudFire export (not externally verified).
- **[SCIENTIFIC UNCERTAINTY]:** Prescribed fires (`45.3%` of local PyroStack; `63.8%` of `2024`) exhibit human-controlled ignitions and suppression that confound pure physics-driven spread calibration.
- **[SCIENTIFIC UNCERTAINTY]:** Native 12-hour FEDS perimeters omit sub-daily spotting, suppression intervention timing, and night/day fire-line behavior required for 10-minute validation.

---

## 13. Repository Structure and Files Created / Modified

**Created:** `.env.example`, `pyproject.toml`, `README.md`, `configs/{default.yaml,feature_registry.yaml}`, `configs/adapters/{pyrostack.yaml,organizer_template.yaml}`, `fireline/{__init__,core/*,data/*,prevent/__init__,react/__init__,contain/__init__,evaluation/__init__}.py`, `scripts/run_audit.py`, `tests/{test_discovery,test_schema_and_adapters,test_splits}.py`, `docs/{canonical_schema,hidden_dataset_ingestion,dataset_card_pyrostack,dataset_card_burnmd}.md`, `reports/{dataset_inventory.json,pyrostack_audit.json,pyrostack_inventory.csv,burnmd_audit.json,burnmd_inventory.csv,split_manifest.json,split_assignments.csv,data_quality_report.md,phase1_engineering_report.md}`, `reports/phase_1/PHASE_1_CONSOLIDATED_REPORT.md`, `experiments/eda/{eda_summary.json,01..06*.png}`, and `.gitkeep` placeholders in `backend/`, `frontend/`, `artifacts/{processed,models,benchmarks}/`, `experiments/{prevent,react,contain}/`.  
**Modified:** `.gitignore` (expanded from 1 line `datasets/` to full Python/artifact/secret exclusions).  
**Removed:** None. **Raw `datasets/`:** Untouched (gitignored).

---

## 14. Git Commit History for Phase 1

| Hash | Date (IST) | Commit Message | Files / Diff |
| --- | --- | --- | --- |
| `572f6e4` | 2026-12-21 10:29 | `chore: establish project structure and repository configuration` | 20 files (+71/-1) |
| `9c0e34a` | 2026-12-21 10:29 | `chore: configure Python dependencies and core configuration` | 5 files (+276) |
| `a5c5fa4` | 2026-12-21 10:39 | `feat(data): implement discovery and full PyroStack/BurnMD audits` | 11 files (+4537) |
| `f50ba04` | 2026-12-21 10:39 | `feat(data): define canonical schema, feature registry, and dataset adapters` | 11 files (+1720) |
| `ce72613` | 2026-12-21 10:43 | `feat(data): implement preprocessing, EDA, splits, and CLI` | 14 files (+2394/-19) |
| `51eab7c` | 2026-12-21 10:43 | `test(data): validate discovery, schema, adapters, and leakage-safe splits` | 3 files (+219) |
| `6f43ef8` | 2026-12-21 10:43 | `docs: finalize dataset cards, quality report, and phase one report` | 5 files (+383) |

*(Followed by this report commit + minor `34+3` wording alignment across docs.)*

---

## 15. Official Problem Statement Requirement Compliance

| Requirement | Status | Evidence |
| --- | --- | --- |
| Grid `64 × 64`, `100 m`, `10 min`, `40.96 km²` | Compliant | `constants.py`, `default.yaml`, verified across 24 `.npz` samples. |
| Offline-capable core functionality | Compliant | Zero network/cloud API calls in `fireline/core/` or `fireline/data/`. |
| Compatibility with unseen organizer dataset | Compliant | `GenericGeoAdapter` + `organizer_template.yaml` + fail-fast `SchemaValidationError`. |
| Scientific integrity (no fake 10-min GT, no leakage) | Compliant | Native timestamps/resolutions preserved; `initial_ignition` anchoring; disjoint splits. |
| Raw dataset preservation | Compliant | Read-only access; excluded from Git via `.gitignore`. |
| Phase 1 scope boundaries | Compliant | No FastAPI, no frontend, no model training, no simulator, no MARL yet. |

---

## 16. Recommended Next Steps and Phase 2 Readiness

**Readiness Verdict: READY FOR PHASE 2** (data pipeline, schema, splits, and GPU runtime verified; remaining dataset defects explicitly masked/flagged).

1. **Compact full-CONUS preprocessing (`750` `conus_weather_ready` incidents):** Store `600 m` / `9 km` weather at native grid resolution (or `float16`) and resample on-the-fly to stay under `<1 GB` disk.
2. **`REACT` physics baseline:** Implement vectorized PyTorch/NumPy Rothermel-inspired spread engine (`64 × 64`, `100 m`, `10 min`) with intervention channels (firebreak, water, retardant), evaluated against native **12-hour** FEDS increments (Wildfire vs. Prescribed stratified).
3. **`REACT` predictive AI & `PREVENT` susceptibility:** Train compact AMP GPU models on the RTX 4050 using IoU / Dice / CSI / PR-AUC / Brier calibration metrics (accounting for severe class imbalance).
4. **`CONTAIN` multi-agent environment:** Constrained agents (engines, hand crews, dozers, aircraft) with travel time, capacities, and cooldowns; benchmark heuristic vs. adaptive planners, referencing BurnMD control-line statistics for qualitative realism.
5. **Re-run `scripts/run_audit.py` once** to capture the updated `discovery.py` regex (expected `1,064 / 1,184` complete across all 26 layers; 1,065 CONUS minus `NY4117507430420241108` missing `wd`/`ws`) and add real-cube integration tests.

---

## Additional Verification Evidence Required

To independently verify visual quality, full incident-level tables, and serialized arrays beyond this self-contained report:
1. **EDA Figures (`experiments/eda/`):** `01_temporal_spatial_coverage.png`, `02_size_duration_class_imbalance.png`, `03_layer_completeness_missingness.png`, `04_representative_fire_progression.png`, `05_environmental_rasters_and_spread.png`, `06_terrain_fuel_weather_relationships.png`.
2. **Full Per-Incident & Per-Shapefile Manifests:** `reports/pyrostack_inventory.csv` (1,184 rows), `reports/burnmd_inventory.csv` (616 rows), `reports/split_assignments.csv` (1,184 rows), `artifacts/processed/processed_subset_manifest.csv` (24 rows).
3. **Processed Binary Samples (local, gitignored):** `artifacts/processed/historical/*.npz` and `*.json` (24 pairs, `499.87 MB`).
4. **Full Source Code:** `fireline/data/adapters/pyrostack.py`, `fireline/data/adapters/generic.py`, `fireline/data/schema.py`, `configs/feature_registry.yaml`.
5. **Upstream Licensing Verification:** Official license documents for PyroStack and BurnMD (not bundled inside `datasets/`).
