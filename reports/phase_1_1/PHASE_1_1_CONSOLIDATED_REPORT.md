# FIRELINE — Phase 1.1 Corrective Engineering Consolidated Report

**Project:** FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence (Ooty Hacks 2026)  
**Phase:** Phase 1.1 — Corrective Scientific Validation, Leakage Remediation, Domain Integrity & Compact Storage Benchmarking  
**Report Date:** 2026-12-21  
**Baseline Preserved:** Phase 1 reports (`reports/phase_1/PHASE_1_CONSOLIDATED_REPORT.md`) and baseline manifests archived unmodified in `reports/archive_phase1/`.  
**Scope Honored:** Zero production AI training, zero wildfire propagation engine, zero FastAPI server, and zero frontend implemented. Raw datasets under `datasets/` remain strictly read-only.  
**Evidence Status Legend:** `[VERIFIED]` = measured directly on local disk/runtime; `[SIMULATED]` = synthetic unit-test fixture only; `[UPSTREAM DOC]` = confirmed from official published documentation/web records.

---

## 1. Issues Identified and Resolutions (Before vs. After)

| # | Issue Identified in Phase 1 | Resolution Implemented in Phase 1.1 | Before → After [VERIFIED] |
| --- | --- | --- | --- |
| 1 | Geographic split exposed locked `2024` test data & risked BurnMD-2019 overlaps in non-train splits | Created `splits_v2.py` with `geo_dev_2019_2023` strictly excluding `2024` and holding out `plains_south`/`east_other` (0 BurnMD overlaps) | `2024` in geo `val/test`: `35` (`9+26`) → **`0`**; BurnMD in geo `val/test`: `0` (verified programmatically) |
| 2 | Earlier prose misreported `Incid_Type` counts on `eligible` vs `conus_weather_ready` and `35+2` vs `34+3` BurnMD overlap breakdown | Verified programmatically in `split_manifest_v2.json` and fixed docs; baseline preserved in `reports/archive_phase1/` | Ambiguous prose → Exact reconciled counts (`456 WF + 294 RX = 750`; `34` name + `3` bbox = `37`) |
| 3 | `tp` labeled `m/hr` (`precip_mm_hr`) per PyroStack `Dataset_README.md` | Empirically inspected 5 wet fires; proved ERA5-Land `tp.tif` accumulates daily and resets at `01:00 UTC`. Renamed to `precip_cum_daily_mm` + added `deaccumulate_era5_tp()` | Erroneous `m/hr` rate semantics → Exact daily cumulative `mm` + tested de-accumulator |
| 4 | Post-reprojection sentinel masking allowed unmarked `-10000` / `-6000` sentinels to contaminate bilinear neighbors | Moved NoData, sentinel, and physical-bounds masking **before** unit conversion and **before** GDAL reprojection; added normalized-convolution mask-aware bilinear resampling | Post-reproject clip → Pre-reproject mask + mask-aware bilinear + post-reproject validation |
| 5 | No explicit simulation-domain mask or boundary-clipping loss tracking | Added `valid_domain_mask` `(64,64)` and `DomainIntegrityMetrics` (in-domain vs. complete incident area, edge-contact steps) | Unquantified clipping → Measured on all 24 samples (`54.2%` touch edge; `3,060.72 km²` lost outside `64×64`) |
| 6 | Axis-indexing bug introduced during `valid_domain_mask` implementation (`f_mask[fi_idx]` instead of `f_mask[:, fi_idx]`) | Caught immediately by inspecting `storage_benchmark.json` (`0.0` valid fracs), fixed, and covered by regression assertion | `valid_domain_fraction min = 0.0` → **`min = 0.75, med = 1.00, max = 1.00`** |
| 7 | `earliest_feds_band1_centroid` not explicitly separated from true physical ignition point; no forecast vs. hindcast guard | Added `InitializationMode` and `ObservationMode` enums; `OPERATIONAL_FORECAST` rejects timestamps `> forecast_issue_time_utc` | Implicit note → Schema-enforced enums & hard anti-future-leakage gate |
| 8 | 5 PyroStack incidents missed `fbfm13`/`fbfm40` due to `220f13_22.tif` / `220f40_22.tif` filenames; JSON key still said `complete_22_layers_count` | Re-ran full audit after regex fix; renamed key to `complete_26_layers_count` in code | `1,060/1,184` complete (`5` missing `fbfm13/40`) → **`1,064/1,184` complete (`0` missing `fbfm13/40`)** |
| 9 | `261` manifest bbox check failures unquantified | Computed exact 4-corner `EPSG:5070` projection overflow & center-shift across all `1,184` incidents | Unexplained `261` failures → **`0`** grossly misregistered (`>10 km`); `172/261` MTBS extent wider than FEDS cube + AK Albers distortion |
| 10 | Upsampled weather consumed `499.87 MB` for 24 incidents | Implemented `compact_v1` native-resolution weather storage + on-demand resampling; benchmarked `f32` and `f16` empirically | `499.871 MB` → **`147.950 MB` (`f32`, −70.40%)** / **`59.360 MB` (`f16`, −88.12%)** |
| 11 | Duplicate `.gitignore` block from open editor buffer | Restored clean `.gitignore` from committed revision | Duplicate block → Clean single block |
| 12 | Missing upstream license verification | Confirmed via official sources (Zenodo & MITRE Fireline GitHub) | Unverified → PyroStack **CC BY 4.0**; BurnMD **Apache-2.0** (`[UPSTREAM DOC]`) |

