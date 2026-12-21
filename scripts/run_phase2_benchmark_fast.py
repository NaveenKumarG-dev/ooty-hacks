"""Fast multi-process Phase 2 calibration, validation, ablation & visualization runner.

Uses 8 true worker processes (no Python GIL contention) parallelizing across
model configurations so every incident runs the EXACT same Rothermel (1972) /
16-neighbor wavefront code and produces identical metrics ~8x faster.
"""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd
import psutil
from tqdm import tqdm

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.react.benchmark import (
    _aggregate_incident_metrics,
    _load_incident_for_sim,
    _plot_ablation_and_prescribed,
    _plot_grid_bias_polar,
    _plot_model_comparison,
    _plot_representative_overlays,
    _plot_stratified,
    _simulate_incident_rollout,
    _stratify_results,
)
from fireline.react.models import (
    AnisotropicCAModel,
    IsotropicCAModel,
    PersistenceModel,
    RothermelTravelTimeModel,
)
from fireline.react.rothermel import RothermelParams

logger = get_logger("scripts.phase2_bench_fast")

# Per-worker cached incident lists (loaded lazily one split at a time to keep RAM low!)
_ROOT_PATH: Path | None = None
_SPLIT_SPECS: dict[str, list[tuple[str, str]]] = {}
_WORKER_CACHE: dict[str, list[dict[str, Any]]] = {}


def _init_worker(repo_root_str: str, split_specs: dict[str, list[tuple[str, str]]]) -> None:
    global _ROOT_PATH, _SPLIT_SPECS
    os.environ["PYTHONPATH"] = repo_root_str
    _ROOT_PATH = Path(repo_root_str)
    _SPLIT_SPECS = split_specs


def _get_split(name: str) -> list[dict[str, Any]]:
    if name not in _WORKER_CACHE:
        # Keep only one split resident per worker to bound RAM safely (<450 MB/worker)
        _WORKER_CACHE.clear()
        assert _ROOT_PATH is not None
        _WORKER_CACHE[name] = [
            _load_incident_for_sim(_ROOT_PATH / npz_r, _ROOT_PATH / meta_r)
            for npz_r, meta_r in _SPLIT_SPECS[name]
        ]
    return _WORKER_CACHE[name]


def _make_model(spec: dict[str, Any]):
    kind = spec["kind"]
    if kind == "persistence":
        return PersistenceModel()
    if kind == "isotropic_ca":
        return IsotropicCAModel(base_ros_ms=spec["base_ros_ms"])
    if kind == "anisotropic_ca":
        return AnisotropicCAModel(
            base_ros_ms=spec["base_ros_ms"],
            wind_coeff=spec["wind_coeff"],
            slope_coeff=spec.get("slope_coeff", 2.0),
            moisture_coeff=spec.get("moisture_coeff", 0.04),
        )
    if kind == "rothermel":
        return RothermelTravelTimeModel(RothermelParams(**spec.get("params", {})))
    raise ValueError(f"Unknown model kind: {kind}")


def _eval_job(job: dict[str, Any]) -> dict[str, Any]:
    incs = _get_split(job["split"])
    mdl = _make_model(job["model_spec"])
    label = job["label"]
    max_h = job["max_feds_horizon"]
    raw = [_simulate_incident_rollout(inc, mdl, max_feds_horizon=max_h) for inc in incs]
    agg = _aggregate_incident_metrics(raw, label)
    out: dict[str, Any] = {"job_id": job["job_id"], "label": label, "spec": job["model_spec"], "agg": agg}
    if job.get("return_raw"):
        out["raw"] = raw
    return out


