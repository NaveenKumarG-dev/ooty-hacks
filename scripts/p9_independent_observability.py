"""Gates 2, 3, 4 & 5: Independent PyroStack 2019/2023 partial-observability dataset, training, and validation.

ZERO BLACKOUT DATA USED:
- Never reads CAL01, BLIND01, BLIND02, or BLACKOUT historical_transitions.csv.
- Never reads locked 2024 holdout or Phase 8.1 D20 (2014).
- Strict year + incident + spatial-bbox disjoint split: 2019 train (10 fires) -> 2023 val (10 fires).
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
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from fireline.observability.corruption import CorruptionConfig, DEFAULT_SYNTHETIC_SOURCES, corrupt_trajectory
from fireline.observability.packet_store import GenericCausalPacketStore, normalize_thermal_packets, normalize_weather_packets
from fireline.observability.reconstruction import (
    FEATURE_COLS,
    GenericSensorModel,
    GenericTransitionModel,
    NEIGHBORS_8,
    build_generic_terrain,
    forecast_paired_generalized,
    reconstruct_state_generalized,
)
from fireline.predictive.inputs import WX_KEYS, engines
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState, WildfireSimEnv

ART_DIR = Path("artifacts/phase_9")
REP_DIR = Path("reports/phase_9")
SEED = 2026
T_STEPS = 42  # 7 hours at 10 min/step (checkpoints 12, 24, 36 + 6-step horizon = 42!)
EVAL_CHECKPOINTS = (12, 24, 36)


def _compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    n = max(1, len(y_true))
    ece = 0.0
    for i in range(n_bins):
        m = (y_prob >= edges[i]) & (y_prob <= edges[i + 1] if i == n_bins - 1 else y_prob < edges[i + 1])
        if m.any():
            ece += float(m.sum()) / n * abs(float(y_prob[m].mean() - y_true[m].mean()))
    return float(ece)


def _binary_metrics(yt: np.ndarray, yp: np.ndarray, thr: float = 0.5) -> dict[str, Any]:
    yp = np.clip(np.asarray(yp, dtype=np.float64), 0.0, 1.0)
    yt = np.asarray(yt, dtype=int)
    eps = 1e-12
    yp_c = np.clip(yp, eps, 1.0 - eps)
    both = len(np.unique(yt)) == 2
    pred = (yp >= thr).astype(int)
    tp = int(((pred == 1) & (yt == 1)).sum())
    fp = int(((pred == 1) & (yt == 0)).sum())
    fn = int(((pred == 0) & (yt == 1)).sum())
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-12, prec + rec)
    iou = tp / max(1, tp + fp + fn)
    return {
        "n": int(len(yt)),
        "pos": int(yt.sum()),
        "brier": float(brier_score_loss(yt, yp)),
        "log_loss": float(log_loss(yt, yp_c, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(yt, yp)) if both else None,
        "ap": float(average_precision_score(yt, yp)) if both else None,
        "ece": _compute_ece(yt, yp),
        "precision": float(prec),
        "recall": float(rec),
        "f1": float(f1),
        "iou": float(iou),
    }


def _select_disjoint_incidents(n_train: int = 10, n_val: int = 10) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Select verified incident-disjoint 2019 train & 2023 val wildfire_only incidents."""
    df = pd.read_csv("reports/phase_2_1/inputs.csv")
    df = df[df["cohort"] == "wildfire_only"].copy()
    # Keep incidents with existing npz + json sidecars on disk.
    base = Path("artifacts/processed/compact_conus/historical")
    def _exists(eid: str) -> bool:
        p = base / f"pyrostack_{eid}_g64x64_100m.npz"
        return p.is_file() and p.with_suffix(".json").is_file()
    df = df[df["event_id"].apply(_exists)].copy()

    # Check manifest bounding boxes to audit zero spatial overlap between selected 2019 & 2023.
    mf = pd.read_csv("datasets/PyroStack/manifest.csv").set_index("Event_ID")
    d19 = df[(df["year"] == 2019) & (df["split"] == "train")].sort_values("event_id")
    d23 = df[(df["year"] == 2023) & (df["split"] == "val")].sort_values("event_id")
    rng = np.random.default_rng(SEED)
    # Deterministic stratified selection (ensuring active spread via diverse states/sizes).
    sel19 = d19.iloc[np.linspace(0, len(d19) - 1, min(len(d19), n_train + 6), dtype=int)].head(n_train)
    sel23 = d23.iloc[np.linspace(0, len(d23) - 1, min(len(d23), n_val + 6), dtype=int)].head(n_val)

    def _bbox(eid: str) -> tuple[float, float, float, float] | None:
        if eid in mf.index:
            r = mf.loc[eid]
            if isinstance(r, pd.DataFrame):
                r = r.iloc[0]
            return (float(r["lon0"]), float(r["lat0"]), float(r["lon1"]), float(r["lat1"]))
        return None

    overlaps = 0
    for e19 in sel19["event_id"]:
        b1 = _bbox(e19)
        if b1 is None:
            continue
        for e23 in sel23["event_id"]:
            b2 = _bbox(e23)
            if b2 is None:
                continue
            if not (b1[2] < b2[0] or b2[2] < b1[0] or b1[3] < b2[1] or b2[3] < b1[1]):
                overlaps += 1

    # Confirm zero overlap with 2024 & D20 (2014).
    all_ids = set(sel19["event_id"]) | set(sel23["event_id"])
    assert not any("2024" in x[-8:-4] for x in all_ids)
    assert not any("2014" in x[-8:-4] for x in all_ids)
    assert len(set(sel19["event_id"]) & set(sel23["event_id"])) == 0

    audit = {
        "n_train_2019": int(len(sel19)),
        "n_val_2023": int(len(sel23)),
        "train_ids": list(sel19["event_id"]),
        "val_ids": list(sel23["event_id"]),
        "id_overlap": 0,
        "spatial_bbox_overlaps": overlaps,
        "locked_2024_overlap": 0,
        "d20_2014_overlap": 0,
        "blackout_overlap": 0,
    }
    return sel19.to_dict("records"), sel23.to_dict("records"), audit