---

## 2. Exact Experimental Split Counts & Overlap Matrices (`v2.0.0`)

Source: `reports/phase_1_1/split_manifest_v2.json` & `split_assignments_v2.csv` [VERIFIED].  
Archived baseline: `reports/archive_phase1/split_manifest.json` (`v1.0.0`).

### 2.1 Automated Anti-Leakage Assertions (All Verified `True` / `0`)

| Check | Result |
| --- | --- |
| `chronological_all_disjoint` (`event_id` level) | **`True`** |
| `chronological_conus_disjoint` (`event_id` level) | **`True`** |
| `geo_dev_2019_2023_disjoint` (`event_id` level) | **`True`** |
| `locked_2024_in_geo_dev` (zero 2024 exposure in dev) | **`0`** |
| `burnmd_2019_in_chrono_val_or_test` | **`0`** |
| `burnmd_2019_in_geo_dev_val_or_test` | **`0`** |

### 2.2 Partition Counts & FEDS Observation Pairs (`sum(n_feds_steps - 1)`)

| Experiment | Partition | Incidents | FEDS Obs Pairs | Years | BurnMD-2019 Overlaps |
| --- | --- | ---: | ---: | --- | ---: |
| `chronological_all` (eligible, `≥2` FEDS) | `train` | 379 | 8,103 | 2019 | 36 |
| `chronological_all` | `val` | 286 | 6,019 | 2023 | 0 |
| `chronological_all` | `test` (locked) | 204 | 1,574 | 2024 | 0 |
| `chronological_all` | `excluded` (`<2` FEDS) | 315 | — | — | 1 |
| **`chronological_conus_primary`** (`REACT`) | `train` | **284** | **4,745** | 2019 | 36 |
| **`chronological_conus_primary`** | `val` | **263** | **5,475** | 2023 | 0 |
| **`chronological_conus_primary`** | `test` (locked) | **203**\* | **1,557** | 2024 | 0 |
| **`chronological_conus_primary`** | `excluded` | 434 | — | — | 1 |
| **`geo_dev_2019_2023`** (no `2024`!) | `train` (West US: CA/SW/GB/PNW/NR/RSW) | **376** | **8,235** | 2019 (180), 2023 (196) | 36 |
| **`geo_dev_2019_2023`** | `val` (`plains_south`) | **76** | **828** | 2019 (28), 2023 (48) | 0 |
| **`geo_dev_2019_2023`** | `test` (`east_other`) | **95** | **1,157** | 2019 (76), 2023 (19) | 0 |
| **`geo_dev_2019_2023`** | `locked_2024_excluded` | 203 | — | 2024 | 0 |
| **`geo_dev_2019_2023`** | `excluded` | 434 | — | — | 1 |

