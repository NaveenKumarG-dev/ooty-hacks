"""Retrospective context only. Never import operational records into simulation."""

from pathlib import Path
import pandas as pd
import geopandas as gpd
import numpy as np

ROOT = Path("datasets/BurnMD/BurnMD")
OUT = Path("reports/phase_4")
CATS = [
    "Completed Dozer Line",
    "Completed Hand Line",
    "Completed Line",
    "Staging Area",
    "Helispot",
    "Water Source",
    "Aerial Retardant Drop",
    "Dip Site",
]


def inspect(path):
    d = gpd.read_file(path)
    base = dict(file=path.name, n=len(d), crs=str(d.crs))
    if not path.with_suffix(".prj").exists() or d.crs is None or d.crs.to_epsg() not in (4326, 3857):
        return dict(**base, reason="unknown CRS"), None
    line = "_LINES_" in path.name
    time = "LineDateTi" if line else "PointDateT"
    if not {"FeatureCat", "DeleteThis", "RepairStat", time}.issubset(d.columns):
        return dict(**base, reason="missing fields"), None
    d = d.loc[
        (d.DeleteThis == "No")
        & d.FeatureCat.isin(CATS)
        & d.RepairStat.fillna("Unknown").isin(
            ["Unknown", "No Repair Needed", "In Use - Fire Management", "Completed - Inspected"]
        )
    ].copy()
    stamp = pd.to_datetime(d[time], errors="coerce")
    d = d.loc[stamp.dt.year == 2019].copy()
    d["date"] = stamp.loc[d.index].dt.date
    broken = int((~d.is_valid).sum())
    d.geometry = d.geometry.make_valid()
    types = ["LineString", "MultiLineString"] if line else ["Point", "MultiPoint"]
    d = d.loc[d.is_valid & ~d.is_empty & d.geom_type.isin(types)].to_crs(4326)
    b = d.bounds
    d = d.loc[(b.minx >= -125) & (b.maxx <= -100) & (b.miny >= 30) & (b.maxy <= 50)].copy()
    d["m"] = d.to_crs(5070).length if line else np.nan
    return dict(**base, reason="reviewed", invalid=broken, retained=len(d)), pd.DataFrame(
        d[["FeatureCat", "date", "m"]]
    )


if __name__ == "__main__":
    rows = []
    frames = []
    for path in sorted(ROOT.glob("*/2019/*.shp")):
        if "_LINES_" not in path.name and "_POINTS_" not in path.name:
            continue
        row, frame = inspect(path)
        rows.append(row)
        if frame is not None:
            frames.append(frame)
    pd.DataFrame(rows).to_csv(OUT / "burnmd_files.csv", index=False)
    d = (
        pd.concat(frames)
        .groupby("FeatureCat")
        .agg(
            features=("date", "size"),
            first=("date", "min"),
            last=("date", "max"),
            median_m=("m", "median"),
            total_m=("m", lambda x: x.sum(min_count=1)),
        )
    )
    print(d)
    d.to_csv(OUT / "burnmd.csv")