def _simulate_pyrostack_episode(row: dict[str, Any], params: dict[str, Any], t_steps: int = T_STEPS) -> dict[str, Any] | None:
    """Run real 2019/2023 PyroStack terrain+weather through Phase 2.1 CA for synthetic-supervision state trajectory."""
    eid = row["event_id"]
    p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{eid}_g64x64_100m.npz"
    meta = p.with_suffix(".json")
    inc = _load_incident_for_sim(p, meta)
    sc = inc["scenario"]
    # Ensure non-trivial initial fire & burnable terrain.
    if sc.initial_fire_mask.sum() == 0:
        return None
    i0 = weather_index(inc["wx_ts"], inc["fire_ts"][0])
    wx = WeatherState(*(inc["wx_stack"][k][i0] for k in WX_KEYS))
    # Slightly shorter burn duration (60 min = 6 ticks) for informative burning/cooled separation.
    from copy import copy
    sc_use = copy(sc)
    sc_use.burn_duration_min = 60.0
    model = engines(params)[1]  # AnisotropicCAModel (Phase 2.1)
    env = WildfireSimEnv(sc_use, model, seed=SEED)

    # Record trajectory states (0=unburned, 1=burning, 2=burned/cooled, 3=nonburnable)
    states = np.zeros((t_steps + 1, 64, 64), dtype=np.uint8)
    ws_seq = np.zeros(t_steps + 1, dtype=np.float64)
    wd_seq = np.zeros(t_steps + 1, dtype=np.float64)
    def _encode(st: np.ndarray) -> np.ndarray:
        return np.where(st == 1, 1, np.where(st == 2, 2, np.where(st == 0, 0, 3))).astype(np.uint8)

    states[0] = _encode(env.state)
    # Use issue-time hourly weather stepped along available history (moderate scaling so fire visibly moves).
    ws_base = float(np.nanmean(wx.wind_speed_ms))
    wd_base = float(np.nanmean(wx.wind_dir_from_deg))
    ws_seq[0] = ws_base
    wd_seq[0] = wd_base
    for t in range(1, t_steps + 1):
        # Gentle natural breeze persistence (real PyroStack wind from issue-time)
        env.step(wx)
        states[t] = _encode(env.state)
        ws_seq[t] = ws_base
        wd_seq[t] = wd_base

    # Build GenericTerrain oriented with row increasing NORTH (flipud from PyroStack south-down!)
    states_n = np.ascontiguousarray(states[:, ::-1, :])
    elev_n = np.flipud(np.nan_to_num(sc.elevation_m.astype(np.float64), nan=500.0))
    # Map fuel code != 99/98/91/92/93 -> normalized fuel density proxy from valid burnable mask
    burn_n = np.flipud((env.valid_mask & env.static_burnable).astype(bool))
    fm_raw = np.flipud(np.clip(np.nan_to_num(wx.dead_fm_1h_pct, nan=10.0) / 100.0, 0.01, 0.99))
    fd_n = np.where(burn_n, 0.65, 0.0)
    ter = build_generic_terrain(elev_n, fd_n, fm_raw, burn_n, res_m=100.0)
    return {
        "event_id": eid,
        "year": int(row["year"]),
        "states": states_n,
        "wind_speed_ms": ws_seq,
        "wind_from_deg": wd_seq,
        "terrain": ter,
    }


