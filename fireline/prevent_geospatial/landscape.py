"""Separate, non-multiplied local landscape susceptibility assessment for PREVENT v3.

Design constraints (Phase 10.2.2):
- NEVER multiplies FWI, NDMI, slope, or land cover into an arbitrary combined index.
- NEVER claims ESA WorldCover classes are validated US FBFM40 fuel models.
- Masks water, snow/ice, and tidal mangroves clearly; treats built-up cells cautiously
  (mixed urban/vegetation cells at ~100 m display scale); treats bare/sparse as low fuel.
- Terrain slope bands and vegetation moisture (Sentinel-2 NDMI) are reported strictly as
  independent physical descriptors on fixed, crop-invariant scales.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .spec import WORLDCOVER_LABELS

# WorldCover codes masked as non-burnable / special handling
NON_BURNABLE_WATER = frozenset({80})
NON_BURNABLE_SNOW_ICE = frozenset({70})
NON_BURNABLE_TIDAL = frozenset({95})
BUILT_UP_CLASS = frozenset({50})
SPARSE_BARE_CLASS = frozenset({60})
BURNABLE_VEG_CLASSES = frozenset({10, 20, 30, 40, 90, 100})

# Fixed categorical landscape classes (crop-invariant, descriptive only — NOT FWI!)
LANDSCAPE_CLASSES: dict[int, tuple[str, str, tuple[int, int, int, int]]] = {
    0: ("nodata", "No data / masked", (72, 82, 96, 130)),
    1: ("non_burnable", "Non-burnable (water / snow / tidal)", (52, 118, 198, 205)),
    2: ("builtup_wui", "Built-up / mixed WUI caution", (190, 92, 128, 205)),
    3: ("sparse_bare", "Sparse / bare (low fuel continuity)", (148, 138, 122, 190)),
    4: ("burnable_gentle", "Burnable · gentle slope (<15°)", (56, 168, 118, 195)),
    5: ("burnable_moderate", "Burnable · moderate slope (15–25°)", (188, 204, 78, 200)),
    6: ("burnable_steep", "Burnable · steep slope (25–35°)", (244, 146, 52, 210)),
    7: ("burnable_very_steep", "Burnable · very steep slope (≥35°)", (214, 62, 54, 220)),
}

# Fixed NDMI canopy moisture classes (optical vegetation water content — NOT dead 1-h FM!)
NDMI_CLASSES: dict[int, tuple[str, str, tuple[int, int, int, int]]] = {
    0: ("unavailable", "Cloud-masked / nodata", (80, 90, 104, 110)),
    1: ("very_dry", "Very low (< -0.10)", (186, 86, 48, 210)),
    2: ("low", "Low (-0.10 to 0.10)", (226, 162, 74, 205)),
    3: ("moderate", "Moderate (0.10 to 0.30)", (168, 204, 96, 200)),
    4: ("moist", "Moist (0.30 to 0.50)", (66, 178, 132, 200)),
    5: ("high", "High (≥ 0.50)", (28, 122, 152, 205)),
}


def classify_slope_label(slope_deg: float | None) -> str:
    if slope_deg is None or not np.isfinite(slope_deg):
        return "Unavailable"
    if slope_deg < 5.0:
        return "Flat (<5°)"
    if slope_deg < 15.0:
        return "Gentle (5–15°)"
    if slope_deg < 25.0:
        return "Moderate (15–25°)"
    if slope_deg < 35.0:
        return "Steep (25–35°)"
    return "Very steep (≥35°)"


def classify_ndmi(ndmi: np.ndarray) -> np.ndarray:
    """Fixed NDMI canopy-water bins (independent of BBOX)."""
    out = np.zeros(ndmi.shape, dtype=np.uint8)
    ok = np.isfinite(ndmi)
    out[ok & (ndmi < -0.10)] = 1
    out[ok & (ndmi >= -0.10) & (ndmi < 0.10)] = 2
    out[ok & (ndmi >= 0.10) & (ndmi < 0.30)] = 3
    out[ok & (ndmi >= 0.30) & (ndmi < 0.50)] = 4
    out[ok & (ndmi >= 0.50)] = 5
    return out


def assess_local_landscape(
    worldcover_class: np.ndarray,
    slope_deg: np.ndarray,
    terrain_valid: np.ndarray,
    landcover_valid: np.ndarray,
    cell_area_km2: float,
    *,
    ndmi: np.ndarray | None = None,
    ndvi: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compute separate, non-multiplied local landscape susceptibility descriptor grid."""
    wc = np.asarray(worldcover_class, dtype=np.uint8)
    slope = np.asarray(slope_deg, dtype=np.float32)
    valid = terrain_valid.astype(bool) & landcover_valid.astype(bool) & np.isfinite(slope)

    cls = np.zeros(wc.shape, dtype=np.uint8)
    burnable_mask = np.zeros(wc.shape, dtype=bool)
    non_burnable_mask = np.zeros(wc.shape, dtype=bool)
    builtup_mask = np.zeros(wc.shape, dtype=bool)
    sparse_mask = np.zeros(wc.shape, dtype=bool)

    for code in NON_BURNABLE_WATER | NON_BURNABLE_SNOW_ICE | NON_BURNABLE_TIDAL:
        m = valid & (wc == code)
        cls[m] = 1
        non_burnable_mask |= m

    for code in BUILT_UP_CLASS:
        m = valid & (wc == code)
        cls[m] = 2
        builtup_mask |= m

    for code in SPARSE_BARE_CLASS:
        m = valid & (wc == code)
        cls[m] = 3
        sparse_mask |= m

    veg = np.isin(wc, list(BURNABLE_VEG_CLASSES)) & valid
    burnable_mask |= veg
    cls[veg & (slope < 15.0)] = 4
    cls[veg & (slope >= 15.0) & (slope < 25.0)] = 5
    cls[veg & (slope >= 25.0) & (slope < 35.0)] = 6
    cls[veg & (slope >= 35.0)] = 7

    counts_raw = np.bincount(cls.ravel(), minlength=8).tolist()
    class_counts = {LANDSCAPE_CLASSES[i][0]: int(counts_raw[i]) for i in range(8)}
    class_areas_km2 = {k: round(v * cell_area_km2, 4) for k, v in class_counts.items()}

    total = int(cls.size)
    valid_n = int(valid.sum())
    burn_n = int(burnable_mask.sum())
    non_burn_n = int(non_burnable_mask.sum())
    built_n = int(builtup_mask.sum())
    sparse_n = int(sparse_mask.sum())

    # Burnable land cover breakdown (native ESA WorldCover labels — NO FBFM40!)
    wc_vals, wc_cnts = np.unique(wc[valid], return_counts=True) if valid_n else (np.array([]), np.array([]))
    lc_breakdown = [
        {
            "worldcover_code": int(code),
            "label": WORLDCOVER_LABELS.get(int(code), f"Class {int(code)}"),
            "count": int(cnt),
            "area_km2": round(int(cnt) * cell_area_km2, 4),
            "pct_of_valid": round(100.0 * int(cnt) / max(1, valid_n), 1),
            "handling": (
                "non_burnable_masked" if int(code) in (NON_BURNABLE_WATER | NON_BURNABLE_SNOW_ICE | NON_BURNABLE_TIDAL)
                else "mixed_wui_caution" if int(code) in BUILT_UP_CLASS
                else "sparse_low_fuel" if int(code) in SPARSE_BARE_CLASS
                else "burnable_vegetation"
            ),
        }
        for code, cnt in sorted(zip(wc_vals.tolist(), wc_cnts.tolist()), key=lambda x: -x[1])
    ]

    ndmi_summary: dict[str, Any] = {"available": False}
    ndmi_cls = None
    if ndmi is not None:
        ok = np.isfinite(ndmi) & valid
        if ok.any():
            ndmi_cls = classify_ndmi(np.where(valid, ndmi, np.nan))
            nc_raw = np.bincount(ndmi_cls.ravel(), minlength=6).tolist()
            ndmi_summary = {
                "available": True,
                "valid_cells": int(ok.sum()),
                "missing_cells": int(total - int(ok.sum())),
                "mean": round(float(np.nanmean(ndmi[ok])), 3),
                "min": round(float(np.nanmin(ndmi[ok])), 3),
                "max": round(float(np.nanmax(ndmi[ok])), 3),
                "class_counts": {NDMI_CLASSES[i][0]: int(nc_raw[i]) for i in range(6)},
            }

    ndvi_summary: dict[str, Any] = {"available": False}
    if ndvi is not None:
        ok_v = np.isfinite(ndvi) & valid
        if ok_v.any():
            ndvi_summary = {
                "available": True,
                "valid_cells": int(ok_v.sum()),
                "missing_cells": int(total - int(ok_v.sum())),
                "mean": round(float(np.nanmean(ndvi[ok_v])), 3),
                "min": round(float(np.nanmin(ndvi[ok_v])), 3),
                "max": round(float(np.nanmax(ndvi[ok_v])), 3),
            }

    return {
        "landscape_class_grid": cls,
        "burnable_mask": burnable_mask,
        "non_burnable_mask": non_burnable_mask,
        "builtup_wui_mask": builtup_mask,
        "sparse_bare_mask": sparse_mask,
        "ndmi_class_grid": ndmi_cls,
        "summary": {
            "method": "separate_physical_descriptors_v1 (non-multiplied with FWI)",
            "total_cells": total,
            "valid_cells": valid_n,
            "burnable_cells": burn_n,
            "burnable_pct": round(100.0 * burn_n / max(1, total), 1),
            "non_burnable_masked_cells": non_burn_n,
            "builtup_wui_cells": built_n,
            "sparse_bare_cells": sparse_n,
            "slope_mean_deg": round(float(np.nanmean(slope[valid])), 1) if valid_n else None,
            "slope_max_deg": round(float(np.nanmax(slope[valid])), 1) if valid_n else None,
            "slope_p90_deg": round(float(np.nanpercentile(slope[valid], 90)), 1) if valid_n else None,
            "steep_burnable_pct": round(100.0 * float((burnable_mask & (slope >= 25.0)).sum()) / max(1, burn_n), 1) if burn_n else 0.0,
            "class_counts": class_counts,
            "class_areas_km2": class_areas_km2,
            "landcover_breakdown": lc_breakdown,
            "ndmi": ndmi_summary,
            "ndvi": ndvi_summary,
            "mixed_urban_note": (
                "WorldCover Built-up (class 50) cells at ~100 m display scale often mix structures with trees, "
                "gardens, or scrub. They are flagged separately as 'Built-up / mixed WUI caution' rather than "
                "assumed completely non-burnable."
            ),
            "fuel_mapping_note": (
                "Native ESA WorldCover 10 m classes are reported directly. Indian vegetation is NOT mapped to "
                "US FBFM40 as a validated fuel model."
            ),
        },
    }
