# Phase 10.2.2 — BBOX Cropping Invariance Report

**Historical Phase 10.2.1 baseline (`within_grid_rank_v1`):** Cropping Mudumalai to `SE_32x32` flipped **`74.44%`** of cells' susceptibility bands (`Extreme: 20 → 204`, `10.2×`; `max |Δpct| = 77.49`).

---

## 1. Phase 10.2.2 Fixed EFFIS/GWIS Classification Invariance

### A. Real Mudumalai `2026-03-15` Array Sub-Cropping (`save_v3_results_from_cache.py`)

| Subregion Crop | Cells Evaluated | Band Flips vs Full `64×64` | Flip Rate (%) |
|---|---:|---:|---:|
| `NW_32x32` | `1,024` | **`0`** | **`0.0000%`** |
| `NE_32x32` | `1,024` | **`0`** | **`0.0000%`** |
| `SW_32x32` | `1,024` | **`0`** | **`0.0000%`** |
| `SE_32x32` | `1,024` | **`0`** | **`0.0000%`** |
| `Center_16x16` | `256` | **`0`** | **`0.0000%`** |

### B. Synthetic Heterogeneous Multi-Regime Array (`test_fixed_effis_classification_and_bbox_invariance`)
A `64×64` grid combining monsoon (`FWI = 0.8`), dry (`FWI = 42.5`), and heatwave (`FWI = 58.0`) rows plus masked nodata cell `(0, 0)` produced **`0` band flips** across all four overlapping sub-crops (`[0:32,0:32]`, `[16:48,16:48]`, `[32:64,32:64]`, `[10:54,0:64]`).

### C. Uniform Weather Check
Uniform `FWI = 3.4` across `4,096` burnable cells assigns **`4,096 / 4,096` (`100%`)** to `Low` (`class 1`) and **`0`** to `Moderate / High / Very High / Extreme / Very Extreme`.

---

## 2. Practical Caveat: Live Multi-Point Probe Selection & Resampling Boundaries

While the classification rule itself is **`100%` invariant (`0.00%` flips)** for identical FWI values, two acquisition-stage effects can change inputs when a user draws a different BBOX:
1. **Native weather cell selection:** Shifting a BBOX center can switch which snapped Open-Meteo cell (`~9–11 km` or `~25 km`) represents the center (e.g., Mudumalai cell 0 `910 m` `FWI = 34.98` vs cell 1 `1083 m` `FWI = 27.96` on `2026-12-23`, `ΔFWI = 7.02`).
2. **10 m WorldCover resampling onto cropped `N×N` grids:** Shifting pixel boundaries slightly changes which boundary pixels are masked as water/nodata.
3. **Transient live fetch note:** Attempted fresh live `SE_32x32` download hit the documented AWS S3 COG truncation on `N11_00_E076_00` after 3 retries (properly raised `DataAcquisitionError`, no fabricated values). Exact cropping invariance was verified on the real cached Mudumalai `64×64` `2026-03-15` field and synthetic mixed-regime grids.

**Verdict: `GO`** (mathematical & classification invariance `0.0000%` flips; acquisition snapping caveats transparently documented).