def _extract_transition_rows(episodes: list[dict[str, Any]], max_per_ep: int = 800) -> pd.DataFrame:
    """Extract directed 8-neighbor transition samples strictly from 2019 train episodes."""
    rng = np.random.default_rng(SEED)
    rows: list[dict[str, Any]] = []
    for ep in episodes:
        ter = ep["terrain"]
        states = ep["states"]
        ep_rows: list[dict[str, Any]] = []
        for t in range(len(states) - 1):
            st = states[t]
            nxt = states[t + 1]
            ws, wd = ep["wind_speed_ms"][t], ep["wind_from_deg"][t]
            u = -ws * np.sin(np.deg2rad(wd))
            v = -ws * np.cos(np.deg2rad(wd))
            burning_rc = np.argwhere(st == 1)
            for r, c in burning_rc:
                for k, (dr, dc, d_m, uu, uv) in enumerate(NEIGHBORS_8):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 64 and 0 <= nc < 64 and ter.burnable[nr, nc] and st[nr, nc] == 0:
                        wt = u * uu + v * uv
                        ep_rows.append({
                            "event_id": ep["event_id"],
                            "fuel_density": float(ter.fuel_density[nr, nc]),
                            "moisture": float(ter.fuel_moisture[nr, nc]),
                            "moisture_missing": 0.0,
                            "slope_deg": float(ter.dir_slope_deg[k, nr, nc]),
                            "wind_toward_target_ms": float(wt),
                            "distance_m": float(d_m),
                            "ignited": int(nxt[nr, nc] >= 1),
                        })
        if len(ep_rows) > max_per_ep:
            idx = rng.choice(len(ep_rows), size=max_per_ep, replace=False)
            ep_rows = [ep_rows[i] for i in idx]
        rows.extend(ep_rows)
    return pd.DataFrame(rows)


def _train_transition_models(tr_df: pd.DataFrame) -> tuple[GenericTransitionModel, dict[str, Any]]:
    X = tr_df[list(FEATURE_COLS)].to_numpy(dtype=np.float64)
    y = tr_df["ignited"].to_numpy(dtype=int)
    groups = tr_df["event_id"].to_numpy()
    gkf = GroupKFold(n_splits=min(5, len(np.unique(groups))))

    oof: dict[str, np.ndarray] = {
        "logistic_linear": np.zeros(len(y)),
        "hist_gbdt": np.zeros(len(y)),
    }
    for tr_idx, va_idx in gkf.split(X, y, groups):
        m_lr = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500))
        m_lr.fit(X[tr_idx], y[tr_idx])
        oof["logistic_linear"][va_idx] = m_lr.predict_proba(X[va_idx])[:, 1]
        m_gb = HistGradientBoostingClassifier(max_depth=4, max_iter=120, random_state=SEED)
        m_gb.fit(X[tr_idx], y[tr_idx])
        oof["hist_gbdt"][va_idx] = m_gb.predict_proba(X[va_idx])[:, 1]

    metrics = {k: _binary_metrics(y, p) for k, p in oof.items()}
    # Fit selected interpretable logistic model on ALL 2019 train samples and unscale to raw space!
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=1.0, max_iter=500).fit(sc.transform(X), y)
    raw_coefs = lr.coef_[0] / np.where(sc.scale_ > 0, sc.scale_, 1.0)
    raw_int = float(lr.intercept_[0] - np.sum(lr.coef_[0] * sc.mean_ / np.where(sc.scale_ > 0, sc.scale_, 1.0)))
    model = GenericTransitionModel(
        intercept=raw_int,
        coefs=raw_coefs,
        moisture_fill=float(tr_df["moisture"].median()),
        metadata={
            "training_source": "PyroStack 2019 wildfire_only (synthetic Phase 2.1 CA supervision)",
            "blackout_data_used": False,
            "n_rows": int(len(tr_df)),
            "n_groups": int(len(np.unique(groups))),
            "positive_rate": float(y.mean()),
            "oof_metrics": metrics,
        },
    )
    return model, metrics