\*`NY4117507430420241108` excluded from `conus_weather_ready` because `wd.tif`/`ws.tif` are missing.

### 2.3 Cross-Experiment Overlap Matrix (`chronological_conus_primary` vs. `geo_dev_2019_2023`) [VERIFIED]

| | `geo_train` | `geo_val` | `geo_test` | `geo_locked_2024_excluded` | `geo_excluded` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `chrono_train` (2019) | 180 | 28 | 76 | **0** | 0 |
| `chrono_val` (2023) | 196 | 48 | 19 | **0** | 0 |
| **`chrono_test` (2024 locked)** | **0** | **0** | **0** | **203** | **0** |
| `chrono_excluded` | 0 | 0 | 0 | 0 | 434 |

---

## 3. Wildfire-Only and Prescribed-Fire Cohort Statistics (`conus_weather_ready`, `750` total) [VERIFIED]

| Cohort | Split | Partition | Incidents | FEDS Pairs | Key Regions (Incidents) | BurnMD Overlaps |
| --- | --- | --- | ---: | ---: | --- | ---: |
| **`wildfire_only`** | **Chronological** | `train` (2019) | 174 | 3,321 | SW 56, NR 24, CA 22, PS 21, GB 21, PNW 13, East 12, RSW 5 | 35 |
| **`wildfire_only`** (456 inc, 8,769 pairs) | **Chronological** | `val` (2023) | 178 | 4,571 | SW 46, PS 38, PNW 27, CA 24, NR 20, RSW 11, East 10, GB 2 | 0 |
| | **Chronological** | `test` (2024) | 104 | 877 | PS 39, SW 19, NR 17, East 11, PNW 9, RSW 4, GB 3, CA 2 | 0 |
| | **Geo Dev (19+23)** | `train` | 271 | 6,897 | SW 102, CA 46, NR 44, PNW 40, GB 23, RSW 16 | 35 |
| | **Geo Dev (19+23)** | `val` (`plains_south`) | 59 | 672 | PS 59 | 0 |
| | **Geo Dev (19+23)** | `test` (`east_other`) | 22 | 323 | East 22 | 0 |
| **`prescribed_only`** | **Chronological** | `train` (2019) | 110 | 1,424 | East 64, SW 20, PNW 8, PS 7, NR 5, GB 3, CA 2, RSW 1 | 1 |
| **`prescribed_only`** (294 inc, 3,008 pairs) | **Chronological** | `val` (2023) | 85 | 904 | SW 51, PS 10, East 9, NR 4, GB 4, CA 3, RSW 2, PNW 2 | 0 |
| | **Chronological** | `test` (2024) | 99 | 680 | **East 85**, PS 10, SW 4 | 0 |
| | **Geo Dev (19+23)** | `train` | 105 | 1,338 | SW 71, PNW 10, NR 9, GB 7, CA 5, RSW 3 | 1 |
| | **Geo Dev (19+23)** | `val` (`plains_south`) | 17 | 156 | PS 17 | 0 |
| | **Geo Dev (19+23)** | `test` (`east_other`) | 73 | 834 | East 73 | 0 |

Notice the striking scientific finding: **85 of 99 (85.9%)** prescribed fires in the locked 2024 test set occur in `east_other` (FL/AR/AL/LA/etc.), confirming why `wildfire_only` and `prescribed_only` MUST always be evaluated separately in Phase 2.

---

## 4. Source Unit Verification, Licensing & References

| Dataset / Source | Verified License & Provenance `[UPSTREAM DOC]` |
| --- | --- |
| **PyroStack** (`datasets/PyroStack/`) | **Creative Commons Attribution 4.0 International (CC BY 4.0)** via Zenodo; companion repo `github.com/aryarksub/PyroStack`. Local archive has no bundled `LICENSE` file (verify version match with Zenodo record). |
| **BurnMD** (`datasets/BurnMD/BurnMD/`) | **Apache-2.0** (MITRE Fireline, `github.com/mitrefireline/burnmd`, `fireline.mitre.org/burnmd`; Approved for Public Release, Distribution Unlimited). Full published dataset: 308 fires (2018–2021); local download: 243 unique incidents. |

