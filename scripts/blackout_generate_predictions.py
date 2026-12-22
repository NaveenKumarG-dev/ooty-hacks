"""Gate 6: Frozen offline blind prediction pipeline for BLIND01 and BLIND02.

Produces strictly verified outputs in `outputs/blackout/`:
    - BLIND01_predictions.csv (20,480 rows)
    - BLIND02_predictions.csv (20,480 rows)
    - blackout_submission.csv (40,960 rows)
    - inference_config.json
    - submission_validation.json
plus:
    - reports/blackout/BLIND_INFERENCE_MANIFEST.json
    - artifacts/blackout/blind_maps_cache.npz (compact arrays for plotting, no fabricated truth!)
    - artifacts/blackout/cal01_maps_cache.npz (compact CAL01 arrays for plotting!)
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ARTIFACTS_DIR,
    BLIND_SCENARIOS,
    CAL_SCENARIO,
    CHECKPOINTS,
    GRID_H,
    GRID_W,
    OUTPUTS_DIR,
    RAW_DIR,
    REPORTS_DIR,
    rc_to_cell_id,
)
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact

SUB_COLS = [
    "scenario_id",
    "cutoff_step",
    "cell_id",
    "burning_now",
    "affected_now",
    "new_affected_3",
    "new_affected_6",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _validate_submission(df: pd.DataFrame, terrain_burnable_flat: np.ndarray) -> dict[str, Any]:
    """Validate row count, keys, finiteness, bounds, structural invariants, and rock mask."""
    checks: dict[str, Any] = {}
    checks["row_count"] = int(len(df))
    checks["expected_row_count"] = 40960
    checks["row_count_ok"] = len(df) == 40960
    checks["columns_ok"] = list(df.columns) == SUB_COLS
    checks["unique_keys_ok"] = not df.duplicated(subset=["scenario_id", "cutoff_step", "cell_id"]).any()
    checks["scenarios"] = sorted(df["scenario_id"].unique().tolist())
    checks["scenarios_ok"] = checks["scenarios"] == sorted(BLIND_SCENARIOS)
    checks["checkpoints_per_scenario"] = {
        s: sorted(df.loc[df["scenario_id"] == s, "cutoff_step"].unique().tolist()) for s in BLIND_SCENARIOS
    }
    checks["checkpoints_ok"] = all(
        checks["checkpoints_per_scenario"][s] == list(CHECKPOINTS) for s in BLIND_SCENARIOS
    )
    cells_per_ckpt = df.groupby(["scenario_id", "cutoff_step"])["cell_id"].nunique()
    checks["cells_per_checkpoint_ok"] = bool((cells_per_ckpt == GRID_H * GRID_W).all())
    prob_cols = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
    arr = df[prob_cols].to_numpy(dtype=np.float64)
    checks["no_missing_ok"] = bool(not df.isna().any().any())
    checks["all_finite_ok"] = bool(np.isfinite(arr).all())
    checks["bounds_ok"] = bool((arr >= 0.0).all() and (arr <= 1.0).all())
    b, a, n3, n6 = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3]
    tol = 1e-12
    checks["burning_le_affected_ok"] = bool((b <= a + tol).all())
    checks["new3_le_new6_ok"] = bool((n3 <= n6 + tol).all())
    checks["new6_plus_affected_le_1_ok"] = bool((n6 + a <= 1.0 + tol).all())
    cell_idx = df["cell_id"].str[1:].astype(int).to_numpy()
    nonburn = ~terrain_burnable_flat[cell_idx]
    checks["nonburnable_zero_ok"] = bool((arr[nonburn] == 0.0).all())
    checks["all_passed"] = bool(all(v for k, v in checks.items() if k.endswith("_ok")))
    return checks


def main() -> None:
    t_start = perf_counter()
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    assert cfg.get("cal01_only_selected") is True and cfg.get("blind_tuned") is False

    t0 = perf_counter()
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))
    load_s = perf_counter() - t0

    cell_ids = np.array([rc_to_cell_id(r, c) for r in range(GRID_H) for c in range(GRID_W)])
    timings: dict[str, float] = {"data_and_model_load_s": load_s}
    checkpoint_summaries: dict[str, Any] = {}
    blind_npz: dict[str, np.ndarray] = {}
    cal_npz: dict[str, np.ndarray] = {}
    frames_by_scenario: dict[str, list[pd.DataFrame]] = {}

    # Generate CAL01 map cache (for figures) + BLIND01/BLIND02 submission outputs using IDENTICAL frozen config.
    for scen in (CAL_SCENARIO, *BLIND_SCENARIOS):
        scen_frames: list[pd.DataFrame] = []
        for ck in CHECKPOINTS:
            tc0 = perf_counter()
            pkts = store.get_available_packets(scen, ck)
            assim = assimilate_state(
                pkts,
                terrain,
                tmodel,
                smodel,
                burn_duration=cfg["burn_duration"],
                rate_scale=cfg["rate_scale"],
                obs_weight=cfg["obs_weight"],
                max_step_llr=cfg["max_step_llr"],
                use_observations=cfg["use_observations"],
                use_reliability=cfg["use_reliability"],
                use_delayed=cfg["use_delayed"],
                use_robust_weather=cfg["use_robust_weather"],
                use_trend_forecast=cfg["use_trend_forecast"],
            )
            fc = generate_paired_forecast(
                assim,
                terrain,
                tmodel,
                n_ensemble=cfg["n_ensemble"],
                use_uncertainty=cfg["use_uncertainty"],
                rate_scale=cfg["rate_scale"],
                seed=cfg["seed"],
            )
            dt = perf_counter() - tc0
            key = f"{scen}_ck{ck}"
            timings[key] = dt
            store_dict = cal_npz if scen == CAL_SCENARIO else blind_npz
            store_dict[f"{key}_burning_now"] = fc.burning_now.astype(np.float32)
            store_dict[f"{key}_affected_now"] = fc.affected_now.astype(np.float32)
            store_dict[f"{key}_new_affected_3"] = fc.new_affected_3.astype(np.float32)
            store_dict[f"{key}_new_affected_6"] = fc.new_affected_6.astype(np.float32)
            store_dict[f"{key}_unc_aff"] = fc.uncertainty_affected_std.astype(np.float32)
            store_dict[f"{key}_unc_new6"] = fc.uncertainty_new6_std.astype(np.float32)
            store_dict[f"{key}_entropy_aff"] = fc.entropy_affected.astype(np.float32)
            store_dict[f"{key}_obs_cnt"] = assim.obs_count_map.astype(np.int16)
            store_dict[f"{key}_conflict"] = assim.conflict_map.astype(np.int16)

            checkpoint_summaries[key] = {
                "scenario_id": scen,
                "cutoff_step": ck,
                "wall_s": dt,
                "n_thermal_available": assim.diagnostics["n_thermal_available"],
                "n_thermal_valid_used": assim.diagnostics["n_thermal_valid_used"],
                "n_delayed_used": assim.diagnostics["n_delayed_used"],
                "n_conflicts_seen": assim.diagnostics["n_conflicts_seen"],
                "n_detected_wind_shifts": assim.weather.diagnostics["n_detected_shifts"],
                "detected_wind_shifts": assim.weather.detected_shifts,
                "cutoff_wind_speed_ms": assim.weather.diagnostics["cutoff_wind_speed_ms"],
                "cutoff_wind_from_deg": assim.weather.diagnostics["cutoff_wind_from_deg"],
                "expected_burning_cells": fc.diagnostics["expected_burning_cells"],
                "expected_affected_cells": fc.diagnostics["expected_affected_cells"],
                "expected_new3_cells": fc.diagnostics["expected_new3_cells"],
                "expected_new6_cells": fc.diagnostics["expected_new6_cells"],
            }
            print(
                f"  {key:14s}: burn={fc.diagnostics['expected_burning_cells']:6.1f} "
                f"aff={fc.diagnostics['expected_affected_cells']:7.1f} "
                f"new3={fc.diagnostics['expected_new3_cells']:6.1f} "
                f"new6={fc.diagnostics['expected_new6_cells']:6.1f} "
                f"shifts={assim.weather.diagnostics['n_detected_shifts']} "
                f"wind={assim.weather.diagnostics['cutoff_wind_speed_ms']:.1f}m/s@{assim.weather.diagnostics['cutoff_wind_from_deg']:.0f}deg "
                f"({dt:.2f}s)",
                flush=True,
            )
            if scen in BLIND_SCENARIOS:
                scen_frames.append(
                    pd.DataFrame(
                        {
                            "scenario_id": scen,
                            "cutoff_step": ck,
                            "cell_id": cell_ids,
                            "burning_now": np.round(fc.burning_now.ravel(), 8),
                            "affected_now": np.round(fc.affected_now.ravel(), 8),
                            "new_affected_3": np.round(fc.new_affected_3.ravel(), 8),
                            "new_affected_6": np.round(fc.new_affected_6.ravel(), 8),
                        }
                    )
                )
        if scen in BLIND_SCENARIOS:
            df_s = pd.concat(scen_frames, ignore_index=True)
            df_s.to_csv(OUTPUTS_DIR / f"{scen}_predictions.csv", index=False)
            frames_by_scenario[scen] = scen_frames

    # Combined blind submission CSV — enforce invariants post-rounding too!
    sub = pd.concat(
        [pd.concat(frames_by_scenario["BLIND01"], ignore_index=True), pd.concat(frames_by_scenario["BLIND02"], ignore_index=True)],
        ignore_index=True,
    )
    # Re-enforce exact invariants after decimal rounding so floating-point epsilon never triggers violations.
    b = sub["burning_now"].to_numpy(dtype=np.float64)
    a = np.maximum(sub["affected_now"].to_numpy(dtype=np.float64), b)
    n3 = np.clip(sub["new_affected_3"].to_numpy(dtype=np.float64), 0.0, 1.0 - a)
    n6 = np.clip(np.maximum(sub["new_affected_6"].to_numpy(dtype=np.float64), n3), 0.0, 1.0 - a)
    sub["burning_now"] = b
    sub["affected_now"] = a
    sub["new_affected_3"] = n3
    sub["new_affected_6"] = n6
    sub_path = OUTPUTS_DIR / "blackout_submission.csv"
    sub.to_csv(sub_path, index=False)

    # Also rewrite per-scenario files from the exact validated rows of sub.
    for scen in BLIND_SCENARIOS:
        sub[sub["scenario_id"] == scen].to_csv(OUTPUTS_DIR / f"{scen}_predictions.csv", index=False)

    validation = _validate_submission(sub, terrain.burnable.ravel())
    assert validation["all_passed"], f"Submission validation failed: {validation}"

    np.savez_compressed(ARTIFACTS_DIR / "blind_maps_cache.npz", **blind_npz)
    np.savez_compressed(ARTIFACTS_DIR / "cal01_maps_cache.npz", **cal_npz)

    (OUTPUTS_DIR / "inference_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    (OUTPUTS_DIR / "submission_validation.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")

    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "total_wall_s": perf_counter() - t_start,
        "frozen_config": cfg,
        "model_hashes": {
            "transition_model.pkl": _sha256(Path(cfg["transition_model_path"])),
            "sensor_model.pkl": _sha256(Path(cfg["sensor_model_path"])),
        },
        "output_hashes": {
            "BLIND01_predictions.csv": _sha256(OUTPUTS_DIR / "BLIND01_predictions.csv"),
            "BLIND02_predictions.csv": _sha256(OUTPUTS_DIR / "BLIND02_predictions.csv"),
            "blackout_submission.csv": _sha256(sub_path),
            "inference_config.json": _sha256(OUTPUTS_DIR / "inference_config.json"),
        },
        "submission_validation": validation,
        "timings_s": timings,
        "checkpoint_summaries": checkpoint_summaries,
        "blind_tuning_performed": False,
        "temporal_guard": "scenario_id == s AND event_step <= cutoff_step AND available_step <= cutoff_step",
    }
    (REPORTS_DIR / "BLIND_INFERENCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nALL BLIND PREDICTIONS GENERATED & VALIDATED ({len(sub)} rows, sha256={manifest['output_hashes']['blackout_submission.csv'][:16]}...)")


if __name__ == "__main__":
    main()
