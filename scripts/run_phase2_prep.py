"""Scale cropped compact_v1 float32 preprocessing to all 750 CONUS weather-ready incidents.

Outputs:
- `artifacts/processed/compact_conus/historical/<sample_id>.npz` + `.json`
- `reports/phase_2/preprocessing_manifest_750.csv`
- `reports/phase_2/preprocessing_summary_750.json`

Never modifies raw datasets or leaks locked 2024 data into calibration/selection.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd
import psutil
from tqdm import tqdm

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.compact_storage import save_compact_sample
from fireline.data.feature_registry import FeatureRegistry
from fireline.data.schema import ObservationMode

logger = get_logger("scripts.run_phase2_prep")


def main() -> None:
    cfg = FirelineConfig.load()
    root = resolve_repo_root()
    out_dir = cfg.paths.resolve(root, "processed_dir") / "compact_conus" / "historical"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_dir = cfg.paths.resolve(root, "reports_dir") / "phase_2"
    report_dir.mkdir(parents=True, exist_ok=True)

    reports_root = cfg.paths.resolve(root, "reports_dir")
    inv_path = reports_root / "phase_1" / "pyrostack_inventory.csv"
    if not inv_path.is_file():
        inv_path = reports_root / "pyrostack_inventory.csv"
    inv_df = pd.read_csv(inv_path)
    split_df = pd.read_csv(reports_root / "phase_1_1" / "split_assignments_v2.csv")
    merged = split_df.merge(inv_df[["event_id", "rel_dir"]], on="event_id", how="left")
    target = merged[merged["conus_weather_ready"] == True].copy().reset_index(drop=True)  # noqa: E712

    adapter_cfg = AdapterConfig.load(root / "configs" / "adapters" / "pyrostack.yaml")
    registry = FeatureRegistry.load()

    logger.info("Starting cropped compact_v1 float32 preprocessing for %d CONUS incidents", len(target))
    t0 = time.perf_counter()
    proc = psutil.Process()
    peak_rss_mb = proc.memory_info().rss / 1e6

    def _process_one(row: dict[str, Any]) -> dict[str, Any]:
        eid = str(row["event_id"])
        inc_dir = (root / str(row["rel_dir"])).resolve()
        adapter = PyroStackAdapter(adapter_cfg, registry)
        try:
            sample = adapter.load_sample(
                source=inc_dir,
                event_id=eid,
                year=int(row["year"]),
                region=str(row["region"]),
                target_crs=cfg.preprocess.target_crs,
                grid_height=cfg.preprocess.grid_height,
                grid_width=cfg.preprocess.grid_width,
                resolution_m=cfg.preprocess.resolution_m,
                min_valid_fraction=0.0,  # Retain flat/coastal & report valid_domain_fraction explicitly
                observation_mode=ObservationMode.HISTORICAL_HINDCAST,
            )
            npz_path, meta_path = save_compact_sample(
                sample=sample,
                incident_dir=inc_dir,
                adapter_cfg=adapter_cfg,
                registry=registry,
                out_dir=out_dir,
                weather_dtype="float32",
                crop_to_domain=True,
                halo_pixels=1,
            )
            di = sample.metadata.domain_integrity
            return {
                "event_id": eid,
                "year": int(row["year"]),
                "state": str(row["state"]),
                "macro_region": str(row["macro_region"]),
                "incid_type": str(row["incid_type"]),
                "cohort": str(row["cohort"]),
                "split_chronological_conus": str(row["split_chronological_conus"]),
                "split_geo_dev_2019_2023": str(row["split_geo_dev_2019_2023"]),
                "overlaps_burnmd_2019": bool(row["overlaps_burnmd_2019"]),
                "status": "ok",
                "error": "",
                "npz_path": npz_path.resolve().relative_to(root).as_posix(),
                "meta_path": meta_path.resolve().relative_to(root).as_posix(),
                "npz_bytes": int(npz_path.stat().st_size),
                "t_weather": int(len(sample.metadata.weather_timestamps_utc)),
                "t_fire": int(len(sample.metadata.fire_timestamps_utc)),
                "n_feds_pairs": int(max(0, len(sample.metadata.fire_timestamps_utc) - 1)),
                "in_domain_final_burned_px": di.in_domain_final_burned_px_64x64 if di else 0,
                "total_incident_final_burned_km2": di.total_incident_final_burned_area_km2 if di else 0.0,
                "in_domain_area_fraction": di.in_domain_area_fraction if di else 0.0,
                "lost_outside_domain_km2": di.lost_outside_domain_area_km2 if di else 0.0,
                "touches_domain_boundary": bool(di.touches_domain_boundary) if di else False,
                "boundary_contact_steps": di.boundary_contact_steps if di else 0,
                "valid_domain_fraction": di.valid_domain_fraction if di else 0.0,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "event_id": eid,
                "year": int(row["year"]),
                "state": str(row["state"]),
                "macro_region": str(row["macro_region"]),
                "incid_type": str(row["incid_type"]),
                "cohort": str(row["cohort"]),
                "split_chronological_conus": str(row["split_chronological_conus"]),
                "split_geo_dev_2019_2023": str(row["split_geo_dev_2019_2023"]),
                "overlaps_burnmd_2019": bool(row["overlaps_burnmd_2019"]),
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "npz_path": "",
                "meta_path": "",
                "npz_bytes": 0,
                "t_weather": 0,
                "t_fire": 0,
                "n_feds_pairs": 0,
                "in_domain_final_burned_px": 0,
                "total_incident_final_burned_km2": 0.0,
                "in_domain_area_fraction": 0.0,
                "lost_outside_domain_km2": 0.0,
                "touches_domain_boundary": False,
                "boundary_contact_steps": 0,
                "valid_domain_fraction": 0.0,
            }

    results: list[dict[str, Any]] = []
    # Use 6 worker threads (GDAL releases GIL; avoids memory spikes across 750 files)
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_process_one, row) for row in target.to_dict(orient="records")]
        for fut in tqdm(as_completed(futs), total=len(futs), desc="Prep 750 CONUS", unit="inc"):
            results.append(fut.result())
            rss = proc.memory_info().rss / 1e6
            if rss > peak_rss_mb:
                peak_rss_mb = rss

    elapsed_s = time.perf_counter() - t0
    df = pd.DataFrame(results).sort_values(["year", "event_id"]).reset_index(drop=True)
    csv_out = report_dir / "preprocessing_manifest_750.csv"
    df.to_csv(csv_out, index=False)

    ok_df = df[df["status"] == "ok"]
    fail_df = df[df["status"] != "ok"]
    summary = {
        "storage_format": "compact_v1_cropped_float32",
        "halo_pixels": 1,
        "target_incidents": int(len(df)),
        "succeeded": int(len(ok_df)),
        "failed": int(len(fail_df)),
        "failures": fail_df[["event_id", "error"]].to_dict(orient="records")[:30],
        "total_npz_mb": round(float(ok_df["npz_bytes"].sum()) / 1e6, 2),
        "median_npz_mb": round(float(ok_df["npz_bytes"].median()) / 1e6, 4) if not ok_df.empty else 0.0,
        "max_npz_mb": round(float(ok_df["npz_bytes"].max()) / 1e6, 4) if not ok_df.empty else 0.0,
        "elapsed_seconds": round(elapsed_s, 2),
        "peak_rss_mb": round(peak_rss_mb, 1),
        "by_cohort": {
            str(k): int(v) for k, v in ok_df["cohort"].value_counts().items()
        },
        "by_chrono_split": {
            str(k): int(v) for k, v in ok_df["split_chronological_conus"].value_counts().items()
        },
        "by_cohort_and_split": {
            coh: {
                str(sp): int(cnt)
                for sp, cnt in ok_df[ok_df["cohort"] == coh]["split_chronological_conus"].value_counts().items()
            }
            for coh in ("wildfire_only", "prescribed_only")
        },
        "boundary_clipping": {
            "touches_boundary_count": int(ok_df["touches_domain_boundary"].sum()),
            "touches_boundary_pct": round(float(ok_df["touches_domain_boundary"].mean() * 100.0), 2) if not ok_df.empty else 0.0,
            "median_in_domain_area_fraction": round(float(ok_df["in_domain_area_fraction"].median()), 4) if not ok_df.empty else 0.0,
        },
    }
    json_out = report_dir / "preprocessing_summary_750.json"
    json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info(
        "Phase 2 prep complete: %d/%d ok, %.2f MB total, %.1f s, peak RSS %.1f MB",
        summary["succeeded"], summary["target_incidents"], summary["total_npz_mb"],
        summary["elapsed_seconds"], summary["peak_rss_mb"],
    )


if __name__ == "__main__":
    main()