| Variable Group | Source Units & Empirical Check `[VERIFIED]` | Official Spec `[UPSTREAM DOC]` | Canonical Conversion |
| --- | --- | --- | --- |
| `cbh` (Canopy Base Height) | 2019 `int16` max `100.0`, 2023/24 `float32` max `100.0` | LANDFIRE: `m × 10` (`0–9.9/10.0 m`) | `× 0.1` → `m` |
| `ch` (Canopy Height) | 2019 `int16` max `390.0` (p50 `93`), 2023/24 `float32` max `390.0` | PyroStack README: `m × 10` (`max 39.0 m` realistic) | `× 0.1` → `m` |
| `cbd` (Canopy Bulk Density) | 2019/23/24 max `33–44` | LANDFIRE: `kg/m³ × 100` (`max 0.44 kg/m³`) | `× 0.01` → `kg/m³` |
| `cc` (Canopy Cover) | 2019/23/24 max `85–95` | LANDFIRE: percent `0–100%` | identity → `%` |
| `fbfm13` | Sample CONUS codes: `[1,2,3,4,5,7,8,9,10,11,12,91,93,98,99]` | Anderson 13 (`1–13`) + non-burnable (`91,92,93,98,99`) | identity (categorical) |
| `fbfm40` | Sample CONUS codes: `[91,93,98,99,101–106,121–124,142–149,161–163,181–189,201–203]` | Scott & Burgan 40 (`101–204`) + non-burnable (`91–99`) | identity (categorical) |
| `wd` (Wind Direction) | `[0, 360]` deg | RTMA `WDIR`: meteorological **FROM** direction clockwise from True North | identity + `wind_met_to_uv()` ($u=-V\sin\phi$, $v=-V\cos\phi$) |
| **`tp` (Total Precipitation)** | **5 wet fires checked; e.g. `AL3277908693520190402`: `0.000205` at `00:00` → `0.000000` at `01:00` UTC, then climbs monotonically (`0.000013` → `0.000014`)** | ERA5-Land: **daily cumulative depth (m), resetting at `01:00 UTC`** *(PyroStack README erroneously states `m/hr`)* | `× 1000` → `precip_cum_daily_mm` + `deaccumulate_era5_tp()` |

---

## 5. Geospatial, Temporal & Boundary Clipping Validation

### 5.1 Investigation of the `261` Manifest Bounding-Box Discrepancies (`bbox_discrepancy_analysis.json`) [VERIFIED]

- **Gross misregistration count (`center_shift > 10 km`):** **`0 / 1,184`**.
- **Failed original 50 m corner check:** `261 / 1,184` (`207` CONUS, `54` AK).
- **Root causes quantified:**
  1. **`172 / 261` (65.9%)** have MTBS manifest WGS84 dimensions strictly **wider or taller** than the clipped FEDS `farea.tif` cube (e.g., `ND4853910347320241005`: raster `27×18 km` vs. manifest `55.4×26.8 km`; `OR4261011964820190915`: raster `9×9 km` vs. manifest `24.8×22.7 km`).
  2. **Conus Albers (`EPSG:5070`) high-latitude curvature** rotates rectangular WGS84 boxes in Alaska (AK median `max_outside_m = 721.0 m`, max `41,476.8 m` on `126 km` fire `AK6657114321520190709`; CONUS median `max_outside_m = 0.0 m`).
- **Failed-subset quantiles:** `max_outside_m`: p05 `140.1 m`, p25 `613.5 m`, p50 `1,325.8 m`, p75 `3,274.0 m`, p95 `9,075.1 m`, max `41,476.8 m`. `center_shift_m`: p50 `1,415.0 m`, p95 `4,400.9 m`, max `9,999.5 m`.
- **Internal raster-to-raster alignment:** `1,183 / 1,184` agree to `p95 = 9.31e-10 m`; `AZ3338011031820240727` (`3.3 km` difference) is a clean nested sub-box handled by validity masking.

