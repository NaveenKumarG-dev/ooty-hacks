"""Phase 6.1 PREVENT: Training & 5-fold Spatially-Buffered CV strictly on 2019 CONUS.

ZERO access to 2023 dev, 2014 fresh, or locked 2024 holdout.
All scalers, medians, monotone Platt calibrators, and model weights are fitted
strictly on 2019 training folds and saved for single-pass evaluation after freezing.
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
import torch.nn.functional as F
import xgboost as xgb
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from fireline.prevent.eval import evaluate_predictions_df, paired_bootstrap_delta
from fireline.prevent.features import ALL_FEATURES, CORE_FEATURES, FORBIDDEN_LEAKAGE_FEATURES
from fireline.prevent.spatial_net import PreventDilatedNet, PreventUNet

DATA_DIR = Path("artifacts/prevent_p61")
MODEL_DIR = DATA_DIR / "models"
OUT_DIR = Path("reports/phase_6_1")

SEED = 2026
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def fit_monotone_platt(logits: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Fit monotone Platt scaling sigmoid(a * z + b) with strict constraint a >= 1e-4."""
    z = np.asarray(logits, dtype=np.float64)
    yt = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(z) & np.isfinite(yt)
    z, yt = z[ok], yt[ok]
    if len(z) < 20 or yt.std() == 0:
        return 1.0, 0.0

    def nll(params: np.ndarray) -> float:
        a, b = params
        p = np.clip(expit(a * z + b), 1e-7, 1.0 - 1e-7)
        return float(-np.mean(yt * np.log(p) + (1.0 - yt) * np.log(1.0 - p)))

    res = minimize(nll, x0=np.array([1.0, 0.0]), bounds=[(1e-4, 10.0), (-10.0, 10.0)], method="L-BFGS-B")
    a, b = float(res.x[0]), float(res.x[1])
    return a, b


def _check_no_leakage_cols(cols: list[str]) -> None:
    bad = sorted(set(cols) & FORBIDDEN_LEAKAGE_FEATURES)
    if bad:
        raise ValueError(f"LEAKAGE DETECTED in feature columns: {bad}")


def load_year_cubes(year: int, df_meta: pd.DataFrame) -> list[dict[str, Any]]:
    if int(year) == 2024:
        raise ValueError("REFUSED: 2024 is strictly locked")
    cdir = DATA_DIR / f"cubes_{year}"
    cubes = []
    for row in df_meta.itertuples(index=False):
        p = cdir / f"{row.event_id}.npz"
        if not p.is_file():
            continue
        with np.load(p) as d:
            cubes.append({
                "event_id": str(row.event_id),
                "year": int(row.year),
                "incid_type": str(row.incid_type),
                "macro_region": str(row.macro_region),
                "month": int(row.month),
                "has_step_48h": bool(row.has_step_48h),
                "spatial_fold": int(getattr(row, "spatial_fold_20km", -1)),
                "features": d["features"].astype(np.float32),
                "burnable_valid": d["burnable_valid"].astype(bool),
                "valid_final_any": d["valid_final_any"].astype(bool),
                "y_init": d["y_init"].astype(bool),
                "y_48h": d["y_48h"].astype(bool),
                "y_final": d["y_final"].astype(bool),
                "dist_to_t0_m": d["dist_to_t0_m"].astype(np.float32),
                "dist_to_center_norm": d["dist_to_center_norm"].astype(np.float32),
                "base_within_grid_rank_v1": d["base_within_grid_rank_v1"].astype(np.float32),
                "base_within_grid_rank_valid": d["base_within_grid_rank_valid"].astype(bool),
                "base_rothermel_ros_head_ms": d["base_rothermel_ros_head_ms"].astype(np.float32),
                "base_rothermel_ir": d["base_rothermel_ir"].astype(np.float32),
            })
    return cubes


def build_tabular(cubes: list[dict[str, Any]], feat_idx: np.ndarray, max_cells_per_inc: int | None = None, seed: int = SEED) -> dict[str, np.ndarray]:
    """Flatten valid post-issue unburned burnable cells across incidents."""
    rng = np.random.default_rng(seed)
    xs, ys, y48s, dts, dcs, folds, eids, itypes, h48s, b_rank, b_ros, b_ir, b_rvalid = (
        [], [], [], [], [], [], [], [], [], [], [], [], []
    )
    inc_idx_list = []
    for gi, c in enumerate(cubes):
        m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
        if m.sum() == 0:
            continue
        ri, ci = np.where(m)
        if max_cells_per_inc is not None and len(ri) > max_cells_per_inc:
            # Stratified subsampling preserving ALL positives when huge cube
            pos_sel = np.flatnonzero(c["y_final"][ri, ci])
            neg_sel = np.flatnonzero(~c["y_final"][ri, ci])
            keep_neg = min(len(neg_sel), max(1, max_cells_per_inc - len(pos_sel)))
            chosen_neg = rng.choice(neg_sel, size=keep_neg, replace=False)
            pick = np.sort(np.concatenate([pos_sel, chosen_neg]))
            ri, ci = ri[pick], ci[pick]
        n = len(ri)
        x_sub = c["features"][feat_idx][:, ri, ci].T
        xs.append(x_sub)
        ys.append(c["y_final"][ri, ci].astype(np.int8))
        y48s.append(c["y_48h"][ri, ci].astype(np.int8))
        dts.append(c["dist_to_t0_m"][ri, ci])
        dcs.append(c["dist_to_center_norm"][ri, ci])
        folds.append(np.full(n, c["spatial_fold"], dtype=np.int32))
        eids.append(np.full(n, c["event_id"], dtype=object))
        itypes.append(np.full(n, c["incid_type"], dtype=object))
        h48s.append(np.full(n, c["has_step_48h"], dtype=bool))
        b_rank.append(c["base_within_grid_rank_v1"][ri, ci])
        b_rvalid.append(c["base_within_grid_rank_valid"][ri, ci])
        b_ros.append(c["base_rothermel_ros_head_ms"][ri, ci])
        b_ir.append(c["base_rothermel_ir"][ri, ci])
        inc_idx_list.append(np.full(n, gi, dtype=np.int32))

    return {
        "X": np.concatenate(xs, axis=0).astype(np.float32),
        "y": np.concatenate(ys, axis=0),
        "y48": np.concatenate(y48s, axis=0),
        "dist_t0": np.concatenate(dts, axis=0),
        "dist_center": np.concatenate(dcs, axis=0),
        "fold": np.concatenate(folds, axis=0),
        "event_id": np.concatenate(eids, axis=0),
        "incid_type": np.concatenate(itypes, axis=0),
        "has_48h": np.concatenate(h48s, axis=0),
        "base_rank": np.concatenate(b_rank, axis=0),
        "base_rank_valid": np.concatenate(b_rvalid, axis=0),
        "base_ros": np.concatenate(b_ros, axis=0),
        "base_ir": np.concatenate(b_ir, axis=0),
        "inc_idx": np.concatenate(inc_idx_list, axis=0),
    }


