"""Retrospective BurnMD 2019 fireline effectiveness assessment (Gannon et al., 2020, R10).

Strictly retrospective and descriptive:
- Uses ONLY approved 2019 BurnMD per-fire directories containing both polygons and lines.
- Never feeds historical mitigation geometries into any autonomous planner.
- Never infers causal area saved from coincidence between line geometry and final perimeter.
- Evaluates sensitivity across spatial tolerances (50 m, 100 m, 200 m in EPSG:5070).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.ops import unary_union

BURNMD_ROOT = Path("datasets/BurnMD/BurnMD")
OUT_DIR = Path("reports/phase_8_3")
MITIGATION_CATS = {
    "Completed Dozer Line",
    "Completed Hand Line",
    "Completed Line",
    "Completed Mixed Construction Line",
    "Road as Completed Line",
    "Natural Barrier as Line",
    "Completed Fuel Break",
    "Aerial Retardant Drop",
}
ACCEPTED_REPAIR = {
    "Unknown",
    "No Repair Needed",
    "In Use - Fire Management",
    "Completed - Inspected",
}
TOLERANCES_M = (50.0, 100.0, 200.0)
MIN_SAMPLE_M = 20.0


def _classify_segment(
    geom: Any,
    final_poly: Any,
    poly_buf: Any,
    tol_m: float,
) -> dict[str, float]:
    """Sample a line geometry at <=20 m spacing and classify as held/breached/not_engaged/indeterminate.

    Heuristic geospatial screen inspired by Gannon et al. (2020):
    - Inside final polygon minus buffer => engaged_breached (overrun).
    - Within tolerance band of final perimeter boundary => engaged_held.
    - Outside final polygon plus buffer => not_engaged (never reached by fire).
    """
    length = float(geom.length)
    if length <= 0 or not np.isfinite(length):
        return {"held": 0.0, "breached": 0.0, "not_engaged": 0.0, "indeterminate": 0.0}
    n_pts = max(3, int(np.ceil(length / MIN_SAMPLE_M)) + 1)
    dists = np.linspace(0.0, length, n_pts)
    seg_len = length / max(1, n_pts - 1)
    inner = final_poly.buffer(-tol_m)
    counts = {"held": 0, "breached": 0, "not_engaged": 0, "indeterminate": 0}
    for d in dists:
        pt = geom.interpolate(float(d))
        if pt.is_empty:
            counts["indeterminate"] += 1
        elif (not inner.is_empty) and inner.contains(pt):
            counts["breached"] += 1
        elif poly_buf.contains(pt):
            counts["held"] += 1
        else:
            counts["not_engaged"] += 1
    total = sum(counts.values())
    return {k: length * (v / max(1, total)) for k, v in counts.items()}


def assess_fire(fire_dir: Path, state: str, tol_m: float) -> dict[str, Any] | None:
    line_files = sorted(fire_dir.glob("*_LINES.shp"))
    poly_files = sorted(fire_dir.glob("*_POLYGONS.shp"))
    if not line_files or not poly_files:
        return None
    try:
        lines = gpd.read_file(line_files[0])
        polys = gpd.read_file(poly_files[0])
    except Exception:
        return None
    if lines.empty or polys.empty or lines.crs is None or polys.crs is None:
        return None
    if "FeatureCat" not in lines.columns or "DeleteThis" not in lines.columns:
        return None
    if "DeleteThis" not in polys.columns:
        return None

    # Filter mitigation lines with conservative status checks.
    rep_col = lines["RepairStat"].fillna("Unknown") if "RepairStat" in lines.columns else "Unknown"
    mit = lines.loc[
        (lines["DeleteThis"] == "No")
        & lines["FeatureCat"].isin(MITIGATION_CATS)
        & (rep_col.isin(ACCEPTED_REPAIR) if isinstance(rep_col, pd.Series) else True)
    ].copy()
    if mit.empty:
        return None

    # Filter valid 2019 polygons and take the largest approved/final extent polygon.
    pf = polys.loc[polys["DeleteThis"] == "No"].copy()
    if "GISAcres" in pf.columns:
        pf["GISAcres"] = pd.to_numeric(pf["GISAcres"], errors="coerce")
        pf = pf.sort_values("GISAcres", ascending=False)
    if pf.empty:
        return None
    pf = pf.to_crs(5070)
    mit = mit.to_crs(5070)
    pf["geometry"] = pf.geometry.make_valid()
    mit["geometry"] = mit.geometry.make_valid()
    pf = pf.loc[pf.is_valid & ~pf.is_empty & pf.geom_type.isin(["Polygon", "MultiPolygon"])]
    mit = mit.loc[mit.is_valid & ~mit.is_empty & mit.geom_type.isin(["LineString", "MultiLineString"])]
    if pf.empty or mit.empty:
        return None

    # Identify earliest/latest timestamp availability for indeterminacy flagging.
    poly_dates = (
        pd.to_datetime(pf["PolygonDat"], errors="coerce")
        if "PolygonDat" in pf.columns
        else pd.Series(dtype="datetime64[ns]")
    )
    has_poly_date = bool(poly_dates.notna().any())
    max_poly_date = poly_dates.max() if has_poly_date else pd.NaT

    final_poly = unary_union([pf.iloc[0].geometry])
    poly_buf = final_poly.buffer(tol_m)
    totals = {"held": 0.0, "breached": 0.0, "not_engaged": 0.0, "indeterminate": 0.0}
    n_lines = 0
    for _, row in mit.iterrows():
        line_date = pd.to_datetime(row.get("LineDateTi"), errors="coerce") if "LineDateTi" in mit.columns else pd.NaT
        geom = row.geometry
        # Lines recorded strictly after latest perimeter date or missing date when ambiguous -> indeterminate!
        if pd.isna(line_date) or (has_poly_date and line_date > max_poly_date):
            totals["indeterminate"] += float(geom.length)
            n_lines += 1
            continue
        res = _classify_segment(geom, final_poly, poly_buf, tol_m)
        for k, v in res.items():
            totals[k] += v
        n_lines += 1

    l_total = sum(totals.values())
    l_engaged = totals["held"] + totals["breached"]
    l_assessable = l_engaged + totals["not_engaged"]
    return {
        "state": state,
        "fire_name": fire_dir.name,
        "tolerance_m": tol_m,
        "n_mitigation_features": n_lines,
        "final_poly_area_km2": float(final_poly.area / 1e6),
        "L_held_m": totals["held"],
        "L_breached_m": totals["breached"],
        "L_not_engaged_m": totals["not_engaged"],
        "L_indeterminate_m": totals["indeterminate"],
        "L_total_m": l_total,
        "L_engaged_m": l_engaged,
        "L_assessable_m": l_assessable,
        "held_to_engaged_ratio": (totals["held"] / l_engaged) if l_engaged > 0 else None,
        "engaged_to_total_ratio": (l_engaged / l_assessable) if l_assessable > 0 else None,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    # Strictly 2019 only (aligned with Phase 4 audit; 2024 untouched).
    for fire_dir in sorted(BURNMD_ROOT.glob("*/2019/fires/*")):
        if not fire_dir.is_dir():
            continue
        state = fire_dir.parent.parent.parent.name
        for tol in TOLERANCES_M:
            res = assess_fire(fire_dir, state, tol)
            if res is not None:
                rows.append(res)

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "burnmd_effectiveness.csv", index=False)

    summary_by_tol: dict[str, Any] = {}
    if not df.empty:
        for tol, sub in df.groupby("tolerance_m"):
            l_held = float(sub["L_held_m"].sum())
            l_breached = float(sub["L_breached_m"].sum())
            l_not = float(sub["L_not_engaged_m"].sum())
            l_ind = float(sub["L_indeterminate_m"].sum())
            l_eng = l_held + l_breached
            l_ass = l_eng + l_not
            summary_by_tol[f"{int(tol)}m"] = {
                "fires_assessed": int(len(sub)),
                "L_held_m": l_held,
                "L_breached_m": l_breached,
                "L_not_engaged_m": l_not,
                "L_indeterminate_m": l_ind,
                "L_total_m": l_held + l_breached + l_not + l_ind,
                "L_engaged_m": l_eng,
                "L_assessable_m": l_ass,
                "held_to_engaged_ratio": (l_held / l_eng) if l_eng > 0 else None,
                "engaged_to_total_ratio": (l_eng / l_ass) if l_ass > 0 else None,
            }

    payload = {
        "method": "Gannon et al. (2020) geospatial overlay adapted to BurnMD 2019",
        "year_scope": "2019_only",
        "tolerances_m": list(TOLERANCES_M),
        "causal_area_saved_claimed": False,
        "planner_exposure": "none (strictly retrospective)",
        "limitations": [
            "Day-level LineDateTi and PolygonDat cannot establish sub-daily construction timing.",
            "Observed historical final perimeters already reflect operational suppression.",
            "Possible overlapping/duplicate line updates are not deduplicated.",
            "Positional uncertainty is bounded only via tolerance sensitivity (50/100/200 m).",
        ],
        "summary_by_tolerance": summary_by_tol,
    }
    (OUT_DIR / "burnmd_effectiveness.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
