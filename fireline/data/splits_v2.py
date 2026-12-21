"""Phase 1.1 leakage-safe dataset splits (v2.0.0) and fire-type cohorts.

Key guarantees:
1. Preserves `2024` as the strictly locked chronological test set (`test_locked_2024`).
2. Geographic development splits use ONLY `2019 + 2023` data — ZERO exposure of `2024`.
3. Resolves BurnMD-2019 cross-dataset leakage explicitly: all PyroStack incidents
   overlapping BurnMD-2019 stay strictly inside `train`/`dev_train` (ZERO in any
   `val` or `test` partition of either experiment).
4. Generates explicit `wildfire_only` and `prescribed_only` cohorts with incident
   counts, consecutive FEDS observation-pair counts, and geographic distributions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.splits import _macro_region, verify_no_leakage

logger = get_logger(__name__)


def _cohort_summary(df: pd.DataFrame, split_col: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for sp in sorted(df[split_col].unique()):
        if sp in ("excluded", "locked_2024_excluded"):
            continue
        sub = df[df[split_col] == sp]
        out[sp] = {
            "incidents": int(len(sub)),
            "feds_obs_pairs": int(sub["n_feds_pairs"].sum()),
            "by_year": {str(k): int(v) for k, v in sub["year"].value_counts().sort_index().items()},
            "by_macro_region": {
                str(k): int(v) for k, v in sub["macro_region"].value_counts().items()
            },
            "burnmd_2019_overlaps": int(sub["overlaps_burnmd_2019"].sum()),
        }
    return out


def build_splits_v2(
    inventory_df: pd.DataFrame,
    burnmd_audit: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build v2.0.0 chronological + 2019/2023-only geographic dev splits + cohorts."""
    df = inventory_df.copy()
    df["macro_region"] = df["state"].map(_macro_region)
    df["n_feds_pairs"] = (df["n_feds_steps"].fillna(0).astype(int) - 1).clip(lower=0)

    miss_col = df["missing_layers"] if "missing_layers" in df.columns else pd.Series("", index=df.index)
    eligible = (
        (df["has_fire_times"] == True)  # noqa: E712
        & (df["n_corrupt_files"] == 0)
        & (df["n_feds_steps"] >= 2)
        & (df["temporal_aligned"] == True)  # noqa: E712
        & (df["farea_burned_px_final"].fillna(0) > 0)
    )
    conus_ready = (
        eligible
        & (df["region"] == "CONUS")
        & (~miss_col.fillna("").str.contains(r"\b(?:wd|ws)\b", regex=True))
    )
    df["is_eligible"] = eligible
    df["conus_weather_ready"] = conus_ready

    # Identify PyroStack 2019 incidents overlapping BurnMD 2019
    overlap_ids: set[str] = set()
    if burnmd_audit is not None:
        for m in burnmd_audit.get("pyrostack_2019_overlap_matches", []):
            if m.get("pyrostack_event_id"):
                overlap_ids.add(str(m["pyrostack_event_id"]))
    df["overlaps_burnmd_2019"] = df["event_id"].isin(overlap_ids)

    # 1. Primary chronological split (ALL eligible, with 2024 strictly locked)
    def _chrono_all(row: pd.Series) -> str:
        if not row["is_eligible"]:
            return "excluded"
        yr = int(row["year"])
        if yr == 2019:
            return "train"
        if yr == 2023:
            return "val"
        if yr == 2024:
            return "test"
        return "excluded"

    # 2. Primary chronological split restricted to CONUS weather-ready (REACT primary)
    def _chrono_conus(row: pd.Series) -> str:
        if not row["conus_weather_ready"]:
            return "excluded"
        yr = int(row["year"])
        if yr == 2019:
            return "train"
        if yr == 2023:
            return "val"
        if yr == 2024:
            return "test"
        return "excluded"

    # 3. Geographic development split (2019 + 2023 CONUS weather-ready ONLY; ZERO 2024 exposure!)
    #    - Hold out `east_other` + `plains_south`? Check BurnMD-2019 overlaps:
    #      BurnMD covers 11 WESTERN states (AZ, CA, CO, ID, MT, NV, NM, OR, UT, WA, WY).
    #      Therefore `east_other` and `plains_south` have ZERO BurnMD-2019 overlaps by geography!
    #    - Better yet: hold out `plains_south` as `val` and `east_other` as `test` for pure
    #      non-overlapping eastern/plains generalization — AND verify 0 BurnMD overlaps in val/test!
    def _geo_dev_2019_2023(row: pd.Series) -> str:
        if not row["conus_weather_ready"]:
            return "excluded"
        if int(row["year"]) == 2024:
            return "locked_2024_excluded"
        mr = str(row["macro_region"])
        if mr == "east_other":
            return "test"
        if mr == "plains_south":
            return "val"
        return "train"

    df["split_chronological_all"] = df.apply(_chrono_all, axis=1)
    df["split_chronological_conus"] = df.apply(_chrono_conus, axis=1)
    df["split_geo_dev_2019_2023"] = df.apply(_geo_dev_2019_2023, axis=1)

    # Cohort flags (restricted to CONUS weather-ready)
    df["cohort"] = "excluded"
    df.loc[df["conus_weather_ready"] & (df["incid_type"] == "Wildfire"), "cohort"] = "wildfire_only"
    df.loc[df["conus_weather_ready"] & (df["incid_type"] == "Prescribed Fire"), "cohort"] = "prescribed_only"
    df.loc[
        df["conus_weather_ready"] & (~df["incid_type"].isin(["Wildfire", "Prescribed Fire"])),
        "cohort",
    ] = "unknown_type"

    # Programmatic leakage verification
    chrono_all_chk = verify_no_leakage(df, "split_chronological_all")
    chrono_conus_chk = verify_no_leakage(df, "split_chronological_conus")
    geo_dev_chk = verify_no_leakage(df, "split_geo_dev_2019_2023")

    # Verify ZERO 2024 incidents appear in geo_dev train/val/test
    locked_2024_in_geo_dev = int(
        ((df["year"] == 2024) & df["split_geo_dev_2019_2023"].isin(["train", "val", "test"])).sum()
    )
    if locked_2024_in_geo_dev != 0:
        raise ValueError(f"Locked 2024 leaked into geo_dev split: {locked_2024_in_geo_dev}")

    # Verify ZERO BurnMD-2019 overlaps appear in ANY val/test partition
    bm_in_chrono_vt = int(
        (df["overlaps_burnmd_2019"] & df["split_chronological_conus"].isin(["val", "test"])).sum()
    )
    bm_in_geo_vt = int(
        (df["overlaps_burnmd_2019"] & df["split_geo_dev_2019_2023"].isin(["val", "test"])).sum()
    )
    if bm_in_chrono_vt != 0 or bm_in_geo_vt != 0:
        raise ValueError(
            f"BurnMD-2019 overlap leaked into val/test: chrono={bm_in_chrono_vt}, geo_dev={bm_in_geo_vt}"
        )

    # Cross-experiment overlap matrix (chronological_conus vs geo_dev_2019_2023)
    overlap_matrix: dict[str, dict[str, int]] = {}
    for c_sp in ("train", "val", "test", "excluded"):
        overlap_matrix[f"chrono_{c_sp}"] = {}
        for g_sp in ("train", "val", "test", "locked_2024_excluded", "excluded"):
            overlap_matrix[f"chrono_{c_sp}"][f"geo_{g_sp}"] = int(
                ((df["split_chronological_conus"] == c_sp) & (df["split_geo_dev_2019_2023"] == g_sp)).sum()
            )

    # Cohort summaries (wildfire_only & prescribed_only) across both splits
    cohorts: dict[str, Any] = {}
    for coh in ("wildfire_only", "prescribed_only"):
        sub = df[df["cohort"] == coh]
        cohorts[coh] = {
            "total_incidents": int(len(sub)),
            "total_feds_obs_pairs": int(sub["n_feds_pairs"].sum()),
            "chronological_conus": _cohort_summary(sub, "split_chronological_conus"),
            "geo_dev_2019_2023": _cohort_summary(sub, "split_geo_dev_2019_2023"),
        }

    manifest: dict[str, Any] = {
        "schema_version": "2.0.0",
        "supersedes": "reports/archive_phase1/split_manifest.json (preserved for reproducibility)",
        "total_incidents": int(len(df)),
        "eligible_incidents": int(df["is_eligible"].sum()),
        "conus_weather_ready_incidents": int(df["conus_weather_ready"].sum()),
        "burnmd_2019_overlaps_total": int(df["overlaps_burnmd_2019"].sum()),
        "leakage_checks": {
            "chronological_all_disjoint": chrono_all_chk["disjoint_incidents"],
            "chronological_conus_disjoint": chrono_conus_chk["disjoint_incidents"],
            "geo_dev_2019_2023_disjoint": geo_dev_chk["disjoint_incidents"],
            "locked_2024_in_geo_dev": locked_2024_in_geo_dev,
            "burnmd_2019_in_chrono_val_or_test": bm_in_chrono_vt,
            "burnmd_2019_in_geo_dev_val_or_test": bm_in_geo_vt,
        },
        "chronological_all": {
            **chrono_all_chk,
            "details": _cohort_summary(df, "split_chronological_all"),
        },
        "chronological_conus_primary": {
            **chrono_conus_chk,
            "rationale": (
                "Primary REACT evaluation split restricted to CONUS weather-ready incidents "
                "(2019 train, 2023 val, strictly locked 2024 test). Excludes Alaska (100% NaN RTMA) "
                "and NY4117507430420241108 (missing wd/ws)."
            ),
            "details": _cohort_summary(df, "split_chronological_conus"),
        },
        "geo_dev_2019_2023": {
            **geo_dev_chk,
            "locked_2024_excluded_count": int((df["split_geo_dev_2019_2023"] == "locked_2024_excluded").sum()),
            "region_assignment": {
                "val": ["plains_south"],
                "test": ["east_other"],
                "train": ["california", "southwest", "great_basin", "pacific_nw", "northern_rockies", "rockies_sw"],
            },
            "rationale": (
                "Geographic generalization dev split built strictly from 2019+2023 CONUS "
                "weather-ready incidents. ZERO 2024 exposure keeps 2024 locked for final test. "
                "Holding out plains_south (val) and east_other (test) places ALL 37 BurnMD-2019 "
                "western-US overlaps strictly inside train."
            ),
            "details": _cohort_summary(df, "split_geo_dev_2019_2023"),
        },
        "cross_experiment_overlap_matrix": overlap_matrix,
        "cohorts": cohorts,
    }
    return df, manifest


def run_splits_v2(cfg: FirelineConfig) -> tuple[Path, Path]:
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")
    out_dir = reports_dir / "phase_1_1"
    out_dir.mkdir(parents=True, exist_ok=True)
    inv_df = pd.read_csv(reports_dir / "pyrostack_inventory.csv")
    bm_path = reports_dir / "burnmd_audit.json"
    bm_audit = json.loads(bm_path.read_text(encoding="utf-8")) if bm_path.is_file() else None

    split_df, manifest = build_splits_v2(inv_df, burnmd_audit=bm_audit)
    cols = [
        "event_id", "year", "state", "region", "macro_region", "incid_type",
        "is_eligible", "conus_weather_ready", "cohort", "overlaps_burnmd_2019",
        "n_feds_steps", "n_feds_pairs", "duration_hours", "farea_burned_px_final",
        "split_chronological_all", "split_chronological_conus", "split_geo_dev_2019_2023",
    ]
    csv_out = out_dir / "split_assignments_v2.csv"
    json_out = out_dir / "split_manifest_v2.json"
    split_df[cols].to_csv(csv_out, index=False)
    json_out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Phase 1.1 v2 splits written -> %s, %s", csv_out, json_out)
    return csv_out, json_out
