"""Single-pass independent evaluation of FROZEN Phase 6.1 PREVENT models on:
- 2023 CONUS development evaluation cohort (previously inspected in Phases 2-5.2)
- 2014 CONUS fresh temporal evaluation cohort (all AND strictly untouched vs Phase 5 REACT)
- Canonical 64 x 64 @ 100 m Phase 3/5.2 window grids (cross-resolution Phase 6 parity test)

STRICTLY NO 2024 access. ZERO retuning or threshold selection on evaluation cohorts.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from scipy.special import expit

from fireline.prevent.eval import (
    ece_10bin,
    evaluate_predictions_df,
    paired_bootstrap_delta,
)
from fireline.prevent.features import ALL_FEATURES, CORE_FEATURES
from fireline.prevent.model import LearnedPreventModel
from scripts.p61_train_cv import DATA_DIR, MODEL_DIR, OUT_DIR, SEED, build_tabular, load_year_cubes

EVAL_MODELS = [
    "logistic_core_unw",
    "logistic_core_exp",
    "logistic_core_inc",
    "logistic_ext_inc",
    "lgbm_core_unw",
    "lgbm_core_exp",
    "lgbm_core_inc",
    "lgbm_core_pu",
    "lgbm_core_rank",
    "lgbm_core_wf_only",
    "xgb_core_exp",
    "xgb_core_inc",
    "xgb_core_rank",
    "dilated_net_core",
    "unet_core",
    "lgbm_ext_unw",
    "lgbm_ext_exp",
    "lgbm_ext_inc",
    "lgbm_ext_rank",
    "xgb_ext_inc",
    "dilated_net_ext",
    "unet_ext",
]


def _score_cubes(model: LearnedPreventModel, cubes: list[dict[str, Any]], tab: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Score flat post-issue burnable cells in `tab` using frozen offline CPU model."""
    feat_pos = np.array([ALL_FEATURES.index(k) for k in model.features], dtype=np.int32)
    if model.kind in ("dilated_net", "unet"):
        eid_to_pos = {str(e): np.flatnonzero(tab["event_id"] == e) for e in np.unique(tab["event_id"])}
        zs = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        ps = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        oods = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        med = model.fill_medians
        mean = model.scaler_mean
        std = np.maximum(model.scaler_std, 1e-8)
        a, b = model.calibration
        with torch.no_grad():
            for c in cubes:
                m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
                if m.sum() == 0:
                    continue
                x_chw = c["features"][feat_pos].astype(np.float64)
                x_flat = x_chw[:, m].T
                ood_v = model._compute_ood(x_flat)
                xf = np.where(np.isfinite(x_chw), x_chw, med[:, None, None])
                xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8.0, 8.0).astype(np.float32)
                z_all = model._torch_net(torch.from_numpy(xs[None])).numpy()[0]
                zv = z_all[m].astype(np.float32)
                pos = eid_to_pos[c["event_id"]]
                zs[pos] = zv
                ps[pos] = expit(a * zv + b).astype(np.float32)
                oods[pos] = ood_v
        return zs, ps, oods

    if model.incident_center:
        zs = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        ps = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        oods = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        for eid_u in np.unique(tab["event_id"]):
            sel = tab["event_id"] == eid_u
            zv, pv, ov = model.predict_matrix(tab["X"][sel][:, feat_pos], calibrated=True)
            zs[sel] = zv
            ps[sel] = pv
            oods[sel] = ov
        return zs, ps, oods

    X = tab["X"][:, feat_pos]
    return model.predict_matrix(X, calibrated=True)