### 5.2 Updated Full Audit After Regex Fix [VERIFIED]

- `complete_26_layers_count`: `1,060` → **`1,064 / 1,184`**.
- `missing_layer_counts.fbfm13` / `fbfm40`: `5` / `5` → **`0` / `0`**.
- Remaining `unmatched_files` are secondary duplicate vintage files (`240evt.tif`: 2, `240fbfm13.tif`: 2, `240fbfm40.tif`: 2, `230evt.tif`: 1, `230fbfm13.tif`: 1, `230fbfm40.tif`: 1) alongside already-matched layers.

### 5.3 Simulation-Domain Clipping Statistics (24 Representative Incidents, `64 × 64 @ 100 m = 40.96 km²`) [VERIFIED]

- **Touches `64×64` boundary:** **`13 / 24` (`54.17%`)** incidents.
- **Median `in_domain_area_fraction`:** **`0.8979`** (min **`0.0178`** on `TX3584810143320240226`).
- **Cumulative burned area across 24 incidents:** Complete native = **`3,355.20 km²`**; In-domain `64×64` = **`294.48 km²`**; **Lost outside `64×64` = `3,060.72 km²`**.
- **Extreme clipping examples:**
  - `AK6657114321520190709`: `1,951.38 km²` → `35.29 km²` (`1.81%`, `38` contact steps).
  - `TX3584810143320240226`: `725.49 km²` → `12.93 km²` (`1.78%`, `11` contact steps).
  - `CA4185912384020230815`: `403.83 km²` → `40.96 km²` (`10.14%`, `75` contact steps, entire tile burned).
  - `CA3433711905320191031` (Maria): `43.11 km²` → `29.70 km²` (`68.89%`, `2` contact steps).
- **`valid_domain_fraction` (fixed):** `min = 0.75` (`AK6540814259720190626`), `median = 1.00`, `max = 1.00` (19/24 incidents = `1.00`; remaining 5 = `0.75–0.92`).
- **Initialization clarity:** All 24 samples tag `initialization_mode = earliest_observation_centroid` (NOT true physical ignition point).

---

## 6. Measured Storage & Latency Benchmarks (`storage_benchmark.json`, `n = 24`) [VERIFIED]

| Format | Total Size (MB) | vs. Baseline | Ratio | Median Load(+Resample) Latency | Numerical Precision |
| --- | ---: | ---: | ---: | ---: | --- |
| **Baseline upsampled `float32`** | **499.871** | — | 1.00× | **98.17 ms** | Reference |
| **`compact_v1` native `float32`** | **147.950** | **−70.40%** | **3.38×** | 348.46 ms | **Exact `float32` (0 loss)** |
| **`compact_v1` native `float16`** | **59.360** | **−88.12%** | **8.42×** | 335.18 ms | Quantized (see table) |

**Critical unclipped-tile anomaly caught by real measurement:** `TX3584810143320240226` **grew** from `15.49 MB` (baseline) to **`63.56 MB`** (`compact_f32`) / **`21.06 MB`** (`compact_f16`) because Smokehouse Creek's unclipped native `600 m` RTMA cube covers a huge Texas Panhandle footprint larger than a `64×64` tile. **Phase 2 action:** Crop native weather arrays to the `64×64` bounding box + 1 native pixel halo before saving to eliminate megafire bloat completely.

### Exact `float16` vs. `float32` Resampled Error Across All 24 Incidents [VERIFIED]

