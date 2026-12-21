# Dataset Card — PyroStack (Local Subset)

## Overview

- **Local location:** `datasets/PyroStack/` (unmodified, excluded from Git)
- **Full published catalog (`manifest.csv`):** 6,994 US fire incidents (2012–2024; 4,495 Wildfire, 2,414 Prescribed Fire, 85 Unknown)
- **Locally available incidents:** **1,184** incidents (`11.44 GB`, `30,672` GeoTIFFs, `0` corrupt files)
  - `fires_2019`: **501** incidents
  - `fires_2023`: **349** incidents
  - `fires_2024`: **334** incidents
- **Geographic coverage:** **1,065 CONUS**, **119 Alaska** (top states: AZ 154, AK 119, FL 111, AR 91, TX 90, OK 71, CA 59, NM 59)
- **Incident types (local subset):** **646 Wildfire**, **536 Prescribed Fire**, **2 Unknown**

## Provenance & Licensing

Documented in local `Dataset_README.md`:
- `fire_spread`: FEDS algorithm (Chen et al., 2022) on MTBS data (Chen et al., 2026) — 300 m, 12-hour.
- `low_res_climate`: ERA5-Land (Muñoz Sabater et al., 2021) — 9,000 m, 1-hour.
- `high_res_climate`: RTMA via CloudFire Inc. Worldgen Server — 600 m, 1-hour.
- `fuel_structure`: LANDFIRE canopy structure via CloudFire Inc. Worldgen Server — 30 m, static.
- `veg_fm_topo`: LANDFIRE vegetation, fuel model, roads, and topography (Ryan & Opperman, 2013) — 30 m, static.
- **License file check:** No standalone `LICENSE` file is bundled inside `datasets/PyroStack/`; verify upstream dataset license terms before any redistribution.

## Verified Data Characteristics

- **CRS:** All 1,184 incidents decode as `EPSG:5070` (NAD83 / Conus Albers) once GDAL uses its bundled PROJ database (`proj_data`). *(Note: a system-wide `PROJ_LIB` pointing to an older PROJ v4 `proj.db` causes GDAL 3.10.3 to misreport these files as `LOCAL_CS`.)*
- **Temporal alignment:** **1,184 / 1,184** incidents align cleanly with `fire_times.csv`, with monotonic timestamps and **0 gaps > 1 hour**.
- **Duration:** min 71 h, median 119 h, p75 269 h, p95 811 h, max 2,207 h.
- **FEDS 12-hour steps:** min 1, median 5, p95 62.7, max 180. **315 incidents have `< 2` FEDS steps** (excluded from dynamic spread prediction splits; still usable for static susceptibility).
- **Layer completeness:** **1,060 / 1,184** incidents have all **26** expected layers (4 `fire_spread` + 4 `low_res_climate` + 7 `high_res_climate` + 4 `fuel_structure` + 7 `veg_fm_topo`).
  - `roads`: absent in all **119 Alaska** incidents (present in 100% of CONUS incidents).
  - `wd`, `ws`: missing file in **1** incident (`NY4117507430420241108`).
  - `fbfm13`, `fbfm40`: stored under variant filenames (e.g., `220f13_22.tif`, `220f40_22.tif`, `ak_220f13_22.tif`) in 5 incidents — resolved via updated filename matcher.
- **Global class imbalance (`farea`):** `7,875,224` burned pixels / `52,034,640` valid pixel-steps = **15.13%** positive rate. Active fire line (`fline`), new fire pixels (`nfp`), and nonzero `frp` are much sparser (**0.88%**, **0.44%**, and **0.36%** in stratified sample).

## Known Data Quality Issues & Limitations

1. **Alaska `high_res_climate` (RTMA) is completely empty (`100% NaN`)!** Verified on 10/10 sampled Alaska incidents (`ws.tif` band 1 = `100% NaN` vs. `0% NaN` on 10/10 CONUS incidents). This explains the `27.2%` NaN fraction seen across `lh`, `lw`, `m1`, `m10`, `m100`, `wd`, `ws` in the stratified sample. **Consequence:** Alaska incidents cannot be used for wind-driven `REACT` simulation or weather-conditioned spread models without sourcing an external reanalysis dataset.
2. **Unmarked sentinel / extreme values in `low_res_climate` (ERA5-Land, 9 km):** Stratified audit detected impossible values including `t2m = -1464.77`, `d2m = -6062.21`, `tp = -6175.70`, and `sp = 0.0` (particularly in Alaska). Handled in preprocessing via physical-range masking from `configs/feature_registry.yaml` (setting invalid entries to `NaN` with `valid_mask=False`).
2. **Unmarked `-10000` sentinel & mixed dtype in `fuel_structure`:** `cbd`, `cbh`, `cc`, `ch` mix `int16` (525 incidents, NoData `32767`/`255`/`127`) and `float32` (659 incidents, NoData `NaN`), with occasional `-10000.0` values. Handled via NoData normalization + physical-range masking.
3. **Aspect (`asp`) missingness on flat terrain:** 51.48% NaN in stratified sample reflects undefined aspect where `slope == 0°` (verified on `FL2528808064020191216`: `slope == 0` on 100% of pixels, `asp == NaN` on 100%).
4. **Spatial bounds difference on 1 incident:** `AZ3338011031820240727` stores `fire_spread`, `fuel_structure`, and `high_res_climate` on a 2.4 × 3.0 km sub-box while `veg_fm_topo` and `low_res_climate` span a 9 × 9 km box. Reprojection handles this cleanly via validity masks.
5. **Resolution mismatch vs. competition grid (100 m, 10 min):**
   - `veg_fm_topo` & `fuel_structure` (30 m) → downsampled to 100 m.
   - `fire_spread` (300 m, 12 h) → upsampled spatially **3×**; **NOT 10-minute ground truth**.
   - `high_res_climate` (600 m, 1 h) → upsampled spatially **6×**.
   - `low_res_climate` (9,000 m, 1 h) → upsampled spatially **90×**.
6. **Prescribed fires mixed with wildfires:** 45.3% of local incidents (536 / 1,184) are `Prescribed Fire`, which undergo human-controlled ignition and suppression.
7. **2024 distribution shift:** Zero Alaska incidents and only 2 California incidents appear in `fires_2024`.
8. **No firefighting agent trajectories:** Does not include suppression actions, crew/resource counts, capacities, or cooldowns.
