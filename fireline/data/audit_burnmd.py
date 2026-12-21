"""Streaming audit of the locally downloaded BurnMD shapefile dataset."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union  # noqa: F401
from tqdm import tqdm

from fireline.core.logging import get_logger
from fireline.data.discovery import discover_burnmd_shapefiles

logger = get_logger(__name__)

# US state name -> 2-letter postal code for cross-dataset overlap checking
STATE_ABBR: dict[str, str] = {
    "Arizona": "AZ",
    "California": "CA",
    "Colorado": "CO",
    "Idaho": "ID",
    "Montana": "MT",
    "Nevada": "NV",
    "New Mexico": "NM",
    "Oregon": "OR",
    "Utah": "UT",
    "Washington": "WA",
    "Wyoming": "WY",
}

# Keywords indicative of firefighting operational / trajectory / containment fields
OPERATIONAL_KEYWORDS = (
    "contain",
    "control",
    "line",
    "dozer",
    "hand",
    "retard",
    "drop",
    "crew",
    "engine",
    "agent",
    "resource",
    "capacity",
    "cooldown",
    "traj",
    "helic",
    "tanker",
    "method",
    "status",
    "delete",
    "featurecat",
)


def _normalize_fire_name(name: str | None) -> str:
    if not name:
        return ""
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()
    # Strip trailing generic tokens like "fire" or "complex" for fuzzy matching check
    cleaned = re.sub(r"\b(fire|complex)\b$", "", cleaned).strip()
    return cleaned


def audit_burnmd(
    burnmd_dir: Path,
    repo_root: Path,
    pyrostack_inventory: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Audit BurnMD shapefiles, operational attributes, CRS completeness, and PyroStack overlap."""
    logger.info("Discovering BurnMD shapefiles under %s", burnmd_dir)
    refs = discover_burnmd_shapefiles(burnmd_dir, repo_root)
    logger.info("Found %d BurnMD shapefiles (excluding __MACOSX)", len(refs))

    records: list[dict[str, Any]] = []
    schema_columns_by_kind: dict[str, Counter[str]] = defaultdict(Counter)
    geom_types_by_kind: dict[str, Counter[str]] = defaultdict(Counter)
    feature_cat_counts: dict[str, Counter[str]] = defaultdict(Counter)
    crs_counts: Counter[str] = Counter()
    corrupt_files: list[dict[str, str]] = []
    date_values: list[pd.Timestamp] = []

    incident_keys: set[tuple[str, int, str]] = set()
    incident_bboxes: dict[tuple[str, int, str], tuple[float, float, float, float]] = {}
    operational_columns_found: set[str] = set()
    control_line_keywords_found: Counter[str] = Counter()

    for ref in tqdm(refs, desc="Auditing BurnMD", unit="shp"):
        rec: dict[str, Any] = {
            "state": ref.state,
            "state_abbr": STATE_ABBR.get(ref.state, "UNK"),
            "year": ref.year,
            "scope": ref.scope,
            "fire_name": ref.fire_name,
            "layer_kind": ref.layer_kind,
            "rel_path": ref.rel_path,
            "has_dbf": ref.has_dbf,
            "has_shx": ref.has_shx,
            "has_cpg": ref.has_cpg,
            "has_prj": ref.has_prj,
            "crs": None,
            "n_features": 0,
            "n_empty_geom": 0,
            "n_invalid_geom": 0,
            "geom_types": "",
            "columns": "",
            "date_min": None,
            "date_max": None,
            "read_ok": True,
            "error": None,
        }
        if ref.scope == "incident" and ref.fire_name:
            incident_keys.add((ref.state, ref.year, ref.fire_name))

        try:
            gdf = gpd.read_file(ref.abs_path)
            crs_str = str(gdf.crs) if gdf.crs is not None else "MISSING"
            rec["crs"] = crs_str
            crs_counts[crs_str] += 1
            rec["n_features"] = int(len(gdf))

            non_geom_cols = [c for c in gdf.columns if c != "geometry"]
            rec["columns"] = ";".join(non_geom_cols)
            for col in non_geom_cols:
                schema_columns_by_kind[ref.layer_kind][col] += 1
                col_l = col.lower()
                if any(kw in col_l for kw in OPERATIONAL_KEYWORDS):
                    operational_columns_found.add(col)

            if len(gdf) > 0:
                rec["n_empty_geom"] = int(gdf.geometry.is_empty.sum() + gdf.geometry.isna().sum())
                rec["n_invalid_geom"] = int((~gdf.geometry.is_valid).sum())
                gtypes = gdf.geometry.geom_type.dropna().value_counts().to_dict()
                rec["geom_types"] = ";".join(f"{k}:{v}" for k, v in gtypes.items())
                for gt, cnt in gtypes.items():
                    geom_types_by_kind[ref.layer_kind][str(gt)] += int(cnt)

                # Track bounds for cross-dataset overlap check (if CRS exists)
                if ref.scope == "incident" and ref.fire_name and gdf.crs is not None:
                    try:
                        b4326 = gdf.to_crs("EPSG:4326").total_bounds
                        key = (ref.state, ref.year, ref.fire_name)
                        if key not in incident_bboxes:
                            incident_bboxes[key] = tuple(float(x) for x in b4326)
                    except Exception:  # noqa: BLE001
                        pass

                # Inspect FeatureCat / MapMethod / Label style categorical fields
                for cat_col in ("FeatureCat", "FEATURECAT", "type", "Type", "MapMethod", "Status"):
                    if cat_col in gdf.columns:
                        vals = gdf[cat_col].dropna().astype(str).value_counts().head(25)
                        for v, cnt in vals.items():
                            feature_cat_counts[f"{ref.layer_kind}.{cat_col}"][v] += int(cnt)
                            vl = v.lower()
                            for kw in (
                                "line",
                                "dozer",
                                "hand",
                                "retard",
                                "burnout",
                                "backfire",
                                "perimeter",
                                "spot",
                                "drop",
                                "escape",
                            ):
                                if kw in vl:
                                    control_line_keywords_found[kw] += int(cnt)

                # Extract date range from common date columns
                dt_found: list[pd.Timestamp] = []
                for dcol in gdf.columns:
                    dl = dcol.lower()
                    if any(k in dl for k in ("date", "time", "datetime", "created", "poly")):
                        parsed = pd.to_datetime(gdf[dcol], errors="coerce", format="mixed")
                        valid = parsed.dropna()
                        # Filter out bogus sentinel years like 1899 or 9999
                        valid = valid[(valid.dt.year >= 2015) & (valid.dt.year <= 2025)]
                        if len(valid) > 0:
                            dt_found.extend([valid.min(), valid.max()])
                if dt_found:
                    rec["date_min"] = min(dt_found).isoformat()
                    rec["date_max"] = max(dt_found).isoformat()
                    date_values.extend(dt_found)
        except Exception as exc:  # noqa: BLE001
            rec["read_ok"] = False
            rec["error"] = f"{type(exc).__name__}: {exc}"
            corrupt_files.append({"file": ref.rel_path, "error": rec["error"]})

        records.append(rec)

    df = pd.DataFrame(records)

    # Check shared incidents with PyroStack (especially 2019 temporal overlap)
    overlap_matches: list[dict[str, Any]] = []
    if pyrostack_inventory is not None and not pyrostack_inventory.empty:
        ps_2019 = pyrostack_inventory[pyrostack_inventory["year"] == 2019].copy()
        ps_lookup: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for row in ps_2019.to_dict(orient="records"):
            nname = _normalize_fire_name(row.get("incid_name"))
            if nname:
                ps_lookup[(str(row["state"]), nname)].append(row)

        burnmd_2019_fires = sorted({k for k in incident_keys if k[1] == 2019})
        for state, yr, fname in burnmd_2019_fires:
            st_abbr = STATE_ABBR.get(state, "UNK")
            nname = _normalize_fire_name(fname)
            # Name match in same state & year
            for ps_row in ps_lookup.get((st_abbr, nname), []):
                overlap_matches.append(
                    {
                        "match_type": "state_year_name",
                        "burnmd_state": state,
                        "burnmd_year": yr,
                        "burnmd_fire": fname,
                        "pyrostack_event_id": ps_row["event_id"],
                        "pyrostack_name": ps_row["incid_name"],
                    }
                )
            # Also spatial bbox overlap check if bbox available and not already name-matched
            if (state, yr, fname) in incident_bboxes:
                bx0, by0, bx1, by1 = incident_bboxes[(state, yr, fname)]
                sub = ps_2019[ps_2019["state"] == st_abbr]
                for ps_row in sub.to_dict(orient="records"):
                    if any(pd.isna(ps_row.get(k)) for k in ("lon0", "lon1", "lat0", "lat1")):
                        continue
                    px0, px1 = float(ps_row["lon0"]), float(ps_row["lon1"])
                    py0, py1 = float(ps_row["lat0"]), float(ps_row["lat1"])
                    intersects = not (bx1 < px0 or bx0 > px1 or by1 < py0 or by0 > py1)
                    if intersects:
                        already = any(
                            m["burnmd_fire"] == fname
                            and m["pyrostack_event_id"] == ps_row["event_id"]
                            for m in overlap_matches
                        )
                        if not already:
                            overlap_matches.append(
                                {
                                    "match_type": "spatial_bbox_overlap_2019",
                                    "burnmd_state": state,
                                    "burnmd_year": yr,
                                    "burnmd_fire": fname,
                                    "pyrostack_event_id": ps_row["event_id"],
                                    "pyrostack_name": ps_row["incid_name"],
                                }
                            )

    inc_by_year = Counter(k[1] for k in incident_keys)
    inc_by_state = Counter(k[0] for k in incident_keys)

    # Specifically summarize availability of operational fields
    summary: dict[str, Any] = {
        "dataset": "BurnMD",
        "total_shapefiles": int(len(df)),
        "state_summary_shapefiles": int((df["scope"] == "state_summary").sum()),
        "incident_shapefiles": int((df["scope"] == "incident").sum()),
        "unique_incidents": int(len(incident_keys)),
        "incidents_by_year": {str(k): int(v) for k, v in sorted(inc_by_year.items())},
        "incidents_by_state": {str(k): int(v) for k, v in sorted(inc_by_state.items())},
        "layer_kind_counts": {str(k): int(v) for k, v in df["layer_kind"].value_counts().items()},
        "missing_prj_count": int((~df["has_prj"]).sum()),
        "missing_dbf_count": int((~df["has_dbf"]).sum()),
        "missing_shx_count": int((~df["has_shx"]).sum()),
        "missing_cpg_count": int((~df["has_cpg"]).sum()),
        "read_failures_count": int(len(corrupt_files)),
        "read_failures_sample": corrupt_files[:20],
        "crs_counts": dict(crs_counts),
        "total_invalid_geometries": int(df["n_invalid_geom"].sum()),
        "total_empty_geometries": int(df["n_empty_geom"].sum()),
        "geom_types_by_kind": {k: dict(v) for k, v in geom_types_by_kind.items()},
        "top_columns_by_kind": {
            k: dict(v.most_common(25)) for k, v in schema_columns_by_kind.items()
        },
        "operational_columns_detected": sorted(operational_columns_found),
        "feature_cat_top_values": {
            k: dict(v.most_common(25)) for k, v in feature_cat_counts.items()
        },
        "control_line_keyword_hits": dict(control_line_keywords_found.most_common(20)),
        "date_coverage": {
            "min": min(date_values).isoformat() if date_values else None,
            "max": max(date_values).isoformat() if date_values else None,
        },
        "pyrostack_2019_overlap_matches": overlap_matches,
        "pyrostack_2019_overlap_count": len(overlap_matches),
        "operational_completeness_assessment": {
            "has_fire_perimeters": "polygons" in df["layer_kind"].values,
            "has_containment_or_control_lines": "lines" in df["layer_kind"].values,
            "has_agent_trajectories": False,
            "has_resource_capacities_or_cooldowns": False,
            "note": (
                "BurnMD contains NIFC/wildland-fire GIS incident polygons, lines, and points "
                "(e.g., FeatureCat categories). It does NOT provide per-agent firefighting "
                "trajectories, fleet counts, water/retardant capacities, or cooldown histories."
            ),
        },
    }
    logger.info(
        "BurnMD audit done: %d shapefiles, %d unique incidents, %d missing .prj, %d PyroStack-2019 overlaps",
        summary["total_shapefiles"],
        summary["unique_incidents"],
        summary["missing_prj_count"],
        summary["pyrostack_2019_overlap_count"],
    )
    return df, summary


def save_burnmd_audit(df: pd.DataFrame, summary: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "burnmd_inventory.csv", index=False)
    with (out_dir / "burnmd_audit.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