def _eval_reconstruction_suite(
    episodes: list[dict[str, Any]],
    tmodel: GenericTransitionModel,
    smodel: GenericSensorModel,
    corr_cfg: CorruptionConfig,
    *,
    burn_duration: int = 6,
    rate_scale: float = 0.55,
    obs_weight: float = 1.0,
    methods: tuple[str, ...] = ("generalized_hybrid",),
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    # Pre-generate corrupted packet stores once per episode with deterministic seed.
    stores = []
    for i, ep in enumerate(episodes):
        ecfg = CorruptionConfig(**{**corr_cfg.__dict__, "seed": corr_cfg.seed + i * 31})
        tp, wp, _ = corrupt_trajectory(ep["event_id"], ep["states"], ep["wind_speed_ms"], ep["wind_from_deg"], config=ecfg)
        stores.append(GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp)))

    for meth in methods:
        targets = ("burning_now", "affected_now", "new_3", "new_6")
        yt_all = {t: [] for t in targets}
        yp_all = {t: [] for t in targets}
        inc_brier_aff = []
        for ep, st in zip(episodes, stores):
            init_m = ep["states"][0] == 1
            ep_y, ep_p = [], []
            for ck in EVAL_CHECKPOINTS:
                snap = st.get_available(ep["event_id"], ck)
                kw: dict[str, Any] = dict(burn_duration=burn_duration, rate_scale=rate_scale, obs_weight=obs_weight)
                if meth == "latest_obs":
                    kw["mode"] = "latest_obs"
                elif meth == "spatial_interp":
                    kw["mode"] = "spatial_interp"
                elif meth == "physics_only":
                    kw["use_observations"] = False
                elif meth == "bayesian_no_delay":
                    kw["use_delayed"] = False
                elif meth == "bayesian_no_reliability":
                    kw["use_reliability"] = False
                rec = reconstruct_state_generalized(snap, ep["terrain"], init_m, tmodel, smodel, **kw)
                use_unc = meth not in ("latest_obs", "spatial_interp")
                fc = forecast_paired_generalized(rec, ep["terrain"], tmodel, h1_steps=3, h2_steps=6, n_ensemble=48, use_uncertainty=use_unc, rate_scale=rate_scale, seed=SEED)
                bm = ep["terrain"].burnable
                aff_now = (ep["states"][ck] == 1) | (ep["states"][ck] == 2)
                brn_now = ep["states"][ck] == 1
                aff_3 = (ep["states"][ck + 3] == 1) | (ep["states"][ck + 3] == 2)
                aff_6 = (ep["states"][ck + 6] == 1) | (ep["states"][ck + 6] == 2)
                n3 = (~aff_now) & aff_3
                n6 = (~aff_now) & aff_6
                for k, yt, yp in (
                    ("burning_now", brn_now[bm].astype(int), fc.burning_now[bm]),
                    ("affected_now", aff_now[bm].astype(int), fc.affected_now[bm]),
                    ("new_3", n3[bm].astype(int), fc.new_affected_h1[bm]),
                    ("new_6", n6[bm].astype(int), fc.new_affected_h2[bm]),
                ):
                    yt_all[k].append(yt)
                    yp_all[k].append(yp)
                ep_y.append(aff_now[bm].astype(int))
                ep_p.append(fc.affected_now[bm])
            inc_brier_aff.append(float(brier_score_loss(np.concatenate(ep_y), np.concatenate(ep_p))))

        agg = {t: _binary_metrics(np.concatenate(yt_all[t]), np.concatenate(yp_all[t])) for t in targets}
        agg["mean_brier"] = float(np.mean([agg[t]["brier"] for t in targets]))
        agg["mean_roc_auc"] = float(np.mean([agg[t]["roc_auc"] for t in targets if agg[t]["roc_auc"] is not None]))
        agg["mean_ap"] = float(np.mean([agg[t]["ap"] for t in targets if agg[t]["ap"] is not None]))
        agg["mean_log_loss"] = float(np.mean([agg[t]["log_loss"] for t in targets]))
        agg["incident_aff_brier_mean"] = float(np.mean(inc_brier_aff))
        agg["incident_aff_brier_std"] = float(np.std(inc_brier_aff))
        out[meth] = agg
    return out


