"""Scientific calibration, benchmarking, ablation, and visual diagnostics for Phase 2.

Strict experimental integrity:
- Calibration uses ONLY `wildfire_only` `train` (`174` incidents).
- Model selection, ablations, and stratifications use `wildfire_only` `val` (`178` incidents).
- Locked `2024` test (`104` wildfire + `99` prescribed) is **explicitly blocked** by assertion.
- Prescribed fires (`110` train + `85` val) are evaluated **separately** with zero re-tuning.
- Compares simulated 10-minute rollouts strictly against native 12-hour FEDS observations
  (zero fabricated 10-minute ground truth).
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psutil
from tqdm import tqdm

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.compact_storage import load_compact_sample
from fireline.evaluation.metrics import bootstrap_ci_mean, evaluate_prediction
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
from fireline.react.models import (
    AnisotropicCAModel,
    BasePropagationModel,
    IsotropicCAModel,
    PersistenceModel,
    RothermelTravelTimeModel,
)
from fireline.react.rothermel import RothermelParams

logger = get_logger(__name__)

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 8.5,
    }
)


def _load_incident_for_sim(
    npz_path: Path, meta_path: Path
) -> dict[str, Any]:
    """Load cropped compact_v1 sample, resample weather on-demand, and extract causal series."""
    import re
    if not re.fullmatch(r"pyrostack_[A-Z]{2}\d+(?:2019|2023)\d{4}_g64x64_100m", npz_path.stem) or meta_path != npz_path.with_suffix(".json"):
        raise RuntimeError("Expected a development split compact pair")
    # Truncate weather arrays strictly to max_feds_horizon * 12h + margin before resampling!
    max_wx_hours = 72
    meta_raw = json.loads(meta_path.read_text(encoding="utf-8"))
    if int(meta_raw["year"]) not in (2019, 2023) or meta_raw["incident_id"] != npz_path.stem.split("_")[1]:
        raise RuntimeError("Unexpected incident identity")
    f_ts_tmp = pd.to_datetime(meta_raw["fire_timestamps_utc"], utc=True)
    w_ts_tmp = pd.to_datetime(meta_raw["weather_timestamps_utc"], utc=True)
    if len(f_ts_tmp) > 1:
        end_needed = f_ts_tmp[min(len(f_ts_tmp) - 1, 4)] + pd.Timedelta(hours=2)
        max_wx_hours = int(max(24, (w_ts_tmp <= end_needed).sum()))

    loaded = load_compact_sample(npz_path, meta_path, resample_weather=False)
    meta = loaded["metadata"]
    arrs = loaded["arrays"]
    if int(meta["year"]) == 2024:
        raise RuntimeError(
            f"LOCKED TEST VIOLATION: attempted to load 2024 incident {meta['incident_id']} "
            "during Phase 2 calibration/benchmarking!"
        )
    # Resample only needed causal weather hours (10x faster load)
    from fireline.data.compact_storage import resample_compact_weather_to_grid
    sp = meta["spatial"]
    hr_d, hr_m = resample_compact_weather_to_grid(
        arrs["hr_weather_data"][:max_wx_hours], arrs["hr_weather_valid_mask"][:max_wx_hours],
        meta["hr_weather_channels"], meta["hr_weather_grid"],
        sp["crs"], tuple(sp["transform"]), sp["height"], sp["width"],
    )
    arrs["weather_data_resampled"] = hr_d
    arrs["weather_valid_mask_resampled"] = hr_m
    arrs["weather_channels_resampled"] = meta["hr_weather_channels"]
    meta["weather_timestamps_utc"] = meta["weather_timestamps_utc"][:max_wx_hours]

    sc_names = meta["static_channels"]
    fc_names = meta["fire_channels"]
    wc_names = arrs["weather_channels_resampled"]
    s_data = arrs["static_data"]
    f_data = arrs["fire_data"]
    f_mask = arrs["fire_valid_mask"]
    w_data = arrs["weather_data_resampled"]
    w_mask = arrs["weather_valid_mask_resampled"]

    def _s_ch(name: str, default: float = 0.0) -> np.ndarray:
        if name in sc_names:
            return np.nan_to_num(s_data[sc_names.index(name)], nan=default).astype(np.float32)
        return np.full((64, 64), default, dtype=np.float32)

    # Keep aspect NaN on flat terrain so upslope vector is cleanly zeroed
    asp = (
        s_data[sc_names.index("aspect_deg")].astype(np.float32)
        if "aspect_deg" in sc_names
        else np.full((64, 64), np.nan, dtype=np.float32)
    )
    f40 = _s_ch("fuel_model_40", default=99.0)
    cc = _s_ch("canopy_cover_pct", default=0.0) if "canopy_cover_pct" in sc_names else None
    fi = fc_names.index("fire_area")
    farea = (f_data[:, fi] > 0) & f_mask[:, fi]
    eval_valid = f_mask[:, fi]
    op_mask = arrs["operational_domain_mask"].astype(bool)

    fire_ts = pd.to_datetime(meta["fire_timestamps_utc"], utc=True)
    wx_ts = pd.to_datetime(meta["weather_timestamps_utc"], utc=True)

    # Pre-index causal hourly weather channels
    def _w_ch(name: str, default: float) -> np.ndarray:
        if name in wc_names:
            ci = wc_names.index(name)
            arr = w_data[:, ci].copy()
            vm = w_mask[:, ci]
            arr[~vm] = default
            return arr.astype(np.float32)
        return np.full((len(wx_ts), 64, 64), default, dtype=np.float32)

    wx_stack = {
        "ws": _w_ch("wind_speed_ms", 0.0),
        "wd": _w_ch("wind_dir_from_deg" if "wind_dir_from_deg" in wc_names else "wind_dir_deg", 0.0),
        "m1": _w_ch("dead_fm_1h_pct", 10.0),
        "m10": _w_ch("dead_fm_10h_pct", 12.0),
        "m100": _w_ch("dead_fm_100h_pct", 14.0),
        "lh": _w_ch("live_herb_fm_pct", 100.0),
        "lw": _w_ch("live_woody_fm_pct", 100.0),
    }

    # True north projected onto a north-up tile. LANDFIRE aspect is assumed grid-relative.
    rotation = grid_north_offset(sp["bounds"], sp["crs"])
    raw_wd = wx_stack["wd"]
    wx_stack["wd"] = (wx_stack["wd"] + rotation) % 360

    scenario = SimulationScenario(
        elevation_m=_s_ch("elevation_m", 0.0),
        slope_deg=_s_ch("slope_deg", 0.0),
        aspect_deg=asp,
        fuel_code_40=f40,
        initial_fire_mask=farea[0].copy(),
        operational_valid_mask=op_mask,
        canopy_cover_pct=cc,
    )
    return {
        "event_id": str(meta["incident_id"]),
        "year": int(meta["year"]),
        "region": str(meta.get("region", "CONUS")),
        "scenario": scenario,
        "raw_wd": raw_wd,
        "north_rotation_deg": rotation,
        "farea": farea,
        "eval_valid": eval_valid,
        "fire_ts": fire_ts,
        "wx_ts": wx_ts,
        "wx_stack": wx_stack,
        "domain_integrity": meta.get("domain_integrity"),
    }


def grid_north_offset(bounds, crs):
    """Grid azimuth of true north, in degrees clockwise from the projected y axis."""
    from pyproj import Transformer
    left, bottom, right, top = bounds
    x, y = (left + right) / 2, (bottom + top) / 2
    tr = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    lon, lat = tr.transform(x, y)
    nx, ny = tr.transform(lon, lat + 0.001, direction="INVERSE")
    return math.degrees(math.atan2(nx - x, ny - y))


def weather_index(times: pd.DatetimeIndex, current: pd.Timestamp) -> int:
    """Compare timezone-aware timestamps, regardless of storage resolution."""
    idx = int(times.searchsorted(current, side="right")) - 1
    if idx < 0:
        raise ValueError("No weather available at issue time")
    return idx


def _simulate_incident_rollout(
    inc: dict[str, Any],
    model: BasePropagationModel,
    max_feds_horizon: int = 4,
) -> dict[str, Any]:
    """Run causal 10-min simulation from `farea[0]` through `min(T_f-1, max_feds_horizon)` FEDS steps."""
    t0 = time.perf_counter()
    env = WildfireSimEnv(inc["scenario"], model=model)
    fire_ts = inc["fire_ts"]
    wx_ts = inc["wx_ts"]
    wx_stack = inc["wx_stack"]
    t_init = fire_ts[0]
    n_target = min(len(fire_ts) - 1, max_feds_horizon)

    step_results: list[dict[str, Any]] = []
    pred_masks: list[np.ndarray] = []
    n_sim_steps = 0

    for k in range(1, n_target + 1):
        target_min = float((fire_ts[k] - t_init).total_seconds() / 60.0)
        if target_min <= env.time_min or not math.isclose(
            target_min % env.scenario.time_step_min, 0, abs_tol=1e-8
        ):
            raise ValueError("FEDS target must be increasing and on a simulation tick")
        last_idx = -1
        cur_wx: WeatherState | None = None
        while env.time_min + 1e-6 < target_min:
            # Causal weather lookup: latest observation timestamp <= current simulation time
            cur_ts = t_init + pd.Timedelta(minutes=env.time_min)
            idx = weather_index(wx_ts, cur_ts)
            if idx != last_idx or cur_wx is None:
                last_idx = idx
                cur_wx = WeatherState(
                    wind_speed_ms=wx_stack["ws"][idx],
                    wind_dir_from_deg=wx_stack["wd"][idx],
                    dead_fm_1h_pct=wx_stack["m1"][idx],
                    dead_fm_10h_pct=wx_stack["m10"][idx],
                    dead_fm_100h_pct=wx_stack["m100"][idx],
                    live_herb_fm_pct=wx_stack["lh"][idx],
                    live_woody_fm_pct=wx_stack["lw"][idx],
                )
            env.step(cur_wx)
            n_sim_steps += 1

        pred_m = env.burned_or_burning_mask
        obs_m = inc["farea"][k]
        ev = inc["eval_valid"][k]
        met = evaluate_prediction(inc["farea"][0], pred_m, obs_m, valid_mask=ev, res_m=100.0)
        met["horizon_feds_step"] = k
        met["horizon_hours"] = round(target_min / 60.0, 2)
        step_results.append(met)
        pred_masks.append(pred_m.copy())

    rollout_ms = (time.perf_counter() - t0) * 1000.0
    final_m = step_results[-1]
    mean_ws = float(np.mean(wx_stack["ws"][weather_index(wx_ts, t_init):idx + 1]))
    return {
        "event_id": inc["event_id"],
        "year": inc["year"],
        "n_sim_steps": n_sim_steps,
        "rollout_ms": rollout_ms,
        "ms_per_step": rollout_ms / max(1, n_sim_steps),
        "sim_boundary_crossed": env.boundary_crossed,
        "obs_touches_boundary": bool(
            (inc["domain_integrity"] or {}).get("touches_domain_boundary", False)
        ),
        "mean_ws_ms": mean_ws,
        "final": final_m,
        "step_results": step_results,
        "pred_masks": pred_masks,
    }


def _aggregate_incident_metrics(results: list[dict[str, Any]], label: str) -> dict[str, Any]:
    finals = [r["final"] for r in results]
    all_steps = [s for r in results for s in r["step_results"]]
    growth_finals = [f for f in finals if f["has_observed_growth"]]
    nogrowth_finals = [f for f in finals if not f["has_observed_growth"]]

    return {
        "model": label,
        "n_incidents": len(results),
        "n_obs_steps": len(all_steps),
        "n_growth_incidents": len(growth_finals),
        "n_nogrowth_incidents": len(nogrowth_finals),
        "final_iou": bootstrap_ci_mean([f["iou"] for f in finals]),
        "final_iou_300m": bootstrap_ci_mean([f["iou_300m"] for f in finals]),
        "final_dice": bootstrap_ci_mean([f["dice"] for f in finals]),
        "final_precision": bootstrap_ci_mean([f["precision"] for f in finals]),
        "final_recall": bootstrap_ci_mean([f["recall"] for f in finals]),
        "growth_new_burn_iou": bootstrap_ci_mean([f["new_burn_iou"] for f in growth_finals]),
        "growth_new_burn_dice": bootstrap_ci_mean([f["new_burn_dice"] for f in growth_finals]),
        "area_mae_km2": bootstrap_ci_mean([f["area_mae_km2"] for f in finals]),
        "area_bias_km2": bootstrap_ci_mean([f["area_bias_km2"] for f in finals]),
        "chamfer_m": bootstrap_ci_mean([f["chamfer_m"] for f in finals]),
        "hausdorff_p95_m": bootstrap_ci_mean([f["hausdorff_p95_m"] for f in finals]),
        "direction_err_deg": bootstrap_ci_mean([f["direction_err_deg"] for f in finals]),
        "step1_12h_iou": bootstrap_ci_mean([r["step_results"][0]["iou"] for r in results]),
        "step1_12h_new_burn_iou": bootstrap_ci_mean(
            [r["step_results"][0]["new_burn_iou"] for r in results if r["step_results"][0]["has_observed_growth"]]
        ),
        "mean_rollout_ms": float(np.mean([r["rollout_ms"] for r in results])) if results else 0.0,
        "mean_ms_per_step": float(np.mean([r["ms_per_step"] for r in results])) if results else 0.0,
        "sim_boundary_crossed_pct": float(
            np.mean([r["sim_boundary_crossed"] for r in results]) * 100.0
        ) if results else 0.0,
    }


def _evaluate_model_set(
    incidents: list[dict[str, Any]],
    model: BasePropagationModel,
    label: str,
    max_feds_horizon: int = 4,
    show_progress: bool = False,
    max_workers: int = 8,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    import copy
    from concurrent.futures import ThreadPoolExecutor

    def _run_one(inc: dict[str, Any]) -> dict[str, Any]:
        # Clone stateless/cache-bearing model per thread so caches never collide
        m_local = copy.copy(model)
        if hasattr(m_local, "clear_cache"):
            m_local.clear_cache()
        return _simulate_incident_rollout(inc, m_local, max_feds_horizon=max_feds_horizon)

    if max_workers <= 1 or len(incidents) <= 4:
        it = tqdm(incidents, desc=label, unit="inc") if show_progress else incidents
        res = [_run_one(inc) for inc in it]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            it = ex.map(_run_one, incidents)
            if show_progress:
                it = tqdm(it, total=len(incidents), desc=label, unit="inc")
            res = list(it)
    return _aggregate_incident_metrics(res, label), res


def _calibrate_models(
    train_incs: list[dict[str, Any]], max_feds_horizon: int = 4
) -> dict[str, Any]:
    """Grid-calibrate compact physically interpretable parameters ONLY on wildfire train (174)."""
    logger.info("Calibrating candidate engines on %d wildfire-only train incidents...", len(train_incs))
    # Subsample deterministically for coarse sweep? No — 174 fast incidents takes only ~2-3s per config!
    # 1. Isotropic CA: base_ros_ms
    iso_grid = [0.005, 0.015, 0.030, 0.060]
    iso_hist = []
    for r0 in tqdm(iso_grid, desc="Calibrate isotropic", unit="cfg"):
        agg, _ = _evaluate_model_set(train_incs, IsotropicCAModel(base_ros_ms=r0), f"iso_{r0}", max_feds_horizon)
        score = 0.5 * (agg["final_iou"]["mean"] or 0.0) + 0.5 * (agg["growth_new_burn_iou"]["mean"] or 0.0)
        iso_hist.append({"base_ros_ms": r0, "train_score": score, "iou": agg["final_iou"]["mean"], "new_burn_iou": agg["growth_new_burn_iou"]["mean"]})
    best_iso = max(iso_hist, key=lambda x: x["train_score"])

    # 2. Anisotropic CA: base_ros_ms x wind_coeff (keep slope/moisture interpretable)
    aniso_hist = []
    aniso_cfgs = [(r0, wc) for r0 in (0.010, 0.025, 0.050) for wc in (0.08, 0.18)]
    for r0, wc in tqdm(aniso_cfgs, desc="Calibrate anisotropic", unit="cfg"):
        m = AnisotropicCAModel(base_ros_ms=r0, wind_coeff=wc, slope_coeff=2.0, moisture_coeff=0.04)
        agg, _ = _evaluate_model_set(train_incs, m, f"aniso_{r0}_{wc}", max_feds_horizon)
        score = 0.5 * (agg["final_iou"]["mean"] or 0.0) + 0.5 * (agg["growth_new_burn_iou"]["mean"] or 0.0)
        aniso_hist.append({"base_ros_ms": r0, "wind_coeff": wc, "train_score": score, "iou": agg["final_iou"]["mean"], "new_burn_iou": agg["growth_new_burn_iou"]["mean"]})
    best_aniso = max(aniso_hist, key=lambda x: x["train_score"])

    # 3. Rothermel (1972): ros_scale x waf_scale (keeps textbook physics structure intact)
    roth_hist = []
    roth_cfgs = [(rs, ws) for rs in (0.20, 0.45, 0.80, 1.20) for ws in (0.70, 1.00)]
    for rs, ws in tqdm(roth_cfgs, desc="Calibrate Rothermel", unit="cfg"):
        p = RothermelParams(ros_scale=rs, waf_scale=ws)
        agg, _ = _evaluate_model_set(train_incs, RothermelTravelTimeModel(p), f"roth_{rs}_{ws}", max_feds_horizon)
        score = 0.5 * (agg["final_iou"]["mean"] or 0.0) + 0.5 * (agg["growth_new_burn_iou"]["mean"] or 0.0)
        roth_hist.append({"ros_scale": rs, "waf_scale": ws, "train_score": score, "iou": agg["final_iou"]["mean"], "new_burn_iou": agg["growth_new_burn_iou"]["mean"], "area_bias_km2": agg["area_bias_km2"]["mean"]})
    best_roth = max(roth_hist, key=lambda x: x["train_score"])

    return {
        "calibration_cohort": "wildfire_only_train_2019",
        "n_train_incidents": len(train_incs),
        "max_feds_horizon": max_feds_horizon,
        "objective": "0.5 * mean(final_iou) + 0.5 * mean(growth_new_burn_iou)",
        "best_isotropic": best_iso,
        "best_anisotropic": best_aniso,
        "best_rothermel": best_roth,
        "isotropic_grid": iso_hist,
        "anisotropic_grid": aniso_hist,
        "rothermel_grid": roth_hist,
    }


def _stratify_results(
    results: list[dict[str, Any]], meta_map: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    rows = []
    for r in results:
        mm = meta_map.get(r["event_id"], {})
        f = r["final"]
        rows.append(
            {
                "event_id": r["event_id"],
                "macro_region": mm.get("macro_region", "UNK"),
                "obs_area_km2": f["obs_area_km2"],
                "mean_ws_ms": r["mean_ws_ms"],
                "obs_touches_boundary": r["obs_touches_boundary"],
                "has_growth": f["has_observed_growth"],
                "iou": f["iou"],
                "new_burn_iou": f["new_burn_iou"],
                "area_mae_km2": f["area_mae_km2"],
                "area_bias_km2": f["area_bias_km2"],
                "chamfer_m": f["chamfer_m"],
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return {}
    df["size_bin"] = pd.qcut(df["obs_area_km2"], q=3, labels=["small", "medium", "large"], duplicates="drop")
    df["wind_bin"] = pd.qcut(df["mean_ws_ms"], q=3, labels=["low_wind", "mod_wind", "high_wind"], duplicates="drop")

    def _grp(col: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, g in df.groupby(col, observed=True):
            out[str(k)] = {
                "n": int(len(g)),
                "mean_iou": float(g["iou"].mean()),
                "mean_new_burn_iou": float(g["new_burn_iou"].dropna().mean()) if g["new_burn_iou"].notna().any() else None,
                "mean_area_mae_km2": float(g["area_mae_km2"].mean()),
                "mean_area_bias_km2": float(g["area_bias_km2"].mean()),
            }
        return out

    return {
        "by_size": _grp("size_bin"),
        "by_wind": _grp("wind_bin"),
        "by_boundary_contact": _grp("obs_touches_boundary"),
        "by_growth": _grp("has_growth"),
        "by_macro_region": _grp("macro_region"),
    }


def _plot_model_comparison(aggs: list[dict[str, Any]], out_path: Path) -> None:
    labels = [a["model"] for a in aggs]
    x = np.arange(len(labels))
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))

    for ax, key, title, ylabel in [
        (axes[0], "final_iou", "Final Burned-Area IoU (val, 95% CI)", "IoU"),
        (axes[1], "growth_new_burn_iou", "Newly Burned-Area IoU (ΔF, growth only)", "ΔF IoU"),
        (axes[2], "area_mae_km2", "Burned-Area MAE (lower is better)", "km²"),
    ]:
        means = [a[key]["mean"] or 0.0 for a in aggs]
        lo = [max(0.0, (a[key]["mean"] or 0.0) - (a[key]["ci_low"] or 0.0)) for a in aggs]
        hi = [max(0.0, (a[key]["ci_high"] or 0.0) - (a[key]["mean"] or 0.0)) for a in aggs]
        colors = ["#7f7f7f", "#1f77b4", "#ff7f0e", "#9467bd", "#2ca02c"][: len(labels)]
        ax.bar(x, means, yerr=[lo, hi], capsize=4, color=colors, alpha=0.88)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=8)
        ax.set_title(title)
        ax.set_ylabel(ylabel)

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_representative_overlays(
    incs: list[dict[str, Any]],
    results: list[dict[str, Any]],
    model_name: str,
    out_path: Path,
) -> None:
    # Pick 4 growth incidents spanning small -> large & different IoUs
    cand = [(i, r) for i, r in enumerate(results) if r["final"]["has_observed_growth"]]
    cand.sort(key=lambda pair: pair[1]["final"]["obs_area_km2"])
    if not cand:
        return
    idxs = np.unique(np.linspace(0, len(cand) - 1, num=min(4, len(cand)), dtype=int))
    chosen = [cand[int(j)] for j in idxs]

    fig, axes = plt.subplots(len(chosen), 4, figsize=(13.5, 3.2 * len(chosen)), squeeze=False)
    for row_i, (inc_idx, res) in enumerate(chosen):
        inc = incs[inc_idx]
        k = len(res["pred_masks"])
        init_m = inc["farea"][0]
        obs_m = inc["farea"][k]
        pred_m = res["pred_masks"][-1]
        ev = inc["eval_valid"][k]

        axes[row_i, 0].imshow(init_m, cmap="inferno", vmin=0, vmax=1, interpolation="nearest")
        axes[row_i, 0].set_title(f"{inc['event_id'][:10]}… | Initial t0\n({int(init_m.sum())} px)", fontsize=8)

        axes[row_i, 1].imshow(obs_m, cmap="inferno", vmin=0, vmax=1, interpolation="nearest")
        axes[row_i, 1].set_title(f"Observed t+{res['final']['horizon_hours']:.0f}h\n({int(obs_m.sum())} px)", fontsize=8)

        axes[row_i, 2].imshow(pred_m, cmap="inferno", vmin=0, vmax=1, interpolation="nearest")
        axes[row_i, 2].set_title(f"Sim ({model_name})\n({int(pred_m.sum())} px)", fontsize=8)

        # RGB error overlay: TP=green, FP=red, FN=blue, TN=dark grey
        rgb = np.full((64, 64, 3), 0.12, dtype=np.float32)
        tp = pred_m & obs_m & ev
        fp = pred_m & (~obs_m) & ev
        fn = (~pred_m) & obs_m & ev
        rgb[tp] = [0.18, 0.80, 0.44]
        rgb[fp] = [0.91, 0.30, 0.24]
        rgb[fn] = [0.20, 0.60, 0.86]
        axes[row_i, 3].imshow(rgb, interpolation="nearest")
        nb = res["final"]["new_burn_iou"]
        nb_s = f"{nb:.2f}" if nb is not None else "n/a"
        axes[row_i, 3].set_title(f"Overlay (G=TP R=FP B=FN)\nIoU={res['final']['iou']:.2f} | ΔF={nb_s}", fontsize=8)

        for ax in axes[row_i]:
            ax.set_xticks([])
            ax.set_yticks([])

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_ablation_and_prescribed(
    ablation_aggs: list[dict[str, Any]],
    wf_val_agg: dict[str, Any],
    rx_val_agg: dict[str, Any],
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.3))

    labels = [a["model"] for a in ablation_aggs]
    x = np.arange(len(labels))
    ious = [a["final_iou"]["mean"] or 0.0 for a in ablation_aggs]
    df_ious = [a["growth_new_burn_iou"]["mean"] or 0.0 for a in ablation_aggs]
    w = 0.36
    axes[0].bar(x - w / 2, ious, width=w, label="Total IoU", color="#2b8cbe")
    axes[0].bar(x + w / 2, df_ious, width=w, label="ΔF New-Burn IoU", color="#f03b20")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=22, ha="right", fontsize=8)
    axes[0].set_title("Rothermel Physics Ablations (Wildfire Val)")
    axes[0].set_ylabel("IoU")
    axes[0].legend()

    # Wildfire vs Prescribed Fire transfer (zero re-tuning)
    grp_labels = ["Total IoU", "ΔF New-Burn IoU", "Dice/F1", "Precision", "Recall"]
    keys = ["final_iou", "growth_new_burn_iou", "final_dice", "final_precision", "final_recall"]
    wf_v = [wf_val_agg[k]["mean"] or 0.0 for k in keys]
    rx_v = [rx_val_agg[k]["mean"] or 0.0 for k in keys]
    xg = np.arange(len(grp_labels))
    axes[1].bar(xg - w / 2, wf_v, width=w, label=f"Wildfire val (n={wf_val_agg['n_incidents']})", color="#2ca02c")
    axes[1].bar(xg + w / 2, rx_v, width=w, label=f"Prescribed val (n={rx_val_agg['n_incidents']})", color="#9467bd")
    axes[1].set_xticks(xg)
    axes[1].set_xticklabels(grp_labels, rotation=18, ha="right", fontsize=8)
    axes[1].set_title("Transfer: Wildfire-Calibrated Model on Prescribed Fires")
    axes[1].set_ylabel("Score")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_stratified(strat: dict[str, Any], out_path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.2))
    for ax, skey, title in [
        (axes[0], "by_size", "By Observed Burned Area"),
        (axes[1], "by_wind", "By Mean Wind Speed"),
        (axes[2], "by_boundary_contact", "By Boundary Contact"),
    ]:
        g = strat.get(skey, {})
        ks = list(g.keys())
        vals = [g[k]["mean_iou"] for k in ks]
        ns = [g[k]["n"] for k in ks]
        ax.bar(np.arange(len(ks)), vals, color="#3182bd", alpha=0.88)
        ax.set_xticks(np.arange(len(ks)))
        ax.set_xticklabels([f"{k}\n(n={n})" for k, n in zip(ks, ns)], fontsize=8)
        ax.set_ylim(0, 1.0)
        ax.set_title(title)
        ax.set_ylabel("Mean Final IoU")
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_grid_bias_polar(out_path: Path) -> None:
    """Visualize flat, no-wind arrival-time contour symmetry (16-neighbor stencil)."""
    init = np.zeros((64, 64), dtype=bool)
    init[32, 32] = True
    sc = SimulationScenario(
        elevation_m=np.full((64, 64), 500.0, dtype=np.float32),
        slope_deg=np.zeros((64, 64), dtype=np.float32),
        aspect_deg=np.zeros((64, 64), dtype=np.float32),
        fuel_code_40=np.full((64, 64), 102.0, dtype=np.float32),
        initial_fire_mask=init,
    )
    wx = WeatherState(
        wind_speed_ms=np.zeros((64, 64), dtype=np.float32),
        wind_dir_from_deg=np.zeros((64, 64), dtype=np.float32),
        dead_fm_1h_pct=np.full((64, 64), 5.0, dtype=np.float32),
        dead_fm_10h_pct=np.full((64, 64), 7.0, dtype=np.float32),
        dead_fm_100h_pct=np.full((64, 64), 9.0, dtype=np.float32),
        live_herb_fm_pct=np.full((64, 64), 35.0, dtype=np.float32),
        live_woody_fm_pct=np.full((64, 64), 70.0, dtype=np.float32),
    )
    env = WildfireSimEnv(sc, RothermelTravelTimeModel(RothermelParams(ros_scale=1.0)))
    for _ in range(36):  # 6 hours
        env.step(wx)
    arr = env.arrival_time_min
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    im = axes[0].imshow(np.where(np.isfinite(arr), arr / 60.0, np.nan), cmap="viridis")
    axes[0].set_title("Flat No-Wind Arrival Time (hr, 16-neighbor stencil)")
    axes[0].set_xticks([])
    axes[0].set_yticks([])
    plt.colorbar(im, ax=axes[0], label="Hours")

    # Compute radius at 16 azimuths for arrival contour <= 4h
    burned = np.isfinite(arr) & (arr <= 240.0)
    angles = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    radii = []
    for ang in angles:
        rmax = 0.0
        for step in np.linspace(0, 28, 120):
            rr = int(round(32 - step * np.sin(ang)))
            cc = int(round(32 + step * np.cos(ang)))
            if 0 <= rr < 64 and 0 <= cc < 64 and burned[rr, cc]:
                rmax = step
        radii.append(rmax)
    axes[1].remove()
    axp = fig.add_subplot(1, 2, 2, projection="polar")
    axp.plot(np.append(angles, angles[0]), np.append(radii, radii[0]), color="#d95f02", lw=2, label="16-neighbor")
    mean_r = float(np.mean(radii))
    axp.plot(np.append(angles, angles[0]), np.full(len(angles) + 1, mean_r), "--", color="black", lw=1, label=f"Ideal circle ({mean_r:.1f} px)")
    axp.set_title("Radial Symmetry (4h Isochrone)")
    axp.legend(loc="lower right", fontsize=7.5)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def run_phase2_benchmark(cfg: FirelineConfig, max_feds_horizon: int = 4) -> dict[str, Any]:
    """Run full Phase 2 calibration, validation, ablations, prescribed transfer, and plots."""
    root = resolve_repo_root()
    rep_dir = cfg.paths.resolve(root, "reports_dir") / "phase_2"
    exp_dir = root / "experiments" / "react"
    rep_dir.mkdir(parents=True, exist_ok=True)
    exp_dir.mkdir(parents=True, exist_ok=True)

    prep_df = pd.read_csv(rep_dir / "preprocessing_manifest_750.csv")
    ok_df = prep_df[prep_df["status"] == "ok"].copy()
    meta_map = {str(r["event_id"]): r for r in ok_df.to_dict(orient="records")}

    # Strictly load ONLY 2019+2023 cohorts (locked 2024 NEVER touched!)
    wf_train_df = ok_df[(ok_df["cohort"] == "wildfire_only") & (ok_df["split_chronological_conus"] == "train")]
    wf_val_df = ok_df[(ok_df["cohort"] == "wildfire_only") & (ok_df["split_chronological_conus"] == "val")]
    rx_val_df = ok_df[(ok_df["cohort"] == "prescribed_only") & (ok_df["split_chronological_conus"] == "val")]
    rx_train_df = ok_df[(ok_df["cohort"] == "prescribed_only") & (ok_df["split_chronological_conus"] == "train")]

    assert (wf_train_df["year"] != 2024).all()
    assert (wf_val_df["year"] != 2024).all()
    assert (rx_val_df["year"] != 2024).all()

    logger.info(
        "Loading pre-2024 compact samples: WF train=%d, WF val=%d, RX train=%d, RX val=%d",
        len(wf_train_df), len(wf_val_df), len(rx_train_df), len(rx_val_df),
    )
    # Avoid redundant weather loading: only load first 80h needed for max_feds_horizon!
    t_load0 = time.perf_counter()
    wf_train = [_load_incident_for_sim(root / r["npz_path"], root / r["meta_path"]) for r in tqdm(wf_train_df.to_dict(orient="records"), desc="Load WF train")]
    wf_val = [_load_incident_for_sim(root / r["npz_path"], root / r["meta_path"]) for r in tqdm(wf_val_df.to_dict(orient="records"), desc="Load WF val")]
    rx_val = [_load_incident_for_sim(root / r["npz_path"], root / r["meta_path"]) for r in tqdm(rx_val_df.to_dict(orient="records"), desc="Load RX val")]
    load_sec = time.perf_counter() - t_load0

    proc = psutil.Process()
    rss_after_load_mb = proc.memory_info().rss / 1e6

    # 1. Calibrate on wildfire_only TRAIN (174) ONLY
    cal = _calibrate_models(wf_train, max_feds_horizon=max_feds_horizon)
    (rep_dir / "calibration_config.json").write_text(json.dumps(cal, indent=2), encoding="utf-8")

    # 2. Evaluate all candidates on wildfire_only VAL (178)
    best_iso = IsotropicCAModel(base_ros_ms=cal["best_isotropic"]["base_ros_ms"])
    best_aniso = AnisotropicCAModel(
        base_ros_ms=cal["best_anisotropic"]["base_ros_ms"],
        wind_coeff=cal["best_anisotropic"]["wind_coeff"],
        slope_coeff=2.0,
        moisture_coeff=0.04,
    )
    roth_uncal = RothermelTravelTimeModel(RothermelParams(ros_scale=1.0, waf_scale=1.0))
    roth_cal = RothermelTravelTimeModel(
        RothermelParams(
            ros_scale=cal["best_rothermel"]["ros_scale"],
            waf_scale=cal["best_rothermel"]["waf_scale"],
        )
    )

    val_models = [
        ("persistence", PersistenceModel()),
        ("isotropic_ca", best_iso),
        ("anisotropic_ca", best_aniso),
        ("rothermel_uncal", roth_uncal),
        ("rothermel_cal", roth_cal),
    ]
    val_aggs: list[dict[str, Any]] = []
    val_raw: dict[str, list[dict[str, Any]]] = {}
    for lbl, mdl in val_models:
        agg, raw = _evaluate_model_set(wf_val, mdl, lbl, max_feds_horizon=max_feds_horizon, show_progress=True)
        val_aggs.append(agg)
        val_raw[lbl] = raw

    # Save per-incident CSV for all val candidates
    inc_rows = []
    for lbl, raw in val_raw.items():
        for r in raw:
            f = r["final"]
            inc_rows.append(
                {
                    "model": lbl,
                    "event_id": r["event_id"],
                    "year": r["year"],
                    "macro_region": meta_map[r["event_id"]]["macro_region"],
                    "iou": f["iou"],
                    "iou_300m": f["iou_300m"],
                    "dice": f["dice"],
                    "precision": f["precision"],
                    "recall": f["recall"],
                    "new_burn_iou": f["new_burn_iou"],
                    "has_observed_growth": f["has_observed_growth"],
                    "pred_area_km2": f["pred_area_km2"],
                    "obs_area_km2": f["obs_area_km2"],
                    "area_mae_km2": f["area_mae_km2"],
                    "area_bias_km2": f["area_bias_km2"],
                    "chamfer_m": f["chamfer_m"],
                    "hausdorff_p95_m": f["hausdorff_p95_m"],
                    "direction_err_deg": f["direction_err_deg"],
                    "rollout_ms": r["rollout_ms"],
                    "ms_per_step": r["ms_per_step"],
                    "sim_boundary_crossed": r["sim_boundary_crossed"],
                    "obs_touches_boundary": r["obs_touches_boundary"],
                    "mean_ws_ms": r["mean_ws_ms"],
                }
            )
    pd.DataFrame(inc_rows).to_csv(rep_dir / "wildfire_val_incident_metrics.csv", index=False)

    # 3. Ablations on wildfire_only VAL
    bp = roth_cal.params
    ablation_models = [
        ("rothermel_cal", roth_cal),
        ("no_wind", RothermelTravelTimeModel(RothermelParams(ros_scale=bp.ros_scale, waf_scale=bp.waf_scale, wind_factor_scale=0.0))),
        ("no_slope", RothermelTravelTimeModel(RothermelParams(ros_scale=bp.ros_scale, waf_scale=bp.waf_scale, slope_factor_scale=0.0))),
        ("canopy_waf", RothermelTravelTimeModel(RothermelParams(ros_scale=bp.ros_scale, waf_scale=bp.waf_scale, use_canopy_waf=True))),
        ("no_wind_limit", RothermelTravelTimeModel(RothermelParams(ros_scale=bp.ros_scale, waf_scale=bp.waf_scale, apply_wind_limit=False))),
    ]
    ablation_aggs = []
    for lbl, mdl in ablation_models:
        if lbl == "rothermel_cal":
            ablation_aggs.append(next(a for a in val_aggs if a["model"] == "rothermel_cal"))
        else:
            agg, _ = _evaluate_model_set(wf_val, mdl, lbl, max_feds_horizon=max_feds_horizon)
            ablation_aggs.append(agg)

    # 4. Separate evaluation on prescribed_only VAL (85) with ZERO re-tuning
    rx_aggs = []
    for lbl, mdl in [("persistence", PersistenceModel()), ("isotropic_ca", best_iso), ("anisotropic_ca", best_aniso), ("rothermel_cal", roth_cal)]:
        agg, _ = _evaluate_model_set(rx_val, mdl, lbl, max_feds_horizon=max_feds_horizon)
        rx_aggs.append(agg)

    # Pick winning engine strictly by validation composite score (0.5*IoU + 0.5*deltaF_IoU)
    non_pers = [a for a in val_aggs if a["model"] != "persistence"]
    winner = max(
        non_pers,
        key=lambda a: 0.5 * (a["final_iou"]["mean"] or 0.0) + 0.5 * (a["growth_new_burn_iou"]["mean"] or 0.0),
    )
    strat = _stratify_results(val_raw[winner["model"]], meta_map)

    # 5. Generate scientific visualizations
    _plot_model_comparison(val_aggs, exp_dir / "01_model_comparison_metrics.png")
    _plot_representative_overlays(wf_val, val_raw["rothermel_cal"], "rothermel_cal", exp_dir / "02_representative_rollout_overlays.png")
    _plot_stratified(strat, exp_dir / "03_stratified_performance.png")
    _plot_ablation_and_prescribed(
        ablation_aggs,
        next(a for a in val_aggs if a["model"] == "rothermel_cal"),
        next(a for a in rx_aggs if a["model"] == "rothermel_cal"),
        exp_dir / "04_ablation_and_prescribed_transfer.png",
    )
    _plot_grid_bias_polar(exp_dir / "05_grid_bias_polar.png")

    summary = {
        "max_feds_horizon_steps": max_feds_horizon,
        "max_horizon_hours": max_feds_horizon * 12,
        "locked_2024_accessed": False,
        "sample_load_time_s": round(load_sec, 2),
        "rss_after_load_mb": round(rss_after_load_mb, 1),
        "peak_rss_mb": round(proc.memory_info().rss / 1e6, 1),
        "winner_by_val_evidence": winner["model"],
        "calibration_summary": {
            "best_isotropic": cal["best_isotropic"],
            "best_anisotropic": cal["best_anisotropic"],
            "best_rothermel": cal["best_rothermel"],
        },
        "wildfire_val_benchmarks": val_aggs,
        "wildfire_val_ablations": ablation_aggs,
        "prescribed_val_transfer": rx_aggs,
        "winner_stratification": strat,
    }
    (rep_dir / "phase2_benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("Phase 2 benchmark complete. Winner by validation evidence: %s", winner["model"])
    return summary