def _exposure_weights(y: np.ndarray, dist_t0: np.ndarray, mode: str, event_ids: np.ndarray | None = None) -> np.ndarray:
    """Scientifically grounded exposure / PU / incident-balanced sample weighting."""
    if mode == "uniform":
        return np.ones(len(y), dtype=np.float32)
    if mode == "exp_decay":
        w_neg = 1.0 / (1.0 + (dist_t0 / 1500.0) ** 2)
        return np.where(y == 1, 1.0, np.clip(w_neg, 0.05, 1.0)).astype(np.float32)
    if mode == "pu_ring":
        w_neg = np.where(dist_t0 <= 1200.0, 1.0, np.where(dist_t0 <= 2400.0, 0.5, 0.10))
        return np.where(y == 1, 1.0, w_neg).astype(np.float32)
    if mode in ("inc_bal", "inc_exp_bal"):
        if event_ids is None:
            raise ValueError("event_ids required for incident-balanced weighting")
        _, inv, cnts = np.unique(event_ids, return_inverse=True, return_counts=True)
        # Inverse incident size weighting (equal total weight per incident, normalized to mean=1)
        w_inc = 1.0 / np.maximum(cnts[inv].astype(np.float64), 1.0)
        if mode == "inc_exp_bal":
            w_exp = np.where(y == 1, 1.0, np.clip(1.0 / (1.0 + (dist_t0 / 1500.0) ** 2), 0.10, 1.0))
            w_inc = w_inc * w_exp
        w_inc = w_inc / max(float(w_inc.mean()), 1e-12)
        return w_inc.astype(np.float32)
    raise ValueError(f"Unknown weight mode {mode}")


