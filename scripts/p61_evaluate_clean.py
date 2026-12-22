"""Single-pass independent evaluation of CLEAN FROZEN Phase 6.1 PREVENT models (`models_clean/`).

Evaluates strictly once (zero retuning!) on:
  - 2023 CONUS dev cohort (Wildfire, Prescribed, exp<=1.2km, annulus, unseen>=20km, 48h)
  - 2014 CONUS fresh temporal cohort (ALL + strictly untouched excluding Phase 5 REACT IDs)
  - Canonical 64 x 64 @ 100 m Phase 3/5.2 window grids (cross-resolution Phase 6 parity test)
  - Spatial CNN shift/crop-invariance & boundary-padding audit
  - Feature-group ablations & Leave-Macro-Region-Out transfer (2019)

STRICTLY NO 2024 access.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
from scipy.special import expit

from fireline.prevent.eval import ece_10bin, evaluate_predictions_df, paired_bootstrap_delta
from fireline.prevent.features import ALL_FEATURES, FEATURE_GROUPS_CORE, FEATURE_GROUPS_EXTENDED
from fireline.prevent.model import LearnedPreventModel
from fireline.prevent.spatial_net import PreventDilatedNet, PreventUNet
from scripts.p61_train_clean import (
    DATA_DIR,
    INCIDENT_CONSTANT_COLS,
    MODEL_DIR,
    OUT_DIR,
    SEED,
    _weights,
    _within_corr,
    build_tabular,
    fit_monotone_platt,
    load_year_cubes,
)


def _score_cubes(model: LearnedPreventModel, cubes: list[dict[str, Any]], tab: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    feat_pos = np.array([ALL_FEATURES.index(k) for k in model.features], dtype=np.int32)
    if model.kind in ("dilated_net", "unet"):
        eid_to_pos = {str(e): np.flatnonzero(tab["event_id"] == e) for e in np.unique(tab["event_id"])}
        zs = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        ps = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        oods = np.full(len(tab["y"]), np.nan, dtype=np.float32)
        med, mean, std = model.fill_medians, model.scaler_mean, np.maximum(model.scaler_std, 1e-8)
        a, b = model.calibration
        with torch.no_grad():
            for c in cubes:
                m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
                if m.sum() == 0:
                    continue
                x_chw = c["features"][feat_pos].astype(np.float64)
                ood_v = model._compute_ood(x_chw[:, m].T)
                xf = np.where(np.isfinite(x_chw), x_chw, med[:, None, None])
                xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8.0, 8.0).astype(np.float32)
                zv = model._torch_net(torch.from_numpy(xs[None])).numpy()[0][m].astype(np.float32)
                pos = eid_to_pos[c["event_id"]]
                zs[pos] = zv
                ps[pos] = expit(a * zv + b).astype(np.float32)
                oods[pos] = ood_v
        return zs, ps, oods
    return model.predict_matrix(tab["X"][:, feat_pos], calibrated=True)


def _season(month: int) -> str:
    return "Winter" if month in (12, 1, 2) else ("Spring" if month in (3, 4, 5) else ("Summer" if month in (6, 7, 8) else "Fall"))


def _dominant_fuel_group(cubes: list[dict[str, Any]]) -> dict[str, str]:
    groups = ("GR", "GS", "SH", "TU", "TL", "SB")
    gidx = [ALL_FEATURES.index(f"is_{g}") for g in groups]
    out = {}
    for c in cubes:
        m = c["burnable_valid"]
        out[c["event_id"]] = "UNK" if m.sum() == 0 else groups[int(np.argmax([float(c["features"][gi][m].sum()) for gi in gidx]))]
    return out


def eval_cohort(cohort_name: str, year: int, meta_df: pd.DataFrame, models: dict[str, LearnedPreventModel], tr19_df: pd.DataFrame) -> None:
    cubes = load_year_cubes(year, meta_df)
    tab = build_tabular(cubes)
    print(f"\n=== Cohort {cohort_name} ({year}): {len(cubes)} cubes, {len(tab['y']):,} cells (pos={int(tab['y'].sum()):,}, rate={tab['y'].mean():.4f}) ===", flush=True)

    meta_map = meta_df.set_index("event_id")
    fuel_map = _dominant_fuel_group(cubes)
    regions_arr = np.array([str(meta_map.loc[str(e), "macro_region"]) for e in tab["event_id"]], dtype=object)
    seasons_arr = np.array([_season(int(meta_map.loc[str(e), "month"])) for e in tab["event_id"]], dtype=object)
    fuels_arr = np.array([fuel_map[str(e)] for e in tab["event_id"]], dtype=object)
    touched_arr = np.array([bool(meta_map.loc[str(e), "touched_phase5_react"]) for e in tab["event_id"]], dtype=bool)

    tx, ty = tr19_df["center_x_m"].to_numpy(np.float64), tr19_df["center_y_m"].to_numpy(np.float64)
    tr_hd = 0.5 * np.hypot(tr19_df["w300"].to_numpy(np.float64) * 300.0, tr19_df["h300"].to_numpy(np.float64) * 300.0)
    ex, ey = meta_df["center_x_m"].to_numpy(np.float64), meta_df["center_y_m"].to_numpy(np.float64)
    er_hd = 0.5 * np.hypot(meta_df["w300"].to_numpy(np.float64) * 300.0, meta_df["h300"].to_numpy(np.float64) * 300.0)
    min_gap = (np.hypot(ex[:, None] - tx[None, :], ey[:, None] - ty[None, :]) - (er_hd[:, None] + tr_hd[None, :])).min(axis=1)
    gap_map = dict(zip(meta_df["event_id"], min_gap))
    unseen20 = np.array([gap_map[str(e)] >= 20_000.0 for e in tab["event_id"]], dtype=bool)

    y, eid, itype, dt0, dc, brv, y48, h48 = (
        tab["y"], tab["event_id"], tab["incid_type"], tab["dist_t0"], tab["dist_center"],
        tab["base_rank_valid"], tab["y48"], tab["has_48h"],
    )

    scores_p: dict[str, np.ndarray] = {}
    oods: dict[str, np.ndarray] = {}
    for mn, mdl in models.items():
        _, p, ood = _score_cubes(mdl, cubes, tab)
        scores_p[mn] = p
        oods[mn] = ood

    candidates: list[tuple[str, np.ndarray, bool]] = [
        ("within_grid_rank_v1", tab["base_rank"], False),
        ("rothermel_ros_head", tab["base_ros"], False),
        ("rothermel_ir", tab["base_ir"], False),
    ]
    for mn in models:
        candidates.append((mn, scores_p[mn], True))
    if all(k in scores_p for k in ("logistic_core_sp", "lgbm_core_sp", "dilated_net_core_sp")):
        candidates.append(("ens_core_lr_lgb_dnet", (scores_p["logistic_core_sp"] + scores_p["lgbm_core_sp"] + scores_p["dilated_net_core_sp"]) / 3.0, True))
    if all(k in scores_p for k in ("logistic_ext_sp", "xgb_ext_sp", "dilated_net_ext_sp")):
        candidates.append(("ens_ext_lr_xgb_dnet", (scores_p["logistic_ext_sp"] + scores_p["xgb_ext_sp"] + scores_p["dilated_net_ext_sp"]) / 3.0, True))

    wf_all = (itype == "Wildfire") & brv
    slices = [
        ("wildfire_all", wf_all, y),
        ("wildfire_exp1200", wf_all & (dt0 <= 1200.0), y),
        ("wildfire_annulus", wf_all & (dc >= 0.25) & (dc <= 0.50), y),
        ("wildfire_unseen20km", wf_all & unseen20, y),
        ("wildfire_48h", wf_all & h48, y48),
        ("prescribed_all", (itype == "Prescribed Fire") & brv, y),
        ("prescribed_exp1200", (itype == "Prescribed Fire") & brv & (dt0 <= 1200.0), y),
    ]
    if year == 2014:
        slices.extend([
            ("wildfire_untouched_all", wf_all & (~touched_arr), y),
            ("wildfire_untouched_unseen20km", wf_all & (~touched_arr) & unseen20, y),
            ("wildfire_untouched_exp1200", wf_all & (~touched_arr) & (dt0 <= 1200.0), y),
        ])

    summary_rows, per_inc_wf = [], {}
    for sname, smask, target in slices:
        ref_pi = None
        for cname, csc, is_p in candidates:
            pi, s = evaluate_predictions_df(eid[smask], target[smask], csc[smask], is_probability=is_p)
            if sname == "wildfire_all":
                per_inc_wf[cname] = pi
            if cname == "within_grid_rank_v1":
                ref_pi = pi
            row: dict[str, Any] = {
                "cohort": cohort_name, "slice": sname, "model": cname,
                "n_incidents": int(s["n_incidents"]), "n_pixels": int(s["n_pixels"]),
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
                "corr_dist_center": _within_corr(eid, csc, dc, smask) if sname == "wildfire_all" else float("nan"),
                "corr_dist_t0": _within_corr(eid, csc, dt0, smask) if sname == "wildfire_all" else float("nan"),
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

    for sname in ("wildfire_all", "wildfire_exp1200", "wildfire_annulus", "wildfire_unseen20km", "prescribed_all"):
        sub = sum_df[sum_df["slice"] == sname].sort_values("inc_auc", ascending=False)
        print(f"\n--- {cohort_name} | {sname} (n={int(sub.iloc[0]['n_incidents'])}) ---")
        for r in sub.head(12).itertuples(index=False):
            ds = f"d={r.d_auc:+.4f}[{r.d_auc_lo:+.4f},{r.d_auc_hi:+.4f}]" if pd.notna(getattr(r, "d_auc", np.nan)) else "REF"
            bs = f"br={r.pooled_brier:.4f} ece={r.pooled_ece10:.4f}" if pd.notna(r.pooled_brier) else "rank-only"
            cc = f"cDC={r.corr_dist_center:+.3f}" if pd.notna(r.corr_dist_center) else ""
            print(f"  {r.model:24s} | AUC={r.inc_auc:.4f} cap20={r.inc_cap20:.4f} | {ds:27s} | {bs:20s} {cc}")

    # Rings, subgroups, reliability, per-incident
    cand_map = {n: (s, ip) for n, s, ip in candidates}
    focus = ["within_grid_rank_v1", "rothermel_ros_head", "logistic_core_sp", "lgbm_core_sp_wf", "lgbm_ext_pu", "xgb_ext_sp", "dilated_net_core_sp", "dilated_net_ext_sp", "unet_core_sp", "unet_ext_sp"]
    rings = [("(0,600]", 0.0, 600.0), ("(600,1200]", 600.0, 1200.0), ("(1200,2400]", 1200.0, 2400.0), ("(2400,4800]", 2400.0, 4800.0), (">4800", 4800.0, 1e9)]
    ring_rows = []
    for rlbl, lo, hi in rings:
        rm = wf_all & (dt0 > lo) & (dt0 <= hi)
        if rm.sum() < 20:
            continue
        for mn in focus:
            if mn in cand_map:
                sc, ip = cand_map[mn]
                _, sr = evaluate_predictions_df(eid[rm], y[rm], sc[rm], is_probability=ip)
                ring_rows.append({"cohort": cohort_name, "ring_m": rlbl, "model": mn, "n_incidents": int(sr["n_incidents"]), "n_pixels": int(sr["n_pixels"]), "prev": sr["prev_pooled"], "inc_auc": sr.get("inc_auc", float("nan")), "inc_ap": sr.get("inc_ap", float("nan")), "inc_cap20": sr.get("inc_capture_top20", float("nan"))})
    pd.DataFrame(ring_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_rings.csv", index=False)

    sub_rows = []
    for dn, da in (("macro_region", regions_arr), ("fuel_group", fuels_arr), ("season", seasons_arr)):
        for val in sorted(np.unique(da)):
            sm = wf_all & (da == val)
            if sm.sum() < 20:
                continue
            for mn in focus:
                if mn in cand_map:
                    sc, ip = cand_map[mn]
                    _, ss = evaluate_predictions_df(eid[sm], y[sm], sc[sm], is_probability=ip)
                    if ss["n_incidents"] >= 1:
                        sub_rows.append({"cohort": cohort_name, "dimension": dn, "group": str(val), "model": mn, "n_incidents": int(ss["n_incidents"]), "prev": ss["prev_pooled"], "inc_auc": ss.get("inc_auc", float("nan")), "inc_ap": ss.get("inc_ap", float("nan")), "inc_cap20": ss.get("inc_capture_top20", float("nan"))})
    pd.DataFrame(sub_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_subgroups.csv", index=False)

    rel_rows = []
    for mn in ("logistic_core_sp", "lgbm_ext_pu", "xgb_ext_sp", "dilated_net_core_sp", "dilated_net_ext_sp", "unet_core_sp", "unet_ext_sp"):
        if mn in cand_map:
            ece, bins = ece_10bin(y[wf_all], cand_map[mn][0][wf_all], 10)
            for b in bins:
                rel_rows.append({"cohort": cohort_name, "model": mn, "ece10": ece, **b})
    pd.DataFrame(rel_rows).to_csv(OUT_DIR / f"eval_{cohort_name}_reliability.csv", index=False)

    base_pi = per_inc_wf["within_grid_rank_v1"].rename(columns={"auc": "base_auc", "ap": "base_ap", "capture_top20": "base_cap20"})
    merged = base_pi[["event_id", "n_cells", "n_pos", "prev", "base_auc", "base_ap", "base_cap20"]]
    for mn in ("rothermel_ros_head", "logistic_core_sp", "lgbm_ext_pu", "xgb_ext_sp", "dilated_net_core_sp", "dilated_net_ext_sp", "unet_core_sp", "unet_ext_sp"):
        if mn in per_inc_wf:
            mp = per_inc_wf[mn][["event_id", "auc", "ap", "capture_top20"]].rename(columns={"auc": f"{mn}_auc", "ap": f"{mn}_ap", "capture_top20": f"{mn}_cap20"})
            merged = merged.merge(mp, on="event_id", how="left")
    merged.to_csv(OUT_DIR / f"eval_{cohort_name}_per_incident_wf.csv", index=False)


def eval_100m_windows(models: dict[str, LearnedPreventModel]) -> None:
    from scripts import p61_eval_100m

    p61_eval_100m.OUT_DIR = OUT_DIR
    p61_eval_100m.main()


def audit_cnn_boundaries(cubes23: list[dict[str, Any]], models: dict[str, LearnedPreventModel]) -> None:
    print("\n=== Spatial CNN Shift/Crop-Invariance & Boundary Leakage Audit (2023 cubes) ===", flush=True)
    out = {}
    for mn in ("dilated_net_core_sp", "dilated_net_ext_sp", "unet_core_sp", "unet_ext_sp"):
        if mn not in models:
            continue
        mdl = models[mn]
        fidx = np.array([ALL_FEATURES.index(k) for k in mdl.features], dtype=np.int32)
        med, mean, std = mdl.fill_medians, mdl.scaler_mean, np.maximum(mdl.scaler_std, 1e-8)
        crop_corrs, crop_maes, cdc_full, cdc_int = [], [], [], []
        with torch.no_grad():
            for c in cubes23[:60]:
                x = c["features"][fidx].astype(np.float64)
                xf = np.where(np.isfinite(x), x, med[:, None, None])
                xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8, 8).astype(np.float32)
                h, w = xs.shape[1], xs.shape[2]
                zf = mdl._torch_net(torch.from_numpy(xs[None])).numpy()[0]
                m = c["burnable_valid"]
                dc = c["dist_to_center_norm"]
                if m.sum() >= 15 and np.std(zf[m]) > 1e-6:
                    cdc_full.append(float(np.corrcoef(zf[m], dc[m])[0, 1]))
                if h >= 22 and w >= 22:
                    # Strictly interior mask >= 6 cells from cube edge
                    mi = m.copy()
                    mi[:6, :] = False; mi[-6:, :] = False; mi[:, :6] = False; mi[:, -6:] = False
                    if mi.sum() >= 10 and np.std(zf[mi]) > 1e-6 and np.std(dc[mi]) > 1e-6:
                        cdc_int.append(float(np.corrcoef(zf[mi], dc[mi])[0, 1]))
                    sub = xs[:, 4 : h - 4, 4 : w - 4]
                    zs = mdl._torch_net(torch.from_numpy(sub[None])).numpy()[0]
                    zc = zf[4 : h - 4, 4 : w - 4]
                    if zs.shape[0] >= 10 and zs.shape[1] >= 10:
                        zi, zo = zs[3:-3, 3:-3].ravel(), zc[3:-3, 3:-3].ravel()
                        if np.std(zi) > 1e-6 and np.std(zo) > 1e-6:
                            crop_corrs.append(float(np.corrcoef(zi, zo)[0, 1]))
                            crop_maes.append(float(np.mean(np.abs(zi - zo))))
        out[mn] = {
            "crop_vs_full_interior_corr": float(np.mean(crop_corrs)) if crop_corrs else float("nan"),
            "crop_vs_full_interior_mae": float(np.mean(crop_maes)) if crop_maes else float("nan"),
            "corr_dist_center_full": float(np.mean(cdc_full)) if cdc_full else float("nan"),
            "corr_dist_center_interior_ge6px": float(np.mean(cdc_int)) if cdc_int else float("nan"),
        }
        print(f"  {mn:22s}: {out[mn]}", flush=True)
    (OUT_DIR / "cnn_boundary_audit_2023.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


def run_ablations_and_lmro(tr19_df: pd.DataFrame) -> None:
    print("\n=== Feature-Group Ablations & LMRO Geo Transfer (2019 spatial CV, lgbm_ext_pu) ===", flush=True)
    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    tr_meta = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].merge(tr19_df[["event_id", "spatial_fold_20km"]], on="event_id")
    cubes = load_year_cubes(2019, tr_meta)
    tab = build_tabular(cubes)
    X_all, y, fold, dt0, eids, itype, brv = tab["X"], tab["y"], tab["fold"], tab["dist_t0"], tab["event_id"], tab["incid_type"], tab["base_rank_valid"]

    # Ablations on EXT_SPATIAL (clean, zero 9km constants!)
    all_groups = {
        k: tuple(c for c in cols if c not in INCIDENT_CONSTANT_COLS)
        for k, cols in {**FEATURE_GROUPS_CORE, **FEATURE_GROUPS_EXTENDED}.items()
    }
    all_groups = {k: v for k, v in all_groups.items() if len(v) > 0}
    ext_sp_cols = [c for c in ALL_FEATURES if c not in INCIDENT_CONSTANT_COLS]

    def eval_cols(cols: list[str]) -> tuple[float, float, float, float]:
        fi = np.array([ALL_FEATURES.index(k) for k in cols], dtype=np.int32)
        oof = np.full(len(y), np.nan, dtype=np.float32)
        for f in range(5):
            tr, va = fold != f, fold == f
            wtr = _weights(y[tr], dt0[tr], eids[tr], "pu_ring")
            bst = lgb.train({
                "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                "seed": SEED + f, "num_threads": 4, "verbose": -1,
            }, lgb.Dataset(X_all[tr][:, fi], label=y[tr], weight=wtr), num_boost_round=160)
            oof[va] = bst.predict(X_all[va][:, fi], raw_score=True, num_threads=4).astype(np.float32)
        wf = (itype == "Wildfire") & brv
        _, sw = evaluate_predictions_df(eids[wf], y[wf], oof[wf], is_probability=False)
        _, se = evaluate_predictions_df(eids[wf & (dt0 <= 1200.0)], y[wf & (dt0 <= 1200.0)], oof[wf & (dt0 <= 1200.0)], is_probability=False)
        return sw["inc_auc"], sw["inc_ap"], sw["inc_capture_top20"], se["inc_auc"]

    fa, fap, fc20, fea = eval_cols(ext_sp_cols)
    rows = [{"experiment": "EXT_SPATIAL_FULL", "kind": "full", "n_features": len(ext_sp_cols), "wf_inc_auc": fa, "wf_inc_ap": fap, "wf_cap20": fc20, "wf_exp1200_auc": fea, "delta_auc_vs_full": 0.0}]
    print(f"  FULL EXT_SP ({len(ext_sp_cols)}): auc={fa:.4f} exp1200={fea:.4f}", flush=True)
    for gn, gc in all_groups.items():
        cols = [c for c in ext_sp_cols if c not in gc]
        a, ap, c20, ea = eval_cols(cols)
        rows.append({"experiment": f"drop_{gn}", "kind": "logo", "n_features": len(cols), "wf_inc_auc": a, "wf_inc_ap": ap, "wf_cap20": c20, "wf_exp1200_auc": ea, "delta_auc_vs_full": a - fa})
        print(f"  DROP {gn:18s}: auc={a:.4f} (d={a-fa:+.4f})", flush=True)
    cum: list[str] = []
    for gn in ("topo", "fuel", "canopy", "moisture", "weather", "physics", "context", "subgrid_fuel", "subgrid_structure"):
        if gn not in all_groups:
            continue
        cum.extend(all_groups[gn])
        a, ap, c20, ea = eval_cols(list(cum))
        rows.append({"experiment": f"add_{gn}", "kind": "forward", "n_features": len(cum), "wf_inc_auc": a, "wf_inc_ap": ap, "wf_cap20": c20, "wf_exp1200_auc": ea, "delta_auc_vs_full": a - fa})
    pd.DataFrame(rows).to_csv(OUT_DIR / "ablations_2019.csv", index=False)

    # LMRO geographic transfer (2019)
    reg_map = dict(zip(tr_meta["event_id"], tr_meta["macro_region"]))
    regs = np.array([reg_map[str(e)] for e in eids], dtype=object)
    core_sp = [c for c in ext_sp_cols if c in FEATURE_GROUPS_CORE["topo"] + FEATURE_GROUPS_CORE["fuel"] + FEATURE_GROUPS_CORE["canopy"] + FEATURE_GROUPS_CORE["moisture"] + FEATURE_GROUPS_CORE["weather"] + FEATURE_GROUPS_CORE["physics"] + FEATURE_GROUPS_CORE["context"]]
    lmro_rows = []
    for reg in sorted(np.unique(regs)):
        wf_va = (regs == reg) & (itype == "Wildfire") & brv
        tr = regs != reg
        if wf_va.sum() < 20:
            continue
        pi_b, sb = evaluate_predictions_df(eids[wf_va], y[wf_va], tab["base_rank"][wf_va], is_probability=False)
        if len(pi_b) < 2:
            continue
        _, sr = evaluate_predictions_df(eids[wf_va], y[wf_va], tab["base_ros"][wf_va], is_probability=False)
        ro = {"macro_region": str(reg), "n_wf_incidents": int(len(pi_b)), "base_rank_auc": sb["inc_auc"], "rothermel_auc": sr["inc_auc"]}
        for lbl, cols in (("lgbm_core_sp", core_sp), ("lgbm_ext_pu", ext_sp_cols)):
            fi = np.array([ALL_FEATURES.index(k) for k in cols], dtype=np.int32)
            wtr = _weights(y[tr], dt0[tr], eids[tr], "pu_ring")
            bst = lgb.train({
                "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                "seed": SEED, "num_threads": 4, "verbose": -1,
            }, lgb.Dataset(X_all[tr][:, fi], label=y[tr], weight=wtr), num_boost_round=160)
            pv = bst.predict(X_all[wf_va][:, fi], raw_score=True, num_threads=4)
            pi_m, sm = evaluate_predictions_df(eids[wf_va], y[wf_va], pv, is_probability=False)
            d = paired_bootstrap_delta(pi_m, pi_b, "auc", n_boot=2000, seed=SEED)
            ro.update({f"{lbl}_auc": sm["inc_auc"], f"{lbl}_d_auc": d["delta"], f"{lbl}_d_lo": d["lo"], f"{lbl}_d_hi": d["hi"]})
        lmro_rows.append(ro)
        print(f"  LMRO {str(reg):18s} (n={ro['n_wf_incidents']:2d}) | base={ro['base_rank_auc']:.4f} core={ro['lgbm_core_sp_auc']:.4f} ({ro['lgbm_core_sp_d_auc']:+.4f}) ext={ro['lgbm_ext_pu_auc']:.4f} ({ro['lgbm_ext_pu_d_auc']:+.4f})", flush=True)
    pd.DataFrame(lmro_rows).to_csv(OUT_DIR / "lmro_geo_transfer_2019.csv", index=False)


def main() -> None:
    t0 = time.perf_counter()
    models: dict[str, LearnedPreventModel] = {}
    for p in sorted(MODEL_DIR.iterdir()):
        if (p / "model_spec.json").is_file():
            models[p.name] = LearnedPreventModel(p)
    print(f"Loaded {len(models)} clean frozen 2019 checkpoints from {MODEL_DIR}.", flush=True)

    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    tr19_df = pd.read_csv(OUT_DIR / "train_2019_spatial_folds.csv")
    meta_23 = inv[(inv["year"] == 2023) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    meta_14 = inv[(inv["year"] == 2014) & (inv["status"] == "ok")].copy().reset_index(drop=True)

    eval_cohort("dev_2023", 2023, meta_23, models, tr19_df)
    eval_cohort("fresh_2014", 2014, meta_14, models, tr19_df)
    eval_100m_windows(models)
    audit_cnn_boundaries(load_year_cubes(2023, meta_23), models)
    run_ablations_and_lmro(tr19_df)
    print(f"\nAll clean evaluations, boundary audits & ablations finished in {time.perf_counter()-t0:.1f}s")


if __name__ == "__main__":
    main()
