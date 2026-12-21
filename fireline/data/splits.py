"""Leakage-safe dataset partitioning across wildfire incidents, time, and geography."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger

logger = get_logger(__name__)

# US state -> broad geographic ecoregion macro-group for spatial holdout audit
STATE_REGION_GROUP: dict[str, str] = {
    "AK": "alaska",
    "WA": "pacific_nw",
    "OR": "pacific_nw",
    "CA": "california",
    "NV": "great_basin",
    "UT": "great_basin",
    "ID": "northern_rockies",
    "MT": "northern_rockies",
    "WY": "northern_rockies",
    "CO": "rockies_sw",
    "AZ": "southwest",
    "NM": "southwest",
    "TX": "plains_south",
    "OK": "plains_south",
    "KS": "plains_south",
    "NE": "plains_south",
    "SD": "plains_south",
    "ND": "plains_south",
}


def _macro_region(state: str) -> str:
    return STATE_REGION_GROUP.get(str(state).upper(), "east_other")


def verify_no_leakage(df: pd.DataFrame, split_col: str) -> dict[str, Any]:
    """Verify strict incident-level disjointness across train/val/test partitions."""
    train_ids = set(df.loc[df[split_col] == "train", "event_id"])
    val_ids = set(df.loc[df[split_col] == "val", "event_id"])
    test_ids = set(df.loc[df[split_col] == "test", "event_id"])

    tv = train_ids & val_ids
    tt = train_ids & test_ids
    vt = val_ids & test_ids
    ok = (len(tv) == 0) and (len(tt) == 0) and (len(vt) == 0)
    if not ok:
        raise ValueError(
            f"Data leakage detected in '{split_col}': "
            f"train∩val={len(tv)}, train∩test={len(tt)}, val∩test={len(vt)}"
        )
    return {
        "disjoint_incidents": True,
        "train_count": len(train_ids),
        "val_count": len(val_ids),
        "test_count": len(test_ids),
        "excluded_count": int((df[split_col] == "excluded").sum()),
    }


def build_splits(
    inventory_df: pd.DataFrame,
    burnmd_audit: dict[str, Any] | None = None,
    train_years: list[int] | None = None,
    val_years: list[int] | None = None,
    test_years: list[int] | None = None,
    seed: int = 2026,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build primary chronological split + secondary geographic macro-region holdout split.

    All splits operate strictly at the wildfire `event_id` level so multiple
    timestamps or patches from the same incident can never cross partitions.
    """
    t_years = set(train_years or [2019])
    v_years = set(val_years or [2023])
    te_years = set(test_years or [2024])

    df = inventory_df.copy()
    df["macro_region"] = df["state"].map(_macro_region)

    # Eligibility gate: must have fire_times, >=2 FEDS steps, zero corrupt files,
    # temporal alignment, and at least 1 burned pixel in farea.
    eligible_mask = (
        (df["has_fire_times"] == True)  # noqa: E712
        & (df["n_corrupt_files"] == 0)
        & (df["n_feds_steps"] >= 2)
        & (df["temporal_aligned"] == True)  # noqa: E712
        & (df["farea_burned_px_final"].fillna(0) > 0)
    )
    df["is_eligible"] = eligible_mask
    # Separate flag for CONUS incidents with RTMA wind/fuel moisture coverage
    # (Alaska incidents lack roads and have 100% NaN RTMA high_res_climate layers).
    miss_col = df["missing_layers"] if "missing_layers" in df.columns else pd.Series("", index=df.index)
    df["conus_weather_ready"] = eligible_mask & (df["region"] == "CONUS") & (
        ~miss_col.fillna("").str.contains(r"\b(?:wd|ws)\b", regex=True)
    )

    # Flag PyroStack 2019 incidents that overlap with BurnMD 2019 incidents
    overlap_ids: set[str] = set()
    if burnmd_audit is not None:
        for m in burnmd_audit.get("pyrostack_2019_overlap_matches", []):
            if m.get("pyrostack_event_id"):
                overlap_ids.add(str(m["pyrostack_event_id"]))
    df["overlaps_burnmd_2019"] = df["event_id"].isin(overlap_ids)

    # Primary split: strict chronological holdout (train=2019, val=2023, locked test=2024)
    def _chrono_split(row: pd.Series) -> str:
        if not row["is_eligible"]:
            return "excluded"
        yr = int(row["year"])
        if yr in t_years:
            return "train"
        if yr in v_years:
            return "val"
        if yr in te_years:
            return "test"
        return "excluded"

    df["split_chronological"] = df.apply(_chrono_split, axis=1)

    # Secondary split: geographic macro-region holdout (tests out-of-region generalization)
    # Deterministic assignment: California & Pacific NW -> val/test? Better: hold out
    # entire distinct regions: southwest + great_basin -> test, pacific_nw -> val, rest -> train.
    # (Preserves multi-year diversity in train AND tests unseen geography simultaneously.)
    def _geo_split(row: pd.Series) -> str:
        if not row["is_eligible"]:
            return "excluded"
        mr = row["macro_region"]
        if mr in {"southwest", "great_basin"}:
            return "test"
        if mr in {"pacific_nw"}:
            return "val"
        return "train"

    df["split_geographic"] = df.apply(_geo_split, axis=1)

    # Also build a spatial-temporal strict split note (both unseen year 2024 and counts per region)
    chrono_check = verify_no_leakage(df, "split_chronological")
    geo_check = verify_no_leakage(df, "split_geographic")

    # Sanity check: ensure no BurnMD-2019-overlapping incident enters val/test in chronological split
    overlap_in_val_test = int(
        (
            df["overlaps_burnmd_2019"]
            & df["split_chronological"].isin(["val", "test"])
        ).sum()
    )

    summary: dict[str, Any] = {
        "schema_version": "1.0.0",
        "random_seed": seed,
        "total_incidents": int(len(df)),
        "eligible_incidents": int(df["is_eligible"].sum()),
        "conus_weather_ready_incidents": int(df["conus_weather_ready"].sum()),
        "excluded_incidents": int((~df["is_eligible"]).sum()),
        "primary_strategy": "chronological_holdout",
        "primary_rationale": (
            "Primary locked split uses strict chronological year holdouts "
            f"(train={sorted(t_years)}, val={sorted(v_years)}, test={sorted(te_years)}) "
            "at the wildfire incident level (event_id). This mirrors real operational "
            "deployment (predicting future fire seasons from past seasons), prevents "
            "temporal leakage across overlapping weather regimes, and isolates any "
            "PyroStack-2019 <-> BurnMD-2019 shared incidents entirely inside train "
            "(never contaminating the locked 2024 test or 2023 validation sets)."
        ),
        "secondary_strategy": "geographic_macro_region_holdout",
        "secondary_rationale": (
            "Secondary split holds out entire US macro-regions (val=pacific_nw, "
            "test=southwest+great_basin) to diagnose cross-biome generalization "
            "(important for transfer to an unseen organizer dataset)."
        ),
        "chronological_split": {
            **chrono_check,
            "years": {
                "train": sorted(t_years),
                "val": sorted(v_years),
                "test": sorted(te_years),
            },
            "burnmd_overlap_in_val_or_test": overlap_in_val_test,
            "by_region": {
                sp: {
                    str(k): int(v)
                    for k, v in df.loc[df["split_chronological"] == sp, "macro_region"]
                    .value_counts()
                    .items()
                }
                for sp in ("train", "val", "test")
            },
            "ak_vs_conus": {
                sp: {
                    str(k): int(v)
                    for k, v in df.loc[df["split_chronological"] == sp, "region"]
                    .value_counts()
                    .items()
                }
                for sp in ("train", "val", "test")
            },
        },
        "geographic_split": {
            **geo_check,
            "region_assignment": {
                "val": ["pacific_nw"],
                "test": ["southwest", "great_basin"],
                "train": ["alaska", "california", "northern_rockies", "rockies_sw", "plains_south", "east_other"],
            },
            "by_year": {
                sp: {
                    str(k): int(v)
                    for k, v in df.loc[df["split_geographic"] == sp, "year"]
                    .value_counts()
                    .sort_index()
                    .items()
                }
                for sp in ("train", "val", "test")
            },
        },
        "burnmd_2019_overlap_incidents_flagged": int(df["overlaps_burnmd_2019"].sum()),
    }
    _ = np.random.default_rng(seed)
    return df, summary