def _season(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Spring"
    if month in (6, 7, 8):
        return "Summer"
    return "Fall"


def _dominant_fuel_group(cubes: list[dict[str, Any]]) -> dict[str, str]:
    groups = ("GR", "GS", "SH", "TU", "TL", "SB")
    gidx = [ALL_FEATURES.index(f"is_{g}") for g in groups]
    out = {}
    for c in cubes:
        m = c["burnable_valid"]
        if m.sum() == 0:
            out[c["event_id"]] = "UNK"
            continue
        cnts = [float(c["features"][gi][m].sum()) for gi in gidx]
        out[c["event_id"]] = groups[int(np.argmax(cnts))]
    return out


def eval_cohort(cohort_name: str, year: int, meta_df: pd.DataFrame, models: dict[str, LearnedPreventModel]) -> dict[str, Any]:
    cubes = load_year_cubes(year, meta_df)
    tab = build_tabular(cubes, np.arange(len(ALL_FEATURES), dtype=np.int32))
    print(f"\n=== Cohort {cohort_name} (year={year}): {len(cubes)} cubes, {len(tab['y']):,} cells (pos={int(tab['y'].sum()):,}, rate={tab['y'].mean():.4f}) ===", flush=True)

    meta_map = meta_df.set_index("event_id")
    fuel_map = _dominant_fuel_group(cubes)
    regions_arr = np.array([str(meta_map.loc[str(e), "macro_region"]) for e in tab["event_id"]], dtype=object)
    seasons_arr = np.array([_season(int(meta_map.loc[str(e), "month"])) for e in tab["event_id"]], dtype=object)
    fuels_arr = np.array([fuel_map[str(e)] for e in tab["event_id"]], dtype=object)
    touched_arr = np.array([bool(meta_map.loc[str(e), "touched_phase5_react"]) for e in tab["event_id"]], dtype=bool)

    y, eid, itype, dt0, brv, y48, h48 = (
        tab["y"], tab["event_id"], tab["incid_type"], tab["dist_t0"],
        tab["base_rank_valid"], tab["y48"], tab["has_48h"],
    )

    scores_z: dict[str, np.ndarray] = {}
    scores_p: dict[str, np.ndarray] = {}
    oods: dict[str, np.ndarray] = {}

    for mname, mdl in models.items():
        z, p, ood = _score_cubes(mdl, cubes, tab)
        scores_z[mname] = z
        scores_p[mname] = p
        oods[mname] = ood

    # Add baselines
    candidates: list[tuple[str, np.ndarray, bool]] = [
        ("within_grid_rank_v1", tab["base_rank"], False),
        ("rothermel_ros_head", tab["base_ros"], False),
        ("rothermel_ir", tab["base_ir"], False),
    ]
    for mname in models:
        candidates.append((mname, scores_p[mname], True))

    # Build diversity blends on frozen models (zero eval fitting!)
    if all(k in scores_p for k in ("logistic_ext_inc", "lgbm_ext_inc", "xgb_ext_inc")):
        pb_ext = (scores_p["logistic_ext_inc"] + scores_p["lgbm_ext_inc"] + scores_p["xgb_ext_inc"]) / 3.0
        candidates.append(("ens_ext_lr_lgbm_xgb", pb_ext, True))
    if all(k in scores_p for k in ("logistic_core_inc", "lgbm_core_inc", "xgb_core_inc")):
        pb_core = (scores_p["logistic_core_inc"] + scores_p["lgbm_core_inc"] + scores_p["xgb_core_inc"]) / 3.0
        candidates.append(("ens_core_lr_lgbm_xgb", pb_core, True))
    if all(k in scores_p for k in ("lgbm_ext_inc", "xgb_ext_inc", "dilated_net_ext")):
        pb_cnn = (scores_p["lgbm_ext_inc"] + scores_p["xgb_ext_inc"] + scores_p["dilated_net_ext"]) / 3.0
        candidates.append(("ens_ext_lgbm_xgb_cnn", pb_cnn, True))

    # Compute exact minimum edge gap (m) to ANY 2019 training cube (for buffered unseen-landscape slice!)
    tr19_df = pd.read_csv(OUT_DIR / "train_2019_spatial_folds.csv")
    tx = tr19_df["center_x_m"].to_numpy(np.float64)
    ty = tr19_df["center_y_m"].to_numpy(np.float64)
    tr_hd = 0.5 * np.hypot(tr19_df["w300"].to_numpy(np.float64) * 300.0, tr19_df["h300"].to_numpy(np.float64) * 300.0)
    ex = meta_df["center_x_m"].to_numpy(np.float64)
    ey = meta_df["center_y_m"].to_numpy(np.float64)
    er_hd = 0.5 * np.hypot(meta_df["w300"].to_numpy(np.float64) * 300.0, meta_df["h300"].to_numpy(np.float64) * 300.0)
    min_gap_to_tr = (np.hypot(ex[:, None] - tx[None, :], ey[:, None] - ty[None, :]) - (er_hd[:, None] + tr_hd[None, :])).min(axis=1)
    gap_map = dict(zip(meta_df["event_id"], min_gap_to_tr))
    unseen20km_arr = np.array([gap_map[str(e)] >= 20_000.0 for e in tab["event_id"]], dtype=bool)

    # Define evaluation slices
    slices: list[tuple[str, np.ndarray, np.ndarray]] = [
        ("wildfire_all", (itype == "Wildfire") & brv, y),
        ("wildfire_exp1200", (itype == "Wildfire") & brv & (dt0 <= 1200.0), y),
        ("wildfire_unseen20km", (itype == "Wildfire") & brv & unseen20km_arr, y),
        ("wildfire_48h", (itype == "Wildfire") & brv & h48, y48),
        ("prescribed_all", (itype == "Prescribed Fire") & brv, y),
        ("prescribed_exp1200", (itype == "Prescribed Fire") & brv & (dt0 <= 1200.0), y),
    ]
    if year == 2014:
        slices.extend([
            ("wildfire_untouched_all", (itype == "Wildfire") & brv & (~touched_arr), y),
            ("wildfire_untouched_unseen20km", (itype == "Wildfire") & brv & (~touched_arr) & unseen20km_arr, y),
            ("wildfire_untouched_exp1200", (itype == "Wildfire") & brv & (~touched_arr) & (dt0 <= 1200.0), y),
        ])

    summary_rows = []
    per_inc_store: dict[str, dict[str, pd.DataFrame]] = {}
    for sname, smask, target in slices:
        per_inc_store[sname] = {}
        ref_pi = None
        for cname, cscores, is_prob in candidates:
            pi, s = evaluate_predictions_df(eid[smask], target[smask], cscores[smask], is_probability=is_prob)
            per_inc_store[sname][cname] = pi
            if cname == "within_grid_rank_v1":
                ref_pi = pi
            row: dict[str, Any] = {
                "cohort": cohort_name,
                "slice": sname,
                "model": cname,
                "n_incidents": int(s["n_incidents"]),
                "n_pixels": int(s["n_pixels"]),
                "prev_pooled": s["prev_pooled"],
                "inc_auc": s.get("inc_auc", float("nan")),
                "inc_ap": s.get("inc_ap", float("nan")),
                "inc_cap10": s.get("inc_capture_top10", float("nan")),
                "inc_cap20": s.get("inc_capture_top20", float("nan")),
                "inc_cap40": s.get("inc_capture_top40", float("nan")),
                "inc_lift20": s.get("inc_lift_top20", float("nan")),
                "pooled_auc": s.get("pooled_auc", float("nan")),
                "pooled_ap": s.get("pooled_ap", float("nan")),
                "pooled_brier": s.get("pooled_brier", float("nan")),
                "pooled_ece10": s.get("pooled_ece10", float("nan")),
                "ood_mean": float(np.nanmean(oods[cname][smask])) if cname in oods else float("nan"),
                "ood_ge15_pct": float(100.0 * np.nanmean(oods[cname][smask] >= 0.15)) if cname in oods else float("nan"),
            }
            if ref_pi is not None and cname != "within_grid_rank_v1":
                for met in ("auc", "ap", "capture_top20"):
                    d = paired_bootstrap_delta(pi, ref_pi, met, n_boot=5000, seed=SEED)
                    row[f"d_{met}"] = d["delta"]
                    row[f"d_{met}_lo"] = d["lo"]
                    row[f"d_{met}_hi"] = d["hi"]
                    row[f"win_{met}"] = d["win_rate"]
            summary_rows.append(row)

    sum_df = pd.DataFrame(summary_rows)
    sum_df.to_csv(OUT_DIR / f"eval_{cohort_name}_summary.csv", index=False)

    # Print key headline table (wildfire_all & wildfire_exp1200)
    for sname in ("wildfire_all", "wildfire_exp1200", "prescribed_all"):
        sub = sum_df[sum_df["slice"] == sname].sort_values("inc_auc", ascending=False)
        print(f"\n--- {cohort_name} | {sname} (n={int(sub.iloc[0]['n_incidents'])}) ---")
        for r in sub.itertuples(index=False):
            d_str = f"dAUC={r.d_auc:+.4f} [{r.d_auc_lo:+.4f},{r.d_auc_hi:+.4f}]" if pd.notna(getattr(r, "d_auc", np.nan)) else "REFERENCE"
            b_str = f"brier={r.pooled_brier:.4f} ece={r.pooled_ece10:.4f}" if pd.notna(r.pooled_brier) else "ranking-only"
            print(f"  {r.model:24s} | AUC={r.inc_auc:.4f} AP={r.inc_ap:.4f} cap20={r.inc_cap20:.4f} | {d_str:32s} | {b_str}")

    # Distance-ring stratification (proving skill AT EQUAL EXPOSURE from t0!)
    wf_base_m = (itype == "Wildfire") & brv
    rings = [
        ("(0,600]", 0.0, 600.0),
        ("(600,1200]", 600.0, 1200.0),
        ("(1200,2400]", 1200.0, 2400.0),
        ("(2400,4800]", 2400.0, 4800.0),
        (">4800", 4800.0, 1e9),
    ]
    focus_models = ["within_grid_rank_v1", "rothermel_ros_head", "logistic_core_inc", "lgbm_core_inc", "lgbm_ext_inc", "lgbm_ext_rank", "dilated_net_ext"]
    cand_map = {n: (s, ip) for n, s, ip in candidates}
    ring_rows = []
    for rlbl, lo, hi in rings:
        rm = wf_base_m & (dt0 > lo) & (dt0 <= hi)
        if rm.sum() < 20:
            continue
        for mname in focus_models:
            if mname not in cand_map:
                continue
            sc, ip = cand_map[mname]
            _, sr = evaluate_predictions_df(eid[rm], y[rm], sc[rm], is_probability=ip)
            ring_rows.append({
                "cohort": cohort_name,
                "ring_m": rlbl,
                "model": mname,
                "n_incidents": int(sr["n_incidents"]),
                "n_pixels": int(sr["n_pixels"]),
                "prev": sr["prev_pooled"],
                "inc_auc": sr.get("inc_auc", float("nan")),
                "inc_ap": sr.get("inc_ap", float("nan")),
                "inc_cap20": sr.get("inc_capture_top20", float("nan")),
            })
    pd.DataFrame(ring_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_rings.csv", index=False)

    # Subgroup breakdowns (macro_region, dominant fuel_group, season) for top models vs baseline
    sub_rows = []
    for dim_name, dim_arr in (("macro_region", regions_arr), ("fuel_group", fuels_arr), ("season", seasons_arr)):
        for val in sorted(np.unique(dim_arr)):
            sm = wf_base_m & (dim_arr == val)
            if sm.sum() < 20:
                continue
            for mname in focus_models:
                if mname not in cand_map:
                    continue
                sc, ip = cand_map[mname]
                _, ss = evaluate_predictions_df(eid[sm], y[sm], sc[sm], is_probability=ip)
                if ss["n_incidents"] < 1:
                    continue
                sub_rows.append({
                    "cohort": cohort_name,
                    "dimension": dim_name,
                    "group": str(val),
                    "model": mname,
                    "n_incidents": int(ss["n_incidents"]),
                    "prev": ss["prev_pooled"],
                    "inc_auc": ss.get("inc_auc", float("nan")),
                    "inc_ap": ss.get("inc_ap", float("nan")),
                    "inc_cap20": ss.get("inc_capture_top20", float("nan")),
                })
    pd.DataFrame(sub_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_subgroups.csv", index=False)

    # Save calibration reliability bins for probabilistic focus models
    rel_rows = []
    for mname in ("logistic_core_exp", "logistic_core_inc", "lgbm_core_inc", "lgbm_core_exp", "lgbm_ext_inc", "lgbm_ext_exp", "xgb_ext_inc", "dilated_net_ext"):
        if mname not in cand_map:
            continue
        sc, _ = cand_map[mname]
        ece, bins = ece_10bin(y[wf_base_m], sc[wf_base_m], 10)
        for b in bins:
            rel_rows.append({"cohort": cohort_name, "model": mname, "ece10": ece, **b})
    pd.DataFrame(rel_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_reliability.csv", index=False)

    # Save per-incident CSVs for representative models (used for failure/success selection & CIs!)
    save_pi = per_inc_store["wildfire_all"]
    base_pi = save_pi["within_grid_rank_v1"].rename(columns={"auc": "base_auc", "ap": "base_ap", "capture_top20": "base_cap20"})
    merged_pi = base_pi[["event_id", "n_cells", "n_pos", "prev", "base_auc", "base_ap", "base_cap20"]]
    for mname in ("rothermel_ros_head", "logistic_core_inc", "logistic_ext_inc", "lgbm_core_inc", "lgbm_core_exp", "lgbm_ext_inc", "lgbm_ext_exp", "lgbm_ext_rank", "dilated_net_ext"):
        if mname in save_pi:
            mp = save_pi[mname][["event_id", "auc", "ap", "capture_top20"]].rename(
                columns={"auc": f"{mname}_auc", "ap": f"{mname}_ap", "capture_top20": f"{mname}_cap20"}
            )
            merged_pi = merged_pi.merge(mp, on="event_id", how="left")
    merged_pi.to_csv(OUT_DIR / f"eval_{cohort_name}_per_incident_wf.csv", index=False)

    return {"cohort": cohort_name, "n_cubes": len(cubes), "n_cells": len(tab["y"])}


def eval_phase6_100m_windows(models: dict[str, LearnedPreventModel]) -> None:
    """Cross-resolution transfer check on canonical 64 x 64 @ 100 m Phase 3/5.2 2023 windows."""
    print("\n=== Cross-Resolution 100 m Phase 3/5.2 Window Evaluation (2023 dev) ===", flush=True)
    s3 = pd.read_csv("reports/phase_3/samples.csv")
    # One row per unique 2023 tile (h == 48 or max h available)
    sub = s3[(s3["year"] == 2023) & (s3["split"] == "val")].sort_values("h").groupby("tile").last().reset_index()
    wdir = Path("artifacts/processed/phase3_v1/windows")
    comp_dir = Path("artifacts/processed/compact_conus/historical")

    rows = []
    core_models = [k for k in ("logistic_core_inc", "logistic_core_exp", "lgbm_core_inc", "lgbm_core_exp", "xgb_core_inc", "lgbm_core_rank", "dilated_net_core") if k in models]

    from fireline.prevent.features import compute_core_features

    # Note: Phase 3 windows have compact_conus (legacy) or windows/ (additional components)
    evaluated = 0
    all_recs = []
    for r in sub.itertuples(index=False):
        if r.anchor == "None":
            npz_p = comp_dir / f"pyrostack_{r.event_id}_g64x64_100m.npz"
        else:
            npz_p = wdir / f"{r.tile}.npz"
        json_p = npz_p.with_suffix(".json")
        if not npz_p.is_file() or not json_p.is_file():
            continue
        meta = json.loads(json_p.read_text(encoding="utf-8"))
        with np.load(npz_p) as d:
            sc_names = meta["static_channels"]
            wx_names = meta["weather_channels"]
            fr_names = meta["fire_channels"]
            st = d["static_data"]
            st_m = d["static_valid_mask"]
            wx = d["weather_data"]
            wx_m = d["weather_valid_mask"]
            fr = d["fire_data"]
            fr_m = d["fire_valid_mask"]
        ft = pd.to_datetime(meta["fire_timestamps_utc"], utc=True)
        wt = pd.to_datetime(meta["weather_timestamps_utc"], utc=True)
        if len(ft) < 2:
            continue
        # Weather index matching t0 (strictly <= ft[0])
        wi_cand = np.flatnonzero(wt <= ft[0])
        if len(wi_cand) == 0:
            continue
        wi = int(wi_cand[-1])
        fi = fr_names.index("fire_area")
        y_init = (fr[0, fi] > 0) & fr_m[0, fi]
        y_after = ((fr[1:, fi] > 0) & fr_m[1:, fi]).any(axis=0) & (~y_init) & fr_m[0, fi] & fr_m[1:, fi].any(axis=0)
        dom_v = fr_m[0, fi] & fr_m[1:, fi].any(axis=0)

        def sget(name: str) -> np.ndarray | None:
            if name not in sc_names:
                return None
            i = sc_names.index(name)
            return np.where(st_m[i], st[i], np.nan)

        def wget(name: str) -> np.ndarray | None:
            if name not in wx_names:
                return None
            i = wx_names.index(name)
            return np.where(wx_m[wi, i], wx[wi, i], np.nan)

        elev = sget("elevation_m")
        slp = sget("slope_deg")
        asp = sget("aspect_deg")
        fuel = sget("fuel_model_40")
        cc = sget("canopy_cover_pct")
        ws = wget("wind_speed_ms")
        wd = wget("wind_dir_deg")
        m1 = wget("dead_fm_1h_pct")
        m10 = wget("dead_fm_10h_pct")
        m100 = wget("dead_fm_100h_pct")
        lh = wget("live_herb_fm_pct")
        lw = wget("live_woody_fm_pct")
        t2m = wget("temperature_c")
        d2m = wget("dewpoint_c")
        sp = wget("surface_pressure_hpa")
        if any(x is None for x in (elev, slp, asp, fuel, ws, wd, m1, m10, m100, lh, lw, t2m)):
            continue

        # Approximate 24h prior precip? Not deaccumulated inside compact sample -> pass 0? NO! Never fabricate!
        # Use available precip_cum_daily_mm only when explicitly valid; compute baseline with zero only if absent?
        # Instead check if precip_cum_daily_mm exists; compute deaccumulated if >= 24h prior weather rows exist.
        rain = None
        if "precip_cum_daily_mm" in wx_names and wi >= 23:
            from fireline.data.feature_registry import deaccumulate_era5_tp

            pi_idx = wx_names.index("precip_cum_daily_mm")
            tp_arr = np.where(wx_m[wi - 23 : wi + 1, pi_idx], wx[wi - 23 : wi + 1, pi_idx], np.nan)
            hrs = wt[wi - 23 : wi + 1].hour.values
            inc = deaccumulate_era5_tp(tp_arr, hrs, reset_hour_utc=1)
            vcnt = np.isfinite(inc).sum(axis=0)
            rain = np.where(vcnt >= 18, np.nansum(inc, axis=0), np.nan).astype(np.float32)

        feats, ok, base = compute_core_features(
            fuel_model_40=fuel, elevation_m=elev, slope_deg=slp, aspect_deg=asp,
            wind_speed_ms=ws, wind_dir_from_deg=wd, dead_fm_1h_pct=m1, dead_fm_10h_pct=m10,
            dead_fm_100h_pct=m100, live_herb_fm_pct=lh, live_woody_fm_pct=lw,
            temperature_c=t2m, dewpoint_c=d2m, surface_pressure_hpa=sp, precip_24h_mm=rain,
            canopy_cover_pct=cc, day_of_year=int(ft[0].dayofyear), domain_valid_mask=dom_v,
            resolution_m=100.0,
        )
        m_eval = ok & (~y_init) & base["within_grid_rank_valid"]
        if m_eval.sum() < 10 or y_after[m_eval].sum() == 0 or y_after[m_eval].sum() == m_eval.sum():
            continue

        evaluated += 1
        y_v = y_after[m_eval].astype(np.int8)
        br_v = base["within_grid_rank_v1"][m_eval]
        rr_v = base["rothermel_ros_head_ms"][m_eval]
        all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": "within_grid_rank_v1", "y": y_v, "s": br_v})
        all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": "rothermel_ros_head", "y": y_v, "s": rr_v})

        for mn in core_models:
            mdl = models[mn]
            stack = np.stack([feats[k] for k in mdl.features], axis=0)
            if mdl.kind in ("dilated_net", "unet"):
                xf = np.where(np.isfinite(stack), stack, mdl.fill_medians[:, None, None])
                xs = np.clip((xf - mdl.scaler_mean[:, None, None]) / np.maximum(mdl.scaler_std[:, None, None], 1e-8), -8, 8).astype(np.float32)
                with torch.no_grad():
                    z = mdl._torch_net(torch.from_numpy(xs[None])).numpy()[0][m_eval]
                pv = expit(mdl.calibration[0] * z + mdl.calibration[1])
            else:
                _, pv, _ = mdl.predict_matrix(stack[:, m_eval].T, calibrated=True)
            all_recs.append({"tile": r.tile, "cohort": r.cohort, "model": mn, "y": y_v, "s": pv})

    if evaluated == 0:
        print("  No eligible 100 m windows with 24h prior precip found.")
        return

    # Aggregate per-tile metrics
    for cohort_lbl in ("wildfire_only", "prescribed_only"):
        c_recs = [rc for rc in all_recs if rc["cohort"] == cohort_lbl]
        if not c_recs:
            continue
        by_m: dict[str, list[tuple[str, np.ndarray, np.ndarray]]] = {}
        for rc in c_recs:
            by_m.setdefault(rc["model"], []).append((rc["tile"], rc["y"], rc["s"]))
        ref_pi = None
        for mn in ("within_grid_rank_v1", "rothermel_ros_head", *core_models):
            if mn not in by_m:
                continue
            eids_c = np.concatenate([np.full(len(yy), t, dtype=object) for t, yy, _ in by_m[mn]])
            ys_c = np.concatenate([yy for _, yy, _ in by_m[mn]])
            ss_c = np.concatenate([ss for _, _, ss in by_m[mn]])
            pi, s = evaluate_predictions_df(eids_c, ys_c, ss_c, is_probability=mn in core_models)
            if mn == "within_grid_rank_v1":
                ref_pi = pi
            r_out: dict[str, Any] = {
                "cohort": cohort_lbl, "model": mn, "n_tiles": int(s["n_incidents"]),
                "inc_auc": s["inc_auc"], "inc_ap": s["inc_ap"], "inc_cap20": s["inc_capture_top20"],
                "pooled_brier": s.get("pooled_brier", float("nan")),
                "pooled_ece10": s.get("pooled_ece10", float("nan")),
            }
            if ref_pi is not None and mn != "within_grid_rank_v1":
                d = paired_bootstrap_delta(pi, ref_pi, "auc", n_boot=5000, seed=SEED)
                r_out.update({"d_auc": d["delta"], "d_auc_lo": d["lo"], "d_auc_hi": d["hi"]})
            rows.append(r_out)
    out_df = pd.DataFrame(rows)
    out_df.to_csv(OUT_DIR / "eval_100m_windows_2023.csv", index=False)
    print(out_df.to_string(index=False))


def main() -> None:
    t0 = time.perf_counter()
    models: dict[str, LearnedPreventModel] = {}
    for mname in EVAL_MODELS:
        mdir = MODEL_DIR / mname
        if (mdir / "model_spec.json").is_file():
            models[mname] = LearnedPreventModel(mdir)
    print(f"Loaded {len(models)} frozen 2019 checkpoints for single-pass evaluation.", flush=True)

    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    meta_2023 = inv[(inv["year"] == 2023) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    meta_2014 = inv[(inv["year"] == 2014) & (inv["status"] == "ok")].copy().reset_index(drop=True)

    eval_cohort("dev_2023", 2023, meta_2023, models)
    eval_cohort("fresh_2014", 2014, meta_2014, models)
    eval_phase6_100m_windows(models)
    print(f"\nAll evaluations finished in {time.perf_counter()-t0:.1f}s")


if __name__ == "__main__":
    main()
