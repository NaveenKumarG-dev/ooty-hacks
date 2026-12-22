"""Phase 8.1: Incident-level prior-use and geographic/temporal separation audit.

Produces:
  - reports/phase_8_1/prior_use_audit_2014.csv (all 410 manifest 2014 rows with flags & box gaps)
  - reports/phase_8_1/prior_use_summary.json (model-specific eligibility counts)

Zero 2024 access: refuses any 2024 raster/evaluation file. Uses only manifest metadata for
2014/2019/2023 and the previously generated Phase 1-6.1 audit CSVs.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from fireline.data.splits import _macro_region

OUT_DIR = Path("reports/phase_8_1")


def min_box_gaps(src_df: pd.DataFrame, ref_df: pd.DataFrame) -> np.ndarray:
    """Exact axis-aligned rectangle edge-to-edge gap (metres) in EPSG:5070."""
    if len(src_df) == 0 or len(ref_df) == 0:
        return np.full(len(src_df), np.nan, dtype=np.float64)
    sx = src_df["center_x_m"].to_numpy(np.float64)
    sy = src_df["center_y_m"].to_numpy(np.float64)
    sw = src_df["w300"].to_numpy(np.float64) * 150.0
    sh = src_df["h300"].to_numpy(np.float64) * 150.0
    rx = ref_df["center_x_m"].to_numpy(np.float64)
    ry = ref_df["center_y_m"].to_numpy(np.float64)
    rw = ref_df["w300"].to_numpy(np.float64) * 150.0
    rh = ref_df["h300"].to_numpy(np.float64) * 150.0
    gx = np.maximum(0.0, np.abs(sx[:, None] - rx[None, :]) - (sw[:, None] + rw[None, :]))
    gy = np.maximum(0.0, np.abs(sy[:, None] - ry[None, :]) - (sh[:, None] + rh[None, :]))
    return np.hypot(gx, gy).min(axis=1)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    man = pd.read_csv("datasets/PyroStack/manifest.csv")
    m14 = man[man["Year"] == 2014].copy().reset_index(drop=True)
    m14["event_id"] = m14["Event_ID"].astype(str)
    m14["state"] = m14["event_id"].str[:2]
    m14["region"] = np.where(m14["state"] == "AK", "AK", "CONUS")
    m14["macro_region"] = m14["state"].map(_macro_region)

    # Prior Phase 5 REACT 2014 exposure sources
    exp5_ids = set(pd.read_csv("reports/phase_5/expanded.csv")["event_id"].astype(str))
    p5_cubes_dir = Path("artifacts/phase5/cubes")
    p5_cubes_ids = {p.name for p in p5_cubes_dir.iterdir() if p.is_dir()} if p5_cubes_dir.is_dir() else set()
    p5_win_dir = Path("artifacts/phase5/windows")
    p5_win_ids = {
        p.name.split("_")[0] for p in p5_win_dir.iterdir() if p.suffix == ".npz"
    } if p5_win_dir.is_dir() else set()
    p5_union_ids = exp5_ids | p5_cubes_ids | p5_win_ids

    # Check if any 2014 event IDs appear in Phase 1-4 / 5.1 / 5.2 / BurnMD reports
    s2 = pd.read_csv("reports/phase_1_1/split_assignments_v2.csv")
    burnmd_ids = set(s2.loc[s2["overlaps_burnmd_2019"] == True, "event_id"].astype(str))  # noqa: E712
    p21_ids = set(pd.read_csv("reports/phase_2_1/inputs.csv")["event_id"].astype(str))
    p3_ids = set(pd.read_csv("reports/phase_3/samples.csv")["event_id"].astype(str))
    p52_prog_path = Path("reports/phase_5_2/progression.csv")
    p52_ids = set(pd.read_csv(p52_prog_path, usecols=["event_id"])["event_id"].astype(str)) if p52_prog_path.is_file() else set()

    # Exact 2014/2019/2023 geometry from Phase 6.1 structural inventory (read-only metadata;
    # note Phase 6.1 never altered phase52_v4.zip)
    inv = pd.read_csv("reports/phase_6_1/cube_inventory.csv")
    assert (inv["year"] != 2024).all(), "Unexpected 2024 row in cube_inventory.csv!"
    ok14 = inv[(inv["year"] == 2014) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    ok19 = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    ok23 = inv[(inv["year"] == 2023) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    ref_19_23 = pd.concat([ok19, ok23], ignore_index=True)

    # Also compute exact gap to ONLY 2019 phase3_v1 training wildfire incidents and 2023 dev incidents
    p3_19_ids = set(pd.read_csv("reports/phase_3/samples.csv").query("year == 2019")["event_id"].astype(str))
    p3_23_ids = set(pd.read_csv("reports/phase_3/samples.csv").query("year == 2023")["event_id"].astype(str))
    ok19_p3 = ok19[ok19["event_id"].isin(p3_19_ids)].reset_index(drop=True)
    ok23_p3 = ok23[ok23["event_id"].isin(p3_23_ids)].reset_index(drop=True)

    # Also check Phase 2.1 physics calibration inputs (all 2019 & 2023 dev)
    ok19_p21 = ok19[ok19["event_id"].isin(p21_ids)].reset_index(drop=True)

    # Check exact name/year duplicates against 2019 and 2023 manifest
    m19_names = set(man.loc[man["Year"] == 2019, "Event_ID"].astype(str))
    m23_names = set(man.loc[man["Year"] == 2023, "Event_ID"].astype(str))

    ok14["gap_box_19_all_m"] = min_box_gaps(ok14, ok19)
    ok14["gap_box_23_all_m"] = min_box_gaps(ok14, ok23)
    ok14["gap_box_19_23_all_m"] = min_box_gaps(ok14, ref_19_23)
    ok14["gap_box_19_p3_m"] = min_box_gaps(ok14, ok19_p3)
    ok14["gap_box_23_p3_m"] = min_box_gaps(ok14, ok23_p3)
    ok14["gap_box_19_p21_m"] = min_box_gaps(ok14, ok19_p21)

    keep_geom = [
        "event_id", "status", "reason", "t0_utc", "month", "doy", "feds0_idx",
        "n_feds_steps", "has_step_12h", "has_step_24h", "has_step_48h",
        "h300", "w300", "center_x_m", "center_y_m", "n_burnable_valid",
        "n_y_init_burnable", "n_y_final_burnable", "n_unburned_valid_final",
        "n_tp24_valid", "n_base_rank_valid",
        "gap_box_19_all_m", "gap_box_23_all_m", "gap_box_19_23_all_m",
        "gap_box_19_p3_m", "gap_box_23_p3_m", "gap_box_19_p21_m",
    ]
    audit = m14[["event_id", "Incid_Name", "Incid_Type", "BurnBndAc", "tst", "ted", "lon0", "lon1", "lat0", "lat1", "state", "region", "macro_region"]].merge(
        ok14[keep_geom], on="event_id", how="left"
    )
    audit["cube_ok"] = audit["status"] == "ok"
    audit["in_p5_expanded_csv"] = audit["event_id"].isin(exp5_ids)
    audit["in_p5_cubes_dir"] = audit["event_id"].isin(p5_cubes_ids)
    audit["in_p5_windows_dir"] = audit["event_id"].isin(p5_win_ids)
    audit["p5_touched_any"] = audit["event_id"].isin(p5_union_ids)
    audit["in_p21_inputs"] = audit["event_id"].isin(p21_ids)
    audit["in_p3_samples"] = audit["event_id"].isin(p3_ids)
    audit["in_p52_progression"] = audit["event_id"].isin(p52_ids)
    audit["in_burnmd_2019"] = audit["event_id"].isin(burnmd_ids)
    audit["id_in_2019_or_2023"] = audit["event_id"].isin(m19_names | m23_names)
    audit["p61_cube_extracted"] = audit["event_id"].isin(set(ok14["event_id"]))
    audit["geo_sep_10km_19_23"] = audit["gap_box_19_23_all_m"] >= 10_000.0
    audit["geo_sep_20km_19_23"] = audit["gap_box_19_23_all_m"] >= 20_000.0
    audit["geo_sep_20km_19_only"] = audit["gap_box_19_all_m"] >= 20_000.0
    audit["direct_overlap_19_23"] = audit["gap_box_19_23_all_m"] == 0.0
    audit["direct_overlap_19_only"] = audit["gap_box_19_all_m"] == 0.0

    # Strict independent flags per module
    # Note: phase52_v4.zip (within_grid_rank_v1, phase3_v1, Phase 2.1 physics, CONTAIN) was frozen
    # BEFORE Phase 6.1, so Phase 6.1 inspection did NOT influence phase52_v4.zip. However, to be
    # maximally conservative, we report BOTH P5-untouched AND >=20km from ALL 2019+2023 cubes!
    audit["cohort_A_temporal_all_ok"] = audit["cube_ok"]
    audit["cohort_B_p5_untouched"] = audit["cube_ok"] & (~audit["p5_touched_any"])
    audit["cohort_C_geo20km_19_23"] = audit["cube_ok"] & audit["geo_sep_20km_19_23"]
    audit["cohort_D_strict_indep"] = audit["cube_ok"] & (~audit["p5_touched_any"]) & audit["geo_sep_20km_19_23"]
    audit["cohort_D_strict_10km"] = audit["cube_ok"] & (~audit["p5_touched_any"]) & audit["geo_sep_10km_19_23"]
    audit["dynamic_ge2_steps"] = audit["cube_ok"] & (audit["n_feds_steps"].fillna(0) >= 2)
    audit["react_strict_indep"] = audit["cohort_D_strict_indep"] & audit["dynamic_ge2_steps"] & audit["has_step_12h"].fillna(False)

    audit.to_csv(OUT_DIR / "prior_use_audit_2014.csv", index=False)

    # Check Phase 6.1 178/116 reconciliation explicitly!
    p61_14_wf = pd.read_csv("reports/phase_6_1/eval_fresh_2014_per_incident_wf.csv")
    wf_ok = audit[(audit["Incid_Type"] == "Wildfire") & audit["cube_ok"]]
    p61_14_wf_ids = set(p61_14_wf["event_id"].astype(str))
    wf_in_p61_eval = audit[audit["event_id"].isin(p61_14_wf_ids)]

    summary = {
        "manifest_2014_total": int(len(m14)),
        "manifest_2014_conus": int((m14["region"] == "CONUS").sum()),
        "manifest_2014_ak": int((m14["region"] == "AK").sum()),
        "manifest_2014_by_type": {str(k): int(v) for k, v in m14["Incid_Type"].value_counts().items()},
        "prior_exposure_counts_2014": {
            "in_phase21_inputs": int(audit["in_p21_inputs"].sum()),
            "in_phase3_samples": int(audit["in_p3_samples"].sum()),
            "in_phase52_progression": int(audit["in_p52_progression"].sum()),
            "in_burnmd_2019": int(audit["in_burnmd_2019"].sum()),
            "id_in_2019_or_2023": int(audit["id_in_2019_or_2023"].sum()),
            "in_p5_expanded_csv": int(audit["in_p5_expanded_csv"].sum()),
            "in_p5_cubes_dir": int(audit["in_p5_cubes_dir"].sum()),
            "in_p5_windows_dir": int(audit["in_p5_windows_dir"].sum()),
            "p5_touched_union": int(audit["p5_touched_any"].sum()),
            "p61_cube_extracted": int(audit["p61_cube_extracted"].sum()),
        },
        "reconcile_phase61_2014_wf_eval": {
            "p61_eval_wf_n": int(len(p61_14_wf_ids)),
            "p61_eval_p5_touched": int(wf_in_p61_eval["p5_touched_any"].sum()),
            "p61_eval_p5_untouched": int((~wf_in_p61_eval["p5_touched_any"]).sum()),
            "p61_eval_untouched_direct_overlap_2019": int((~wf_in_p61_eval["p5_touched_any"] & (wf_in_p61_eval["gap_box_19_all_m"] == 0.0)).sum()),
            "p61_eval_untouched_within_20km_2019": int((~wf_in_p61_eval["p5_touched_any"] & (wf_in_p61_eval["gap_box_19_all_m"] < 20_000.0)).sum()),
            "p61_eval_all_direct_overlap_2019": int((wf_in_p61_eval["gap_box_19_all_m"] == 0.0).sum()),
            "p61_eval_all_within_20km_2019": int((wf_in_p61_eval["gap_box_19_all_m"] < 20_000.0).sum()),
        },
        "cohorts_2014_by_type": {},
        "locked_2024_accessed": False,
        "manifest_sha256": sha256_file(Path("datasets/PyroStack/manifest.csv")),
        "zip_2014_sha256": sha256_file(Path("artifacts/phase5/2014.zip")),
    }

    for itype in ("Wildfire", "Prescribed Fire", "Unknown"):
        sub = audit[(audit["Incid_Type"] == itype) & audit["cube_ok"]]
        dyn = sub[sub["dynamic_ge2_steps"]]
        strict_dyn = sub[sub["react_strict_indep"]]
        summary["cohorts_2014_by_type"][itype] = {
            "A_temporal_all_ok": int(len(sub)),
            "B_p5_untouched_all_ok": int(sub["cohort_B_p5_untouched"].sum()),
            "C_geo20km_19_23_all_ok": int(sub["cohort_C_geo20km_19_23"].sum()),
            "D_strict_indep_20km_all_ok": int(sub["cohort_D_strict_indep"].sum()),
            "D_strict_indep_10km_all_ok": int(sub["cohort_D_strict_10km"].sum()),
            "dynamic_ge2_steps_total": int(len(dyn)),
            "dynamic_ge2_p5_untouched": int((~dyn["p5_touched_any"]).sum()),
            "dynamic_ge2_geo10km_19_23": int(dyn["geo_sep_10km_19_23"].sum()),
            "dynamic_ge2_geo20km_19_23": int(dyn["geo_sep_20km_19_23"].sum()),
            "dynamic_strict_indep_10km": int((dyn["cohort_D_strict_10km"] & dyn["has_step_12h"].fillna(False)).sum()),
            "dynamic_strict_indep_20km": int(len(strict_dyn)),
            "dynamic_strict_indep_20km_has_48h": int(strict_dyn["has_step_48h"].fillna(False).sum()),
            "dynamic_strict_indep_20km_regions": {
                str(k): int(v) for k, v in strict_dyn["macro_region"].value_counts().items()
            },
        }

    # Verify exact 2019/2023 cube counts in existing manifests
    summary["historical_dev_counts"] = {
        "pyrostack_2019_ok": int(len(ok19)),
        "pyrostack_2023_ok": int(len(ok23)),
        "phase3_2019_unique_events": int(len(p3_19_ids)),
        "phase3_2023_unique_events": int(len(p3_23_ids)),
        "phase21_inputs_unique_events": int(len(p21_ids)),
    }

    (OUT_DIR / "prior_use_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