| Channel | Valid Cells Measured | MAE | RMSE | Max Abs Error |
| --- | ---: | ---: | ---: | ---: |
| `surface_pressure_hpa` | 28,862,720 | 0.11009 | 0.13038 | **0.25000 hPa** |
| `wind_dir_deg` | 23,109,120 | 0.03386 | 0.04625 | **0.12500°** |
| `live_woody_fm_pct` | 23,109,120 | 0.00701 | 0.01117 | 0.06168 % |
| `live_herb_fm_pct` | 23,109,120 | 0.00640 | 0.01088 | 0.06154 % |
| `temperature_c` | 27,977,984 | 0.00238 | 0.00311 | 0.01456 °C |
| `dead_fm_100h_pct` | 23,109,120 | 0.00132 | 0.00173 | 0.00778 % |
| `dead_fm_10h_pct` | 23,109,120 | 0.00124 | 0.00171 | 0.01549 % |
| `dead_fm_1h_pct` | 23,109,120 | 0.00123 | 0.00181 | 0.01545 % |
| `dewpoint_c` | 27,977,984 | 0.00105 | 0.00143 | 0.00763 °C |
| `wind_speed_ms` | 23,109,120 | 0.00026 | 0.00040 | 0.00388 m/s |
| `precip_cum_daily_mm` | 29,382,144 | 0.00005 | 0.00022 | 0.00687 mm |

**Recommendation:** Keep **`compact_v1 float32`** as the canonical scientific reference format (zero precision loss, 3.38× smaller); `float16` is scientifically acceptable for cached ML training batches only after verifying downstream sensitivity on `surface_pressure_hpa` (`±0.25 hPa`) and `wind_dir_deg` (`±0.125°`).

---

## 7. Critical Source Code Excerpts

### 7.1 Mask-Aware Normalized-Convolution Bilinear Resampling (`fireline/data/adapters/pyrostack.py`)

```python
w_src = src_valid[start:end].astype(np.float32)
val_src = np.where(src_valid[start:end], src_conv[start:end], 0.0).astype(np.float32)
num_dst = np.zeros((end - start, dst_height, dst_width), dtype=np.float32)
den_dst = np.zeros((end - start, dst_height, dst_width), dtype=np.float32)
reproject(source=val_src, destination=num_dst, src_transform=src.transform,
          src_crs=eff_crs, src_nodata=None, dst_transform=dst_transform,
          dst_crs=dst_crs, dst_nodata=None, resampling=Resampling.bilinear)
reproject(source=w_src, destination=den_dst, src_transform=src.transform,
          src_crs=eff_crs, src_nodata=None, dst_transform=dst_transform,
          dst_crs=dst_crs, dst_nodata=None, resampling=Resampling.bilinear)
ok = den_dst > np.float32(1e-6)
dst_chunk = np.full_like(num_dst, np.nan, dtype=np.float32)
dst_chunk[ok] = num_dst[ok] / den_dst[ok]
```

### 7.2 ERA5-Land `tp` De-Accumulation (`fireline/data/feature_registry.py`)

```python
def deaccumulate_era5_tp(cum_tp: np.ndarray, hours_utc: np.ndarray, reset_hour_utc: int = 1) -> np.ndarray:
    arr = cum_tp.astype(np.float32, copy=True)
    out = np.full_like(arr, np.nan, dtype=np.float32)
    if arr.shape[0] == 0:
        return out
    if int(hours_utc[0]) == reset_hour_utc:
        out[0] = arr[0]
    for t in range(1, arr.shape[0]):
        if int(hours_utc[t]) == reset_hour_utc:
            out[t] = arr[t]
        else:
            diff = arr[t] - arr[t - 1]
            diff = np.where((diff < 0.0) & (diff >= -1e-6), 0.0, diff)
            out[t] = np.where(diff < -1e-6, np.nan, diff)
    return out
```

### 7.3 Fixed `valid_domain_mask` Channel Axis (`fireline/data/adapters/pyrostack.py`)

```python
if "fire_area" in f_names:
    fi_idx = f_names.index("fire_area")
    valid_domain_mask &= f_mask[:, fi_idx].all(axis=0)  # fixed from f_mask[fi_idx]
```

---

## 8. Automated Test Results (`17 passed in 2.01 s`, Python `3.11.9`) [VERIFIED]