def run_splits(cfg: FirelineConfig) -> tuple[Path, Path]:
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")
    inv_path = reports_dir / "pyrostack_inventory.csv"
    bm_path = reports_dir / "burnmd_audit.json"
    if not inv_path.is_file():
        raise FileNotFoundError(f"Missing {inv_path}; run audit first.")
    inv_df = pd.read_csv(inv_path)
    bm_audit = json.loads(bm_path.read_text(encoding="utf-8")) if bm_path.is_file() else None

    split_df, summary = build_splits(
        inventory_df=inv_df,
        burnmd_audit=bm_audit,
        train_years=cfg.splits.train_years,
        val_years=cfg.splits.val_years,
        test_years=cfg.splits.test_years,
        seed=cfg.splits.random_seed,
    )
    cols = [
        "event_id",
        "year",
        "state",
        "region",
        "macro_region",
        "is_eligible",
        "conus_weather_ready",
        "overlaps_burnmd_2019",
        "n_feds_steps",
        "duration_hours",
        "farea_burned_px_final",
        "split_chronological",
        "split_geographic",
    ]
    csv_out = reports_dir / "split_assignments.csv"
    json_out = reports_dir / "split_manifest.json"
    split_df[cols].to_csv(csv_out, index=False)
    json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("Split manifest written: %s and %s", csv_out, json_out)
    return csv_out, json_out
