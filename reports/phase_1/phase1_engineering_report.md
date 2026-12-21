# FIRELINE Phase 1 Engineering Report

**Project:** FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence (Ooty Hacks 2026)  
**Phase:** Phase 1 — Foundation, Dataset Audit, EDA, Canonical Schema & Preprocessing  
**Date:** 2026-12-21  
**Repository:** `D:\ooty-hacks` (Git initialized; clean Conventional Commit history)

---

## 1. Executive Summary

Phase 1 established a reproducible, scientifically rigorous, offline-capable data foundation for `PREVENT`, `REACT`, and `CONTAIN`, with **no production model training, no simulator implementation, no FastAPI server, and no frontend built yet** (per scope).

All **1,184 PyroStack incidents** (`30,672` GeoTIFFs, `11.44 GB`) and **616 BurnMD shapefiles** (`243` unique incidents, `1.11 GB`) were audited read-only with **0 corrupt PyroStack files** and **0 BurnMD read failures**. Six scientific EDA visualisations were produced and visually inspected, a versioned canonical schema (`v1.0.0`) and YAML-driven hidden-dataset adapter layer were implemented, leakage-safe chronological and geographic splits were finalized, and a **24/24 representative subset** of canonical `64 × 64 @ 100 m` samples was generated and verified.

---

## 2. Verified Findings vs. Assumptions vs. Limitations

### 2.1 Verified Findings (Measured Directly on Disk)

1. **Environment & Hardware:**
   - GPU: **NVIDIA GeForce RTX 4050 Laptop GPU** (`6,141 MiB` VRAM, driver `621.47`).
   - Disk free: `C:` `30.5 GB`, `D:` `32.4 GB`.
   - Python interpreters found: Python 3.14 (Miniconda base, no geospatial/CUDA), Python 3.12 (dev tools, no geospatial/CUDA), and **Python 3.11.9**, which already hosts **CUDA-verified `torch 2.5.1+cu121`**, `rasterio 1.4.4`, `geopandas 1.1.2`, `pyproj 3.7.2`, `shapely 2.1.2`, `pyarrow 20.0.0`, `numpy 2.4.4`, `pandas 3.0.1`, `scipy 1.17.0`, `scikit-learn 1.8.0`, `matplotlib 3.10.8`, `pytest 9.0.2`.
   - Windows `PROJ_LIB` mismatch detected and resolved programmatically via `configure_proj_env()`.
2. **PyroStack (`datasets/PyroStack/`, 11.44 GB):**
   - `1,184` local incidents: `2019` (**501**), `2023` (**349**), `2024` (**334**); `1,065` CONUS, `119` Alaska.
   - Incident types: `646` Wildfire, `536` Prescribed Fire, `2` Unknown.
   - Full `manifest.csv`: `6,994` rows (`2012–2024`), `0` duplicate `Event_ID`s.
   - `1,060 / 1,184` complete across all **26** expected layers (`4 fire + 4 low_res + 7 high_res + 4 fuel + 7 veg`).
   - `1,184 / 1,184` temporally aligned with `fire_times.csv`, monotonic timestamps, `0` gaps > 1 h, `EPSG:5070` CRS.
   - `315 / 1,184` incidents have `< 2` FEDS 12-hour steps.
   - **Critical defect:** Alaska `high_res_climate` (RTMA) is `100% NaN` (verified 10/10 AK vs. 0/10 CONUS), and Alaska lacks `roads` (119/119).
   - **Critical defect:** `low_res_climate` (ERA5-Land 9 km) contains corrupted sentinel values (`t2m = -1464.77` to `-7931.62`, `d2m = -6062.21`, `tp = -6175.70`, `sp = 0.0`); `fuel_structure` mixes `int16`/`float32` and contains unmarked `-10000.0` sentinels.
   - Global `farea` positive rate = **`15.13%`**; stratified sample `fline = 0.88%`, `nfp = 0.44%`, nonzero `frp = 0.36%`.
   - `asp` NaN fraction (`51.48%`) corresponds to flat terrain (`slope == 0°`).