| Suite | Count | Key Scenarios Verified |
| --- | ---: | --- |
| `tests/test_discovery.py` | 2 | `__MACOSX`/`.DS_Store` ignored; 19 `veg_fm_topo` filename variants incl. `220f13_22.tif` |
| `tests/test_schema_and_adapters.py` | 5 | 7 unit conversions, registry load, NaN-in-valid-mask rejection, missing required field failure, valid organizer bundle `[SIMULATED]` |
| `tests/test_splits.py` | 2 | v1 disjointness & overlap exception `[SIMULATED]` |
| `tests/test_phase1_1_validation.py` | 8 | Pre-reproject `-10000` sentinel bleed prevention, FBFM40 exact categorical preservation, `-9999` NoData propagation, RTMA meteorological `(u,v)` + `0/360` seam, ERA5 `01:00 UTC` `tp` de-accumulation, v2 zero-`2024`/zero-BurnMD leakage + exact cohort pairs, real `CA3433711905320191031` integration + forecast guard + `compact_v1` roundtrip + `valid_domain_fraction > 0.5`, real `NY4117507430420241108` missing-wind `SchemaValidationError` |

---

## 9. Remaining Limitations

- **Large incidents clip heavily at `64×64 @ 100 m`:** `54.2%` of the stratified subset hits the boundary (`3,060.72 km²` lost across 24 fires). Phase 2 simulation/training must either mask boundary-truncated steps or extract sliding/multi-tile `64×64` patches around active fronts (without leaking future boundaries).
- **Unclipped `compact_v1` weather cubes bloat megafires** (e.g., `TX3584810143320240226` `63.56 MB`). Add bounding-box cropping + 1-cell halo before scaling to all `750` CONUS incidents.
- **No `10-minute` historical ground truth** (FEDS is `12-hourly`, weather is `hourly`).
- **Alaska RTMA `100% NaN` & missing `roads`** (`119/119`), **BurnMD `125` missing `.prj` & `270` invalid geometries**, and **no local `LICENSE` files** bundled in `datasets/`.

---

## 10. Git Commit History (Phase 1.1)

| Hash | Commit Message | Files / Diff |
| --- | --- | --- |
| `c644faa` | `feat: initialize project directory structure and update gitignore` *(external editor commit restoring `.gitignore`)* | — |
| `079f78c` | `chore(data): archive Phase 1 baselines, re-audit PyroStack, and analyze bbox discrepancies` | 14 files (+4907/-46) |
| `d191fdf` | `fix(data): add pre-reproject masking, tp semantics fix, and domain integrity` | 8 files (+445/-81) |
| `a19dc99` | `feat(data): implement v2 leakage-safe splits and fire-type cohorts` | 3 files (+1882) |
| `3775dd2` | `test(data): add compact storage module and comprehensive Phase 1.1 validation suite` | 2 files (+688) |

*(Followed by the commit adding `storage_benchmark.{json,csv}` and this report.)*

---

## 11. Phase 2 Readiness Verdict

**VERDICT: READY TO PROCEED TO PHASE 2 (Subject to 1 Small Scaling Prep Step).**

All experimental-integrity, leakage, unit-semantics, pre-reprojection masking, domain-integrity, and verification blockers from Phase 1 are resolved and backed by `17/17` passing automated tests (including real PyroStack cubes). Before batch-preprocessing all `750` `conus_weather_ready` incidents in Phase 2, add spatial bounding-box cropping (+1 native pixel halo) inside `save_compact_sample()` so megafires do not store oversized RTMA cubes.

**Stopping cleanly at Phase 1.1 checkpoint as instructed — Phase 2 has NOT been started.**

---

## Additional Verification Evidence Required

1. `reports/phase_1_1/split_manifest_v2.json` & `reports/phase_1_1/split_assignments_v2.csv` (full `1,184`-row assignment table).
2. `reports/phase_1_1/storage_benchmark.json` & `reports/phase_1_1/storage_benchmark.csv` (full per-incident measured timings, sizes, and clipping metrics).
3. `reports/phase_1_1/bbox_discrepancy_analysis.json` (top-10 worst discrepancies and quantiles).
4. `reports/archive_phase1/*` (unmodified Phase 1 baseline snapshots for diff reproducibility).
5. `artifacts/processed/compact_bench/` (local gitignored `compact_v1` `f32`/`f16` archives for direct spot-checking).
6. Official upstream Zenodo license text for PyroStack (`CC BY 4.0`) and `github.com/mitrefireline/burnmd` license text (`Apache-2.0`).