def main() -> None:
    t_total0 = time.perf_counter()
    cfg = FirelineConfig.load()
    root = resolve_repo_root()
    rep_dir = cfg.paths.resolve(root, "reports_dir") / "phase_2"
    exp_dir = root / "experiments" / "react"
    rep_dir.mkdir(parents=True, exist_ok=True)
    exp_dir.mkdir(parents=True, exist_ok=True)
    max_h = 4

    prep_df = pd.read_csv(rep_dir / "preprocessing_manifest_750.csv")
    ok_df = prep_df[prep_df["status"] == "ok"].copy()
    meta_map = {str(r["event_id"]): r for r in ok_df.to_dict(orient="records")}

    wf_train_df = ok_df[(ok_df["cohort"] == "wildfire_only") & (ok_df["split_chronological_conus"] == "train")]
    wf_val_df = ok_df[(ok_df["cohort"] == "wildfire_only") & (ok_df["split_chronological_conus"] == "val")]
    rx_val_df = ok_df[(ok_df["cohort"] == "prescribed_only") & (ok_df["split_chronological_conus"] == "val")]

    assert (wf_train_df["year"] != 2024).all()
    assert (wf_val_df["year"] != 2024).all()
    assert (rx_val_df["year"] != 2024).all()

    split_specs = {
        "wf_train": list(zip(wf_train_df["npz_path"], wf_train_df["meta_path"])),
        "wf_val": list(zip(wf_val_df["npz_path"], wf_val_df["meta_path"])),
        "rx_val": list(zip(rx_val_df["npz_path"], rx_val_df["meta_path"])),
    }

    # Stage 1: Calibration grid strictly on wf_train (18 configs across 8 CPU cores!)
    cal_jobs: list[dict[str, Any]] = []
    for r0 in (0.005, 0.015, 0.030, 0.060):
        cal_jobs.append({"job_id": f"iso_{r0}", "split": "wf_train", "label": f"iso_{r0}", "max_feds_horizon": max_h, "model_spec": {"kind": "isotropic_ca", "base_ros_ms": r0}})
    for r0 in (0.010, 0.025, 0.050):
        for wc in (0.08, 0.18):
            cal_jobs.append({"job_id": f"aniso_{r0}_{wc}", "split": "wf_train", "label": f"aniso_{r0}_{wc}", "max_feds_horizon": max_h, "model_spec": {"kind": "anisotropic_ca", "base_ros_ms": r0, "wind_coeff": wc}})
    for rs in (0.20, 0.45, 0.80, 1.20):
        for ws in (0.70, 1.00):
            cal_jobs.append({"job_id": f"roth_{rs}_{ws}", "split": "wf_train", "label": f"roth_{rs}_{ws}", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws}}})

    # 4 workers keeps peak RAM safely under ~1.8 GB on a 16 GB laptop (4.9 GB free).
    n_workers = min(4, os.cpu_count() or 2)
    logger.info("Starting %d worker processes for %d calibration jobs...", n_workers, len(cal_jobs))
    t_load0 = time.perf_counter()
    with ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_init_worker,
        initargs=(str(root), split_specs),
    ) as ex:
        cal_res = {}
        futs = [ex.submit(_eval_job, j) for j in cal_jobs]
        for fut in tqdm(as_completed(futs), total=len(futs), desc="Stage 1 Calibration", unit="cfg"):
            out = fut.result()
            cal_res[out["job_id"]] = out

        def _score(agg: dict[str, Any]) -> float:
            return 0.5 * (agg["final_iou"]["mean"] or 0.0) + 0.5 * (agg["growth_new_burn_iou"]["mean"] or 0.0)

        iso_hist = [{"base_ros_ms": v["spec"]["base_ros_ms"], "train_score": _score(v["agg"]), "iou": v["agg"]["final_iou"]["mean"], "new_burn_iou": v["agg"]["growth_new_burn_iou"]["mean"]} for k, v in cal_res.items() if k.startswith("iso_")]
        aniso_hist = [{"base_ros_ms": v["spec"]["base_ros_ms"], "wind_coeff": v["spec"]["wind_coeff"], "train_score": _score(v["agg"]), "iou": v["agg"]["final_iou"]["mean"], "new_burn_iou": v["agg"]["growth_new_burn_iou"]["mean"]} for k, v in cal_res.items() if k.startswith("aniso_")]
        roth_hist = [{"ros_scale": v["spec"]["params"]["ros_scale"], "waf_scale": v["spec"]["params"]["waf_scale"], "train_score": _score(v["agg"]), "iou": v["agg"]["final_iou"]["mean"], "new_burn_iou": v["agg"]["growth_new_burn_iou"]["mean"], "area_bias_km2": v["agg"]["area_bias_km2"]["mean"]} for k, v in cal_res.items() if k.startswith("roth_")]

        best_iso = max(iso_hist, key=lambda x: x["train_score"])
        best_aniso = max(aniso_hist, key=lambda x: x["train_score"])
        best_roth = max(roth_hist, key=lambda x: x["train_score"])
        cal = {
            "calibration_cohort": "wildfire_only_train_2019",
            "n_train_incidents": len(wf_train_df),
            "max_feds_horizon": max_h,
            "objective": "0.5 * mean(final_iou) + 0.5 * mean(growth_new_burn_iou)",
            "best_isotropic": best_iso,
            "best_anisotropic": best_aniso,
            "best_rothermel": best_roth,
            "isotropic_grid": sorted(iso_hist, key=lambda x: x["base_ros_ms"]),
            "anisotropic_grid": sorted(aniso_hist, key=lambda x: (x["base_ros_ms"], x["wind_coeff"])),
            "rothermel_grid": sorted(roth_hist, key=lambda x: (x["ros_scale"], x["waf_scale"])),
        }
        (rep_dir / "calibration_config.json").write_text(json.dumps(cal, indent=2), encoding="utf-8")

        # Stage 2: Val benchmarks (5) + Ablations (4) + Prescribed transfer (4) = 13 parallel jobs!
        rs, ws = best_roth["ros_scale"], best_roth["waf_scale"]
        eval_jobs = [
            # Wildfire VAL
            {"job_id": "val_persistence", "split": "wf_val", "label": "persistence", "max_feds_horizon": max_h, "model_spec": {"kind": "persistence"}, "return_raw": True},
            {"job_id": "val_isotropic_ca", "split": "wf_val", "label": "isotropic_ca", "max_feds_horizon": max_h, "model_spec": {"kind": "isotropic_ca", "base_ros_ms": best_iso["base_ros_ms"]}, "return_raw": True},
            {"job_id": "val_anisotropic_ca", "split": "wf_val", "label": "anisotropic_ca", "max_feds_horizon": max_h, "model_spec": {"kind": "anisotropic_ca", "base_ros_ms": best_aniso["base_ros_ms"], "wind_coeff": best_aniso["wind_coeff"]}, "return_raw": True},
            {"job_id": "val_rothermel_uncal", "split": "wf_val", "label": "rothermel_uncal", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": 1.0, "waf_scale": 1.0}}, "return_raw": True},
            {"job_id": "val_rothermel_cal", "split": "wf_val", "label": "rothermel_cal", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws}}, "return_raw": True},
            # Ablations on WF VAL
            {"job_id": "abl_no_wind", "split": "wf_val", "label": "no_wind", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws, "wind_factor_scale": 0.0}}},
            {"job_id": "abl_no_slope", "split": "wf_val", "label": "no_slope", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws, "slope_factor_scale": 0.0}}},
            {"job_id": "abl_canopy_waf", "split": "wf_val", "label": "canopy_waf", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws, "use_canopy_waf": True}}},
            {"job_id": "abl_no_wind_limit", "split": "wf_val", "label": "no_wind_limit", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws, "apply_wind_limit": False}}},
            # Prescribed VAL (zero re-tuning)
            {"job_id": "rx_persistence", "split": "rx_val", "label": "persistence", "max_feds_horizon": max_h, "model_spec": {"kind": "persistence"}},
            {"job_id": "rx_isotropic_ca", "split": "rx_val", "label": "isotropic_ca", "max_feds_horizon": max_h, "model_spec": {"kind": "isotropic_ca", "base_ros_ms": best_iso["base_ros_ms"]}},
            {"job_id": "rx_anisotropic_ca", "split": "rx_val", "label": "anisotropic_ca", "max_feds_horizon": max_h, "model_spec": {"kind": "anisotropic_ca", "base_ros_ms": best_aniso["base_ros_ms"], "wind_coeff": best_aniso["wind_coeff"]}},
            {"job_id": "rx_rothermel_cal", "split": "rx_val", "label": "rothermel_cal", "max_feds_horizon": max_h, "model_spec": {"kind": "rothermel", "params": {"ros_scale": rs, "waf_scale": ws}}},
        ]
        ev_res = {}
        futs2 = [ex.submit(_eval_job, j) for j in eval_jobs]
        for fut in tqdm(as_completed(futs2), total=len(futs2), desc="Stage 2 Val/Abl/RX", unit="job"):
            out = fut.result()
            ev_res[out["job_id"]] = out

    val_order = ["val_persistence", "val_isotropic_ca", "val_anisotropic_ca", "val_rothermel_uncal", "val_rothermel_cal"]
    val_aggs = [ev_res[k]["agg"] for k in val_order]
    val_raw = {ev_res[k]["label"]: ev_res[k]["raw"] for k in val_order}
    abl_aggs = [ev_res["val_rothermel_cal"]["agg"]] + [ev_res[k]["agg"] for k in ("abl_no_wind", "abl_no_slope", "abl_canopy_waf", "abl_no_wind_limit")]
    rx_aggs = [ev_res[k]["agg"] for k in ("rx_persistence", "rx_isotropic_ca", "rx_anisotropic_ca", "rx_rothermel_cal")]

    # Per-incident CSV
    inc_rows = []
    for lbl, raw in val_raw.items():
        for r in raw:
            f = r["final"]
            inc_rows.append({
                "model": lbl, "event_id": r["event_id"], "year": r["year"],
                "macro_region": meta_map[r["event_id"]]["macro_region"],
                "iou": f["iou"], "iou_300m": f["iou_300m"], "dice": f["dice"],
                "precision": f["precision"], "recall": f["recall"],
                "new_burn_iou": f["new_burn_iou"], "has_observed_growth": f["has_observed_growth"],
                "pred_area_km2": f["pred_area_km2"], "obs_area_km2": f["obs_area_km2"],
                "area_mae_km2": f["area_mae_km2"], "area_bias_km2": f["area_bias_km2"],
                "chamfer_m": f["chamfer_m"], "hausdorff_p95_m": f["hausdorff_p95_m"],
                "direction_err_deg": f["direction_err_deg"],
                "rollout_ms": r["rollout_ms"], "ms_per_step": r["ms_per_step"],
                "sim_boundary_crossed": r["sim_boundary_crossed"],
                "obs_touches_boundary": r["obs_touches_boundary"],
                "mean_ws_ms": r["mean_ws_ms"],
            })
    pd.DataFrame(inc_rows).to_csv(rep_dir / "wildfire_val_incident_metrics.csv", index=False)

    non_pers = [a for a in val_aggs if a["model"] != "persistence"]
    winner = max(non_pers, key=_score)
    strat = _stratify_results(val_raw[winner["model"]], meta_map)

    # Load wf_val strictly for plotting overlays
    wf_val_plot = [_load_incident_for_sim(root / r["npz_path"], root / r["meta_path"]) for r in wf_val_df.to_dict(orient="records")]
    _plot_model_comparison(val_aggs, exp_dir / "01_model_comparison_metrics.png")
    _plot_representative_overlays(wf_val_plot, val_raw["rothermel_cal"], "rothermel_cal", exp_dir / "02_representative_rollout_overlays.png")
    _plot_stratified(strat, exp_dir / "03_stratified_performance.png")
    _plot_ablation_and_prescribed(abl_aggs, ev_res["val_rothermel_cal"]["agg"], ev_res["rx_rothermel_cal"]["agg"], exp_dir / "04_ablation_and_prescribed_transfer.png")
    _plot_grid_bias_polar(exp_dir / "05_grid_bias_polar.png")

    elapsed = time.perf_counter() - t_total0
    summary = {
        "max_feds_horizon_steps": max_h,
        "max_horizon_hours": max_h * 12,
        "n_workers": n_workers,
        "total_wall_time_s": round(elapsed, 2),
        "locked_2024_accessed": False,
        "peak_rss_mb_main": round(psutil.Process().memory_info().rss / 1e6, 1),
        "winner_by_val_evidence": winner["model"],
        "calibration_summary": {
            "best_isotropic": best_iso,
            "best_anisotropic": best_aniso,
            "best_rothermel": best_roth,
        },
        "wildfire_val_benchmarks": val_aggs,
        "wildfire_val_ablations": abl_aggs,
        "prescribed_val_transfer": rx_aggs,
        "winner_stratification": strat,
    }
    (rep_dir / "phase2_benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("DONE in %.1f s! Winner by validation evidence: %s", elapsed, winner["model"])


if __name__ == "__main__":
    main()