3. **BurnMD (`datasets/BurnMD/BurnMD/`, 1.11 GB):**
   - `616` shapefiles (`105` state summaries, `511` incident-level), `243` unique incidents (`2018`: 51, `2019`: 38, `2020`: 86, `2021`: 68) across 11 western US states.
   - Contains daily/final perimeters (`32,623` daily), completed dozer lines (`18,278`), hand lines (`3,976`), roads as line (`2,911`), contained lines (`6,358`), retardant drops (`900`), helispots (`11,093`), dip sites (`5,500`), and water sources (`4,786`).
   - **Does NOT contain** continuous agent trajectories, fleet counts, capacities, or cooldown histories.
   - **Defects:** `125` missing `.prj` files, `270` invalid geometries, `16` Polygons inside `points` shapefiles.
4. **Cross-Dataset Overlap:**
   - **37** PyroStack-2019 ↔ BurnMD-2019 overlap matches detected (**34** exact state+year+name + **3** spatial bbox: AZ *Castle* ↔ *MOQUITCH RX 2019*, CA *Red_Bank* ↔ *RANCH*, CA *Saddle_Ridge* ↔ *SADDLERIDGE* `CA3432611848120191010`).
5. **Representative Preprocessing Validation (`artifacts/processed/historical/`):**
   - **24 / 24** incidents (`8` each from `2019`, `2023`, `2024`; `21` CONUS, `3` AK) preprocessed in **38 s** after vectorizing multi-band GDAL reprojection.
   - Total compressed size: **`499.87 MB`** (~`20.8 MB/incident`).
   - Physical-range guardrail successfully masked `884,736` corrupt `temperature_c` and `884,736` corrupt `dewpoint_c` cells on `AK6636914261120230803`.
   - Window anchoring strictly used `earliest_feds_band1_centroid` (zero future-boundary leakage).
6. **Dataset Partitioning (`reports/split_manifest.json`):**
   - Primary chronological split (`train=2019`, `val=2023`, locked `test=2024`):
     - Eligible (`>=2` FEDS steps): `train=379`, `val=286`, `test=204`, `excluded=315`.
     - **`conus_weather_ready`** (recommended for `REACT`): `train=284`, `val=263`, `test=203` (`750` total; `0` BurnMD overlaps in `val`/`test`).
   - Secondary geographic macro-region split (`val=pacific_nw`, `test=southwest+great_basin`):
     - Eligible: `train=581`, `val=59`, `test=229` (`conus_weather_ready`: `462` / `59` / `229`).
   - Disjointness verified programmatically (`verify_no_leakage`).
7. **Automated Tests:** **`9 / 9 passed`** in `0.80 s` (`tests/test_discovery.py`, `tests/test_schema_and_adapters.py`, `tests/test_splits.py`).

### 2.2 Explicit Assumptions & Design Decisions

- Reused Python 3.11 for execution to avoid duplicating a multi-GB CUDA PyTorch install on a `30 GB`-free disk; `pyproject.toml` pins `requires-python = ">=3.11,<3.14"` and exact versions verified in the working environment.
- Treated `PyroStack` `EVENT_ID` prefix as US state abbreviation (verified consistent with `manifest.csv` coordinates).
- Used `initial_ignition` (earliest FEDS band-1 centroid) as window center so future perimeters never leak into patch extraction.

### 2.3 Limitations & Unresolved Issues

- **No standalone `LICENSE` files** are present inside `datasets/PyroStack/` or `datasets/BurnMD/`. Confirm upstream licensing before any redistribution or public demo hosting.
- **No 10-minute historical ground truth:** FEDS fire masks are 12-hourly; weather is hourly. Model validation must evaluate against native 12-hour observed increments (or clearly separated simulated rollouts).
- **Disk scaling bottleneck for full-dataset preprocessing:** Saving upsampled 64×64×T float32 weather arrays for all 750+ CONUS incidents would consume **~16–18 GB**. Before scaling full preprocessing in Phase 2, store coarse climate layers (600 m and 9 km) at native grid size or use float16/Zarr compression.
- **2024 test distribution shift:** Zero Alaska fires, only 2 California fires, and `48.5%` prescribed fires inside the eligible 2024 test set.

---

## 3. Key Deliverables Index