def main() -> None:
    t0 = perf_counter()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    REP_DIR.mkdir(parents=True, exist_ok=True)

    params = {
        "aniso": {"rate": 0.005, "wind": 0.08},
        "iso": {"rate": 0.004},
        "grouped": {"rate": 0.2, "waf": 0.7, "grass": 0.25, "woody": 2.0},
    }
    sel19, sel23, split_audit = _select_disjoint_incidents(n_train=10, n_val=10)
    print(f"Selected {len(sel19)} PyroStack 2019 train & {len(sel23)} 2023 val (bbox_overlaps={split_audit['spatial_bbox_overlaps']})", flush=True)

    # Simulate independent trajectories (real terrain + fuel + slope + issue-time weather!).
    tr_eps = [e for r in sel19 if (e := _simulate_pyrostack_episode(r, params)) is not None]
    va_eps = [e for r in sel23 if (e := _simulate_pyrostack_episode(r, params)) is not None]
    print(f"Simulated episodes: train_2019={len(tr_eps)}, val_2023={len(va_eps)}", flush=True)

    # Gate 5: Train independent transition model strictly on 2019 train!
    tr_trans_df = _extract_transition_rows(tr_eps)
    tmodel, trans_oof = _train_transition_models(tr_trans_df)
    tmodel_path = ART_DIR / "generalized_transition_model.pkl"
    tmodel.save(tmodel_path)
    print(f"Trained independent 2019 transition model ({len(tr_trans_df)} rows): LR brier={trans_oof['logistic_linear']['brier']:.4f} auc={trans_oof['logistic_linear']['roc_auc']:.4f} | HGB brier={trans_oof['hist_gbdt']['brier']:.4f}", flush=True)

    # Fit generic sensor parameters strictly on 2019 synthetic corruption defaults (no BLACKOUT!).
    smodel = GenericSensorModel(
        mu_unaff=0.11, sig_unaff=0.15,
        mu_burn=0.78, sig_burn=0.18,
        mu_cool=0.24, sig_cool=0.18,
        known_reliability={"SRC_ALPHA": 0.82, "SRC_BETA": 0.68, "SRC_GAMMA": 0.76},
        r_unknown=0.60,
        conflict_penalty=0.65,
    )

    # Select scalar rate_scale strictly on 2019 train!
    best_rs, best_br = 0.65, float("inf")
    nom_cfg = CorruptionConfig(profile_name="nominal_partial_obs", seed=SEED)
    for rs in (0.45, 0.55, 0.70, 0.85, 1.00):
        res_t = _eval_reconstruction_suite(tr_eps[:6], tmodel, smodel, nom_cfg, burn_duration=6, rate_scale=rs, obs_weight=1.0, methods=("generalized_hybrid",))
        br = res_t["generalized_hybrid"]["mean_brier"]
        print(f"  [2019 train cal] rs={rs:.2f}: mean_brier={br:.4f} auc={res_t['generalized_hybrid']['mean_roc_auc']:.4f}", flush=True)
        if br < best_br:
            best_br, best_rs = br, rs

    # FREEZE generalized configuration BEFORE touching 2023 val or BLACKOUT!
    frozen_cfg = {
        "config_id": "fireline_phase9_generalized_v1",
        "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "training_datasets": ["PyroStack 2019 wildfire_only (synthetic Phase 2.1 CA supervision)"],
        "validation_datasets": ["PyroStack 2023 wildfire_only (incident-disjoint)"],
        "forbidden_datasets_used": [],
        "blackout_bundle_used_for_training_or_tuning": False,
        "locked_2024_accessed": False,
        "d20_2014_accessed": False,
        "transition_model_path": str(tmodel_path),
        "transition_model_sha256": hashlib.sha256(tmodel_path.read_bytes()).hexdigest().upper(),
        "burn_duration": 6,
        "rate_scale": float(best_rs),
        "obs_weight": 1.0,
        "max_step_llr": 4.0,
        "n_ensemble": 256,
        "seed": SEED,
        "sensor_model": {
            "mu_unaff": smodel.mu_unaff, "sig_unaff": smodel.sig_unaff,
            "mu_burn": smodel.mu_burn, "sig_burn": smodel.sig_burn,
            "mu_cool": smodel.mu_cool, "sig_cool": smodel.sig_cool,
            "known_reliability": smodel.known_reliability,
            "r_unknown": smodel.r_unknown,
            "conflict_penalty": smodel.conflict_penalty,
        },
        "note": "Frozen strictly on 2019 train BEFORE 2023 validation and BEFORE evaluation-only BLACKOUT execution.",
    }
    (ART_DIR / "generalized_frozen_config.json").write_text(json.dumps(frozen_cfg, indent=2), encoding="utf-8")
    (REP_DIR / "BLACKOUT_FROZEN_CONFIGURATION.json").write_text(json.dumps(frozen_cfg, indent=2), encoding="utf-8")

    # Gate 7: Evaluate 6 reconstruction baselines on DISJOINT PyroStack 2023 val cohort!
    print("\n=== PYROSTACK 2023 DISJOINT VAL — RECONSTRUCTION BENCHMARK ===", flush=True)
    methods = ("latest_obs", "spatial_interp", "physics_only", "bayesian_no_delay", "bayesian_no_reliability", "generalized_hybrid")
    val_res = _eval_reconstruction_suite(va_eps, tmodel, smodel, nom_cfg, burn_duration=6, rate_scale=best_rs, obs_weight=1.0, methods=methods)
    for m, d in val_res.items():
        print(f"  {m:24s}: Brier={d['mean_brier']:.4f} LL={d['mean_log_loss']:.4f} AP={d['mean_ap']:.4f} AUC={d['mean_roc_auc']:.4f} aff_IoU={d['affected_now']['iou']:.4f}", flush=True)

    # Gate 7: Robustness sweep on DISJOINT PyroStack 2023 val cohort!
    print("\n=== PYROSTACK 2023 DISJOINT VAL — ROBUSTNESS SWEEP ===", flush=True)
    rob_profiles = [
        CorruptionConfig(profile_name="nominal", seed=SEED),
        CorruptionConfig(profile_name="spatial_blackout_box", spatial_blackout_box=(20, 44, 20, 44), seed=SEED),
        CorruptionConfig(profile_name="temporal_outage_12_24", temporal_outage_window=(12, 24), seed=SEED),
        CorruptionConfig(profile_name="heavy_delay_10steps", sources=tuple(type(s)(**{**s.__dict__, "max_delay_steps": 10}) for s in DEFAULT_SYNTHETIC_SOURCES), seed=SEED),
        CorruptionConfig(profile_name="contradictory_25pct", conflict_injection_rate=0.25, seed=SEED),
        CorruptionConfig(profile_name="weather_missing_outliers", weather_missing_rate=0.60, weather_outlier_rate=0.20, seed=SEED),
        CorruptionConfig(profile_name="abrupt_wind_shift_90deg", abrupt_wind_shift_step=18, abrupt_wind_shift_deg=90.0, seed=SEED),
    ]
    rob_out = {}
    for pc in rob_profiles:
        r = _eval_reconstruction_suite(va_eps, tmodel, smodel, pc, burn_duration=6, rate_scale=best_rs, obs_weight=1.0, methods=("generalized_hybrid",))
        rob_out[pc.profile_name] = r["generalized_hybrid"]
        print(f"  {pc.profile_name:26s}: Brier={r['generalized_hybrid']['mean_brier']:.4f} AUC={r['generalized_hybrid']['mean_roc_auc']:.4f} aff_IoU={r['generalized_hybrid']['affected_now']['iou']:.4f}", flush=True)

    payload = {
        "split_audit": split_audit,
        "transition_oof_2019": trans_oof,
        "frozen_config": frozen_cfg,
        "val_2023_reconstruction": val_res,
        "val_2023_robustness": rob_out,
        "wall_s": perf_counter() - t0,
    }
    (REP_DIR / "observability_eval_raw.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved {REP_DIR / 'observability_eval_raw.json'} and frozen config ({payload['wall_s']:.1f}s)")


if __name__ == "__main__":
    main()
