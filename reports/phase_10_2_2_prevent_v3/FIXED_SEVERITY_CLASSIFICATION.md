# Phase 10.2.2 — Fixed Fire-Weather Severity Classification

**Specification selected:** **`effis_gwis_harmonized_2021_6class`** — **EFFIS / GWIS Harmonized 6-Class Fire Danger Thresholds** (Copernicus Emergency Management Service, 2021).  
**Implemented in:** [`cffdrs.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cffdrs.py) (`EFFIS_BREAKPOINTS`, `classify_fwi_effis`, `classify_index_grid_effis`).

---

## 1. Exact Threshold Specification (Single Consistent Source Across All 6 Indices)

Upper breakpoints are exclusive (`v < upper`); the final class (`Very Extreme`) covers `v ≥ edge_5`.

| Class ID | Class Key | Label | FWI | FFMC | DMC | DC | ISI | BUI | Color |
|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| `0` | `nodata` | Non-burnable / nodata | masked | masked | masked | masked | masked | masked | `#5a6676` |
| `1` | `low` | **Low** | `< 11.2` | `< 82.7` | `< 15.7` | `< 256.1` | `< 3.2` | `< 24.2` | `#2cb99b` |
| `2` | `moderate` | **Moderate** | `11.2–21.3` | `82.7–86.1` | `15.7–27.9` | `256.1–334.1` | `3.2–5.0` | `24.2–40.7` | `#a8cc60` |
| `3` | `high` | **High** | `21.3–38.0` | `86.1–89.2` | `27.9–53.1` | `334.1–450.6` | `5.0–7.5` | `40.7–73.3` | `#ffca45` |
| `4` | `very_high` | **Very High** | `38.0–50.0` | `89.2–93.0` | `53.1–83.6` | `450.6–600.0` | `7.5–13.4` | `73.3–133.1` | `#fa7926` |
| `5` | `extreme` | **Extreme** | `50.0–70.0` | `93.0–96.0` | `83.6–160.7` | `600.0–749.4` | `13.4–26.8` | `133.1–193.1` | `#e43822` |
| `6` | `very_extreme` | **Very Extreme** | `≥ 70.0` | `≥ 96.0` | `≥ 160.7` | `≥ 749.4` | `≥ 26.8` | `≥ 193.1` | `#8f1d5e` |

*Supplementary diagnostic:* `raw_fwi_indices.fwi_below_5_2_very_low` preserves the classic EFFIS `5.2` "Very Low" sub-boundary for wet-day diagnostics without splitting the unified 6-class table.

---

## 2. Zero Within-BBOX Normalization Proof (Real Mudumalai Historical Dates)

| Mudumalai Date (`4,096` cells) | Weather (12:00 LST) | Raw FWI | **PREVENT v3 Fixed EFFIS** | **Legacy `within_grid_rank_v1`** |
|---|---|---:|---|---|
| **Peak Monsoon `2026-06-03`** | `23.3°C / 78% / 38.2 mm` | **`0.039`** | **`4,096` Low (`100%`), `0` Extreme** | `[818, 819, 818, 819, 818]` (`20%` Extreme!) |
| **Rain-Shadow Break `2026-07-15`** | `28.1°C / 45% / 0.0 mm` | **`16.892`** | **`4,096` Moderate (`100%`), `0` Extreme** | `[818, 819, 818, 819, 818]` (`20%` Extreme!) |
| **Dry Peak `2026-03-15`** | `30.6°C / 23% / 0.0 mm` | **`58.634`** | **`4,096` Extreme (`100%`), `0` Low** | `[818, 819, 818, 819, 818]` (`20%` Extreme!) |

Raw numerical values (`FWI`, `FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `DFMC %`, `VPD kPa`, `DSR`) are ALWAYS preserved alongside the class labels in both the API and UI.

---

## 3. Mandatory Calibration & Semantic Disclosures

1. **NOT locally calibrated for India:** EFFIS/GWIS breakpoints were derived for European/global temperate and Mediterranean fire regimes — they have **not** been validated or recalibrated against Indian Forest Survey of India (FSI) internal breakpoints or regional Nilgiris/Central India fire occurrence data.
2. **NOT an ignition probability:** FWI quantifies meteorological fire-danger potential assuming dry fuel ignition availability; it is never labeled a probability and never passed to Brier score calculations.

**Verdict: `GO`** (classification mechanics & invariance) / **India local threshold calibration: `CONDITIONAL GO`** (requires future local empirical calibration).
