"""Cross-resolution evaluation on canonical Phase 3/5.2 64 x 64 @ 100 m 2023 windows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from scipy.special import expit

from fireline.prevent.eval import evaluate_predictions_df, paired_bootstrap_delta
from fireline.prevent.features import ALL_FEATURES, compute_core_features
from fireline.prevent.model import LearnedPreventModel
from fireline.react.benchmark import _load_incident_for_sim, weather_index

MODEL_DIR = Path("artifacts/prevent_p61/models_clean")
OUT_DIR = Path("reports/phase_6_1")
SEED = 2026


def sample_input_paths(
    anchor: object, tile: str, event_id: str, window_dir: Path, compact_dir: Path
) -> tuple[Path, Path]:
    if pd.isna(anchor) or str(anchor) == "None":
        npz_path = compact_dir / f"pyrostack_{event_id}_g64x64_100m.npz"
    else:
        window = window_dir / str(tile)
        matches = sorted(window.glob("*.npz")) if window.is_dir() else []
        npz_path = matches[0] if matches else window / f"{tile}.npz"
    return npz_path, npz_path.with_suffix(".json")


def main() -> None:
    s3 = pd.read_csv("reports/phase_3/samples.csv")
    sub = s3[(s3["year"] == 2023) & (s3["split"] == "val")].sort_values("h").groupby("tile").last().reset_index()
    wdir = Path("artifacts/processed/phase3_v1/windows")
    comp_dir = Path("artifacts/processed/compact_conus/historical")

    core_names = ["logistic_core_sp", "lgbm_core_sp_wf", "xgb_core_sp", "dilated_net_core_sp", "unet_core_sp"]
    models = {n: LearnedPreventModel(MODEL_DIR / n) for n in core_names if (MODEL_DIR / n / "model_spec.json").is_file()}

    all_recs: list[dict[str, Any]] = []
    skip_reasons: dict[str, int] = {}
    n_ok = 0

    t2m_i = ALL_FEATURES.index("temperature_c")
    d2m_i = ALL_FEATURES.index("dewpoint_c")
    sp_i = ALL_FEATURES.index("surface_pressure_hpa")
    tp_i = ALL_FEATURES.index("precip_24h_mm")

    for r in sub.itertuples(index=False):
        npz_p, jp = sample_input_paths(r.anchor, str(r.tile), str(r.event_id), wdir, comp_dir)
        c23_p = Path("artifacts/prevent_p61/cubes_2023") / f"{r.event_id}.npz"
        if not npz_p.is_file() or not jp.is_file() or not c23_p.is_file():
            skip_reasons["missing_file"] = skip_reasons.get("missing_file", 0) + 1
            continue

        inc = _load_incident_for_sim(npz_p, jp)
        ft = inc["fire_ts"]
        if len(ft) < 2:
            skip_reasons["lt2_feds"] = skip_reasons.get("lt2_feds", 0) + 1
            continue
        wi = weather_index(inc["wx_ts"], ft[0])
        sc = inc["scenario"]
        wx_s = inc["wx_stack"]
        farea = inc["farea"]
        ev_v = inc["eval_valid"]
        y_init = (farea[0] > 0) & ev_v[0]
        dom_v = ev_v[0] & ev_v[1:].any(axis=0)
        y_after = ((farea[1:] > 0) & ev_v[1:]).any(axis=0) & (~y_init) & dom_v

        # Read exact 9 km uniform ERA5 scalars at t0 from Phase 6.1 cache (zero fabrication)
        with np.load(c23_p) as dc:
            cf = dc["features"]
            med_scalar = lambda idx: (
                float(np.median(cf[idx][np.isfinite(cf[idx])])) if np.isfinite(cf[idx]).any() else np.nan
            )
            t2m_v, d2m_v, sp_v, tp_v = med_scalar(t2m_i), med_scalar(d2m_i), med_scalar(sp_i), med_scalar(tp_i)
        if not np.isfinite(t2m_v) or not np.isfinite(tp_v):
            skip_reasons["missing_era5"] = skip_reasons.get("missing_era5", 0) + 1
            continue

        feats, ok, base = compute_core_features(
            fuel_model_40=sc.fuel_code_40,
            elevation_m=sc.elevation_m,
            slope_deg=sc.slope_deg,
            aspect_deg=sc.aspect_deg,
            wind_speed_ms=wx_s["ws"][wi],
            wind_dir_from_deg=wx_s["wd"][wi],
            dead_fm_1h_pct=wx_s["m1"][wi],
            dead_fm_10h_pct=wx_s["m10"][wi],
            dead_fm_100h_pct=wx_s["m100"][wi],
            live_herb_fm_pct=wx_s["lh"][wi],
            live_woody_fm_pct=wx_s["lw"][wi],
            temperature_c=np.full((64, 64), t2m_v, dtype=np.float32),
            dewpoint_c=np.full((64, 64), d2m_v, dtype=np.float32) if np.isfinite(d2m_v) else None,
            surface_pressure_hpa=np.full((64, 64), sp_v, dtype=np.float32) if np.isfinite(sp_v) else None,
            precip_24h_mm=np.full((64, 64), tp_v, dtype=np.float32),
            canopy_cover_pct=sc.canopy_cover_pct,
            day_of_year=int(ft[0].dayofyear),
            domain_valid_mask=dom_v,
            resolution_m=100.0,
        )
        m_eval = ok & (~y_init) & base["within_grid_rank_valid"]
        if m_eval.sum() < 10 or y_after[m_eval].sum() == 0 or y_after[m_eval].sum() == m_eval.sum():
            skip_reasons["no_contrast"] = skip_reasons.get("no_contrast", 0) + 1
            continue

        n_ok += 1
        yv = y_after[m_eval].astype(np.int8)
        all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": "within_grid_rank_v1", "y": yv, "s": base["within_grid_rank_v1"][m_eval]})
        all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": "rothermel_ros_head", "y": yv, "s": base["rothermel_ros_head_ms"][m_eval]})
        for mn, mdl in models.items():
            stack = np.stack([feats[k] for k in mdl.features], axis=0)
            if mdl.kind in ("dilated_net", "unet"):
                xf = np.where(np.isfinite(stack), stack, mdl.fill_medians[:, None, None])
                xs = np.clip((xf - mdl.scaler_mean[:, None, None]) / np.maximum(mdl.scaler_std[:, None, None], 1e-8), -8, 8).astype(np.float32)
                with torch.no_grad():
                    z = mdl._torch_net(torch.from_numpy(xs[None])).numpy()[0][m_eval]
                pv = expit(mdl.calibration[0] * z + mdl.calibration[1])
            else:
                _, pv, _ = mdl.predict_matrix(stack[:, m_eval].T, calibrated=True)
            all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": mn, "y": yv, "s": pv})

    print(f"Evaluated 100 m tiles: {n_ok} | skips: {skip_reasons}", flush=True)
    rows = []
    for cl in ("wildfire_only", "prescribed_only"):
        crecs = [x for x in all_recs if x["cohort"] == cl]
        if not crecs:
            continue
        by_m: dict[str, list] = {}
        for x in crecs:
            by_m.setdefault(x["model"], []).append((x["tile"], x["y"], x["s"]))
        ref_pi = None
        for mn in ("within_grid_rank_v1", "rothermel_ros_head", *models.keys()):
            if mn not in by_m:
                continue
            ec = np.concatenate([np.full(len(yy), t, dtype=object) for t, yy, _ in by_m[mn]])
            yc = np.concatenate([yy for _, yy, _ in by_m[mn]])
            sc = np.concatenate([ss for _, _, ss in by_m[mn]])
            pi, s = evaluate_predictions_df(ec, yc, sc, is_probability=mn in models)
            if mn == "within_grid_rank_v1":
                ref_pi = pi
            ro: dict[str, Any] = {
                "cohort": cl, "model": mn, "n_tiles": int(s["n_incidents"]),
                "inc_auc": s["inc_auc"], "inc_ap": s["inc_ap"], "inc_cap20": s["inc_capture_top20"],
                "pooled_brier": s.get("pooled_brier", float("nan")),
                "pooled_ece10": s.get("pooled_ece10", float("nan")),
            }
            if ref_pi is not None and mn != "within_grid_rank_v1":
                d = paired_bootstrap_delta(pi, ref_pi, "auc", n_boot=5000, seed=SEED)
                ro.update({"d_auc": d["delta"], "d_auc_lo": d["lo"], "d_auc_hi": d["hi"]})
            rows.append(ro)
    out = pd.DataFrame(rows)
    out.to_csv(OUT_DIR / "eval_100m_windows_2023.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
