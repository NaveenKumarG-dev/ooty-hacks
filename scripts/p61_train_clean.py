"""Phase 6.1 PREVENT — Clean, Zero-Shortcut Training & 5-Fold Spatial Block CV (2019 CONUS).

Key anti-leakage controls (informed by our caught `incident_center` triangulation audit!):
- ZERO `incident_center` transformation (eliminates IEEE-754 constant-noise & linear-gradient
  bounding-box center triangulation!).
- Compares 3 transparent feature tiers:
    * `STATIC_LOCAL` — 30 m LANDFIRE terrain, TPI, fuel model, canopy cover (zero weather/season)
    * `CORE_SPATIAL` — Phase 6 100 m-compatible features WITH spatially varying fuel/terrain/wind/moisture,
                       EXCLUDING spatially constant 9 km ERA5 scalars & day-of-year (prevents incident memorization!)
    * `CORE_FULL`    — All Phase 6 100 m-compatible features (for exact ablation of constant weather/season)
    * `EXT_SPATIAL`  — Native 300 m PyroStack features (incl. 30 m sub-grid fuel fractions, canopy height/CBD, roads),
                       EXCLUDING spatially constant 9 km scalars & season
    * `EXT_FULL`     — All 75 native 300 m features
- Logs `corr(pred, dist_center)`, `corr(pred, dist_t0)`, `exp1200_auc`, and
  `center_annulus_auc` (`dist_center in [0.25, 0.50]`) for EVERY model to detect any shortcut!
- STRICTLY NO 2023, 2014, or locked 2024 access during training/selection.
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
MODEL_DIR = DATA_DIR / "models_clean"
OUT_DIR = Path("reports/phase_6_1")
SEED = 2026
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Spatially constant across a 9x9 km cube (9 km ERA5 + incident day-of-year)
INCIDENT_CONSTANT_COLS = frozenset({
    "temperature_c", "dewpoint_c", "surface_pressure_hpa", "precip_24h_mm",
    "rh_pct", "vpd_kpa", "burning_dryness_index", "doy_sin", "doy_cos",
})

# Strictly static local landscape features (zero weather/moisture/season)
STATIC_LOCAL_CORE = [
    c for c in CORE_FEATURES
    if c not in INCIDENT_CONSTANT_COLS
    and not c.startswith(("dead_fm_", "live_", "m1_over_", "wind_", "upslope_", "rothermel_", "effective_wind"))
]
CORE_SPATIAL = [c for c in CORE_FEATURES if c not in INCIDENT_CONSTANT_COLS]
CORE_FULL = list(CORE_FEATURES)
EXT_SPATIAL = [c for c in ALL_FEATURES if c not in INCIDENT_CONSTANT_COLS]
EXT_FULL = list(ALL_FEATURES)


def fit_monotone_platt(logits: np.ndarray, y: np.ndarray) -> tuple[float, float]:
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
    return float(res.x[0]), float(res.x[1])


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


def build_tabular(cubes: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    xs, ys, y48s, dts, dcs, folds, eids, itypes, h48s, b_rank, b_ros, b_ir, b_rvalid = (
        [], [], [], [], [], [], [], [], [], [], [], [], []
    )
    for c in cubes:
        m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
        if m.sum() == 0:
            continue
        ri, ci = np.where(m)
        n = len(ri)
        xs.append(c["features"][:, ri, ci].T)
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
    }


def _weights(y: np.ndarray, dist_t0: np.ndarray, event_ids: np.ndarray, mode: str) -> np.ndarray:
    if mode == "uniform":
        return np.ones(len(y), dtype=np.float32)
    if mode == "exp_decay":
        wn = np.clip(1.0 / (1.0 + (dist_t0 / 1500.0) ** 2), 0.10, 1.0)
        return np.where(y == 1, 1.0, wn).astype(np.float32)
    if mode == "inc_bal":
        _, inv, cnts = np.unique(event_ids, return_inverse=True, return_counts=True)
        w = 1.0 / np.maximum(cnts[inv].astype(np.float64), 1.0)
        return (w / max(float(w.mean()), 1e-12)).astype(np.float32)
    if mode == "inc_exp_bal":
        _, inv, cnts = np.unique(event_ids, return_inverse=True, return_counts=True)
        w_inc = 1.0 / np.maximum(cnts[inv].astype(np.float64), 1.0)
        w_exp = np.where(y == 1, 1.0, np.clip(1.0 / (1.0 + (dist_t0 / 1500.0) ** 2), 0.15, 1.0))
        w = w_inc * w_exp
        return (w / max(float(w.mean()), 1e-12)).astype(np.float32)
    if mode == "pu_ring":
        wn = np.where(dist_t0 <= 1200.0, 1.0, np.where(dist_t0 <= 2400.0, 0.5, 0.10))
        return np.where(y == 1, 1.0, wn).astype(np.float32)
    raise ValueError(mode)


def _rank_groups_capped(event_ids: np.ndarray, y: np.ndarray, max_per_group: int = 8000, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    idx_parts, counts = [], []
    for eid in sorted(np.unique(event_ids)):
        pos_all = np.flatnonzero(event_ids == eid)
        ys = y[pos_all]
        if ys.sum() == 0 or ys.sum() == len(ys):
            continue
        if len(pos_all) > max_per_group:
            p_idx = pos_all[ys == 1]
            n_idx = pos_all[ys == 0]
            if len(p_idx) >= max_per_group // 2:
                pk = rng.choice(p_idx, size=max_per_group // 2, replace=False)
                nk = rng.choice(n_idx, size=max_per_group - len(pk), replace=False)
            else:
                pk = p_idx
                nk = rng.choice(n_idx, size=min(len(n_idx), max_per_group - len(pk)), replace=False)
            chosen = np.sort(np.concatenate([pk, nk]))
        else:
            chosen = pos_all
        idx_parts.append(chosen)
        counts.append(len(chosen))
    return np.concatenate(idx_parts), np.array(counts, dtype=np.int32)


def _fit_stats(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    std = np.where(Xf.std(axis=0) > 1e-8, Xf.std(axis=0), 1.0)
    p01 = np.where(np.isfinite(np.nanpercentile(X, 1, axis=0)), np.nanpercentile(X, 1, axis=0), mean - 3 * std)
    p99 = np.where(np.isfinite(np.nanpercentile(X, 99, axis=0)), np.nanpercentile(X, 99, axis=0), mean + 3 * std)
    return med, mean, std, p01, p99


def _save_bundle(
    name: str, kind: str, features: list[str], artifact_file: str,
    cal_ab: tuple[float, float], stats: tuple[np.ndarray, ...], extra: dict[str, Any] | None = None,
) -> None:
    mdir = MODEL_DIR / name
    mdir.mkdir(parents=True, exist_ok=True)
    med, mean, std, p01, p99 = stats
    spec: dict[str, Any] = {
        "model_id": name,
        "version": "phase61_prevent_v1",
        "kind": kind,
        "features": features,
        "artifact_file": artifact_file,
        "incident_center": False,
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


def _within_corr(eids: np.ndarray, scores: np.ndarray, ref: np.ndarray, mask: np.ndarray) -> float:
    df = pd.DataFrame({"e": eids[mask], "s": scores[mask], "r": ref[mask]})
    vals = []
    for _, g in df.groupby("e"):
        if len(g) >= 10 and g["s"].std() > 1e-6 and g["r"].std() > 1e-6:
            vals.append(float(np.corrcoef(g["s"], g["r"])[0, 1]))
    return float(np.mean(vals)) if vals else float("nan")


def _summarize(
    name: str, tab: dict[str, np.ndarray], scores: np.ndarray, is_prob: bool,
    elapsed: float, ref_pi: pd.DataFrame | None = None,
) -> tuple[dict[str, Any], pd.DataFrame]:
    y, eid, itype, dt0, dc, brv = tab["y"], tab["event_id"], tab["incid_type"], tab["dist_t0"], tab["dist_center"], tab["base_rank_valid"]
    wf = (itype == "Wildfire") & brv
    rx = (itype == "Prescribed Fire") & brv
    exp1200 = wf & (dt0 <= 1200.0)
    annulus = wf & (dc >= 0.25) & (dc <= 0.50)

    pi_wf, s_wf = evaluate_predictions_df(eid[wf], y[wf], scores[wf], is_probability=is_prob)
    _, s_rx = evaluate_predictions_df(eid[rx], y[rx], scores[rx], is_probability=is_prob)
    _, s_exp = evaluate_predictions_df(eid[exp1200], y[exp1200], scores[exp1200], is_probability=is_prob)
    _, s_ann = evaluate_predictions_df(eid[annulus], y[annulus], scores[annulus], is_probability=is_prob)

    cdc = _within_corr(eid, scores, dc, wf)
    cdt = _within_corr(eid, scores, dt0, wf)

    rec: dict[str, Any] = {
        "model": name,
        "train_s": round(elapsed, 2),
        "wf_n_inc": int(s_wf["n_incidents"]),
        "wf_inc_auc": s_wf.get("inc_auc", float("nan")),
        "wf_inc_ap": s_wf.get("inc_ap", float("nan")),
        "wf_cap20": s_wf.get("inc_capture_top20", float("nan")),
        "wf_cap40": s_wf.get("inc_capture_top40", float("nan")),
        "wf_pool_auc": s_wf.get("pooled_auc", float("nan")),
        "wf_pool_ap": s_wf.get("pooled_ap", float("nan")),
        "wf_pool_brier": s_wf.get("pooled_brier", float("nan")),
        "wf_pool_ece10": s_wf.get("pooled_ece10", float("nan")),
        "wf_exp1200_auc": s_exp.get("inc_auc", float("nan")),
        "wf_annulus_auc": s_ann.get("inc_auc", float("nan")),
        "corr_dist_center": cdc,
        "corr_dist_t0": cdt,
        "rx_inc_auc": s_rx.get("inc_auc", float("nan")),
        "rx_cap20": s_rx.get("inc_capture_top20", float("nan")),
    }
    if ref_pi is not None:
        da = paired_bootstrap_delta(pi_wf, ref_pi, "auc", n_boot=3000, seed=SEED)
        dp = paired_bootstrap_delta(pi_wf, ref_pi, "ap", n_boot=3000, seed=SEED)
        dc20 = paired_bootstrap_delta(pi_wf, ref_pi, "capture_top20", n_boot=3000, seed=SEED)
        rec.update({
            "wf_d_auc": da["delta"], "wf_d_auc_lo": da["lo"], "wf_d_auc_hi": da["hi"],
            "wf_d_ap": dp["delta"], "wf_d_cap20": dc20["delta"],
        })
    return rec, pi_wf


def _train_spatial_net(
    arch: str, train_cubes: list[dict[str, Any]], val_cubes: list[dict[str, Any]],
    fidx: np.ndarray, med: np.ndarray, mean: np.ndarray, std: np.ndarray,
    epochs: int = 24, seed: int = SEED,
) -> tuple[torch.nn.Module, dict[str, np.ndarray]]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    net: torch.nn.Module = (
        PreventDilatedNet(len(fidx), hidden=32, dropout=0.20)
        if arch == "dilated_net"
        else PreventUNet(len(fidx), base=24, dropout=0.20)
    ).to(DEVICE)

    def prep(c: dict[str, Any]):
        x = c["features"][fidx].astype(np.float64)
        xf = np.where(np.isfinite(x), x, med[:, None, None])
        xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8.0, 8.0).astype(np.float32)
        m = c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]
        y = c["y_final"].astype(np.float32)
        wn = np.clip(1.0 / (1.0 + (c["dist_to_t0_m"] / 1500.0) ** 2), 0.15, 1.0)
        w = np.where(y > 0.5, 1.0, wn).astype(np.float32) * m.astype(np.float32)
        return xs, y, m.astype(np.float32), w

    tr_items = [prep(c) for c in train_cubes if (c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]).sum() >= 2]
    va_items = [(c["event_id"], *prep(c)) for c in val_cubes if (c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]).sum() >= 2]
    tot_pos = sum(float((y * m).sum()) for _, y, m, _ in tr_items)
    tot_neg = sum(float(((1 - y) * m).sum()) for _, y, m, _ in tr_items)
    pos_w = float(np.clip(tot_neg / max(tot_pos, 1.0) * 0.35, 1.0, 4.0))

    opt = torch.optim.AdamW(net.parameters(), lr=1.2e-3, weight_decay=5e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    rng = np.random.default_rng(seed)
    best_loss, best_state = float("inf"), {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}

    for ep in range(epochs):
        net.train()
        for idx in rng.permutation(len(tr_items)):
            xs, y, m, w = tr_items[int(idx)]
            h, wd = xs.shape[1], xs.shape[2]
            ch, cw = min(h, 20), min(wd, 20)
            if h > ch:
                r0 = int(rng.integers(0, h - ch + 1))
                xs, y, m, w = xs[:, r0 : r0 + ch, :], y[r0 : r0 + ch, :], m[r0 : r0 + ch, :], w[r0 : r0 + ch, :]
            if wd > cw:
                c0 = int(rng.integers(0, wd - cw + 1))
                xs, y, m, w = xs[:, :, c0 : c0 + cw], y[:, c0 : c0 + cw], m[:, c0 : c0 + cw], w[:, c0 : c0 + cw]
            ws = w.sum()
            if ws < 1.0:
                continue
            xt, yt, wt = torch.from_numpy(xs[None]).to(DEVICE), torch.from_numpy(y[None]).to(DEVICE), torch.from_numpy(w[None]).to(DEVICE)
            opt.zero_grad(set_to_none=True)
            loss = (F.binary_cross_entropy_with_logits(net(xt), yt, reduction="none", pos_weight=torch.tensor(pos_w, device=DEVICE)) * wt).sum() / ws
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
            opt.step()
        sched.step()
        if va_items and (ep >= epochs // 2 or ep == epochs - 1):
            net.eval()
            vl, vw = 0.0, 0.0
            with torch.no_grad():
                for _, xs, y, _, w in va_items:
                    ws = w.sum()
                    if ws < 1.0:
                        continue
                    xt, yt, wt = torch.from_numpy(xs[None]).to(DEVICE), torch.from_numpy(y[None]).to(DEVICE), torch.from_numpy(w[None]).to(DEVICE)
                    vl += float((F.binary_cross_entropy_with_logits(net(xt), yt, reduction="none") * wt).sum().item())
                    vw += float(ws)
            if vl / max(vw, 1.0) < best_loss:
                best_loss = vl / max(vw, 1.0)
                best_state = {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}

    if va_items:
        net.load_state_dict({k: v.to(DEVICE) for k, v in best_state.items()})
    net.eval()
    preds = {}
    with torch.no_grad():
        for eid, xs, _, m, _ in va_items:
            preds[eid] = net(torch.from_numpy(xs[None]).to(DEVICE)).cpu().numpy()[0][m > 0.5]
    return net, preds


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Device: {DEVICE} | Feature tiers: STATIC={len(STATIC_LOCAL_CORE)}, CORE_SP={len(CORE_SPATIAL)}, CORE_FULL={len(CORE_FULL)}, EXT_SP={len(EXT_SPATIAL)}, EXT_FULL={len(EXT_FULL)}", flush=True)

    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    folds_df = pd.read_csv(OUT_DIR / "train_2019_spatial_folds.csv")[["event_id", "spatial_fold_20km"]]
    tr_meta = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].merge(folds_df, on="event_id", how="inner")
    cubes = load_year_cubes(2019, tr_meta)
    tab = build_tabular(cubes)
    X_all, y, fold, dt0, eids, itype = tab["X"], tab["y"], tab["fold"], tab["dist_t0"], tab["event_id"], tab["incid_type"]
    print(f"Loaded {len(cubes)} 2019 cubes | {len(y):,} cells (pos={int(y.sum()):,}, rate={y.mean():.4f})", flush=True)

    results, oof_store = [], {}
    r_base, ref_pi = _summarize("within_grid_rank_v1", tab, tab["base_rank"], False, 0.0)
    results.append(r_base)
    print(f"[BASE] within_grid_rank_v1    | AUC={r_base['wf_inc_auc']:.4f} AP={r_base['wf_inc_ap']:.4f} cap20={r_base['wf_cap20']:.4f} | exp={r_base['wf_exp1200_auc']:.4f} ann={r_base['wf_annulus_auc']:.4f} cDC={r_base['corr_dist_center']:+.3f} | RX={r_base['rx_inc_auc']:.4f}", flush=True)

    for bn, bs in (
        ("rothermel_ros_head", tab["base_ros"]),
        ("rothermel_ir", tab["base_ir"]),
        ("fine_load_only", X_all[:, ALL_FEATURES.index("fine_load_tac")]),
        ("slope_only", X_all[:, ALL_FEATURES.index("slope_deg")]),
    ):
        rb, _ = _summarize(bn, tab, bs, False, 0.0, ref_pi)
        results.append(rb)
        print(f"[BASE] {bn:22s} | AUC={rb['wf_inc_auc']:.4f} (d={rb['wf_d_auc']:+.4f}) cap20={rb['wf_cap20']:.4f} | exp={rb['wf_exp1200_auc']:.4f} ann={rb['wf_annulus_auc']:.4f} cDC={rb['corr_dist_center']:+.3f} | RX={rb['rx_inc_auc']:.4f}", flush=True)

    # Clean, ZERO incident_center tabular suite
    specs = [
        ("logistic_static", "logistic", STATIC_LOCAL_CORE, "inc_exp_bal", False, True),
        ("logistic_core_sp", "logistic", CORE_SPATIAL, "inc_exp_bal", False, True),
        ("logistic_core_exp", "logistic", CORE_FULL, "exp_decay", False, True),
        ("logistic_core_incbal", "logistic", CORE_FULL, "inc_exp_bal", False, True),
        ("logistic_ext_sp", "logistic", EXT_SPATIAL, "inc_exp_bal", False, True),
        ("logistic_ext_incbal", "logistic", EXT_FULL, "inc_exp_bal", False, True),
        ("rf_core_sp", "rf", CORE_SPATIAL, "inc_exp_bal", False, False),
        ("lgbm_static", "lgbm_bin", STATIC_LOCAL_CORE, "inc_exp_bal", False, True),
        ("lgbm_core_sp", "lgbm_bin", CORE_SPATIAL, "inc_exp_bal", False, True),
        ("lgbm_core_exp", "lgbm_bin", CORE_FULL, "exp_decay", False, True),
        ("lgbm_core_incbal", "lgbm_bin", CORE_FULL, "inc_exp_bal", False, True),
        ("lgbm_core_rank_sp", "lgbm_rank", CORE_SPATIAL, "uniform", False, True),
        ("lgbm_core_sp_wf", "lgbm_bin", CORE_SPATIAL, "inc_exp_bal", True, True),
        ("xgb_core_sp", "xgb_bin", CORE_SPATIAL, "inc_exp_bal", False, True),
        ("xgb_core_rank_sp", "xgb_rank", CORE_SPATIAL, "uniform", False, True),
        ("lgbm_ext_sp", "lgbm_bin", EXT_SPATIAL, "inc_exp_bal", False, True),
        ("lgbm_ext_incbal", "lgbm_bin", EXT_FULL, "inc_exp_bal", False, True),
        ("lgbm_ext_rank_sp", "lgbm_rank", EXT_SPATIAL, "uniform", False, True),
        ("xgb_ext_sp", "xgb_bin", EXT_SPATIAL, "inc_exp_bal", False, True),
        ("lgbm_ext_pu", "lgbm_bin", EXT_SPATIAL, "pu_ring", False, True),
    ]

    for name, kind, fnames, wmode, wf_only, do_freeze in specs:
        assert not (set(fnames) & FORBIDDEN_LEAKAGE_FEATURES)
        fidx = np.array([ALL_FEATURES.index(k) for k in fnames], dtype=np.int32)
        X = X_all[:, fidx]
        t0 = time.perf_counter()
        oof_z = np.full(len(y), np.nan, dtype=np.float32)

        for f in range(5):
            tr = (fold != f) & ((itype == "Wildfire") if wf_only else True)
            va = fold == f
            Xtr, ytr, dtr, etr = X[tr], y[tr], dt0[tr], eids[tr]
            Xva = X[va]
            wtr = _weights(ytr, dtr, etr, wmode)
            if kind == "logistic":
                med, mean, std, _, _ = _fit_stats(Xtr)
                Xts = np.clip((np.where(np.isfinite(Xtr), Xtr, med) - mean) / std, -8, 8)
                Xvs = np.clip((np.where(np.isfinite(Xva), Xva, med) - mean) / std, -8, 8)
                clf = LogisticRegression(C=0.05, max_iter=500)
                clf.fit(Xts, ytr, sample_weight=wtr)
                oof_z[va] = clf.decision_function(Xvs).astype(np.float32)
            elif kind == "rf":
                med, _, _, _, _ = _fit_stats(Xtr)
                Xtf = np.where(np.isfinite(Xtr), Xtr, med)
                Xvf = np.where(np.isfinite(Xva), Xva, med)
                rng = np.random.default_rng(SEED + f)
                sel = rng.choice(len(Xtf), min(len(Xtf), 80_000), replace=False)
                rf = RandomForestClassifier(n_estimators=100, max_depth=8, min_samples_leaf=80, max_features="sqrt", n_jobs=4, random_state=SEED + f)
                rf.fit(Xtf[sel], ytr[sel], sample_weight=wtr[sel])
                pv = np.clip(rf.predict_proba(Xvf)[:, 1], 1e-5, 1 - 1e-5)
                oof_z[va] = np.log(pv / (1 - pv)).astype(np.float32)
            elif kind == "lgbm_bin":
                bst = lgb.train({
                    "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                    "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                    "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                    "seed": SEED + f, "num_threads": 4, "verbose": -1,
                }, lgb.Dataset(Xtr, label=ytr, weight=wtr, feature_name=fnames), num_boost_round=180)
                oof_z[va] = bst.predict(Xva, raw_score=True, num_threads=4).astype(np.float32)
            elif kind == "lgbm_rank":
                ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED + f)
                bst = lgb.train({
                    "objective": "lambdarank", "metric": "ndcg", "ndcg_eval_at": [20], "learning_rate": 0.03,
                    "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                    "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                    "seed": SEED + f, "num_threads": 4, "verbose": -1,
                }, lgb.Dataset(Xtr[ord_tr], label=ytr[ord_tr], group=grp_tr, feature_name=fnames), num_boost_round=160)
                oof_z[va] = bst.predict(Xva, raw_score=True, num_threads=4).astype(np.float32)
            elif kind == "xgb_bin":
                bst = xgb.train({
                    "objective": "binary:logistic", "eval_metric": "logloss", "learning_rate": 0.03,
                    "max_depth": 4, "min_child_weight": 80, "subsample": 0.8, "colsample_bytree": 0.75,
                    "reg_alpha": 2.0, "reg_lambda": 20.0, "tree_method": "hist", "device": "cpu",
                    "nthread": 4, "seed": SEED + f,
                }, xgb.DMatrix(Xtr, label=ytr, weight=wtr, feature_names=fnames), num_boost_round=180)
                oof_z[va] = bst.predict(xgb.DMatrix(Xva, feature_names=fnames), output_margin=True).astype(np.float32)
            elif kind == "xgb_rank":
                ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED + f)
                dm = xgb.DMatrix(Xtr[ord_tr], label=ytr[ord_tr], feature_names=fnames)
                dm.set_group(grp_tr)
                bst = xgb.train({
                    "objective": "rank:pairwise", "learning_rate": 0.03, "max_depth": 4,
                    "min_child_weight": 80, "subsample": 0.8, "colsample_bytree": 0.75,
                    "reg_alpha": 2.0, "reg_lambda": 20.0, "tree_method": "hist", "device": "cpu",
                    "nthread": 4, "seed": SEED + f,
                }, dm, num_boost_round=160)
                oof_z[va] = bst.predict(xgb.DMatrix(Xva, feature_names=fnames), output_margin=True).astype(np.float32)

        cal_m = (itype == "Wildfire") if wf_only else np.ones(len(y), dtype=bool)
        a, b = fit_monotone_platt(oof_z[cal_m], y[cal_m])
        oof_p = expit(a * oof_z + b).astype(np.float32)
        oof_store[name] = oof_z
        el = time.perf_counter() - t0
        rc, _ = _summarize(name, tab, oof_p, True, el, ref_pi)
        results.append(rc)
        print(
            f"[TAB ] {name:22s} | {el:4.1f}s | AUC={rc['wf_inc_auc']:.4f} (d={rc['wf_d_auc']:+.4f} [{rc['wf_d_auc_lo']:+.4f},{rc['wf_d_auc_hi']:+.4f}]) "
            f"cap20={rc['wf_cap20']:.4f} brier={rc['wf_pool_brier']:.4f} | exp={rc['wf_exp1200_auc']:.4f} ann={rc['wf_annulus_auc']:.4f} cDC={rc['corr_dist_center']:+.3f} | RX={rc['rx_inc_auc']:.4f}",
            flush=True,
        )

        if do_freeze:
            tr_a = (itype == "Wildfire") if wf_only else np.ones(len(y), dtype=bool)
            Xtr, ytr, dtr, etr = X[tr_a], y[tr_a], dt0[tr_a], eids[tr_a]
            wtr = _weights(ytr, dtr, etr, wmode)
            stats = _fit_stats(Xtr)
            mdir = MODEL_DIR / name
            mdir.mkdir(parents=True, exist_ok=True)
            extra = {"weight_mode": wmode, "wildfire_only": wf_only, "cal_n_oof": int(cal_m.sum())}
            if kind == "logistic":
                med, mean, std, _, _ = stats
                Xts = np.clip((np.where(np.isfinite(Xtr), Xtr, med) - mean) / std, -8, 8)
                clf = LogisticRegression(C=0.05, max_iter=500)
                clf.fit(Xts, ytr, sample_weight=wtr)
                (mdir / "dummy.txt").write_text("inline_coef", encoding="utf-8")
                _save_bundle(name, "logistic", fnames, "dummy.txt", (a, b), stats, {"coef": [float(v) for v in clf.coef_[0]], "intercept": float(clf.intercept_[0]), **extra})
            elif kind == "lgbm_bin":
                bst = lgb.train({
                    "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                    "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                    "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                    "seed": SEED, "num_threads": 4, "verbose": -1,
                }, lgb.Dataset(Xtr, label=ytr, weight=wtr, feature_name=fnames), num_boost_round=180)
                bst.save_model(str(mdir / "model.txt"))
                _save_bundle(name, "lightgbm", fnames, "model.txt", (a, b), stats, {"objective": "binary", **extra})
            elif kind == "lgbm_rank":
                ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
                bst = lgb.train({
                    "objective": "lambdarank", "metric": "ndcg", "ndcg_eval_at": [20], "learning_rate": 0.03,
                    "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
                    "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
                    "seed": SEED, "num_threads": 4, "verbose": -1,
                }, lgb.Dataset(Xtr[ord_tr], label=ytr[ord_tr], group=grp_tr, feature_name=fnames), num_boost_round=160)
                bst.save_model(str(mdir / "model.txt"))
                _save_bundle(name, "lightgbm", fnames, "model.txt", (a, b), stats, {"objective": "lambdarank", **extra})
            elif kind == "xgb_bin":
                bst = xgb.train({
                    "objective": "binary:logistic", "eval_metric": "logloss", "learning_rate": 0.03,
                    "max_depth": 4, "min_child_weight": 80, "subsample": 0.8, "colsample_bytree": 0.75,
                    "reg_alpha": 2.0, "reg_lambda": 20.0, "tree_method": "hist", "device": "cpu",
                    "nthread": 4, "seed": SEED,
                }, xgb.DMatrix(Xtr, label=ytr, weight=wtr, feature_names=fnames), num_boost_round=180)
                bst.save_model(str(mdir / "model.ubj"))
                _save_bundle(name, "xgboost", fnames, "model.ubj", (a, b), stats, {"objective": "binary:logistic", **extra})
            elif kind == "xgb_rank":
                ord_tr, grp_tr = _rank_groups_capped(etr, ytr, max_per_group=8000, seed=SEED)
                dm = xgb.DMatrix(Xtr[ord_tr], label=ytr[ord_tr], feature_names=fnames)
                dm.set_group(grp_tr)
                bst = xgb.train({
                    "objective": "rank:pairwise", "learning_rate": 0.03, "max_depth": 4,
                    "min_child_weight": 80, "subsample": 0.8, "colsample_bytree": 0.75,
                    "reg_alpha": 2.0, "reg_lambda": 20.0, "tree_method": "hist", "device": "cpu",
                    "nthread": 4, "seed": SEED,
                }, dm, num_boost_round=160)
                bst.save_model(str(mdir / "model.ubj"))
                _save_bundle(name, "xgboost", fnames, "model.ubj", (a, b), stats, {"objective": "rank:pairwise", **extra})

    # Spatial neural networks (RTX 4050 CUDA) on spatial-only channels (no 9km constants!)
    eid_to_pos = {str(eu): np.flatnonzero(eids == eu) for eu in np.unique(eids)}
    for name, arch, fnames, akw in (
        ("dilated_net_core_sp", "dilated_net", CORE_SPATIAL, {"hidden": 32, "dropout": 0.20}),
        ("unet_core_sp", "unet", CORE_SPATIAL, {"base": 24, "dropout": 0.20}),
        ("dilated_net_ext_sp", "dilated_net", EXT_SPATIAL, {"hidden": 32, "dropout": 0.20}),
        ("unet_ext_sp", "unet", EXT_SPATIAL, {"base": 24, "dropout": 0.20}),
    ):
        fidx = np.array([ALL_FEATURES.index(k) for k in fnames], dtype=np.int32)
        t0 = time.perf_counter()
        oof_z = np.full(len(y), np.nan, dtype=np.float32)
        for f in range(5):
            tr_c = [c for c in cubes if c["spatial_fold"] != f]
            va_c = [c for c in cubes if c["spatial_fold"] == f]
            med, mean, std, _, _ = _fit_stats(X_all[fold != f][:, fidx])
            _, va_preds = _train_spatial_net(arch, tr_c, va_c, fidx, med, mean, std, epochs=24, seed=SEED + f)
            for ek, za in va_preds.items():
                pos = eid_to_pos.get(ek)
                if pos is not None and len(pos) == len(za):
                    oof_z[pos] = za.astype(np.float32)
        a, b = fit_monotone_platt(oof_z, y)
        oof_p = expit(a * oof_z + b).astype(np.float32)
        oof_store[name] = oof_z
        el = time.perf_counter() - t0
        rc, _ = _summarize(name, tab, oof_p, True, el, ref_pi)
        results.append(rc)
        print(
            f"[CNN ] {name:22s} | {el:4.1f}s | AUC={rc['wf_inc_auc']:.4f} (d={rc['wf_d_auc']:+.4f} [{rc['wf_d_auc_lo']:+.4f},{rc['wf_d_auc_hi']:+.4f}]) "
            f"cap20={rc['wf_cap20']:.4f} brier={rc['wf_pool_brier']:.4f} | exp={rc['wf_exp1200_auc']:.4f} ann={rc['wf_annulus_auc']:.4f} cDC={rc['corr_dist_center']:+.3f} | RX={rc['rx_inc_auc']:.4f}",
            flush=True,
        )
        stats_full = _fit_stats(X_all[:, fidx])
        net_full, _ = _train_spatial_net(arch, cubes, [], fidx, stats_full[0], stats_full[1], stats_full[2], epochs=22, seed=SEED)
        mdir = MODEL_DIR / name
        mdir.mkdir(parents=True, exist_ok=True)
        torch.save(net_full.state_dict(), mdir / "model.pt")
        _save_bundle(name, arch, fnames, "model.pt", (a, b), stats_full, {"arch_kwargs": akw})

    # Clean OOF ensembles
    for bn, members in (
        ("ens_core_sp_lr_lgb_xgb", ["logistic_core_sp", "lgbm_core_sp", "xgb_core_sp"]),
        ("ens_ext_sp_lr_lgb_xgb", ["logistic_ext_sp", "lgbm_ext_sp", "xgb_ext_sp"]),
        ("ens_ext_sp_lgb_xgb_cnn", ["lgbm_ext_sp", "xgb_ext_sp", "dilated_net_ext_sp"]),
    ):
        if all(m in oof_store for m in members):
            zs = [(oof_store[m] - np.nanmean(oof_store[m])) / max(float(np.nanstd(oof_store[m])), 1e-6) for m in members]
            zb = np.mean(zs, axis=0)
            ab = fit_monotone_platt(zb, y)
            pb = expit(ab[0] * zb + ab[1]).astype(np.float32)
            rb, _ = _summarize(bn, tab, pb, True, 0.0, ref_pi)
            results.append(rb)
            print(
                f"[ENS ] {bn:22s} | AUC={rb['wf_inc_auc']:.4f} (d={rb['wf_d_auc']:+.4f} [{rb['wf_d_auc_lo']:+.4f},{rb['wf_d_auc_hi']:+.4f}]) "
                f"cap20={rb['wf_cap20']:.4f} | exp={rb['wf_exp1200_auc']:.4f} ann={rb['wf_annulus_auc']:.4f} cDC={rb['corr_dist_center']:+.3f}",
                flush=True,
            )

    pd.DataFrame(results).to_csv(OUT_DIR / "cv_2019_clean_results.csv", index=False)
    print(f"\nSaved {OUT_DIR / 'cv_2019_clean_results.csv'} and {MODEL_DIR}")


if __name__ == "__main__":
    main()
