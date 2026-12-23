# Phase 10.2.3 — Scientific Output Verification

1. **FWI Summary Aggregation (`fixed`):**
   - Audit revealed `raw_fwi_indices.fwi` (`27.96`) was the **center native cell only**, while Mudumalai spanned 2 native cells (`min=27.96`, **`mean=29.21`**, **`max=34.98`**).
   - Fixed: backend now exposes `fwi_aggregation: "center_native_cell"`, `fwi_min`, `fwi_max`, `fwi_mean`, `fwi_median`, and `distinct_severity_classes`. UI displays **mean FWI** (`29.21`) + range (`28.0–35.0`) and switches severity label to **`Mixed classes`** whenever >1 class exists.
2. **Severity Thresholds (`verified`):**
   - `fireline/prevent_geospatial/cffdrs.py` applies exact EFFIS/GWIS 2021 breakpoints per index (`FWI`: `11.2, 21.3, 38.0, 50.0, 70.0`; `FFMC`, `DMC`, `DC`, `ISI`, `BUI` each use their own dedicated breakpoints).
3. **Area Calculations (`fixed`):**
   - Eliminated `+0.0002 km²` rounding drift (`41.1691` vs `41.1689`) by deriving `cell_area_km2 = geom["area_km2"] / geom["cell_count"]`. Post-fix: **`sum(severity_class_areas_km2) = 41.1689 == geom.area_km2 = 41.1689`**.
4. **Uniform / Coarse Fire-Weather Honesty:**
   - Zero artificial spatial variation, smoothing, or percentile stretching added. Optional dashed native weather-cell boundary overlay visualizes exact cell transitions.
5. **Fuel Moisture & Ignition Probability:**
   - Fine fuel moisture (`DFMC`) explicitly labeled as an **estimate** derived from `FFMC`.
   - `ignition_probability` remains **`null` (`Unavailable`)**.
6. **Conditional Mudumalai Disclaimer:**
   - Proposed-boundary disclaimer appears **only** when `geomInfo.is_default_mudumalai` is `true`.
