"""Incremental, streaming audit of the locally downloaded PyroStack dataset."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from tqdm import tqdm

from fireline.core.logging import get_logger
from fireline.data.discovery import (
    ALL_PYROSTACK_LAYERS,
    PYROSTACK_SUBDIRS,
    PyroStackIncidentRef,
    discover_pyrostack_incidents,
)

logger = get_logger(__name__)

# Subdirectory -> expected temporal kind
DYNAMIC_FEDS_LAYERS = set(PYROSTACK_SUBDIRS["fire_spread"])
DYNAMIC_HOURLY_LAYERS = set(PYROSTACK_SUBDIRS["low_res_climate"]) | set(
    PYROSTACK_SUBDIRS["high_res_climate"]
)
STATIC_LAYERS = set(PYROSTACK_SUBDIRS["fuel_structure"]) | set(PYROSTACK_SUBDIRS["veg_fm_topo"])


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def _audit_fire_times(csv_path: Path) -> dict[str, Any]:
    df = pd.read_csv(csv_path)
    cols = list(df.columns)
    result: dict[str, Any] = {
        "columns": cols,
        "n_rows": int(len(df)),
        "n_feds": 0,
        "t_start": None,
        "t_end": None,
        "duration_hours": 0.0,
        "is_monotonic": True,
        "n_duplicate_times": 0,
        "n_gaps_gt_1h": 0,
        "max_gap_hours": 0.0,
        "feds_step_modes_hours": [],
    }
    if "time" not in df.columns or "feds" not in df.columns or len(df) == 0:
        result["valid_schema"] = False
        return result

    result["valid_schema"] = True
    ts = pd.to_datetime(df["time"], errors="coerce")
    result["n_invalid_timestamps"] = int(ts.isna().sum())
    result["is_monotonic"] = bool(ts.dropna().is_monotonic_increasing)
    result["n_duplicate_times"] = int(ts.dropna().duplicated().sum())

    if ts.notna().any():
        t_min, t_max = ts.min(), ts.max()
        result["t_start"] = t_min.isoformat()
        result["t_end"] = t_max.isoformat()
        result["duration_hours"] = float((t_max - t_min).total_seconds() / 3600.0)
        diffs_h = ts.dropna().sort_values().diff().dt.total_seconds().dropna() / 3600.0
        if len(diffs_h) > 0:
            result["n_gaps_gt_1h"] = int((diffs_h > 1.0 + 1e-6).sum())
            result["max_gap_hours"] = float(diffs_h.max())

    feds_bool = df["feds"].astype(bool)
    result["n_feds"] = int(feds_bool.sum())
    feds_ts = ts[feds_bool].dropna().sort_values()
    if len(feds_ts) >= 2:
        feds_diffs = (feds_ts.diff().dt.total_seconds().dropna() / 3600.0).round(2)
        result["feds_step_modes_hours"] = [
            float(k) for k, _ in Counter(feds_diffs.tolist()).most_common(3)
        ]
    return result


def audit_pyrostack(
    pyrostack_dir: Path,
    repo_root: Path,
    pixel_stats_sample_per_year: int = 40,
    seed: int = 2026,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run full metadata/integrity audit across all PyroStack incidents + stratified pixel stats."""
    logger.info("Discovering PyroStack incidents under %s", pyrostack_dir)
    incidents = discover_pyrostack_incidents(pyrostack_dir, repo_root)
    logger.info("Found %d PyroStack incident directories", len(incidents))

    manifest_path = pyrostack_dir / "manifest.csv"
    manifest_df = pd.read_csv(manifest_path) if manifest_path.is_file() else pd.DataFrame()
    manifest_map: dict[str, dict[str, Any]] = {}
    manifest_summary: dict[str, Any] = {"present": manifest_path.is_file(), "total_rows": 0}
    if not manifest_df.empty:
        manifest_summary["total_rows"] = int(len(manifest_df))
        manifest_summary["columns"] = list(manifest_df.columns)
        manifest_summary["year_counts"] = {
            str(k): int(v) for k, v in manifest_df["Year"].value_counts().sort_index().items()
        }
        manifest_summary["incident_type_counts"] = {
            str(k): int(v) for k, v in manifest_df["Incid_Type"].value_counts().items()
        }
        manifest_summary["duplicate_event_ids"] = int(manifest_df["Event_ID"].duplicated().sum())
        for row in manifest_df.to_dict(orient="records"):
            eid = str(row["Event_ID"])
            manifest_map[eid] = row

    # Pick stratified pixel-stats sample across years & approximate area
    rng = np.random.default_rng(seed)
    by_year: dict[int, list[PyroStackIncidentRef]] = defaultdict(list)
    for inc in incidents:
        by_year[inc.year].append(inc)
    pixel_sample_ids: set[str] = set()
    for yr, group in sorted(by_year.items()):
        k = min(pixel_stats_sample_per_year, len(group))
        # Sort by manifest BurnBndAc so stratified quantile sampling spans small->huge fires
        group_sorted = sorted(
            group,
            key=lambda x: _safe_float(manifest_map.get(x.event_id, {}).get("BurnBndAc")) or 0.0,
        )
        idx = np.linspace(0, len(group_sorted) - 1, num=k, dtype=int)
        # Small deterministic jitter isn't needed; evenly spaced across size quantiles is reproducible
        for i in idx:
            pixel_sample_ids.add(group_sorted[int(i)].event_id)
    _ = rng  # reserved for reproducible extensions

    records: list[dict[str, Any]] = []
    corrupt_files: list[dict[str, str]] = []
    layer_crs_counts: dict[str, Counter[str]] = defaultdict(Counter)
    layer_res_counts: dict[str, Counter[str]] = defaultdict(Counter)
    layer_dtype_counts: dict[str, Counter[str]] = defaultdict(Counter)
    layer_nodata_counts: dict[str, Counter[str]] = defaultdict(Counter)
    layer_presence_counts: Counter[str] = Counter()
    unmatched_file_counter: Counter[str] = Counter()

    # Streaming pixel-value stats over stratified sample
    sample_pixel_accum: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "total_pixels": 0,
            "nodata_pixels": 0,
            "nan_pixels": 0,
            "valid_pixels": 0,
            "nonzero_pixels": 0,
            "min": math.inf,
            "max": -math.inf,
            "sum": 0.0,
            "sum_sq": 0.0,
            "sample_values": [],
        }
    )

    # Full farea check count across ALL incidents (single tiny band stack per incident)
    total_farea_pixels_all = 0
    total_farea_burned_all = 0
    total_farea_zero_fire_incidents = 0
    manifest_bbox_check_pass = 0
    manifest_bbox_check_fail = 0

    wgs84_to_5070 = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)

    def _audit_one_incident(inc: PyroStackIncidentRef) -> dict[str, Any]:
        mrow = manifest_map.get(inc.event_id)
        in_sample = inc.event_id in pixel_sample_ids
        rec: dict[str, Any] = {
            "event_id": inc.event_id,
            "year": inc.year,
            "state": inc.state,
            "region": "AK" if inc.state == "AK" else "CONUS",
            "rel_dir": inc.rel_dir,
            "in_manifest": mrow is not None,
            "incid_name": str(mrow["Incid_Name"]) if mrow is not None else None,
            "incid_type": str(mrow["Incid_Type"]) if mrow is not None else None,
            "burn_bnd_ac": _safe_float(mrow["BurnBndAc"]) if mrow is not None else None,
            "lon0": _safe_float(mrow["lon0"]) if mrow is not None else None,
            "lon1": _safe_float(mrow["lon1"]) if mrow is not None else None,
            "lat0": _safe_float(mrow["lat0"]) if mrow is not None else None,
            "lat1": _safe_float(mrow["lat1"]) if mrow is not None else None,
            "has_fire_times": inc.has_fire_times,
            "n_layers_present": len(inc.layers),
            "n_layers_expected": len(ALL_PYROSTACK_LAYERS),
            "missing_layers": ";".join(
                sorted(set(ALL_PYROSTACK_LAYERS) - set(inc.layers.keys()))
            ),
            "has_unmatched_files": len(inc.unmatched_files) > 0,
            "n_corrupt_files": 0,
            "n_time_steps": 0,
            "n_feds_steps": 0,
            "duration_hours": 0.0,
            "t_start": None,
            "t_end": None,
            "is_monotonic_time": True,
            "n_time_gaps_gt_1h": 0,
            "temporal_aligned": True,
            "crs_consistent": True,
            "manifest_bbox_in_epsg5070": None,
            "bounds_max_diff_m": 0.0,
            "farea_h": None,
            "farea_w": None,
            "farea_res_x": None,
            "farea_res_y": None,
            "farea_burned_px_final": None,
            "farea_total_px_all_steps": None,
            "farea_pos_rate_all_steps": None,
        }
        local_corrupt: list[dict[str, str]] = []
        local_layer_meta: list[tuple[str, str, str, str, str]] = []
        local_pixel_updates: dict[str, dict[str, Any]] = {}
        local_unmatched = [Path(uf).name for uf in inc.unmatched_files]
        farea_burned = 0
        farea_valid = 0
        farea_zero = 0

        if inc.has_fire_times:
            ft_info = _audit_fire_times(inc.abs_dir / "fire_times.csv")
            rec["n_time_steps"] = ft_info["n_rows"]
            rec["n_feds_steps"] = ft_info["n_feds"]
            rec["duration_hours"] = ft_info["duration_hours"]
            rec["t_start"] = ft_info["t_start"]
            rec["t_end"] = ft_info["t_end"]
            rec["is_monotonic_time"] = ft_info["is_monotonic"]
            rec["n_time_gaps_gt_1h"] = ft_info["n_gaps_gt_1h"]
            rec["feds_step_modes_h"] = ";".join(str(x) for x in ft_info["feds_step_modes_hours"])
        else:
            rec["temporal_aligned"] = False
            rec["feds_step_modes_h"] = ""

        crs_seen: set[str] = set()
        bounds_list: list[tuple[float, float, float, float]] = []

        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            for layer_key, tif_path in sorted(inc.layers.items()):
                try:
                    with rasterio.open(tif_path) as src:
                        crs_str = str(src.crs) if src.crs else "MISSING"
                        res_str = f"{round(abs(src.res[0]), 2)}x{round(abs(src.res[1]), 2)}"
                        dtype_str = str(src.dtypes[0]) if src.dtypes else "unknown"
                        nodata_val = src.nodata
                        nodata_str = "None" if nodata_val is None else str(nodata_val)

                        local_layer_meta.append((layer_key, crs_str, res_str, dtype_str, nodata_str))
                        crs_seen.add(crs_str)
                        bounds_list.append(
                            (src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top)
                        )

                        if layer_key in DYNAMIC_FEDS_LAYERS and inc.has_fire_times:
                            if src.count != rec["n_feds_steps"]:
                                rec["temporal_aligned"] = False
                        elif layer_key in DYNAMIC_HOURLY_LAYERS and inc.has_fire_times:
                            if src.count != rec["n_time_steps"]:
                                rec["temporal_aligned"] = False
                        elif layer_key in STATIC_LAYERS:
                            if src.count != 1:
                                rec["temporal_aligned"] = False

                        if layer_key == "farea":
                            rec["farea_h"] = int(src.height)
                            rec["farea_w"] = int(src.width)
                            rec["farea_res_x"] = float(abs(src.res[0]))
                            rec["farea_res_y"] = float(abs(src.res[1]))
                            if mrow is not None and all(
                                rec[k] is not None for k in ("lon0", "lon1", "lat0", "lat1")
                            ):
                                x0, y0 = wgs84_to_5070.transform(rec["lon0"], rec["lat0"])
                                x1, y1 = wgs84_to_5070.transform(rec["lon1"], rec["lat1"])
                                xmin, xmax = min(x0, x1), max(x0, x1)
                                ymin, ymax = min(y0, y1), max(y0, y1)
                                # Allow small 50m tolerance around corners
                                ok = (
                                    src.bounds.left - 50.0 <= xmin
                                    and xmax <= src.bounds.right + 50.0
                                    and src.bounds.bottom - 50.0 <= ymin
                                    and ymax <= src.bounds.top + 50.0
                                )
                                rec["manifest_bbox_in_epsg5070"] = bool(ok)

                            arr = src.read()
                            valid_mask = np.isfinite(arr)
                            if nodata_val is not None and not (
                                isinstance(nodata_val, float) and math.isnan(nodata_val)
                            ):
                                valid_mask &= arr != nodata_val
                            pos = int(((arr > 0) & valid_mask).sum())
                            tot = int(valid_mask.sum())
                            final_pos = (
                                int(((arr[-1] > 0) & valid_mask[-1]).sum())
                                if arr.shape[0] > 0
                                else 0
                            )
                            rec["farea_burned_px_final"] = final_pos
                            rec["farea_total_px_all_steps"] = tot
                            rec["farea_pos_rate_all_steps"] = (pos / tot) if tot > 0 else 0.0
                            farea_valid = tot
                            farea_burned = pos
                            farea_zero = 1 if pos == 0 else 0

                        if in_sample:
                            if src.count == 1:
                                data = src.read(1).astype(np.float64)
                            else:
                                b_idx = sorted({1, max(1, src.count // 2), src.count})
                                data = src.read(b_idx).astype(np.float64)
                            nan_m = np.isnan(data)
                            nd_m = np.zeros_like(nan_m)
                            if nodata_val is not None and not (
                                isinstance(nodata_val, float) and math.isnan(nodata_val)
                            ):
                                nd_m = data == float(nodata_val)
                            valid = data[(~nan_m) & (~nd_m) & np.isfinite(data)]
                            sv: list[float] = []
                            if valid.size > 0:
                                take = min(500, valid.size)
                                step = max(1, valid.size // take)
                                sv = valid.ravel()[::step][:take].tolist()
                            local_pixel_updates[layer_key] = {
                                "total_pixels": int(data.size),
                                "nan_pixels": int(nan_m.sum()),
                                "nodata_pixels": int(nd_m.sum()),
                                "valid_pixels": int(valid.size),
                                "nonzero_pixels": int((valid != 0).sum()) if valid.size else 0,
                                "min": float(valid.min()) if valid.size else math.inf,
                                "max": float(valid.max()) if valid.size else -math.inf,
                                "sum": float(valid.sum()) if valid.size else 0.0,
                                "sum_sq": float((valid * valid).sum()) if valid.size else 0.0,
                                "sample_values": sv,
                            }
                except Exception as exc:  # noqa: BLE001
                    rec["n_corrupt_files"] += 1
                    local_corrupt.append(
                        {
                            "event_id": inc.event_id,
                            "layer": layer_key,
                            "file": str(tif_path.relative_to(repo_root).as_posix()),
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    )

        rec["crs_consistent"] = len(crs_seen) <= 1
        if len(bounds_list) >= 2:
            arr_b = np.array(bounds_list, dtype=np.float64)
            rec["bounds_max_diff_m"] = float((arr_b.max(axis=0) - arr_b.min(axis=0)).max())

        return {
            "rec": rec,
            "corrupt": local_corrupt,
            "layer_meta": local_layer_meta,
            "pixel_updates": local_pixel_updates,
            "unmatched": local_unmatched,
            "farea_valid": farea_valid,
            "farea_burned": farea_burned,
            "farea_zero": farea_zero,
        }

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(_audit_one_incident, inc) for inc in incidents]
        for fut in tqdm(as_completed(futures), total=len(futures), desc="Auditing PyroStack", unit="inc"):
            res = fut.result()
            rec = res["rec"]
            records.append(rec)
            corrupt_files.extend(res["corrupt"])
            for uf in res["unmatched"]:
                unmatched_file_counter[uf] += 1
            for lk, crs_s, res_s, dt_s, nd_s in res["layer_meta"]:
                layer_presence_counts[lk] += 1
                layer_crs_counts[lk][crs_s] += 1
                layer_res_counts[lk][res_s] += 1
                layer_dtype_counts[lk][dt_s] += 1
                layer_nodata_counts[lk][nd_s] += 1
            for lk, upd in res["pixel_updates"].items():
                acc = sample_pixel_accum[lk]
                acc["total_pixels"] += upd["total_pixels"]
                acc["nan_pixels"] += upd["nan_pixels"]
                acc["nodata_pixels"] += upd["nodata_pixels"]
                acc["valid_pixels"] += upd["valid_pixels"]
                acc["nonzero_pixels"] += upd["nonzero_pixels"]
                acc["min"] = min(acc["min"], upd["min"])
                acc["max"] = max(acc["max"], upd["max"])
                acc["sum"] += upd["sum"]
                acc["sum_sq"] += upd["sum_sq"]
                if len(acc["sample_values"]) < 50_000 and upd["sample_values"]:
                    acc["sample_values"].extend(upd["sample_values"])
            total_farea_pixels_all += res["farea_valid"]
            total_farea_burned_all += res["farea_burned"]
            total_farea_zero_fire_incidents += res["farea_zero"]
            if rec["manifest_bbox_in_epsg5070"] is True:
                manifest_bbox_check_pass += 1
            elif rec["manifest_bbox_in_epsg5070"] is False:
                manifest_bbox_check_fail += 1

    df = pd.DataFrame(records).sort_values(["year", "event_id"]).reset_index(drop=True)

    # Summarize layer metadata & pixel stats
    layer_summary: dict[str, Any] = {}
    for layer_key in ALL_PYROSTACK_LAYERS:
        acc = sample_pixel_accum[layer_key]
        valid_n = acc["valid_pixels"]
        mean = (acc["sum"] / valid_n) if valid_n > 0 else None
        var = ((acc["sum_sq"] / valid_n) - (mean * mean)) if (valid_n > 0 and mean is not None) else None
        std = math.sqrt(max(0.0, var)) if var is not None else None
        sv = np.array(acc["sample_values"], dtype=np.float64) if acc["sample_values"] else np.array([])
        layer_summary[layer_key] = {
            "incidents_present": int(layer_presence_counts[layer_key]),
            "presence_fraction": float(layer_presence_counts[layer_key] / max(1, len(incidents))),
            "crs_counts": dict(layer_crs_counts[layer_key]),
            "resolution_counts": dict(layer_res_counts[layer_key]),
            "dtype_counts": dict(layer_dtype_counts[layer_key]),
            "nodata_counts": dict(layer_nodata_counts[layer_key]),
            "sample_stats": {
                "total_pixels": int(acc["total_pixels"]),
                "valid_pixels": int(valid_n),
                "nan_fraction": float(acc["nan_pixels"] / max(1, acc["total_pixels"])),
                "nodata_fraction": float(acc["nodata_pixels"] / max(1, acc["total_pixels"])),
                "nonzero_fraction": float(acc["nonzero_pixels"] / max(1, valid_n)) if valid_n > 0 else None,
                "min": None if math.isinf(acc["min"]) else float(acc["min"]),
                "max": None if math.isinf(acc["max"]) else float(acc["max"]),
                "mean": mean,
                "std": std,
                "p05": float(np.percentile(sv, 5)) if sv.size else None,
                "p50": float(np.percentile(sv, 50)) if sv.size else None,
                "p95": float(np.percentile(sv, 95)) if sv.size else None,
            },
        }

    # Note: Check if any downloaded incidents aren't in manifest, or which years have overlap
    summary: dict[str, Any] = {
        "dataset": "PyroStack",
        "local_incidents_total": int(len(df)),
        "year_counts": {str(k): int(v) for k, v in df["year"].value_counts().sort_index().items()},
        "region_counts": {str(k): int(v) for k, v in df["region"].value_counts().items()},
        "top_states": {str(k): int(v) for k, v in df["state"].value_counts().head(15).items()},
        "incident_type_counts": {
            str(k): int(v) for k, v in df["incid_type"].fillna("MISSING").value_counts().items()
        },
        "in_manifest_count": int(df["in_manifest"].sum()),
        "has_fire_times_count": int(df["has_fire_times"].sum()),
        "complete_26_layers_count": int((df["n_layers_present"] == len(ALL_PYROSTACK_LAYERS)).sum()),
        "missing_layer_counts": {
            layer: int(len(df) - layer_presence_counts[layer]) for layer in ALL_PYROSTACK_LAYERS
        },
        "temporal_aligned_count": int(df["temporal_aligned"].sum()),
        "monotonic_time_count": int(df["is_monotonic_time"].sum()),
        "incidents_with_time_gaps_gt_1h": int((df["n_time_gaps_gt_1h"] > 0).sum()),
        "crs_consistent_count": int(df["crs_consistent"].sum()),
        "manifest_bbox_in_epsg5070_pass": int(manifest_bbox_check_pass),
        "manifest_bbox_in_epsg5070_fail": int(manifest_bbox_check_fail),
        "bounds_diff_gt_1m_count": int((df["bounds_max_diff_m"] > 1.0).sum()),
        "bounds_diff_gt_100m_count": int((df["bounds_max_diff_m"] > 100.0).sum()),
        "bounds_max_diff_p95_m": float(df["bounds_max_diff_m"].quantile(0.95)),
        "bounds_max_diff_max_m": float(df["bounds_max_diff_m"].max()),
        "corrupt_files_count": len(corrupt_files),
        "corrupt_files_sample": corrupt_files[:25],
        "unmatched_files": dict(unmatched_file_counter.most_common(20)),
        "farea_global_class_balance": {
            "total_valid_pixels_all_steps": int(total_farea_pixels_all),
            "burned_pixels_all_steps": int(total_farea_burned_all),
            "positive_rate": float(total_farea_burned_all / max(1, total_farea_pixels_all)),
            "zero_fire_incidents": int(total_farea_zero_fire_incidents),
        },
        "duration_hours_summary": {
            "min": float(df["duration_hours"].min()),
            "p25": float(df["duration_hours"].quantile(0.25)),
            "median": float(df["duration_hours"].median()),
            "p75": float(df["duration_hours"].quantile(0.75)),
            "p95": float(df["duration_hours"].quantile(0.95)),
            "max": float(df["duration_hours"].max()),
        },
        "n_feds_steps_summary": {
            "min": int(df["n_feds_steps"].min()),
            "median": float(df["n_feds_steps"].median()),
            "p95": float(df["n_feds_steps"].quantile(0.95)),
            "max": int(df["n_feds_steps"].max()),
            "lt_2_feds_steps": int((df["n_feds_steps"] < 2).sum()),
        },
        "manifest_summary": manifest_summary,
        "pixel_stats_sample_size": len(pixel_sample_ids),
        "layer_summary": layer_summary,
        "license_and_provenance": {
            "documented_in_readme": (
                "Sourced from MTBS/FEDS (Chen et al., 2022, 2026), ERA5-Land (Muñoz Sabater et al., 2021), "
                "RTMA via CloudFire Inc. Worldgen Server, and LANDFIRE (Ryan & Opperman, 2013)."
            ),
            "local_license_file_present": any(
                "license" in p.name.lower() for p in pyrostack_dir.iterdir() if p.is_file()
            ),
        },
    }
    logger.info(
        "PyroStack audit done: %d incidents, %d complete (26/26), %d corrupt files, %d temporally aligned",
        summary["local_incidents_total"],
        summary["complete_26_layers_count"],
        summary["corrupt_files_count"],
        summary["temporal_aligned_count"],
    )
    return df, summary


def save_pyrostack_audit(df: pd.DataFrame, summary: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "pyrostack_inventory.csv", index=False)
    with (out_dir / "pyrostack_audit.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
