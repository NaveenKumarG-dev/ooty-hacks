"""Phase 6.1 PREVENT: Feature-group ablations, leave-macro-region-out geographic transfer,
and spatial-CNN boundary/center-bias leakage audit (strictly inside 2019 CONUS).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
from scipy.special import expit

from fireline.prevent.eval import evaluate_predictions_df, paired_bootstrap_delta
from fireline.prevent.features import (
    ALL_FEATURES,
    CORE_FEATURES,
    FEATURE_GROUPS_CORE,
    FEATURE_GROUPS_EXTENDED,
)
from fireline.prevent.spatial_net import PreventDilatedNet, PreventUNet
from scripts.p61_train_cv import (
    DATA_DIR,
    MODEL_DIR,
    OUT_DIR,
    SEED,
    _exposure_weights,
    _fit_stats,
    build_tabular,
    fit_monotone_platt,
    load_year_cubes,
)


def _lgb_oof_eval(tab: dict[str, np.ndarray], feat_cols: list[str], weight_mode: str = "exp_decay") -> tuple[float, float, float, float]:
    fidx = np.array([ALL_FEATURES.index(k) for k in feat_cols], dtype=np.int32)
    X_all = tab["X"][:, fidx]
    y, fold, dt0, eids, itype, brv = tab["y"], tab["fold"], tab["dist_t0"], tab["event_id"], tab["incid_type"], tab["base_rank_valid"]
    oof_z = np.full(len(y), np.nan, dtype=np.float32)
    for f in range(5):
        tr = fold != f
        va = fold == f
        wtr = _exposure_weights(y[tr], dt0[tr], weight_mode)
        dtr = lgb.Dataset(X_all[tr], label=y[tr], weight=wtr, feature_name=feat_cols)
        bst = lgb.train({
            "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.04,
            "num_leaves": 31, "max_depth": 6, "min_child_samples": 60, "subsample": 0.8,
            "subsample_freq": 1, "colsample_bytree": 0.8, "reg_alpha": 1.0, "reg_lambda": 5.0,
            "seed": SEED + f, "num_threads": 4, "verbose": -1,
        }, dtr, num_boost_round=220)
        oof_z[va] = bst.predict(X_all[va], raw_score=True, num_threads=4).astype(np.float32)
    a, b = fit_monotone_platt(oof_z, y)
    p = expit(a * oof_z + b)
    wf = (itype == "Wildfire") & brv
    _, s_wf = evaluate_predictions_df(eids[wf], y[wf], p[wf], is_probability=True)
    _, s_exp = evaluate_predictions_df(eids[wf & (dt0 <= 1200.0)], y[wf & (dt0 <= 1200.0)], p[wf & (dt0 <= 1200.0)], is_probability=True)
    return s_wf["inc_auc"], s_wf["inc_ap"], s_wf["inc_capture_top20"], s_exp["inc_auc"]


def main() -> None:
    t0 = time.perf_counter()
    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    folds_df = pd.read_csv(OUT_DIR / "train_2019_spatial_folds.csv")[["event_id", "spatial_fold_20km"]]
    tr_meta = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].merge(folds_df, on="event_id", how="inner")
    cubes = load_year_cubes(2019, tr_meta)
    tab = build_tabular(cubes, np.arange(len(ALL_FEATURES), dtype=np.int32))
    all_groups = {**FEATURE_GROUPS_CORE, **FEATURE_GROUPS_EXTENDED}

    # 1. Cumulative forward addition + leave-one-group-out ablation
    print("=== Feature-Group Ablations (2019 5-fold Spatial CV, lgbm_ext_exp) ===", flush=True)
    full_auc, full_ap, full_c20, full_eauc = _lgb_oof_eval(tab, list(ALL_FEATURES))
    ab_rows = [{
        "experiment": "ALL_FEATURES",
        "kind": "full",
        "n_features": len(ALL_FEATURES),
        "wf_inc_auc": full_auc,
        "wf_inc_ap": full_ap,
        "wf_cap20": full_c20,
        "wf_exp1200_auc": full_eauc,
        "delta_auc_vs_full": 0.0,
    }]
    print(f"  FULL ({len(ALL_FEATURES)} feats): auc={full_auc:.4f} ap={full_ap:.4f} cap20={full_c20:.4f} exp1200={full_eauc:.4f}", flush=True)

    # Leave-one-group-out
    for gname, gcols in all_groups.items():
        cols = [c for c in ALL_FEATURES if c not in gcols]
        auc, ap, c20, eauc = _lgb_oof_eval(tab, cols)
        ab_rows.append({
            "experiment": f"drop_{gname}",
            "kind": "logo",
            "n_features": len(cols),
            "wf_inc_auc": auc,
            "wf_inc_ap": ap,
            "wf_cap20": c20,
            "wf_exp1200_auc": eauc,
            "delta_auc_vs_full": auc - full_auc,
        })
        print(f"  DROP {gname:18s} ({len(cols):2d}): auc={auc:.4f} (d={auc-full_auc:+.4f}) exp1200={eauc:.4f}", flush=True)

    # Cumulative forward addition
    cum_cols: list[str] = []
    for gname in ("topo", "fuel", "canopy", "moisture", "weather", "physics", "context", "season", "subgrid_fuel", "subgrid_structure"):
        cum_cols.extend(all_groups[gname])
        auc, ap, c20, eauc = _lgb_oof_eval(tab, list(cum_cols))
        ab_rows.append({
            "experiment": f"add_{gname}",
            "kind": "forward",
            "n_features": len(cum_cols),
            "wf_inc_auc": auc,
            "wf_inc_ap": ap,
            "wf_cap20": c20,
            "wf_exp1200_auc": eauc,
            "delta_auc_vs_full": auc - full_auc,
        })
        print(f"  ADD  {gname:18s} ({len(cum_cols):2d}): auc={auc:.4f} ap={ap:.4f} cap20={c20:.4f} exp1200={eauc:.4f}", flush=True)

    pd.DataFrame(ab_rows).to_csv(OUT_DIR / "ablations_2019.csv", index=False)

    # 2. Leave-Macro-Region-Out (LMRO) geographic transfer strictly on 2019
    print("\n=== Leave-Macro-Region-Out Geographic Transfer (2019) ===", flush=True)
    reg_map = dict(zip(tr_meta["event_id"], tr_meta["macro_region"]))
    regions_arr = np.array([reg_map[str(e)] for e in tab["event_id"]], dtype=object)
    core_idx = np.array([ALL_FEATURES.index(k) for k in CORE_FEATURES], dtype=np.int32)
    lmro_rows = []
    for reg in sorted(np.unique(regions_arr)):
        va = regions_arr == reg
        tr = ~va
        wf_va = va & (tab["incid_type"] == "Wildfire") & tab["base_rank_valid"]
        if wf_va.sum() == 0:
            continue
        pi_b, s_b = evaluate_predictions_df(tab["event_id"][wf_va], tab["y"][wf_va], tab["base_rank"][wf_va], is_probability=False)
        if len(pi_b) < 2:
            continue
        _, s_r = evaluate_predictions_df(tab["event_id"][wf_va], tab["y"][wf_va], tab["base_ros"][wf_va], is_probability=False)

        row_out = {
            "macro_region": str(reg),
            "n_wf_incidents": int(len(pi_b)),
            "base_rank_auc": s_b["inc_auc"],
            "base_rank_cap20": s_b["inc_capture_top20"],
            "rothermel_auc": s_r["inc_auc"],
        }
        for label, fidx in (("lgbm_core_exp", core_idx), ("lgbm_ext_exp", np.arange(len(ALL_FEATURES), dtype=np.int32))):
            wtr = _exposure_weights(tab["y"][tr], tab["dist_t0"][tr], "exp_decay")
            dtr = lgb.Dataset(tab["X"][tr][:, fidx], label=tab["y"][tr], weight=wtr)
            bst = lgb.train({
                "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.04,
                "num_leaves": 31, "max_depth": 6, "min_child_samples": 60, "subsample": 0.8,
                "subsample_freq": 1, "colsample_bytree": 0.8, "reg_alpha": 1.0, "reg_lambda": 5.0,
                "seed": SEED, "num_threads": 4, "verbose": -1,
            }, dtr, num_boost_round=220)
            p_va = bst.predict(tab["X"][wf_va][:, fidx], raw_score=True, num_threads=4)
            pi_m, s_m = evaluate_predictions_df(tab["event_id"][wf_va], tab["y"][wf_va], p_va, is_probability=False)
            delta = paired_bootstrap_delta(pi_m, pi_b, "auc", n_boot=2000, seed=SEED)
            row_out[f"{label}_auc"] = s_m["inc_auc"]
            row_out[f"{label}_cap20"] = s_m["inc_capture_top20"]
            row_out[f"{label}_d_auc"] = delta["delta"]
            row_out[f"{label}_d_lo"] = delta["lo"]
            row_out[f"{label}_d_hi"] = delta["hi"]
        lmro_rows.append(row_out)
        print(
            f"  {str(reg):18s} (n={row_out['n_wf_incidents']:2d}) | base={row_out['base_rank_auc']:.4f} roth={row_out['rothermel_auc']:.4f} "
            f"| core={row_out['lgbm_core_exp_auc']:.4f} ({row_out['lgbm_core_exp_d_auc']:+.4f}) "
            f"| ext={row_out['lgbm_ext_exp_auc']:.4f} ({row_out['lgbm_ext_exp_d_auc']:+.4f})",
            flush=True,
        )
    pd.DataFrame(lmro_rows).to_csv(OUT_DIR / "lmro_geo_transfer_2019.csv", index=False)

    # 3. Spatial CNN shift-invariance / boundary-padding leakage check (on frozen 2019 models)
    print("\n=== Spatial CNN Shift/Center-Bias Leakage Audit ===", flush=True)
    cnn_audit = {}
    for mname, cls in (("dilated_net_ext", PreventDilatedNet), ("unet_ext", PreventUNet)):
        mdir = MODEL_DIR / mname
        if not (mdir / "model_spec.json").is_file():
            continue
        spec = json.loads((mdir / "model_spec.json").read_text())
        net = cls(in_channels=len(spec["features"]), **spec.get("arch_kwargs", {}))
        net.load_state_dict(torch.load(mdir / spec["artifact_file"], map_location="cpu", weights_only=True))
        net.eval()
        med = np.asarray(spec["train_medians"], dtype=np.float64)
        mean = np.asarray(spec["scaler_mean"], dtype=np.float64)
        std = np.asarray(spec["scaler_std"], dtype=np.float64)

        corrs = []
        max_diffs = []
        center_corrs = []
        with torch.no_grad():
            for c in cubes[:40]:
                x = c["features"].astype(np.float64)
                xf = np.where(np.isfinite(x), x, med[:, None, None])
                xs = np.clip((xf - mean[:, None, None]) / np.maximum(std[:, None, None], 1e-8), -8, 8).astype(np.float32)
                h, wd = xs.shape[1], xs.shape[2]
                z_full = net(torch.from_numpy(xs[None])).numpy()[0]
                m = c["burnable_valid"]
                if m.sum() >= 10 and np.std(z_full[m]) > 1e-6:
                    center_corrs.append(float(np.corrcoef(z_full[m], c["dist_to_center_norm"][m])[0, 1]))
                if h >= 20 and wd >= 20:
                    sub = xs[:, 4 : h - 4, 4 : wd - 4]
                    z_sub = net(torch.from_numpy(sub[None])).numpy()[0]
                    z_crop = z_full[4 : h - 4, 4 : wd - 4]
                    # Compare strictly interior cells (far from both original and cropped edge)
                    if z_sub.shape[0] >= 8 and z_sub.shape[1] >= 8:
                        zi = z_sub[2:-2, 2:-2].ravel()
                        zo = z_crop[2:-2, 2:-2].ravel()
                        if np.std(zi) > 1e-6 and np.std(zo) > 1e-6:
                            corrs.append(float(np.corrcoef(zi, zo)[0, 1]))
                            max_diffs.append(float(np.mean(np.abs(zi - zo))))
        cnn_audit[mname] = {
            "crop_vs_full_interior_corr_mean": float(np.mean(corrs)) if corrs else float("nan"),
            "crop_vs_full_interior_mae": float(np.mean(max_diffs)) if max_diffs else float("nan"),
            "pred_vs_dist_to_center_corr_mean": float(np.mean(center_corrs)) if center_corrs else float("nan"),
        }
        print(f"  {mname}: {cnn_audit[mname]}", flush=True)

    (OUT_DIR / "cnn_boundary_audit_2019.json").write_text(json.dumps(cnn_audit, indent=2), encoding="utf-8")
    print(f"\nAblations & geo transfer completed in {time.perf_counter()-t0:.1f}s")


if __name__ == "__main__":
    main()
