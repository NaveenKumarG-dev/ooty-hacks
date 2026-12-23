"""Architecturally isolated post-forecast retrospective evaluation.

STRICT CAUSALITY GUARANTEE:
This module accepts ONLY immutable completed forecast outputs (`forecast_record`)
and opens future `farea.tif` bands strictly AFTER forecast generation has completed.
It never imports or calls any inference model, checkpoint selector, or handover builder.
"""

from __future__ import annotations

import math
from typing import Any
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import Affine

from fireline.data.adapters.pyrostack import _resolve_src_crs
from fireline.data.discovery import resolve_pyrostack_layers
from fireline.evaluation.metrics import (
    binary_classification_metrics,
    boundary_distance_errors_m,
    spread_direction_error_deg,
)
from fireline.predictive.inputs import overlap, project

from .allowlist import (
    PYROSTACK_LOCAL_CS_OVERRIDE,
    PYROSTACK_LOCAL_CS_SUBSTRING,
    resolve_allowed_incident_dir,
)
from .geospatial import (
    colorize_evaluation_diff,
    colorize_mask,
    mask_to_geojson_4326,
    warp_rgba_to_leaflet,
)


def evaluate_completed_forecast(
    repo_root: Path,
    forecast_record: dict[str, Any],
    *,
    model_exposure: str,
    overlap_threshold: float = 0.5,
) -> dict[str, Any]:
    """Compare a completed forecast against withheld future native 300 m FEDS observations."""
    incident_id = forecast_record["incident_id"]
    inc_dir, _ = resolve_allowed_incident_dir(repo_root, incident_id)
    ft_path = inc_dir / "fire_times.csv"
    if not ft_path.is_file():
        raise FileNotFoundError(f"Missing fire_times.csv for incident {incident_id}")

    layers = resolve_pyrostack_layers(inc_dir)
    if "farea" not in layers:
        raise FileNotFoundError(f"Missing farea.tif for incident {incident_id}")

    ft_df = pd.read_csv(ft_path)
    wx_ts = pd.DatetimeIndex(pd.to_datetime(ft_df["time"], utc=True))
    fire_ts = wx_ts[ft_df["feds"].astype(bool).to_numpy()]
    issue_ts = pd.Timestamp(forecast_record["issue_time_utc"])
    if issue_ts.tzinfo is None:
        issue_ts = issue_ts.tz_localize("UTC")
    else:
        issue_ts = issue_ts.tz_convert("UTC")

    init_matches = np.where(fire_ts == issue_ts)[0]
    if init_matches.size == 0:
        raise ValueError("Forecast origin timestamp not found in fire_times.csv.")
    init_band = int(init_matches[0]) + 1

    model_bounds = forecast_record["model_bounds_5070"]
    left, bottom, right, top = map(float, model_bounds)

    # Read native farea metadata & origin band first
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(layers["farea"]) as src:
            eff_crs, _ = _resolve_src_crs(
                src.crs,
                layers["farea"],
                PYROSTACK_LOCAL_CS_SUBSTRING,
                PYROSTACK_LOCAL_CS_OVERRIDE,
            )
            src_crs_str = eff_crs.to_string() if hasattr(eff_crs, "to_string") else str(eff_crs)
            tr = src.transform
            res_x = abs(float(tr.a))
            res_y = abs(float(tr.e))
            if abs(res_x - 300.0) > 1e-3 or abs(res_y - 300.0) > 1e-3:
                raise ValueError(
                    f"Expected native 300 m FEDS grid for Phase 3/5 overlap evaluation; got {res_x}×{res_y} m."
                )
            native_h, native_w = int(src.height), int(src.width)
            nd = src.nodata

            # Exact Phase 3/5/5.1/5.2 interior overlap weights (64x64 @ 100 m -> native 300 m)
            iy, wy = overlap(-tr.f + res_y * np.arange(native_h), res_y, -top)
            ix, wx = overlap(tr.c + res_x * np.arange(native_w), res_x, left)
            sub_left = float(tr.c + ix[0] * res_x)
            sub_top = float(tr.f - iy[0] * res_y)
            sub_tr = Affine(res_x, 0.0, sub_left, 0.0, -res_y, sub_top)
            cell_km2 = (res_x * res_y) / 1_000_000.0

            def _read_native(band_1based: int) -> tuple[np.ndarray, np.ndarray, int]:
                arr = src.read(band_1based).astype(np.float32)
                valid_full = np.isfinite(arr)
                if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                    valid_full &= arr != np.float32(nd)
                full_pos = int(((arr > 0) & valid_full).sum())
                sub_a = arr[iy][:, ix]
                sub_v = valid_full[iy][:, ix]
                return (sub_a > 0) & sub_v, sub_v, full_pos

            init_native, init_valid, init_full_pos = _read_native(init_band)
            native_init_km2 = float(init_native.sum() * cell_km2)
            native_init_full_km2 = float(init_full_pos * cell_km2)

            evaluated_frames: list[dict[str, Any]] = []
            pred_frames_raw = forecast_record["_predicted_masks_100m"]  # list of (h, mask_64x64)
            init_100m = np.asarray(forecast_record["_initial_mask_100m"], dtype=bool)
            projected_init = project(init_100m, wy, wx) >= overlap_threshold
            seed_disagreement_px = int((projected_init != init_native).sum())

            for h_hours, target_utc, pred_100m in pred_frames_raw:
                target_ts = issue_ts + pd.Timedelta(hours=h_hours)
                t_matches = np.where(fire_ts == target_ts)[0]
                if t_matches.size == 0:
                    evaluated_frames.append(
                        {
                            "horizon_hours": h_hours,
                            "target_time_utc": target_utc,
                            "evaluation_available": False,
                            "unavailable_reason": f"No observed FEDS perimeter at exact target timestamp {target_utc}.",
                            "metrics": None,
                            "overlays": None,
                        }
                    )
                    continue

                obs_band = int(t_matches[0]) + 1
                obs_native, obs_valid, obs_full_pos = _read_native(obs_band)
                valid_pair = init_valid & obs_valid

                # Exact Phase 3/5 rule: project 100 m predicted mask -> native 300 m,
                # threshold >= 0.5, union with observed native initial mask!
                proj_frac = project(np.asarray(pred_100m, dtype=bool), wy, wx)
                pred_native = (proj_frac >= overlap_threshold) | init_native

                # Total cumulative metrics on valid native 300 m interior
                tot = binary_classification_metrics(pred_native, obs_native, valid_pair)
                pred_new = pred_native & (~init_native) & valid_pair
                obs_new = obs_native & (~init_native) & valid_pair
                has_obs_growth = bool(obs_new.any())
                pred_grew = bool(pred_new.any())

                new_m = binary_classification_metrics(pred_new, obs_new, valid_pair) if has_obs_growth else None
                false_growth_flag: float | None = (
                    (1.0 if pred_grew else 0.0) if not has_obs_growth else None
                )

                pred_km2 = float((pred_native & valid_pair).sum() * cell_km2)
                obs_km2 = float((obs_native & valid_pair).sum() * cell_km2)
                obs_full_km2 = float(obs_full_pos * cell_km2)
                pred_new_km2 = float(pred_new.sum() * cell_km2)
                obs_new_km2 = float(obs_new.sum() * cell_km2)

                bd = boundary_distance_errors_m(pred_native & valid_pair, obs_native & valid_pair, res_m=res_x)
                dir_err = spread_direction_error_deg(init_native & valid_pair, pred_native & valid_pair, obs_native & valid_pair)

                # Classification counts strictly for newly burned growth evaluation
                tp_new = int((pred_new & obs_new).sum())
                fp_new = int((pred_new & ~obs_new).sum())
                fn_new = int((~pred_new & obs_new).sum())
                tn_new = int((~pred_new & ~obs_new & ~init_native & valid_pair).sum())

                # Build EPSG:3857-warped comparison overlay & actual observed overlay
                diff_rgba = colorize_evaluation_diff(init_native, pred_native, obs_native, valid_pair)
                diff_overlay = warp_rgba_to_leaflet(diff_rgba, sub_tr, src_crs="EPSG:5070")
                obs_rgba = colorize_mask(obs_native & valid_pair, (88, 166, 255, 200))
                obs_overlay = warp_rgba_to_leaflet(obs_rgba, sub_tr, src_crs="EPSG:5070")
                obs_geojson = mask_to_geojson_4326(
                    obs_native & valid_pair,
                    sub_tr,
                    src_crs="EPSG:5070",
                    layer="observed_cumulative_feds",
                    horizon_hours=h_hours,
                    native_res_m=res_x,
                )

                # Generate concise diagnostic explanation (never guarantees performance)
                notes: list[str] = []
                if not has_obs_growth:
                    if pred_grew:
                        notes.append(
                            f"False growth: observed native area did not expand beyond origin, while model proposed +{pred_new_km2:.2f} km²."
                        )
                    else:
                        notes.append("Observed and predicted footprints both showed zero new growth (true negative growth).")
                else:
                    bias = pred_km2 - obs_km2
                    if bias > 0.25 * max(0.09, obs_new_km2):
                        notes.append(f"Overprediction relative to native observation (+{bias:.2f} km² area bias).")
                    elif bias < -0.25 * max(0.09, obs_new_km2):
                        notes.append(f"Underprediction relative to native observation ({bias:.2f} km² area bias).")
                if obs_full_km2 > obs_km2 + cell_km2:
                    notes.append(
                        f"Full native incident reached {obs_full_km2:.2f} km², exceeding the interior model-tile evaluation window ({obs_km2:.2f} km²)."
                    )

                evaluated_frames.append(
                    {
                        "horizon_hours": h_hours,
                        "target_time_utc": target_utc,
                        "evaluation_available": True,
                        "unavailable_reason": None,
                        "obs_band_index": obs_band,
                        "native_interior_shape": [int(len(iy)), int(len(ix))],
                        "native_cell_area_km2": cell_km2,
                        "has_observed_growth": has_obs_growth,
                        "predicted_growth": pred_grew,
                        "metrics": {
                            "cumulative_iou": round(tot["iou"], 5),
                            "cumulative_dice": round(tot["dice"], 5),
                            "cumulative_precision": round(tot["precision"], 5),
                            "cumulative_recall": round(tot["recall"], 5),
                            "growth_iou": round(new_m["iou"], 5) if new_m is not None else None,
                            "growth_dice": round(new_m["dice"], 5) if new_m is not None else None,
                            "growth_precision": round(new_m["precision"], 5) if new_m is not None else None,
                            "growth_recall": round(new_m["recall"], 5) if new_m is not None else None,
                            "growth_undefined_reason": None if has_obs_growth else "No newly burned observed cells in native interior.",
                            "false_growth": false_growth_flag,
                            "false_growth_undefined_reason": "Observed fire grew; false-growth rate applies only to no-growth steps." if has_obs_growth else None,
                            "pred_area_native_km2": round(pred_km2, 4),
                            "obs_area_native_km2": round(obs_km2, 4),
                            "obs_area_full_incident_km2": round(obs_full_km2, 4),
                            "pred_new_area_native_km2": round(pred_new_km2, 4),
                            "obs_new_area_native_km2": round(obs_new_km2, 4),
                            "area_abs_error_km2": round(abs(pred_km2 - obs_km2), 4),
                            "area_bias_km2": round(pred_km2 - obs_km2, 4),
                            "chamfer_m": round(bd["chamfer_m"], 2) if bd["chamfer_m"] is not None else None,
                            "hausdorff_p95_m": round(bd["hausdorff_p95_m"], 2) if bd["hausdorff_p95_m"] is not None else None,
                            "direction_err_deg": round(dir_err, 2) if dir_err is not None else None,
                            "counts_growth": {
                                "tp": tp_new,
                                "fp": fp_new,
                                "fn": fn_new,
                                "tn": tn_new,
                                "initial": int((init_native & valid_pair).sum()),
                                "valid_cells": int(valid_pair.sum()),
                            },
                        },
                        "notes": notes,
                        "overlays": {
                            "comparison_diff": diff_overlay,
                            "observed_cumulative": obs_overlay,
                            "observed_geojson": obs_geojson,
                        },
                    }
                )

    exposure_label = {
        "train_2019_wildfire": "IN-SAMPLE TRAINING EXPOSURE (2019 wildfire used to fit Phase 3/5 models — NOT an independent score).",
        "val_2023_wildfire": "Development validation cohort (2023 wildfire — used for model comparison; NOT a locked final test).",
        "val_2023_prescribed": "Transfer validation cohort (2023 prescribed fire — zero refitting; NOT a wildfire benchmark).",
        "unexposed_2019_prescribed": "Unexposed 2019 prescribed fire (outside Phase 3 wildfire training).",
        "unexposed_single_obs": "Single-observation incident (no future observations).",
    }.get(model_exposure, f"Historical exposure classification: {model_exposure}.")

    # Reference aggregate benchmarks strictly quoted from reports/phase_5_2/spread.md (wildfire_only 2023 val)
    reference_benchmarks = {
        "source": "reports/phase_5_2/spread.md (2023 wildfire_only development val, n=178 incidents)",
        "logistic+guided_net": {"iou": 0.485, "growth_iou": 0.180, "false_growth": 0.544, "mae_km2": 2.977, "brier": 0.080},
        "phase5_v2": {"iou": 0.556, "growth_iou": 0.149, "false_growth": 0.328, "mae_km2": 3.036, "brier": 0.080},
        "adaptive": {"iou": 0.512, "growth_iou": 0.169, "false_growth": 0.366, "mae_km2": 2.824, "brier": 0.078},
        "native_rank": {"iou": 0.484, "growth_iou": 0.170, "false_growth": 0.445, "mae_km2": 3.584, "brier": 0.079},
    }

    return {
        "forecast_id": forecast_record["forecast_id"],
        "incident_id": incident_id,
        "issue_time_utc": forecast_record["issue_time_utc"],
        "model_id": forecast_record["model_id"],
        "weather_forcing_mode": forecast_record["weather_forcing_mode"],
        "is_causal_weather": forecast_record["is_causal_weather"],
        "evaluation_grid": {
            "crs": "EPSG:5070",
            "native_res_m": [res_x, res_y],
            "interior_shape": [int(len(iy)), int(len(ix))],
            "overlap_projection": "exact_area_fraction",
            "overlap_threshold": overlap_threshold,
            "seed_projection_disagreement_px": seed_disagreement_px,
            "native_initial_area_interior_km2": round(native_init_km2, 4),
            "native_initial_area_full_incident_km2": round(native_init_full_km2, 4),
            "source_crs_resolved": src_crs_str,
        },
        "observation_semantics": "cumulative_affected_area_only",
        "model_exposure": model_exposure,
        "exposure_notice": exposure_label,
        "single_incident_warning": (
            "Metrics below apply to this single historical incident and checkpoint only; "
            "they do not represent overall model performance."
        ),
        "reference_aggregate_benchmarks": reference_benchmarks,
        "horizons": evaluated_frames,
        "metric_definitions": {
            "cumulative_iou": "Intersection over Union of predicted vs. observed cumulative affected native 300 m cells.",
            "growth_iou": "IoU strictly over newly affected native 300 m cells beyond t0 (prevents persistence inflation). Undefined if observed fire did not grow.",
            "false_growth": "1 if model proposed new cells on a step with zero observed native growth, else 0. Undefined when fire grew.",
            "area_bias_km2": "Predicted minus observed native 300 m affected area (positive = overprediction).",
            "chamfer_m": "Symmetric mean boundary distance (m) between predicted and observed native perimeter pixels.",
            "hausdorff_p95_m": "95th percentile symmetric boundary distance (m).",
            "direction_err_deg": "Angular difference (0–180°) between predicted and observed centroid shifts (requires >=0.5 cell shift).",
        },
        "isolated_post_forecast": True,
        "future_labels_used_in_inference": False,
    }