def _rank_groups_capped(event_ids: np.ndarray, y: np.ndarray, max_per_group: int = 8000, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Return sorted row indices and group counts capped at max_per_group (LightGBM query limit=10k).

    Also drops degenerate incidents with 0 positives or 0 negatives (zero pairwise ranking signal).
    """
    rng = np.random.default_rng(seed)
    idx_parts = []
    counts = []
    for eid in sorted(np.unique(event_ids)):
        pos_all = np.flatnonzero(event_ids == eid)
        ys = y[pos_all]
        if ys.sum() == 0 or ys.sum() == len(ys):
            continue
        if len(pos_all) > max_per_group:
            p_idx = pos_all[ys == 1]
            n_idx = pos_all[ys == 0]
            if len(p_idx) >= max_per_group // 2:
                p_keep = rng.choice(p_idx, size=max_per_group // 2, replace=False)
                n_keep = rng.choice(n_idx, size=max_per_group - len(p_keep), replace=False)
            else:
                p_keep = p_idx
                n_keep = rng.choice(n_idx, size=min(len(n_idx), max_per_group - len(p_keep)), replace=False)
            chosen = np.sort(np.concatenate([p_keep, n_keep]))
        else:
            chosen = pos_all
        idx_parts.append(chosen)
        counts.append(len(chosen))
    return np.concatenate(idx_parts), np.array(counts, dtype=np.int32)


def _incident_center_matrix(X: np.ndarray, event_ids: np.ndarray) -> np.ndarray:
    """Subtract each incident's own valid mean per feature (removes cross-incident weather/size confounding)."""
    Xc = X.copy()
    for eid in np.unique(event_ids):
        m = event_ids == eid
        sub = X[m]
        mu = np.nanmean(sub, axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        Xc[m] = sub - mu[None, :]
    return Xc


def _fit_stats(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    std = Xf.std(axis=0)
    std = np.where(std > 1e-8, std, 1.0)
    p01 = np.nanpercentile(X, 1, axis=0)
    p99 = np.nanpercentile(X, 99, axis=0)
    p01 = np.where(np.isfinite(p01), p01, mean - 3 * std)
    p99 = np.where(np.isfinite(p99), p99, mean + 3 * std)
    return med, mean, std, p01, p99


def _train_spatial_net(
    arch: str,
    train_cubes: list[dict[str, Any]],
    val_cubes: list[dict[str, Any]],
    feat_idx: np.ndarray,
    med: np.ndarray,
    mean: np.ndarray,
    std: np.ndarray,
    weight_mode: str = "exp_decay",
    epochs: int = 28,
    seed: int = SEED,
) -> tuple[torch.nn.Module, dict[str, np.ndarray]]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    n_ch = len(feat_idx)
    if arch == "dilated_net":
        net: torch.nn.Module = PreventDilatedNet(n_ch, hidden=32, dropout=0.15).to(DEVICE)
    elif arch == "unet":
        net = PreventUNet(n_ch, base=24, dropout=0.15).to(DEVICE)
    else:
        raise ValueError(arch)

    def prep(c: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        x = c["features"][feat_idx].astype(np.float64)
        xf = np.where(np.isfinite(x), x, med[:, None, None])
        xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8.0, 8.0).astype(np.float32)
        m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
        y = c["y_final"].astype(np.float32)
        if weight_mode == "exp_decay":
            wn = 1.0 / (1.0 + (c["dist_to_t0_m"] / 1500.0) ** 2)
            w = np.where(y > 0.5, 1.0, np.clip(wn, 0.05, 1.0)).astype(np.float32)
        else:
            w = np.ones_like(y, dtype=np.float32)
        w = w * m.astype(np.float32)
        return xs, y, m.astype(np.float32), w

    tr_items = [prep(c) for c in train_cubes if (c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]).sum() >= 2]
    va_items = [(c["event_id"], *prep(c)) for c in val_cubes if (c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]).sum() >= 2]

    # Positive class balance gently capped (computed strictly on train)
    tot_pos = sum(float((y * m).sum()) for _, y, m, _ in tr_items)
    tot_neg = sum(float(((1 - y) * m).sum()) for _, y, m, _ in tr_items)
    pos_w = float(np.clip(tot_neg / max(tot_pos, 1.0) * 0.35, 1.0, 4.0))

    opt = torch.optim.AdamW(net.parameters(), lr=1.5e-3, weight_decay=2e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    rng = np.random.default_rng(seed)

    best_loss = float("inf")
    best_state = {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}

    for ep in range(epochs):
        net.train()
        order = rng.permutation(len(tr_items))
        for idx in order:
            xs, y, m, w = tr_items[int(idx)]
            h, wd = xs.shape[1], xs.shape[2]
            # Anti-center-bias random spatial cropping during training!
            ch_h = min(h, 24)
            ch_w = min(wd, 24)
            if h > ch_h:
                r0 = int(rng.integers(0, h - ch_h + 1))
                xs, y, m, w = xs[:, r0 : r0 + ch_h, :], y[r0 : r0 + ch_h, :], m[r0 : r0 + ch_h, :], w[r0 : r0 + ch_h, :]
            if wd > ch_w:
                c0 = int(rng.integers(0, wd - ch_w + 1))
                xs, y, m, w = xs[:, :, c0 : c0 + ch_w], y[:, c0 : c0 + ch_w], m[:, c0 : c0 + ch_w], w[:, c0 : c0 + ch_w]
            ws = w.sum()
            if ws < 1.0:
                continue
            xt = torch.from_numpy(xs[None]).to(DEVICE)
            yt = torch.from_numpy(y[None]).to(DEVICE)
            wt = torch.from_numpy(w[None]).to(DEVICE)
            pw = torch.tensor(pos_w, device=DEVICE)
            opt.zero_grad(set_to_none=True)
            logits = net(xt)
            bce = F.binary_cross_entropy_with_logits(logits, yt, reduction="none", pos_weight=pw)
            loss = (bce * wt).sum() / ws
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
            opt.step()
        sched.step()

        if len(va_items) > 0 and (ep >= epochs // 2 or ep == epochs - 1):
            net.eval()
            vloss, vw = 0.0, 0.0
            with torch.no_grad():
                for _, xs, y, _, w in va_items:
                    ws = w.sum()
                    if ws < 1.0:
                        continue
                    xt = torch.from_numpy(xs[None]).to(DEVICE)
                    yt = torch.from_numpy(y[None]).to(DEVICE)
                    wt = torch.from_numpy(w[None]).to(DEVICE)
                    logits = net(xt)
                    bce = F.binary_cross_entropy_with_logits(logits, yt, reduction="none")
                    vloss += float((bce * wt).sum().item())
                    vw += float(ws)
            vl = vloss / max(vw, 1.0)
            if vl < best_loss:
                best_loss = vl
                best_state = {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}

    if len(va_items) > 0:
        net.load_state_dict({k: v.to(DEVICE) for k, v in best_state.items()})
    net.eval()

    preds: dict[str, np.ndarray] = {}
    with torch.no_grad():
        for eid, xs, _, m, _ in va_items:
            xt = torch.from_numpy(xs[None]).to(DEVICE)
            z = net(xt).cpu().numpy()[0]
            preds[eid] = z[m > 0.5]
    return net, preds


def _save_model_bundle(
    name: str,
    kind: str,
    features: list[str],
    artifact_file: str,
    cal_ab: tuple[float, float],
    stats: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    extra: dict[str, Any] | None = None,
) -> Path:
    mdir = MODEL_DIR / name
    mdir.mkdir(parents=True, exist_ok=True)
    med, mean, std, p01, p99 = stats
    spec: dict[str, Any] = {
        "model_id": name,
        "version": "phase61_prevent_v1",
        "kind": kind,
        "features": features,
        "artifact_file": artifact_file,
        "calibration_ab": [float(cal_ab[0]), float(cal_ab[1])],
        "train_medians": [float(v) for v in med],
        "scaler_mean": [float(v) for v in mean],
        "scaler_std": [float(v) for v in std],
        "train_p01": [float(v) for v in p01],
        "train_p99": [float(v) for v in p99],
        "ignition_probability": None,
        "score_semantics": (
            "Conditional relative/calibrated burn susceptibility within active-fire event cubes "
            "(NOT unconditional ignition probability)."
        ),
        "training_cohort": "PyroStack CONUS 2019 (locked 2024 excluded)",
    }
    if extra:
        spec.update(extra)
    (mdir / "model_spec.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return mdir


def _run_tabular_cv_and_freeze(
    name: str,
    kind: str,
    feat_names: list[str],
    tab: dict[str, np.ndarray],
    weight_mode: str = "uniform",
    wildfire_only: bool = False,
    freeze: bool = True,
    inc_center: bool = False,
    lgb_leaves: int = 15,
    lgb_depth: int = 4,
    lgb_reg_lambda: float = 20.0,
) -> tuple[np.ndarray, np.ndarray, float]:
    """5-fold spatial CV on 2019 + monotone Platt calibration + optional full-2019 freeze."""
    _check_no_leakage_cols(feat_names)
    t0 = time.perf_counter()
    X_raw, y, fold, dt0, eids, itype = tab["X"], tab["y"], tab["fold"], tab["dist_t0"], tab["event_id"], tab["incid_type"]
    X = _incident_center_matrix(X_raw, eids) if inc_center else X_raw
    oof_z = np.full(len(y), np.nan, dtype=np.float32)

    for f in range(5):
        tr = fold != f
        if wildfire_only:
            tr &= itype == "Wildfire"
        va = fold == f
        Xtr, ytr, dtr, etr = X[tr], y[tr], dt0[tr], eids[tr]
        Xva = X[va]
        wtr = _exposure_weights(ytr, dtr, weight_mode, event_ids=etr)

        if kind == "logistic":
            med, mean, std, _, _ = _fit_stats(Xtr)
            Xtr_s = np.clip((np.where(np.isfinite(Xtr), Xtr, med) - mean) / std, -8, 8)
            Xva_s = np.clip((np.where(np.isfinite(Xva), Xva, med) - mean) / std, -8, 8)
            clf = LogisticRegression(C=0.1, max_iter=500)
            clf.fit(Xtr_s, ytr, sample_weight=wtr)
            oof_z[va] = clf.decision_function(Xva_s).astype(np.float32)

        elif kind == "rf":
            med, _, _, _, _ = _fit_stats(Xtr)
            Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
            Xva_f = np.where(np.isfinite(Xva), Xva, med)
            # Subsample RF training rows deterministically for speed on large cubes
            rng = np.random.default_rng(SEED + f)
            if len(Xtr_f) > 80_000:
                sel = rng.choice(len(Xtr_f), 80_000, replace=False)
                Xtr_f, ytr_s, wtr_s = Xtr_f[sel], ytr[sel], wtr[sel]
            else:
                ytr_s, wtr_s = ytr, wtr
            rf = RandomForestClassifier(
                n_estimators=100, max_depth=10, min_samples_leaf=40,
                max_features="sqrt", n_jobs=4, random_state=SEED + f,
            )
            rf.fit(Xtr_f, ytr_s, sample_weight=wtr_s)
            pv = np.clip(rf.predict_proba(Xva_f)[:, 1], 1e-5, 1 - 1e-5)
            oof_z[va] = np.log(pv / (1 - pv)).astype(np.float32)

        elif kind == "lgbm_bin":
            dtrain = lgb.Dataset(Xtr, label=ytr, weight=wtr, feature_name=feat_names)
            params = {
                "objective": "binary",
                "metric": "binary_logloss",
                "learning_rate": 0.03,
                "num_leaves": lgb_leaves,
                "max_depth": lgb_depth,
                "min_child_samples": 100,
                "subsample": 0.8,
                "subsample_freq": 1,
                "colsample_bytree": 0.75,
                "reg_alpha": 2.0,
                "reg_lambda": lgb_reg_lambda,
                "seed": SEED + f,
                "num_threads": 4,
                "verbose": -1,
            }
            bst = lgb.train(params, dtrain, num_boost_round=240)
            oof_z[va] = bst.predict(Xva, raw_score=True, num_threads=4).astype(np.float32)

        elif kind == "lgbm_rank":
            ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
            # Only keep training incidents with >= 1 pos and >= 1 neg for LambdaRank
            dtrain = lgb.Dataset(Xtr[ord_tr], label=ytr[ord_tr], group=grp_tr, feature_name=feat_names)
            params = {
                "objective": "lambdarank",
                "metric": "ndcg",
                "ndcg_eval_at": [20],
                "learning_rate": 0.03,
                "num_leaves": lgb_leaves,
                "max_depth": lgb_depth,
                "min_child_samples": 100,
                "subsample": 0.8,
                "subsample_freq": 1,
                "colsample_bytree": 0.75,
                "reg_alpha": 2.0,
                "reg_lambda": lgb_reg_lambda,
                "seed": SEED + f,
                "num_threads": 4,
                "verbose": -1,
            }
            bst = lgb.train(params, dtrain, num_boost_round=200)
            oof_z[va] = bst.predict(Xva, raw_score=True, num_threads=4).astype(np.float32)

        elif kind == "xgb_bin":
            dtr_m = xgb.DMatrix(Xtr, label=ytr, weight=wtr, feature_names=feat_names)
            dva_m = xgb.DMatrix(Xva, feature_names=feat_names)
            params = {
                "objective": "binary:logistic",
                "eval_metric": "logloss",
                "learning_rate": 0.03,
                "max_depth": lgb_depth,
                "min_child_weight": 50,
                "subsample": 0.8,
                "colsample_bytree": 0.75,
                "reg_alpha": 2.0,
                "reg_lambda": lgb_reg_lambda,
                "tree_method": "hist",
                "device": "cpu",
                "nthread": 4,
                "seed": SEED + f,
            }
            bst = xgb.train(params, dtr_m, num_boost_round=240)
            oof_z[va] = bst.predict(dva_m, output_margin=True).astype(np.float32)

        elif kind == "xgb_rank":
            ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
            dtr_m = xgb.DMatrix(Xtr[ord_tr], label=ytr[ord_tr], feature_names=feat_names)
            dtr_m.set_group(grp_tr)
            dva_m = xgb.DMatrix(Xva, feature_names=feat_names)
            params = {
                "objective": "rank:pairwise",
                "learning_rate": 0.03,
                "max_depth": lgb_depth,
                "min_child_weight": 50,
                "subsample": 0.8,
                "colsample_bytree": 0.75,
                "reg_alpha": 2.0,
                "reg_lambda": lgb_reg_lambda,
                "tree_method": "hist",
                "device": "cpu",
                "nthread": 4,
                "seed": SEED + f,
            }
            bst = xgb.train(params, dtr_m, num_boost_round=200)
            oof_z[va] = bst.predict(dva_m, output_margin=True).astype(np.float32)
        else:
            raise ValueError(kind)

    # Monotone Platt calibration fitted on OOF logits (strictly 2019!)
    cal_mask = (itype == "Wildfire") if wildfire_only else np.ones(len(y), dtype=bool)
    a, b = fit_monotone_platt(oof_z[cal_mask], y[cal_mask])
    oof_p = expit(a * oof_z + b).astype(np.float32)
    elapsed = time.perf_counter() - t0

    if freeze:
        tr_all = (itype == "Wildfire") if wildfire_only else np.ones(len(y), dtype=bool)
        Xtr, ytr, dtr, etr = X[tr_all], y[tr_all], dt0[tr_all], eids[tr_all]
        wtr = _exposure_weights(ytr, dtr, weight_mode, event_ids=etr)
        stats = _fit_stats(Xtr)
        mdir = MODEL_DIR / name
        mdir.mkdir(parents=True, exist_ok=True)
        if kind == "logistic":
            med, mean, std, _, _ = stats
            Xtr_s = np.clip((np.where(np.isfinite(Xtr), Xtr, med) - mean) / std, -8, 8)
            clf = LogisticRegression(C=0.1, max_iter=500)
            clf.fit(Xtr_s, ytr, sample_weight=wtr)
            (mdir / "dummy.txt").write_text("inline_coef", encoding="utf-8")
            _save_model_bundle(
                name, "logistic", feat_names, "dummy.txt", (a, b), stats,
                {"coef": [float(v) for v in clf.coef_[0]], "intercept": float(clf.intercept_[0]), "weight_mode": weight_mode, "wildfire_only": wildfire_only, "incident_center": inc_center},
            )
        elif kind == "lgbm_bin":
            dtrain = lgb.Dataset(Xtr, label=ytr, weight=wtr, feature_name=feat_names)
            bst = lgb.train({
                "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                "num_leaves": lgb_leaves, "max_depth": lgb_depth, "min_child_samples": 100, "subsample": 0.8,
                "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": lgb_reg_lambda,
                "seed": SEED, "num_threads": 4, "verbose": -1,
            }, dtrain, num_boost_round=240)
            bst.save_model(str(mdir / "model.txt"))
            _save_model_bundle(name, "lightgbm", feat_names, "model.txt", (a, b), stats, {"objective": "binary", "weight_mode": weight_mode, "wildfire_only": wildfire_only, "incident_center": inc_center})
        elif kind == "lgbm_rank":
            ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
            dtrain = lgb.Dataset(Xtr[ord_tr], label=ytr[ord_tr], group=grp_tr, feature_name=feat_names)
            bst = lgb.train({
                "objective": "lambdarank", "metric": "ndcg", "ndcg_eval_at": [20], "learning_rate": 0.03,
                "num_leaves": lgb_leaves, "max_depth": lgb_depth, "min_child_samples": 100, "subsample": 0.8,
                "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": lgb_reg_lambda,
                "seed": SEED, "num_threads": 4, "verbose": -1,
            }, dtrain, num_boost_round=200)
            bst.save_model(str(mdir / "model.txt"))
            _save_model_bundle(name, "lightgbm", feat_names, "model.txt", (a, b), stats, {"objective": "lambdarank", "weight_mode": weight_mode, "wildfire_only": wildfire_only, "incident_center": inc_center})
        elif kind == "xgb_bin":
            dtr_m = xgb.DMatrix(Xtr, label=ytr, weight=wtr, feature_names=feat_names)
            bst = xgb.train({
                "objective": "binary:logistic", "eval_metric": "logloss", "learning_rate": 0.04,
                "max_depth": 5, "min_child_weight": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                "reg_alpha": 1.0, "reg_lambda": 5.0, "tree_method": "hist", "device": "cpu",
                "nthread": 4, "seed": SEED,
            }, dtr_m, num_boost_round=240)
            bst.save_model(str(mdir / "model.ubj"))
            _save_model_bundle(name, "xgboost", feat_names, "model.ubj", (a, b), stats, {"objective": "binary:logistic", "weight_mode": weight_mode, "wildfire_only": wildfire_only, "incident_center": inc_center})
        elif kind == "xgb_rank":
            ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
            dtr_m = xgb.DMatrix(Xtr[ord_tr], label=ytr[ord_tr], feature_names=feat_names)
            dtr_m.set_group(grp_tr)
            bst = xgb.train({
                "objective": "rank:pairwise", "learning_rate": 0.04, "max_depth": 5,
                "min_child_weight": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                "reg_alpha": 1.0, "reg_lambda": 5.0, "tree_method": "hist", "device": "cpu",
                "nthread": 4, "seed": SEED,
            }, dtr_m, num_boost_round=200)
            bst.save_model(str(mdir / "model.ubj"))
            _save_model_bundle(name, "xgboost", feat_names, "model.ubj", (a, b), stats, {"objective": "rank:pairwise", "weight_mode": weight_mode, "wildfire_only": wildfire_only, "incident_center": inc_center})

    return oof_z, oof_p, elapsed


def _summarize_cv(
    name: str,
    tab: dict[str, np.ndarray],
    scores: np.ndarray,
    is_prob: bool,
    elapsed: float,
    ref_wf_per_inc: pd.DataFrame | None = None,
) -> tuple[dict[str, Any], pd.DataFrame]:
    y, eid, itype, dt0, brv = tab["y"], tab["event_id"], tab["incid_type"], tab["dist_t0"], tab["base_rank_valid"]
    # Fair comparison subset: cells where baseline within_grid_rank_v1 is valid
    wf_mask = (itype == "Wildfire") & brv
    rx_mask = (itype == "Prescribed Fire") & brv
    exp_wf = wf_mask & (dt0 <= 1200.0)

    pi_wf, s_wf = evaluate_predictions_df(eid[wf_mask], y[wf_mask], scores[wf_mask], is_probability=is_prob)
    _, s_rx = evaluate_predictions_df(eid[rx_mask], y[rx_mask], scores[rx_mask], is_probability=is_prob)
    _, s_exp = evaluate_predictions_df(eid[exp_wf], y[exp_wf], scores[exp_wf], is_probability=is_prob)

    rec: dict[str, Any] = {
        "model": name,
        "train_s": round(elapsed, 2),
        "wf_n_inc": int(s_wf["n_incidents"]),
        "wf_inc_ap": s_wf.get("inc_ap", float("nan")),
        "wf_inc_auc": s_wf.get("inc_auc", float("nan")),
        "wf_cap20": s_wf.get("inc_capture_top20", float("nan")),
        "wf_cap40": s_wf.get("inc_capture_top40", float("nan")),
        "wf_pool_ap": s_wf.get("pooled_ap", float("nan")),
        "wf_pool_auc": s_wf.get("pooled_auc", float("nan")),
        "wf_pool_brier": s_wf.get("pooled_brier", float("nan")),
        "wf_pool_ece10": s_wf.get("pooled_ece10", float("nan")),
        "wf_exp1200_auc": s_exp.get("inc_auc", float("nan")),
        "wf_exp1200_ap": s_exp.get("inc_ap", float("nan")),
        "wf_exp1200_cap20": s_exp.get("inc_capture_top20", float("nan")),
        "rx_n_inc": int(s_rx["n_incidents"]),
        "rx_inc_ap": s_rx.get("inc_ap", float("nan")),
        "rx_inc_auc": s_rx.get("inc_auc", float("nan")),
        "rx_cap20": s_rx.get("inc_capture_top20", float("nan")),
    }
    if ref_wf_per_inc is not None:
        da = paired_bootstrap_delta(pi_wf, ref_wf_per_inc, "auc", n_boot=2000, seed=SEED)
        dp = paired_bootstrap_delta(pi_wf, ref_wf_per_inc, "ap", n_boot=2000, seed=SEED)
        dc = paired_bootstrap_delta(pi_wf, ref_wf_per_inc, "capture_top20", n_boot=2000, seed=SEED)
        rec["wf_d_auc"] = da["delta"]
        rec["wf_d_auc_lo"] = da["lo"]
        rec["wf_d_auc_hi"] = da["hi"]
        rec["wf_d_ap"] = dp["delta"]
        rec["wf_d_cap20"] = dc["delta"]
    return rec, pi_wf


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Using device: {DEVICE}", flush=True)

    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    folds_df = pd.read_csv(OUT_DIR / "train_2019_spatial_folds.csv")[["event_id", "spatial_fold_20km"]]
    tr_meta = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].merge(folds_df, on="event_id", how="inner")
    cubes = load_year_cubes(2019, tr_meta)
    print(f"Loaded {len(cubes)} 2019 CONUS cubes for spatial CV.", flush=True)

    core_idx = np.array([ALL_FEATURES.index(k) for k in CORE_FEATURES], dtype=np.int32)
    ext_idx = np.arange(len(ALL_FEATURES), dtype=np.int32)

    # Cap max cells per giant incident to 2500 during training matrix? Keep ALL valid cells for exact CV
    # unless memory > huge: compute exact cell count first.
    tab_ext = build_tabular(cubes, ext_idx, max_cells_per_inc=None)
    core_pos = np.array([ALL_FEATURES.index(k) for k in CORE_FEATURES], dtype=np.int32)
    tab_core = {**tab_ext, "X": tab_ext["X"][:, core_pos]}
    print(f"2019 eligible unburned burnable cells: {len(tab_ext['y']):,} (pos={int(tab_ext['y'].sum()):,}, rate={tab_ext['y'].mean():.4f})", flush=True)

    # Cache baselines
    results: list[dict[str, Any]] = []
    oof_store: dict[str, np.ndarray] = {}

    r_base, ref_wf_pi = _summarize_cv("within_grid_rank_v1", tab_core, tab_core["base_rank"], False, 0.0)
    results.append(r_base)
    print(f"[BASE] within_grid_rank_v1 | WF inc_auc={r_base['wf_inc_auc']:.4f} inc_ap={r_base['wf_inc_ap']:.4f} cap20={r_base['wf_cap20']:.4f} | exp1200_auc={r_base['wf_exp1200_auc']:.4f} | RX auc={r_base['rx_inc_auc']:.4f}", flush=True)

    for bname, bscores in (
        ("rothermel_ros_head", tab_core["base_ros"]),
        ("rothermel_ir", tab_core["base_ir"]),
        ("fine_load_only", tab_core["X"][:, list(CORE_FEATURES).index("fine_load_tac")]),
        ("slope_only", tab_core["X"][:, list(CORE_FEATURES).index("slope_deg")]),
    ):
        rb, _ = _summarize_cv(bname, tab_core, bscores, False, 0.0, ref_wf_pi)
        results.append(rb)
        print(f"[BASE] {bname:22s} | WF inc_auc={rb['wf_inc_auc']:.4f} (d={rb['wf_d_auc']:+.4f}) inc_ap={rb['wf_inc_ap']:.4f} cap20={rb['wf_cap20']:.4f} | exp1200_auc={rb['wf_exp1200_auc']:.4f} | RX auc={rb['rx_inc_auc']:.4f}", flush=True)

    # Tabular model suite (CORE + EXTENDED + incident-balanced + incident-centered + ranking!)
    specs = [
        ("logistic_core_unw", "logistic", list(CORE_FEATURES), tab_core, "uniform", False, True, False),
        ("logistic_core_exp", "logistic", list(CORE_FEATURES), tab_core, "exp_decay", False, True, False),
        ("logistic_core_inc", "logistic", list(CORE_FEATURES), tab_core, "inc_exp_bal", False, True, True),
        ("logistic_ext_inc", "logistic", list(ALL_FEATURES), tab_ext, "inc_exp_bal", False, True, True),
        ("rf_core_inc", "rf", list(CORE_FEATURES), tab_core, "inc_exp_bal", False, False, True),
        ("lgbm_core_unw", "lgbm_bin", list(CORE_FEATURES), tab_core, "uniform", False, True, False),
        ("lgbm_core_exp", "lgbm_bin", list(CORE_FEATURES), tab_core, "exp_decay", False, True, False),
        ("lgbm_core_inc", "lgbm_bin", list(CORE_FEATURES), tab_core, "inc_exp_bal", False, True, True),
        ("lgbm_core_pu", "lgbm_bin", list(CORE_FEATURES), tab_core, "pu_ring", False, True, False),
        ("lgbm_core_rank", "lgbm_rank", list(CORE_FEATURES), tab_core, "uniform", False, True, True),
        ("lgbm_core_wf_only", "lgbm_bin", list(CORE_FEATURES), tab_core, "inc_exp_bal", True, True, True),
        ("xgb_core_exp", "xgb_bin", list(CORE_FEATURES), tab_core, "exp_decay", False, True, False),
        ("xgb_core_inc", "xgb_bin", list(CORE_FEATURES), tab_core, "inc_exp_bal", False, True, True),
        ("xgb_core_rank", "xgb_rank", list(CORE_FEATURES), tab_core, "uniform", False, True, True),
        ("lgbm_ext_unw", "lgbm_bin", list(ALL_FEATURES), tab_ext, "uniform", False, True, False),
        ("lgbm_ext_exp", "lgbm_bin", list(ALL_FEATURES), tab_ext, "exp_decay", False, True, False),
        ("lgbm_ext_inc", "lgbm_bin", list(ALL_FEATURES), tab_ext, "inc_exp_bal", False, True, True),
        ("lgbm_ext_rank", "lgbm_rank", list(ALL_FEATURES), tab_ext, "uniform", False, True, True),
        ("xgb_ext_inc", "xgb_bin", list(ALL_FEATURES), tab_ext, "inc_exp_bal", False, True, True),
    ]

    for name, kind, fnames, tab, wmode, wf_only, do_freeze, ic in specs:
        oz, op, el = _run_tabular_cv_and_freeze(
            name, kind, fnames, tab, wmode, wf_only, freeze=do_freeze, inc_center=ic
        )
        oof_store[name] = oz
        rc, _ = _summarize_cv(name, tab, op, True, el, ref_wf_pi)
        results.append(rc)
        print(
            f"[TAB ] {name:22s} | {el:5.1f}s | WF inc_auc={rc['wf_inc_auc']:.4f} (d={rc['wf_d_auc']:+.4f} [{rc['wf_d_auc_lo']:+.4f},{rc['wf_d_auc_hi']:+.4f}]) "
            f"inc_ap={rc['wf_inc_ap']:.4f} cap20={rc['wf_cap20']:.4f} brier={rc['wf_pool_brier']:.4f} ece={rc['wf_pool_ece10']:.4f} | "
            f"exp1200_auc={rc['wf_exp1200_auc']:.4f} | RX auc={rc['rx_inc_auc']:.4f}",
            flush=True,
        )

    # Spatial neural networks (RTX 4050 CUDA) with anti-center-bias random cropping
    spatial_specs = [
        ("dilated_net_core", "dilated_net", core_idx, list(CORE_FEATURES), {"hidden": 32, "dropout": 0.15}),
        ("unet_core", "unet", core_idx, list(CORE_FEATURES), {"base": 24, "dropout": 0.15}),
        ("dilated_net_ext", "dilated_net", ext_idx, list(ALL_FEATURES), {"hidden": 32, "dropout": 0.15}),
        ("unet_ext", "unet", ext_idx, list(ALL_FEATURES), {"base": 24, "dropout": 0.15}),
    ]
    for name, arch, fidx, fnames, akw in spatial_specs:
        _check_no_leakage_cols(fnames)
        t0 = time.perf_counter()
        # Map (event_id) -> flat row positions in tab_ext
        eid_to_pos: dict[str, np.ndarray] = {}
        for eid_u in np.unique(tab_ext["event_id"]):
            eid_to_pos[str(eid_u)] = np.flatnonzero(tab_ext["event_id"] == eid_u)
        oof_z = np.full(len(tab_ext["y"]), np.nan, dtype=np.float32)

        for f in range(5):
            tr_c = [c for c in cubes if c["spatial_fold"] != f]
            va_c = [c for c in cubes if c["spatial_fold"] == f]
            Xtr_f = tab_ext["X"][tab_ext["fold"] != f][:, fidx]
            med, mean, std, _, _ = _fit_stats(Xtr_f)
            _, va_preds = _train_spatial_net(arch, tr_c, va_c, fidx, med, mean, std, weight_mode="exp_decay", epochs=26, seed=SEED + f)
            for eid_k, z_arr in va_preds.items():
                pos = eid_to_pos.get(eid_k)
                if pos is not None and len(pos) == len(z_arr):
                    oof_z[pos] = z_arr.astype(np.float32)

        a, b = fit_monotone_platt(oof_z, tab_ext["y"])
        oof_p = expit(a * oof_z + b).astype(np.float32)
        oof_store[name] = oof_z
        el = time.perf_counter() - t0
        rc, _ = _summarize_cv(name, tab_ext, oof_p, True, el, ref_wf_pi)
        results.append(rc)
        print(
            f"[CNN ] {name:22s} | {el:5.1f}s | WF inc_auc={rc['wf_inc_auc']:.4f} (d={rc['wf_d_auc']:+.4f} [{rc['wf_d_auc_lo']:+.4f},{rc['wf_d_auc_hi']:+.4f}]) "
            f"inc_ap={rc['wf_inc_ap']:.4f} cap20={rc['wf_cap20']:.4f} brier={rc['wf_pool_brier']:.4f} ece={rc['wf_pool_ece10']:.4f} | "
            f"exp1200_auc={rc['wf_exp1200_auc']:.4f} | RX auc={rc['rx_inc_auc']:.4f}",
            flush=True,
        )

        # Freeze full-2019 spatial model (deterministic fixed epoch count 24)
        stats_full = _fit_stats(tab_ext["X"][:, fidx])
        net_full, _ = _train_spatial_net(arch, cubes, [], fidx, stats_full[0], stats_full[1], stats_full[2], weight_mode="exp_decay", epochs=24, seed=SEED)
        mdir = MODEL_DIR / name
        mdir.mkdir(parents=True, exist_ok=True)
        torch.save(net_full.state_dict(), mdir / "model.pt")
        _save_model_bundle(name, arch, fnames, "model.pt", (a, b), stats_full, {"arch_kwargs": akw, "weight_mode": "exp_decay"})

    # Check diversity blend on OOF (purely inside 2019 CV)
    blend_pairs = [
        ("blend_core_lr_lgbm_xgb", ["logistic_core_inc", "lgbm_core_inc", "xgb_core_inc"]),
        ("blend_core_lgbm_xgb_cnn", ["lgbm_core_inc", "xgb_core_inc", "dilated_net_core"]),
        ("blend_ext_lr_lgbm_xgb", ["logistic_ext_inc", "lgbm_ext_inc", "xgb_ext_inc"]),
        ("blend_ext_lgbm_xgb_cnn", ["lgbm_ext_inc", "xgb_ext_inc", "dilated_net_ext"]),
        ("blend_ext_inc_rank", ["lgbm_ext_inc", "lgbm_ext_rank"]),
    ]
    for bname, members in blend_pairs:
        if all(m in oof_store for m in members):
            zs = [oof_store[m] for m in members]
            # Standardize logits on 2019 OOF before equal averaging
            z_std = []
            for z in zs:
                mu = np.nanmean(z)
                sd = max(float(np.nanstd(z)), 1e-6)
                z_std.append((z - mu) / sd)
            zb = np.mean(z_std, axis=0)
            ab = fit_monotone_platt(zb, tab_ext["y"])
            pb = expit(ab[0] * zb + ab[1]).astype(np.float32)
            rb, _ = _summarize_cv(bname, tab_ext, pb, True, 0.0, ref_wf_pi)
            results.append(rb)
            print(
                f"[ENS ] {bname:22s} | WF inc_auc={rb['wf_inc_auc']:.4f} (d={rb['wf_d_auc']:+.4f} [{rb['wf_d_auc_lo']:+.4f},{rb['wf_d_auc_hi']:+.4f}]) "
                f"inc_ap={rb['wf_inc_ap']:.4f} cap20={rb['wf_cap20']:.4f} brier={rb['wf_pool_brier']:.4f} | exp1200_auc={rb['wf_exp1200_auc']:.4f}",
                flush=True,
            )

    res_df = pd.DataFrame(results)
    res_df.to_csv(OUT_DIR / "cv_2019_results.csv", index=False)

    # Save OOF logits for diagnostic plots & calibration analysis (2019 only)
    np.savez_compressed(
        DATA_DIR / "oof_2019_logits.npz",
        y=tab_ext["y"],
        event_id=tab_ext["event_id"].astype(str),
        incid_type=tab_ext["incid_type"].astype(str),
        dist_t0=tab_ext["dist_t0"],
        base_rank=tab_ext["base_rank"],
        base_rank_valid=tab_ext["base_rank_valid"],
        **{f"z_{k}": v for k, v in oof_store.items()},
    )
    print(f"\nSaved {OUT_DIR / 'cv_2019_results.csv'} and {MODEL_DIR}")


if __name__ == "__main__":
    main()
