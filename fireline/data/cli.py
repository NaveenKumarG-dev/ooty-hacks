"""Reproducible CLI entry points for FIRELINE Phase 1 data workflows."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.data.audit_burnmd import audit_burnmd, save_burnmd_audit
from fireline.data.audit_pyrostack import audit_pyrostack, save_pyrostack_audit
from fireline.data.preprocess import run_pyrostack_preprocessing
from fireline.data.splits import run_splits


def audit_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Audit PyroStack and BurnMD datasets.")
    parser.add_argument("--config", default=None, help="Path to YAML config file.")
    args = parser.parse_args(argv)
    cfg = FirelineConfig.load(args.config)
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")

    ps_df, ps_summary = audit_pyrostack(
        pyrostack_dir=cfg.paths.resolve(root, "pyrostack_dir"),
        repo_root=root,
        pixel_stats_sample_per_year=cfg.audit.pixel_stats_sample_per_year,
        seed=cfg.audit.random_seed,
    )
    save_pyrostack_audit(ps_df, ps_summary, reports_dir)

    bm_df, bm_summary = audit_burnmd(
        burnmd_dir=cfg.paths.resolve(root, "burnmd_dir"),
        repo_root=root,
        pyrostack_inventory=ps_df,
    )
    save_burnmd_audit(bm_df, bm_summary, reports_dir)

    inv = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "pyrostack": {
            "local_dir": cfg.paths.pyrostack_dir,
            "local_incidents_total": ps_summary["local_incidents_total"],
            "year_counts": ps_summary["year_counts"],
            "complete_22_layers_count": ps_summary["complete_22_layers_count"],
            "corrupt_files_count": ps_summary["corrupt_files_count"],
            "manifest_total_rows": ps_summary["manifest_summary"]["total_rows"],
        },
        "burnmd": {
            "local_dir": cfg.paths.burnmd_dir,
            "total_shapefiles": bm_summary["total_shapefiles"],
            "unique_incidents": bm_summary["unique_incidents"],
            "incidents_by_year": bm_summary["incidents_by_year"],
            "missing_prj_count": bm_summary["missing_prj_count"],
            "read_failures_count": bm_summary["read_failures_count"],
            "pyrostack_2019_overlap_count": bm_summary["pyrostack_2019_overlap_count"],
        },
    }
    (reports_dir / "dataset_inventory.json").write_text(json.dumps(inv, indent=2), encoding="utf-8")


def eda_main(argv: list[str] | None = None) -> None:
    from fireline.data.eda import run_eda

    parser = argparse.ArgumentParser(description="Generate scientific EDA report and figures.")
    parser.add_argument("--config", default=None, help="Path to YAML config file.")
    args = parser.parse_args(argv)
    run_eda(FirelineConfig.load(args.config))


def preprocess_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Preprocess PyroStack into canonical 64x64 grids.")
    parser.add_argument("--config", default=None, help="Path to YAML config file.")
    parser.add_argument("--full", action="store_true", help="Process all eligible incidents.")
    parser.add_argument("--subset-size", type=int, default=None, help="Override subset size.")
    parser.add_argument("--max-weather-steps", type=int, default=None)
    parser.add_argument("--max-fire-steps", type=int, default=None)
    args = parser.parse_args(argv)
    run_pyrostack_preprocessing(
        cfg=FirelineConfig.load(args.config),
        subset_only=not args.full,
        subset_size=args.subset_size,
        max_weather_steps=args.max_weather_steps,
        max_fire_steps=args.max_fire_steps,
    )


def split_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create leakage-safe dataset splits.")
    parser.add_argument("--config", default=None, help="Path to YAML config file.")
    args = parser.parse_args(argv)
    run_splits(FirelineConfig.load(args.config))
