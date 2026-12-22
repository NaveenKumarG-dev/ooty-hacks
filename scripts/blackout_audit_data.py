"""Gate 1: Comprehensive SHA-256 manifest and data-quality EDA for THE BLACKOUT."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RAW = Path("datasets/blackout/raw")
OUT = Path("reports/blackout")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files_info: dict[str, Any] = {}
    for p in sorted(RAW.rglob("*.csv")):
        rel = str(p.relative_to(RAW)).replace("\\", "/")
        df = pd.read_csv(p)
        files_info[rel] = {
            "rows": int(len(df)),
            "cols": list(df.columns),
            "bytes": int(p.stat().st_size),
            "sha256": sha256(p),
        }

    # Detailed inspection
    cal = pd.read_csv(RAW / "calibration_truth.csv")
    ck = pd.read_csv(RAW / "checkpoints.csv")
    sc = pd.read_csv(RAW / "scenario_catalog.csv")
    ss = pd.read_csv(RAW / "sensor_sources.csv")
    ht = pd.read_csv(RAW / "core_reference/historical_transitions.csv")
    res = pd.read_csv(RAW / "core_reference/resources.csv")
    ter = pd.read_csv(RAW / "core_reference/terrain.csv")
    cw = pd.read_csv(RAW / "core_reference/weather.csv")
    tp = pd.read_csv(RAW / "thermal_packets.csv")
    wp = pd.read_csv(RAW / "weather_packets.csv")

    print("=== FILE ROW COUNTS & COLUMNS ===")
    for k, v in files_info.items():
        print(f"  {k:45s} rows={v['rows']:6d} cols={v['cols']}")

    print("\n=== TERRAIN EDA ===")
    print("head:\n", ter.head(5).to_string())
    print("dup cell_id:", int(ter.duplicated("cell_id").sum()))
    print("dup exact rows:", int(ter.duplicated().sum()))
    print("unique cell_id:", int(ter["cell_id"].nunique()))
    print("nulls:\n", ter.isna().sum().to_dict())
    print("dtypes:\n", ter.dtypes.to_dict())
    for col in ter.columns:
        if not pd.api.types.is_numeric_dtype(ter[col]) or ter[col].nunique() <= 15:
            print(f"  {col} values:", ter[col].value_counts(dropna=False).head(10).to_dict())
        else:
            vals = pd.to_numeric(ter[col], errors="coerce")
            print(f"  {col} min={vals.min()} p5={vals.quantile(0.05)} med={vals.median()} p95={vals.quantile(0.95)} max={vals.max()} n(-999)={int((vals==-999).sum())}")

    # Check rock cells vs CAL01 burnable
    cal_b = cal[cal["cutoff_step"] == 18][["cell_id", "burnable"]].drop_duplicates()
    ter_u = ter.drop_duplicates("cell_id").merge(cal_b, on="cell_id", how="left")
    if "fuel_type" in ter_u.columns:
        print("fuel_type vs burnable:\n", pd.crosstab(ter_u["fuel_type"].fillna("MISSING"), ter_u["burnable"], dropna=False))
    elif "land_cover" in ter_u.columns:
        print("land_cover vs burnable:\n", pd.crosstab(ter_u["land_cover"].fillna("MISSING"), ter_u["burnable"], dropna=False))
    # Check duplicate terrain rows: do they conflict?
    dup_cells = ter[ter.duplicated("cell_id", keep=False)].sort_values("cell_id")
    n_conflicting_ter = 0
    for cid, g in dup_cells.groupby("cell_id"):
        if g.drop_duplicates().shape[0] > 1:
            n_conflicting_ter += 1
    print(f"Conflicting duplicate terrain cell_ids: {n_conflicting_ter} / {dup_cells['cell_id'].nunique()}")

    print("\n=== HISTORICAL TRANSITIONS EDA ===")
    print("head:\n", ht.head(5).to_string())
    print("unique scenarios:", int(ht["scenario_id"].nunique()))
    print("nulls:", ht.isna().sum().to_dict())
    print("target rate:", float(ht["ignited_next_step"].mean()))
    for col in ["fuel_density", "moisture", "slope_deg", "wind_toward_target_ms", "distance_m"]:
        if col in ht.columns:
            print(f"  {col}: min={ht[col].min()} med={ht[col].median()} max={ht[col].max()} n(-999)={int((ht[col]==-999).sum())} unique_if_small={ht[col].nunique() if ht[col].nunique()<=10 else 'many'}")
            if ht[col].nunique() <= 10:
                print("    counts:", ht[col].value_counts(dropna=False).to_dict())

    print("\n=== CORE WEATHER EDA ===")
    print("head:\n", cw.head(5).to_string())
    print("dup exact:", int(cw.duplicated().sum()))
    print("nulls:", cw.isna().sum().to_dict())
    for col in cw.columns:
        if not pd.api.types.is_numeric_dtype(cw[col]) or cw[col].nunique() <= 10:
            print(f"  {col}:", cw[col].value_counts(dropna=False).head(10).to_dict())
        else:
            print(f"  {col}: min={cw[col].min()} med={cw[col].median()} max={cw[col].max()} n(-999)={int((cw[col]==-999).sum())}")

    print("\n=== THERMAL PACKETS EDA ===")
    print("head:\n", tp.head(5).to_string())
    print("by scenario:", tp["scenario_id"].value_counts().to_dict())
    print("by source:", tp["source_id"].value_counts().to_dict())
    print("dup exact:", int(tp.duplicated().sum()))
    if "packet_id" in tp.columns:
        print("dup packet_id:", int(tp.duplicated("packet_id").sum()))
    print("nulls:", tp.isna().sum().to_dict())
    for col in [c for c in tp.columns if "unit" in c or "hint" in c or "quality" in c or "status" in c or "flag" in c]:
        print(f"  {col}:", tp[col].value_counts(dropna=False).head(15).to_dict())
    val_col = [c for c in tp.columns if "thermal" in c and "unit" not in c][0]
    unit_col = [c for c in tp.columns if "unit" in c][0]
    print(f"  {val_col} raw null={int(tp[val_col].isna().sum())} n(-999)={int((tp[val_col]==-999).sum())}")
    norm = np.where(tp[unit_col] == "pct", tp[val_col] / 100.0, tp[val_col])
    print(f"  normalized <0: {int(np.nansum(norm < 0))}, >1: {int(np.nansum(norm > 1))}, in [0,1]: {int(np.nansum((norm>=0)&(norm<=1)))}")
    delay = tp["available_step"] - tp["event_step"]
    print(f"  delay min={delay.min()} med={delay.median()} p95={delay.quantile(0.95)} max={delay.max()} n(delay>0)={int((delay>0).sum())}")
    print(f"  event_step range: {tp['event_step'].min()}..{tp['event_step'].max()}, available_step range: {tp['available_step'].min()}..{tp['available_step'].max()}")
    # Check duplicate packet_ids: do they differ?
    if "packet_id" in tp.columns:
        dp = tp[tp.duplicated("packet_id", keep=False)]
        n_conf = sum(1 for _, g in dp.groupby("packet_id") if g.drop_duplicates().shape[0] > 1)
        print(f"  conflicting dup packet_ids: {n_conf} / {dp['packet_id'].nunique()}")

    print("\n=== WEATHER PACKETS EDA ===")
    print("head:\n", wp.head(5).to_string())
    print("by scenario:", wp["scenario_id"].value_counts().to_dict())
    print("dup exact:", int(wp.duplicated().sum()))
    if "packet_id" in wp.columns:
        print("dup packet_id:", int(wp.duplicated("packet_id").sum()))
    print("nulls:", wp.isna().sum().to_dict())
    for col in wp.columns:
        if not pd.api.types.is_numeric_dtype(wp[col]) or wp[col].nunique() <= 10:
            print(f"  {col}:", wp[col].value_counts(dropna=False).head(10).to_dict())
        else:
            print(f"  {col}: min={wp[col].min()} p5={wp[col].quantile(0.05)} med={wp[col].median()} p95={wp[col].quantile(0.95)} max={wp[col].max()} n(-999)={int((wp[col]==-999).sum())}")
    wdelay = wp["available_step"] - wp["event_step"]
    print(f"  wp delay min={wdelay.min()} med={wdelay.median()} max={wdelay.max()} n(delay>0)={int((wdelay>0).sum())}")

    print("\n=== CAL01 TRUTH EDA ===")
    for step, g in cal.groupby("cutoff_step"):
        print(
            f"  step={step:2d}: burnable={int(g['burnable'].sum())} "
            f"burning={int(g['burning_now'].sum()):4d} affected={int(g['affected_now'].sum()):4d} "
            f"new3={int(g['new_affected_3'].sum()):4d} new6={int(g['new_affected_6'].sum()):4d} "
            f"non_burn_aff={int(g.loc[g['burnable']==0, 'affected_now'].sum())}"
        )
    # Check CAL01 burning duration insight: cells affected at step 18, are they still burning at step 30, 42?
    c18 = cal[cal["cutoff_step"] == 18].set_index("cell_id")
    c30 = cal[cal["cutoff_step"] == 30].set_index("cell_id")
    c42 = cal[cal["cutoff_step"] == 42].set_index("cell_id")
    c54 = cal[cal["cutoff_step"] == 54].set_index("cell_id")
    c66 = cal[cal["cutoff_step"] == 66].set_index("cell_id")
    aff18 = c18.index[c18["affected_now"] == 1]
    print(f"  Cells affected at t=18 ({len(aff18)}): burning at t=18={int(c18.loc[aff18,'burning_now'].sum())}, t=30={int(c30.loc[aff18,'burning_now'].sum())}, t=42={int(c42.loc[aff18,'burning_now'].sum())}, t=54={int(c54.loc[aff18,'burning_now'].sum())}")
    new18_30 = c30.index[(c30["affected_now"] == 1) & (c18["affected_now"] == 0)]
    print(f"  Cells newly affected in (18,30] ({len(new18_30)}): burning at t=30={int(c30.loc[new18_30,'burning_now'].sum())}, t=42={int(c42.loc[new18_30,'burning_now'].sum())}, t=54={int(c54.loc[new18_30,'burning_now'].sum())}")
    new30_42 = c42.index[(c42["affected_now"] == 1) & (c30["affected_now"] == 0)]
    print(f"  Cells newly affected in (30,42] ({len(new30_42)}): burning at t=42={int(c42.loc[new30_42,'burning_now'].sum())}, t=54={int(c54.loc[new30_42,'burning_now'].sum())}, t=66={int(c66.loc[new30_42,'burning_now'].sum())}")

    # Save manifest
    pdf_path = Path("PS1_THE_BLACKOUT_Participant_Release.pdf")
    zip_path = Path("PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip")
    manifest = {
        "mission": "THE BLACKOUT — Resilient Wildfire Intelligence Under Partial Observability",
        "source_pdf": str(pdf_path) if pdf_path.exists() else None,
        "source_pdf_sha256": sha256(pdf_path) if pdf_path.exists() else None,
        "source_zip": str(zip_path) if zip_path.exists() else None,
        "source_zip_sha256": sha256(zip_path) if zip_path.exists() else None,
        "files": files_info,
        "data_quality_summary": {
            "terrain_dup_cell_ids": int(ter.duplicated("cell_id").sum()),
            "terrain_conflicting_cell_ids": int(n_conflicting_ter),
            "core_weather_dup_exact": int(cw.duplicated().sum()),
            "thermal_dup_exact": int(tp.duplicated().sum()),
            "thermal_missing_raw": int(tp[val_col].isna().sum()),
            "thermal_sentinel_neg999": int((tp[val_col] == -999).sum()),
            "thermal_out_of_bounds_norm": int(np.nansum((norm < 0) | (norm > 1))),
            "weather_packets_dup_exact": int(wp.duplicated().sum()),
            "historical_transitions_null_moisture": int(ht["moisture"].isna().sum()),
            "thermal_max_delay_steps": int(delay.max()),
            "weather_max_delay_steps": int(wdelay.max()),
        },
        "cal01_only_calibration_enforced": True,
        "blind_scenarios_tuned_on": False,
        "pyrostack_2024_accessed": False,
    }
    (OUT / "DATASET_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("\nSaved reports/blackout/DATASET_MANIFEST.json")


if __name__ == "__main__":
    main()
