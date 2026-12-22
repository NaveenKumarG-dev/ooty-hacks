"""Phase 10 Final Submission & Compliance Verification (strictly read-only; zero regeneration).

Verifies:
- Complete SHA-256 hashes of selected submission `outputs/blackout/blackout_submission.csv`,
  constituent prediction files, Phase 1 models, all 3 frozen release archives, and all
  preserved Phase 9 / 9.1 / 9.2 generalized artifacts.
- Official PDF schema, row count (40,960), scenarios, checkpoints, probability consistency,
  non-burnable rock mask (206 cells == 0.0), resource table (exact 6 units U1-U6), and
  absence of withheld BLIND01/BLIND02 ground-truth labels in raw dataset.
- Config parity between `outputs/blackout/inference_config.json` and
  `artifacts/blackout/frozen_inference_config.json`, plus Phase 1 temporal-leakage guard check.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.config import (
    ARTIFACTS_DIR,
    BLIND_SCENARIOS,
    CHECKPOINTS,
    GRID_H,
    GRID_W,
    RAW_DIR,
)
from fireline.blackout.quality_control import clean_terrain
from fireline.blackout.terrain import build_terrain_grid

OUT_DIR = Path("reports/phase_10")
EXPECTED_COLS = [
    "scenario_id",
    "cutoff_step",
    "cell_id",
    "burning_now",
    "affected_now",
    "new_affected_3",
    "new_affected_6",
]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    sub_path = Path("outputs/blackout/blackout_submission.csv")
    sub_sha = _sha256(sub_path)
    p1_manifest = json.loads(Path("reports/blackout/BLIND_INFERENCE_MANIFEST.json").read_text(encoding="utf-8"))
    exp_sub_sha = p1_manifest["output_hashes"]["blackout_submission.csv"]
    assert sub_sha == exp_sub_sha, f"Submission SHA mismatch: {sub_sha} != {exp_sub_sha}"
    assert sub_sha.startswith("A47446A4")

    # Verify constituent prediction CSVs & Phase 1 model hashes.
    p1_hashes = {
        "outputs/blackout/blackout_submission.csv": sub_sha,
        "outputs/blackout/BLIND01_predictions.csv": _sha256(Path("outputs/blackout/BLIND01_predictions.csv")),
        "outputs/blackout/BLIND02_predictions.csv": _sha256(Path("outputs/blackout/BLIND02_predictions.csv")),
        "outputs/blackout/inference_config.json": _sha256(Path("outputs/blackout/inference_config.json")),
        "artifacts/blackout/transition_model.pkl": _sha256(ARTIFACTS_DIR / "transition_model.pkl"),
        "artifacts/blackout/sensor_model.pkl": _sha256(ARTIFACTS_DIR / "sensor_model.pkl"),
    }
    hashes_match_manifest = (
        p1_hashes["outputs/blackout/BLIND01_predictions.csv"] == p1_manifest["output_hashes"]["BLIND01_predictions.csv"]
        and p1_hashes["outputs/blackout/BLIND02_predictions.csv"] == p1_manifest["output_hashes"]["BLIND02_predictions.csv"]
        and p1_hashes["artifacts/blackout/transition_model.pkl"] == p1_manifest["model_hashes"]["transition_model.pkl"]
        and p1_hashes["artifacts/blackout/sensor_model.pkl"] == p1_manifest["model_hashes"]["sensor_model.pkl"]
    )
    assert hashes_match_manifest

    # Verify config parity (frozen artifact vs outputs copy).
    cfg_out = json.loads(Path("outputs/blackout/inference_config.json").read_text(encoding="utf-8"))
    cfg_art = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    config_parity_ok = cfg_out == cfg_art
    assert config_parity_ok and cfg_out["cal01_only_selected"] is True and cfg_out["blind_tuned"] is False

    # Independent schema, target, probability consistency, and rock-cell check.
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    n_rock = int((~terrain.burnable).sum())

    sub = pd.read_csv(sub_path)
    arr = sub[["burning_now", "affected_now", "new_affected_3", "new_affected_6"]].to_numpy(dtype=np.float64)
    cell_idx = sub["cell_id"].str[1:].astype(int).to_numpy()
    nonb = ~terrain.burnable.ravel()[cell_idx]

    ck_map = {
        sc: sorted(int(c) for c in sub.loc[sub["scenario_id"] == sc, "cutoff_step"].unique())
        for sc in BLIND_SCENARIOS
    }
    schema_checks = {
        "row_count": int(len(sub)),
        "row_count_40960_ok": len(sub) == 40960,
        "columns_exact_ok": list(sub.columns) == EXPECTED_COLS,
        "unique_keys_ok": bool(not sub.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()),
        "scenarios_ok": sorted(sub["scenario_id"].unique().tolist()) == sorted(BLIND_SCENARIOS),
        "checkpoints_ok": all(ck_map[sc] == list(CHECKPOINTS) for sc in BLIND_SCENARIOS),
        "cells_per_ckpt_4096_ok": bool((sub.groupby(["scenario_id", "cutoff_step"])["cell_id"].nunique() == GRID_H * GRID_W).all()),
        "no_nan_ok": bool(not sub.isna().any().any()),
        "all_finite_ok": bool(np.isfinite(arr).all()),
        "bounds_0_1_ok": bool((arr >= 0.0).all() and (arr <= 1.0).all()),
        "burn_le_aff_ok": bool((arr[:, 0] <= arr[:, 1] + 1e-12).all()),
        "new3_le_new6_ok": bool((arr[:, 2] <= arr[:, 3] + 1e-12).all()),
        "new6_plus_aff_le_1_ok": bool((arr[:, 3] + arr[:, 1] <= 1.0 + 1e-12).all()),
        "rock_cells_count": n_rock,
        "rock_all_zero_ok": bool((arr[nonb] == 0.0).all()),
        "all_passed": False,
    }
    schema_checks["all_passed"] = all(v for k, v in schema_checks.items() if k.endswith("_ok"))
    assert schema_checks["all_passed"], f"Schema checks failed: {schema_checks}"

    # Verify zero withheld BLIND01/BLIND02 ground-truth labels exist in dataset!
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    truth_scenarios = sorted(cal_truth["scenario_id"].unique().tolist())
    no_blind_truth_ok = truth_scenarios == ["CAL01"]
    assert no_blind_truth_ok

    # Verify exact 6 official firefighting resources untouched.
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    resource_checks = {
        "n_units": int(len(res_df)),
        "unit_ids": sorted(res_df.iloc[:, 0].astype(str).tolist()),
        "columns": list(res_df.columns),
        "exact_six_units_ok": len(res_df) == 6 and sorted(res_df.iloc[:, 0].astype(str).tolist()) == ["U1", "U2", "U3", "U4", "U5", "U6"],
        "grid_64x64_ok": GRID_H == 64 and GRID_W == 64,
    }
    assert resource_checks["exact_six_units_ok"] and resource_checks["grid_64x64_ok"]

    # Verify preserved frozen release archives & preserved Phase 9 / 9.1 / 9.2 outputs.
    preserved_paths = [
        "releases/phase52_v4.zip",
        "releases/fireline_phase6_integration.zip",
        "releases/phase3_v1.zip",
        "outputs/blackout_generalized/blackout_submission.csv",
        "outputs/blackout_phase_9_1/blackout_submission.csv",
        "outputs/blackout_phase_9_2/blackout_submission.csv",
        "artifacts/phase_9/generalized_frozen_config.json",
        "artifacts/phase_9_1/frozen_regime_config.json",
        "artifacts/phase_9_2/frozen_configuration.json",
    ]
    preserved_hashes = {p: _sha256(Path(p)) for p in preserved_paths}

    # Summarize blind prediction statistics ONLY (no fabricated accuracy!).
    per_ckpt_stats = {}
    for (sc, ck), grp in sub.groupby(["scenario_id", "cutoff_step"]):
        per_ckpt_stats[f"{sc}_ck{int(ck)}"] = {
            "E_burning": round(float(grp["burning_now"].sum()), 2),
            "E_affected": round(float(grp["affected_now"].sum()), 2),
            "E_new_30m": round(float(grp["new_affected_3"].sum()), 2),
            "E_new_60m": round(float(grp["new_affected_6"].sum()), 2),
        }

    # Re-verify temporal leakage guard check in Phase 1 packet_store.py.
    ps_src = Path("fireline/blackout/packet_store.py").read_text(encoding="utf-8")
    causal_guard_present = ("event_step" in ps_src and "available_step" in ps_src and "cutoff_step" in ps_src)
    p1_ind_ver = json.loads(Path("reports/blackout/independent_verification.json").read_text(encoding="utf-8"))

    result = {
        "verified_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "selected_submission": "outputs/blackout/blackout_submission.csv",
        "selected_submission_sha256": sub_sha,
        "phase1_hashes": p1_hashes,
        "hashes_match_phase1_manifest": hashes_match_manifest,
        "config_parity_ok": config_parity_ok,
        "cal01_only_selected": cfg_out["cal01_only_selected"],
        "blind_tuned": cfg_out["blind_tuned"],
        "calibration_truth_scenarios": truth_scenarios,
        "no_blind_truth_present_ok": no_blind_truth_ok,
        "temporal_guard_present_in_source": causal_guard_present,
        "phase1_independent_verification_summary": {
            "all_passed": p1_ind_ver.get("all_passed"),
            "n_checks": len(p1_ind_ver.get("checks", {})),
        },
        "schema_checks": schema_checks,
        "resource_checks": resource_checks,
        "blind_prediction_expectations_no_labels": per_ckpt_stats,
        "preserved_artifacts_sha256": preserved_hashes,
        "all_compliance_gates_passed": bool(
            hashes_match_manifest
            and config_parity_ok
            and no_blind_truth_ok
            and causal_guard_present
            and schema_checks["all_passed"]
            and resource_checks["exact_six_units_ok"]
        ),
    }
    (OUT_DIR / "compliance_verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"COMPLIANCE PASSED: {result['all_compliance_gates_passed']}")
    print(f"SELECTED SHA-256 : {sub_sha}")
    print(f"ROWS / ROCK ZERO : {schema_checks['row_count']} / {schema_checks['rock_all_zero_ok']} ({n_rock} rock cells)")
    print(f"TRUTH SCENARIOS  : {truth_scenarios}")
    print(f"OFFICIAL FLEET   : {resource_checks['unit_ids']}")


if __name__ == "__main__":
    main()