| Deliverable | Path |
| --- | --- |
| Dataset inventory manifest | [`reports/dataset_inventory.json`](dataset_inventory.json) |
| PyroStack audit & inventory | [`reports/pyrostack_audit.json`](pyrostack_audit.json), [`reports/pyrostack_inventory.csv`](pyrostack_inventory.csv) |
| BurnMD audit & inventory | [`reports/burnmd_audit.json`](burnmd_audit.json), [`reports/burnmd_inventory.csv`](burnmd_inventory.csv) |
| Data quality report | [`reports/data_quality_report.md`](data_quality_report.md) |
| EDA summary & 6 figures | [`experiments/eda/eda_summary.json`](../experiments/eda/eda_summary.json), `experiments/eda/*.png` |
| Feature registry | [`configs/feature_registry.yaml`](../configs/feature_registry.yaml) |
| Canonical schema & docs | [`fireline/data/schema.py`](../fireline/data/schema.py), [`docs/canonical_schema.md`](../docs/canonical_schema.md) |
| Hidden dataset adapter & guide | [`fireline/data/adapters/generic.py`](../fireline/data/adapters/generic.py), [`docs/hidden_dataset_ingestion.md`](../docs/hidden_dataset_ingestion.md) |
| Dataset split manifest | [`reports/split_manifest.json`](split_manifest.json), [`reports/split_assignments.csv`](split_assignments.csv) |
| Representative processed subset | `artifacts/processed/historical/` (`24` `.npz` + `.json`), [`processed_subset_manifest.csv`](../artifacts/processed/processed_subset_manifest.csv) |
| Dataset cards | [`docs/dataset_card_pyrostack.md`](../docs/dataset_card_pyrostack.md), [`docs/dataset_card_burnmd.md`](../docs/dataset_card_burnmd.md) |
| Automated tests | `tests/` (`9/9` passed) |

---

## 4. Recommendations for Physics Simulation & Predictive AI

1. **Train/calibrate `REACT` on the `750` `conus_weather_ready` incidents**, evaluating Wildfires vs. Prescribed Fires separately and reporting both chronological (`2024`) and geographic (`SW+GB`) holdouts.
2. **Use `Rothermel`-inspired physics baseline first** (on `64 × 64 @ 100 m, Δt = 10 min`) driven by slope, aspect (`sin`/`cos`), Scott & Burgan `fbfm40` fuel class lookup parameters, wind speed/direction vector, and dead/live fuel moisture — then evaluate against observed **12-hour** (`72`-step) FEDS increments (never claiming 10-minute ground truth).
3. **Train a compact GPU residual/spread AI model** (PyTorch on RTX 4050 6 GB VRAM) using mixed precision (`AMP`), class-balanced focal/Dice loss, and explicit validity masks — predicting Δ-burn or 12-hour spread probability over physics prior features.
4. **Compact storage before full-dataset preprocessing:** Store `high_res_climate` (600 m) and `low_res_climate` (9 km) at native grid resolution (or `float16`) and resample on-the-fly during training/simulation to save >90% disk space and preserve resolution honesty.
5. **Ground `CONTAIN` realistically:** Use BurnMD's historical dozer/hand/road/retardant lines for qualitative containment-placement realism checks (especially on overlapping 2019 fires like *Maria*, *Walker*, *Castle*), while clearly documenting that fleet sizes, capacities, and cooldowns are parameterized operational simulation constraints.

---

## 5. Proposed Phase 2 Plan (Checkpoint)

1. **Storage-efficient full CONUS preprocessing** (`750` incidents) with native-resolution weather sidecars.
2. **`REACT` physics core:** Vectorized PyTorch/NumPy cellular + Rothermel-inspired spread engine (`64 × 64`, `100 m`, `10 min`, explicit intervention channels for firebreaks/retardant/water).
3. **`REACT` calibration & predictive AI:** Physics parameter calibration + lightweight U-Net/ConvGRU hybrid evaluated against 12-hour persistence and pure-physics baselines (IoU, Dice, CSI, PR-AUC, Brier).
4. **`PREVENT` baseline:** Susceptibility/ignition probability model (static terrain + fuel + climatology; XGBoost/LightGBM/MLP or compact CNN) with SHAP/feature attribution and calibration plots.
5. **`CONTAIN` multi-agent simulator:** Constrained firefighting agents (engines/crews/aircraft with travel speed, capacity, cooldown, line-construction rate) + heuristic baseline vs. adaptive optimization/RL planner, benchmarked offline.
6. **Phase 3 (Integration):** FastAPI backend (`backend/`) + interactive frontend (`frontend/`) wired strictly to the canonical schema and `GenericGeoAdapter` for unseen organizer test cases.
