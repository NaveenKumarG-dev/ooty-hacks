# Dataset Card — Phase 6.1 Native 300 m Exposure-Aware PyroStack Dataset

## Overview

- **Source:** Local unmodified PyroStack v1 archive (`datasets/PyroStack/` + local `artifacts/phase5/2014.zip`, [Zenodo 20434804](https://zenodo.org/records/20434804), CC BY 4.0)
- **Raw dataset integrity:** **Zero** modifications to any raw source dataset.
- **Locked 2024 holdout:** **STRICTLY UNOPENED** (`_assert_not_2024()` refuses any `year == 2024` or `"2024"` in `event_id`).
- **Alaska exclusion:** Excluded (Phase 1 verified 100% NaN RTMA wind/moisture in Alaska).
- **Cache size:** `149.4 MB` (`artifacts/prevent_p61/`, gitignored).

## Cohorts Extracted (1,121 / 1,134 CONUS Cubes OK; 0 Errors)

| Cohort | Year | Total OK | Wildfire | Prescribed | Unknown | `>=2` FEDS steps | 48 h step | Phase 5 Touched | BurnMD-2019 Overlap | Post-Issue Burnable Cells | Post-Issue Positives (`%`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Train & Spatial CV** | 2019 | **400** | 200 | 199 | 1 | 280 | 199 | 0 | 37 *(all in train)* | 344,909 | 47,284 (`13.71%`) |
| **Dev Eval** *(inspected earlier)* | 2023 | **322** | 207 | 115 | 0 | 261 | 192 | 0 | 0 | 341,961 | 56,174 (`16.43%`) |
| **Fresh Temporal Eval** | 2014 | **399** | 204 | 175 | 20 | 270 | 196 | 79 *(reported separately)* | 0 | 475,107 | 95,498 (`20.10%`) |

Skipped strictly for `insufficient_valid_cells` (`<4` valid domain cells): 2019=`6`, 2023=`3`, 2014=`4`.

## Verified Resolution Alignment & Feature Tiers

- **Target grid:** Native **300 m** FEDS `farea` (eliminates 3× upsampling label inflation).
- **Static covariates:** Native **30 m** LANDFIRE (`10 × 10 = 100` exact sub-grid pixels per 300 m cell).
- **High-res weather:** Native **600 m** RTMA (`2 × 2` exact upsample to 300 m) at exact issue index `feds0`.
- **Low-res climate:** Native **9,000 m** ERA5-Land (`t2m`, `d2m`, `sp`, deaccumulated 24 h prior `tp` over `[feds0-23..feds0]`).
- **Feature tiers:**
  - `STATIC_LOCAL` (`32`): 30 m terrain, TPI, FBFM40 fuel lookup/groups, canopy cover.
  - `CORE_SPATIAL` (`48`): Phase 6 `64 × 64 @ 100 m`-compatible spatially varying environmental/wind/moisture/physics/context features (excludes 9 km constant scalars & DOY).
  - `CORE_FULL` (`57`): `CORE_SPATIAL` + 9 km ERA5 constants (`t2m`, `d2m`, `sp`, `tp24`, `rh`, `vpd`, `burning_dryness_index`) + `doy_sin/cos`.
  - `EXT_SPATIAL` (`66`): `CORE_SPATIAL` + 30 m sub-grid fuel fractions (`frac_burnable`, `frac_GR..SB`, `frac_roads`), `elev_std_sub`, `slope_std_sub`, canopy height/base/CBD.
  - `EXT_FULL` (`75`): all features.

## Quantified Selection Biases & Spatial Overlaps (2019 Train Pool)

1. **Outcome-derived bounding-box centering bias:** Post-issue burn rate drops from **`70.0%`** (`dist_center_norm ∈ [0.0, 0.1]`) to **`0.000%`** (`[0.9, 1.0]`, 0 / 16,535 cells).
2. **Fire exposure decay from `t0`:** Post-issue burn rate drops from **`38.3%`** (`(0, 300] m`) to **`7.9%`** (`(3600, 4800] m`), rising to `15.4%` beyond `7.2 km` (mega-fire cube-size censoring).
3. **30 m mixed-pixel fuel effect:** 300 m FEDS burn rate increases monotonically from **`0.68%`** (`0%` burnable 30 m pixels) to **`13.75%`** (`75–100%`).
4. **Cross-year spatial overlap:** `79/322` (2023) and `142/399` (2014) cubes overlap 2019 cubes directly (`157/322` and `247/399` within 20 km edge gap). Evaluation therefore reports an explicit **`unseen20km` buffered subset** (`n=91` WF in 2023, `n=95` WF in 2014).
