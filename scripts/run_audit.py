"""Run full automated audit of locally available PyroStack and BurnMD datasets."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.audit_burnmd import audit_burnmd, save_burnmd_audit
from fireline.data.audit_pyrostack import audit_pyrostack, save_pyrostack_audit

logger = get_logger("scripts.run_audit")


def main() -> None:
    cfg = FirelineConfig.load()
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")
    pyrostack_dir = cfg.paths.resolve(root, "pyrostack_dir")
    burnmd_dir = cfg.paths.resolve(root, "burnmd_dir")

    ps_df, ps_summary = audit_pyrostack(
        pyrostack_dir=pyrostack_dir,
        repo_root=root,
        pixel_stats_sample_per_year=cfg.audit.pixel_stats_sample_per_year,
        seed=cfg.audit.random_seed,
    )
    save_pyrostack_audit(ps_df, ps_summary, reports_dir)

    bm_df, bm_summary = audit_burnmd(
        burnmd_dir=burnmd_dir,
        repo_root=root,
        pyrostack_inventory=ps_df,
    )
    save_burnmd_audit(bm_df, bm_summary, reports_dir)

    inventory = {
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
    with (reports_dir / "dataset_inventory.json").open("w", encoding="utf-8") as fh:
        json.dump(inventory, fh, indent=2)

    logger.info("Combined dataset inventory written to %s", reports_dir / "dataset_inventory.json")


if __name__ == "__main__":
    main()
