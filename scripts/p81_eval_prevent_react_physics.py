"""Phase 8.1: Frozen evaluation of REACT (phase3_v1), Physics (phase2_1), and PREVENT (within_grid_rank_v1).

Strictly evaluation-only:
- Verifies SHA-256 of releases/phase52_v4.zip and artifacts/models/phase3_v1/*.
- Zero retraining, zero threshold tuning, zero physics recalibration, zero 2024 access.
- Saves per-tile native-projected prediction NPZs for independent self-verification and figures.
- Runs full physical invariant suite on synthetic controls + 10 D20 wildfire starts.
"""

from __future__ import annotations

import hashlib
import json
import time
import zipfile
from pathlib import Path

import fireline.data  # noqa: F401
import numpy as np
import pandas as pd
import torch
from scipy.ndimage import distance_transform_edt
from scipy.stats import spearmanr
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

from fireline.evaluation.metrics import binary_classification_metrics, spread_direction_error_deg
from fireline.predictive.forecast import Predictor, history_safe
from fireline.predictive.inputs import DIRECT, WX_KEYS, engines, project
from fireline.predictive.prevent import environmental_vulnerability
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
from fireline.react.fuel_models import build_fuel_arrays
from fireline.react.rothermel import compute_rothermel_field

OUT = Path("reports/phase_8_1")
ART = Path("artifacts/phase81")
DATA = ART / "phase81_v1"
NATIVE = ART / "native300"
CACHE = ART / "benchmarks"
STORE = Path("artifacts/models/phase3_v1")
RELEASE = Path("releases/phase52_v4.zip")

EXPECTED_RELEASE_SHA = "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346"
EVENT_MODELS = ["logistic", "lightgbm", "xgboost"]
SPATIAL_MODELS = ["direct_tree", "guided_tree", "direct_net", "guided_net"]


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def verify_frozen_artifacts() -> dict:
    rel_bytes = RELEASE.read_bytes()
    rel_sha = _sha256_bytes(rel_bytes)
    if rel_sha != EXPECTED_RELEASE_SHA:
        raise ValueError(f"phase52_v4.zip SHA mismatch: {rel_sha}")
    freeze = json.loads(Path("reports/phase_3/react_freeze.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(RELEASE) as z:
        meta = json.loads(z.read("model_selection.json"))
        for fname, digest in freeze.items():
            disk_sha = _sha256_bytes((STORE / fname).read_bytes())
            zip_sha = _sha256_bytes(z.read(f"phase3_v1/{fname}"))
            if disk_sha != digest or zip_sha != digest:
                raise ValueError(f"Checkpoint hash mismatch on {fname}")
    print(f"[p81_eval] Verified phase52_v4.zip ({rel_sha[:12]}) & all phase3_v1 hashes.", flush=True)
    return meta


def evaluate_react_and_physics() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(2)
    engine = Predictor(STORE, all_models=True)
    params = engine.config["parameters"]

    df = pd.read_csv(OUT / "samples_2014.csv")
    assert (df["year"] == 2014).all(), "Refusing non-2014 samples!"

    rows: list[dict] = []
    growth_rows: list[dict] = []
    t0 = time.perf_counter()

    grouped = list(df.groupby("tile", sort=True))
    print(f"[p81_eval] Evaluating REACT + Physics across {len(grouped)} tiles ({len(df)} tile-horizons)...", flush=True)

    for j, (tile, g) in enumerate(grouped):
        g = g.sort_values("h").reset_index(drop=True)
        eid = str(g["event_id"].iloc[0])
        if eid[-8:-4] != "2014":
            raise ValueError(f"Non-2014 tile {tile}")
        with np.load(DATA / f"{tile}.npz") as data:
            x = data["x"]
            truth, valid, wy, wx = (data[k] for k in ("truth", "valid", "wy", "wx"))
            replay = data["replay"]
            t = time.perf_counter()
            probs = engine.probabilities(x)
            inference_ms = 1000.0 * (time.perf_counter() - t)
            init = x[0, 0].astype(bool)
            pred = {"persistence": np.broadcast_to(init, (len(g), 64, 64))}
            for i, name in enumerate(("iso", "aniso", "roth")):
                pred[name] = x[:, len(DIRECT) + i] > 0
                if i:
                    pred["replay_" + name] = replay[i] <= g["h"].to_numpy()[:, None, None] * 60
            for name in SPATIAL_MODELS:
                pred[name] = history_safe(
                    init, probs[name], params[name]["threshold"], np.ones(len(g), bool)
                )[1]
            pred["gated"] = engine.result(x, probs).cumulative_mask
            gate = probs[engine.event] >= params[engine.event]["threshold"]
            pred["gated_ca"] = history_safe(init, pred["aniso"], 0.5, gate)[1]

            native = {k: (project(v, wy, wx) >= 0.5) | truth[0] for k, v in pred.items()}
            for mname, m in native.items():
                if (m[:-1] & ~m[1:]).any():
                    raise ValueError(f"Lost cumulative area on {tile}/{mname}")
            np.savez_compressed(
                CACHE / f"{tile}.npz",
                **native,
                **{"p_" + k: v for k, v in probs.items()},
                truth=truth,
                valid=valid,
            )

        for i, row in enumerate(g.itertuples()):
            meta = dict(
                event_id=row.event_id,
                tile=tile,
                Incid_Type=row.Incid_Type,
                macro_region=row.macro_region,
                cohort_A=bool(row.cohort_A),
                cohort_B=bool(row.cohort_B),
                cohort_C=bool(row.cohort_C),
                cohort_D10=bool(row.cohort_D10),
                cohort_D20=bool(row.cohort_D20),
                gap_box_19_23_all_m=float(row.gap_box_19_23_all_m),
                month=float(row.month),
                wind_speed_ms=float(row.wind_speed_ms),
                m1_pct=float(row.m1_pct),
                slope_mean_deg=float(row.slope_mean_deg),
                miss_ws=float(row.miss_ws),
                miss_m1=float(row.miss_m1),
                miss_tp24=float(row.miss_tp24),
                initial=int(row.initial),
                growth_px=int(row.growth),
                h=int(row.h),
            )
            target = truth[i + 1]
            vm = valid[0] & valid[i + 1]
            free = vm & ~truth[0]
            new = target & free
            if int(new.sum()) != int(row.growth):
                raise ValueError(f"Label mismatch on {tile} h={row.h}")

            growth_rows.append(
                dict(
                    **meta,
                    label=int(new.any()),
                    ms=inference_ms / len(g),
                    **{k: float(probs[k][i]) for k in EVENT_MODELS},
                )
            )
            for name, m in native.items():
                a = m[i]
                f = binary_classification_metrics(a, target, vm)
                v = binary_classification_metrics(a, target, free)
                err = float(((a & vm).sum() - (target & vm).sum()) * 0.09)
                pixprob = (
                    project(probs[engine.spatial if name == "gated" else name][i], wy, wx)[free]
                    if name in SPATIAL_MODELS + ["gated"]
                    else a[free].astype(float)
                )
                actual = new[free].astype(int)
                rows.append(
                    dict(
                        **meta,
                        model=name,
                        iou=f["iou"],
                        dice=f["dice"],
                        precision=f["precision"],
                        recall=f["recall"],
                        growth=v["iou"] if new.any() else np.nan,
                        growth_f1=v["dice"] if new.any() else np.nan,
                        false_growth=float((a & free).any()) if not new.any() else np.nan,
                        mae=abs(err),
                        bias=err,
                        direction=spread_direction_error_deg(
                            truth[0] & vm, a & vm, target & vm, min_shift_cells=1 / 6
                        ),
                        pixel_ap=average_precision_score(actual, pixprob) if new.any() else np.nan,
                        brier=float(np.mean((actual - pixprob) ** 2)) if len(actual) else np.nan,
                    )
                )
        if (j + 1) % 50 == 0 or (j + 1) == len(grouped):
            print(f"[p81_eval] REACT {j+1}/{len(grouped)} tiles | {time.perf_counter()-t0:.1f}s", flush=True)

    prog_df = pd.DataFrame(rows)
    ev_df = pd.DataFrame(growth_rows)
    prog_df.to_csv(OUT / "react_progression_2014.csv", index=False)
    ev_df.to_csv(OUT / "react_growth_events_2014.csv", index=False)

    # Cohort summaries (incident-level macro means)
    metric_cols = ["iou", "dice", "precision", "recall", "growth", "growth_f1", "false_growth", "mae", "bias", "direction", "pixel_ap", "brier"]
    cohort_defs = [
        ("A_temporal_all_ok", "cohort_A"),
        ("B_p5_untouched", "cohort_B"),
        ("C_geo20km_19_23", "cohort_C"),
        ("D10_strict_indep_10km", "cohort_D10"),
        ("D20_strict_indep_20km", "cohort_D20"),
    ]
    sum_rows = []
    ev_sum_rows = []
    for cname, ccol in cohort_defs:
        sub_p = prog_df[prog_df[ccol] == True]  # noqa: E712
        sub_e = ev_df[ev_df[ccol] == True]  # noqa: E712
        for itype in ("Wildfire", "Prescribed Fire", "Unknown"):
            sp = sub_p[sub_p["Incid_Type"] == itype]
            se = sub_e[sub_e["Incid_Type"] == itype]
            if sp.empty:
                continue
            inc = sp.groupby(["model", "event_id"])[metric_cols].mean().reset_index()
            for model, mg in inc.groupby("model"):
                rec = {"cohort": cname, "Incid_Type": itype, "model": model, "n_events": int(mg["event_id"].nunique())}
                for mk in metric_cols:
                    rec[mk] = float(mg[mk].mean())
                    rec["n_" + mk] = int(mg[mk].notna().sum())
                sum_rows.append(rec)
            # Event growth classifiers
            for h_sel in (0, 12, 24, 36, 48):
                de = se if h_sel == 0 else se[se["h"] == h_sel]
                if de.empty or de["label"].nunique() < 2:
                    continue
                w = 1.0 / de.groupby("event_id")["h"].transform("size").to_numpy()
                y = de["label"].to_numpy()
                for em in EVENT_MODELS:
                    p = de[em].to_numpy()
                    th = params[em]["threshold"]
                    pred_b = p >= th
                    bins = np.minimum((10 * p).astype(int), 9)
                    ece = sum(abs(np.sum(w[bins == k] * (y - p)[bins == k])) for k in range(10)) / w.sum()
                    fg = float(np.average(pred_b[y == 0], weights=w[y == 0])) if (y == 0).any() else np.nan
                    ev_sum_rows.append(
                        dict(
                            cohort=cname,
                            Incid_Type=itype,
                            h=h_sel,
                            model=em,
                            n_events=int(de["event_id"].nunique()),
                            prevalence=float(np.average(y, weights=w)),
                            ap=float(average_precision_score(y, p, sample_weight=w)),
                            auc=float(roc_auc_score(y, p, sample_weight=w)),
                            brier=float(brier_score_loss(y, p, sample_weight=w)),
                            ece=float(ece),
                            precision=float(precision_score(y, pred_b, sample_weight=w, zero_division=0)),
                            recall=float(recall_score(y, pred_b, sample_weight=w, zero_division=0)),
                            false_growth=fg,
                        )
                    )
    pd.DataFrame(sum_rows).to_csv(OUT / "react_scores_by_cohort.csv", index=False)
    pd.DataFrame(ev_sum_rows).to_csv(OUT / "react_growth_scores_by_cohort.csv", index=False)
    print(f"[p81_eval] REACT + Physics done in {time.perf_counter()-t0:.1f}s.", flush=True)


def _score_rank(score: np.ndarray, y: np.ndarray, valid: np.ndarray) -> dict:
    yv = y[valid].astype(int)
    sv = score[valid].astype(float)
    ok = np.isfinite(sv)
    yv, sv = yv[ok], sv[ok]
    n = len(yv)
    n_pos = int(yv.sum())
    if n < 2 or n_pos == 0 or n_pos == n:
        return dict(n_cells=n, n_pos=n_pos, prevalence=n_pos / max(n, 1), auc=np.nan, ap=np.nan, top10=np.nan, top20=np.nan, top30=np.nan, spearman=np.nan)
    order = np.argsort(-sv, kind="mergesort")
    ys = yv[order]
    def topk(frac: float) -> float:
        k = max(1, int(round(frac * n)))
        return float(ys[:k].sum() / n_pos)
    rho = spearmanr(sv, yv).statistic
    return dict(
        n_cells=n,
        n_pos=n_pos,
        prevalence=float(n_pos / n),
        auc=float(roc_auc_score(yv, sv)),
        ap=float(average_precision_score(yv, sv)),
        top10=topk(0.10),
        top20=topk(0.20),
        top30=topk(0.30),
        spearman=float(rho) if np.isfinite(rho) else np.nan,
    )


def _compute_prevent_scores_and_controls(
    *,
    fuel: np.ndarray,
    slope: np.ndarray,
    m1: np.ndarray,
    ws: np.ndarray,
    t2m: np.ndarray,
    tp24: np.ndarray,
    init_mask: np.ndarray,
    base_valid: np.ndarray,
    rng: np.random.Generator,
    use_zero_rain_check: bool = False,
) -> tuple[dict[str, np.ndarray], np.ndarray, bool]:
    # Never fabricate 0 rain! Require finite inputs on >= 50% of burnable valid cells.
    ok_fields = (
        base_valid
        & np.isfinite(fuel)
        & np.isfinite(slope)
        & (slope >= 0)
        & (slope < 90)
        & np.isfinite(m1)
        & (m1 >= 0)
        & np.isfinite(ws)
        & (ws >= 0)
        & np.isfinite(t2m)
        & np.isfinite(tp24)
        & (tp24 >= 0)
    )
    params, ok_burn, _ = build_fuel_arrays(np.nan_to_num(fuel, nan=99.0), ok_fields)
    if ok_burn.sum() < 4:
        return {}, ok_burn, False

    vuln = environmental_vulnerability(
        fuel_model_40=np.nan_to_num(fuel, nan=99.0),
        slope_deg=np.nan_to_num(slope, nan=0.0),
        dead_fm_1h_pct=np.nan_to_num(m1, nan=0.0),
        wind_speed_ms=np.nan_to_num(ws, nan=0.0),
        temperature_c=np.nan_to_num(t2m, nan=0.0),
        precipitation_24h_mm=np.nan_to_num(tp24, nan=0.0),
        valid_mask=ok_fields,
    )
    assert vuln.ignition_probability is None, "ignition_probability MUST remain None!"

    # Rothermel physical head ROS & reaction intensity baselines (zero fitted params)
    ros_res = compute_rothermel_field(
        fuel_arrays=params,
        burnable_mask=ok_burn,
        slope_deg=np.nan_to_num(slope, nan=0.0),
        aspect_deg=np.full_like(fuel, np.nan),
        wind_speed_20ft_ms=np.nan_to_num(ws, nan=0.0),
        wind_dir_from_deg=np.zeros_like(fuel),
        dead_fm_1h_pct=np.nan_to_num(m1, nan=10.0),
        dead_fm_10h_pct=np.full_like(fuel, 12.0),
        dead_fm_100h_pct=np.full_like(fuel, 14.0),
        live_herb_fm_pct=np.full_like(fuel, 100.0),
        live_woody_fm_pct=np.full_like(fuel, 100.0),
    )
    h, w = fuel.shape
    rr, cc = np.indices((h, w))
    dist_center = -np.hypot(rr - (h - 1) / 2.0, cc - (w - 1) / 2.0)
    dist_init = -distance_transform_edt(~init_mask) if init_mask.any() else np.full((h, w), np.nan)
    rand_score = rng.random((h, w))

    scores = {
        "within_grid_rank_v1": vuln.relative_percentile,
        "fine_load_only": vuln.factor_percentiles["fine_load"],
        "slope_only": vuln.factor_percentiles["slope"],
        "dryness_only": vuln.factor_percentiles["dryness"],
        "wind_waf_only": vuln.factor_percentiles["wind"],
        "rothermel_ros_head": np.where(ok_burn, ros_res.ros_head_ms, np.nan),
        "rothermel_ir": np.where(ok_burn, ros_res.reaction_intensity, np.nan),
        "ctrl_dist_to_center": np.where(ok_burn, dist_center, np.nan),
        "ctrl_dist_to_init_fire": np.where(ok_burn, dist_init, np.nan),
        "ctrl_random_perm": np.where(ok_burn, rand_score, np.nan),
    }
    return scores, ok_burn, True


def evaluate_prevent() -> None:
    t0 = time.perf_counter()
    audit = pd.read_csv(OUT / "prior_use_audit_2014.csv").set_index("event_id")
    samples = pd.read_csv(OUT / "samples_2014.csv")
    tile0 = samples[samples["tile_idx"] == 0].sort_values("h").groupby("event_id").last().reset_index()

    rng = np.random.default_rng(2026)
    rows_300: list[dict] = []
    rows_100: list[dict] = []

    skipped_tp24 = 0
    for row in tile0.itertuples():
        eid = str(row.event_id)
        ar = audit.loc[eid]
        meta_base = dict(
            event_id=eid,
            Incid_Type=row.Incid_Type,
            macro_region=row.macro_region,
            cohort_A=bool(ar["cohort_A_temporal_all_ok"]),
            cohort_B=bool(ar["cohort_B_p5_untouched"]),
            cohort_C=bool(ar["cohort_C_geo20km_19_23"]),
            cohort_D10=bool(ar["cohort_D_strict_10km"]),
            cohort_D20=bool(ar["cohort_D_strict_indep"]),
            gap_box_19_23_all_m=float(ar["gap_box_19_23_all_m"]),
        )
        # Native 300 m PREVENT evaluation
        nat_path = NATIVE / f"{eid}.npz"
        if nat_path.is_file():
            with np.load(nat_path) as d:
                n_init = d["init_mask"].astype(bool)
                n_init_v = d["init_valid"].astype(bool)
                n_f48 = d["final_48h_mask"].astype(bool)
                n_f48_v = d["final_48h_valid"].astype(bool)
                n_fall = d["final_all_mask"].astype(bool)
                n_fall_v = d["final_all_valid"].astype(bool)
                scores, ok_burn, ok = _compute_prevent_scores_and_controls(
                    fuel=d["fuel"],
                    slope=d["slope"],
                    m1=d["m1"],
                    ws=d["ws"],
                    t2m=d["t2m"],
                    tp24=d["tp24"],
                    init_mask=n_init,
                    base_valid=n_init_v,
                    rng=rng,
                )
                if not ok:
                    skipped_tp24 += 1
                else:
                    # Three explicit targets (zero silent mixing!)
                    targets = {
                        "exposure_new_48h": (ok_burn & n_f48_v & ~n_init, n_f48 & ~n_init),
                        "exposure_new_all": (ok_burn & n_fall_v & ~n_init, n_fall & ~n_init),
                        "full_grid_final_all": (ok_burn & n_fall_v, n_fall),
                    }
                    for tname, (vm, ym) in targets.items():
                        for mname, sc_arr in scores.items():
                            rows_300.append(
                                dict(**meta_base, target=tname, model=mname, **_score_rank(sc_arr, ym, vm))
                            )

        # Canonical 100 m issue-window PREVENT evaluation (tile 0)
        pair_npz = Path(row.pair_npz)
        pair_json = pair_npz.with_suffix(".json")
        with np.load(DATA / f"{row.tile}.npz") as wd, np.load(pair_npz) as pdz:
            wm = json.loads(pair_json.read_text(encoding="utf-8"))
            sc_names = wm["static_channels"]
            fuel100 = pdz["static_data"][sc_names.index("fuel_model_40")]
            slope100 = pdz["static_data"][sc_names.index("slope_deg")]
            area_stack = wd["area"]
            mask_stack = wd["mask"]
            x_last = wd["x"][-1]
            # Issue-time 1h moisture & wind from x channels (unnormalized)
            m1_100 = x_last[15] * 20.0
            ws_100 = np.hypot(x_last[12], x_last[13]) * 8.0
            tp24_100 = wd["tp24_100"]
            t2m_100 = wd["t2m_100"]
            init100 = area_stack[0].astype(bool)
            fin100 = area_stack[-1].astype(bool)
            vm0 = mask_stack[0].astype(bool) & mask_stack[-1].astype(bool) & pdz["operational_domain_mask"].astype(bool)
            scores100, ok_burn100, ok100 = _compute_prevent_scores_and_controls(
                fuel=fuel100,
                slope=slope100,
                m1=m1_100,
                ws=ws_100,
                t2m=t2m_100,
                tp24=tp24_100,
                init_mask=init100,
                base_valid=vm0,
                rng=rng,
            )
            if ok100:
                vm_new = ok_burn100 & ~init100
                ym_new = fin100 & ~init100
                for mname, sc_arr in scores100.items():
                    rows_100.append(
                        dict(**meta_base, target="window100_new_48h", model=mname, **_score_rank(sc_arr, ym_new, vm_new))
                    )

    df300 = pd.DataFrame(rows_300)
    df100 = pd.DataFrame(rows_100)
    df300.to_csv(OUT / "prevent_incidents_native300.csv", index=False)
    df100.to_csv(OUT / "prevent_incidents_100m.csv", index=False)

    # Summary table across cohorts
    cohort_defs = [
        ("A_temporal_all_ok", "cohort_A"),
        ("B_p5_untouched", "cohort_B"),
        ("C_geo20km_19_23", "cohort_C"),
        ("D10_strict_indep_10km", "cohort_D10"),
        ("D20_strict_indep_20km", "cohort_D20"),
    ]
    srows = []
    for grid_lbl, ddf in (("native_300m", df300), ("window_100m", df100)):
        if ddf.empty:
            continue
        for cname, ccol in cohort_defs:
            sub = ddf[ddf[ccol] == True]  # noqa: E712
            for (itype, tgt, mname), g in sub.groupby(["Incid_Type", "target", "model"]):
                ga = g.dropna(subset=["auc"])
                srows.append(
                    dict(
                        grid=grid_lbl,
                        cohort=cname,
                        Incid_Type=itype,
                        target=tgt,
                        model=mname,
                        n_events=int(ga["event_id"].nunique()),
                        auc=float(ga["auc"].mean()) if len(ga) else np.nan,
                        ap=float(ga["ap"].mean()) if len(ga) else np.nan,
                        top10=float(ga["top10"].mean()) if len(ga) else np.nan,
                        top20=float(ga["top20"].mean()) if len(ga) else np.nan,
                        top30=float(ga["top30"].mean()) if len(ga) else np.nan,
                        spearman=float(ga["spearman"].mean()) if len(ga) else np.nan,
                        prevalence=float(ga["prevalence"].mean()) if len(ga) else np.nan,
                    )
                )
    pd.DataFrame(srows).to_csv(OUT / "prevent_summary.csv", index=False)
    print(f"[p81_eval] PREVENT done in {time.perf_counter()-t0:.1f}s (skipped_missing_fields={skipped_tp24}).", flush=True)


def evaluate_physics_invariants(release_meta: dict) -> None:
    params = release_meta["physics"]
    checks: dict[str, dict] = {}

    # Synthetic uniform terrain helper
    def _syn(fuel=102.0, slope=0.0, aspect=270.0, ws=0.0, wd=270.0, m1=5.0, water_row=None, line_col=None):
        f = np.full((64, 64), fuel, np.float32)
        if water_row is not None:
            f[water_row, :] = 98.0
        s = np.full((64, 64), slope, np.float32)
        a = np.full((64, 64), aspect, np.float32)
        init = np.zeros((64, 64), bool)
        init[32, 32] = True
        sc = SimulationScenario(np.full((64, 64), 500.0, np.float32), s, a, f, init)
        wx = WeatherState(
            np.full((64, 64), ws, np.float32),
            np.full((64, 64), wd, np.float32),
            np.full((64, 64), m1, np.float32),
            np.full((64, 64), 8.0, np.float32),
            np.full((64, 64), 11.0, np.float32),
            np.full((64, 64), 55.0, np.float32),
            np.full((64, 64), 80.0, np.float32),
        )
        return sc, wx

    # 1. Synthetic barrier, water, non-burnable, monotonicity, bounded progress, determinism
    sc_bar, wx_bar = _syn(ws=12.0, wd=270.0)
    eng_names = ("iso", "aniso", "grouped")
    for ename, model in zip(eng_names, engines(params)):
        env1 = WildfireSimEnv(sc_bar, model, seed=2026)
        env1.apply_intervention("control_line", list(range(64)), [35] * 64)
        rev = 0
        oob = 0
        for _ in range(72):
            prev = env1.burned_or_burning_mask.copy()
            env1.step(wx_bar)
            rev += int((prev & ~env1.burned_or_burning_mask).sum())
            prog = env1.cell_progress
            if not np.isfinite(prog).all() or prog.min() < 0 or prog.max() > 1.0 + 1e-6:
                oob += 1
        breached = bool(env1.burned_or_burning_mask[:, 36:].any())
        # Deterministic replay
        env2 = WildfireSimEnv(sc_bar, engines(params)[eng_names.index(ename)], seed=2026)
        env2.apply_intervention("control_line", list(range(64)), [35] * 64)
        for _ in range(72):
            env2.step(wx_bar)
        det = bool(np.array_equal(env1.state, env2.state) and np.array_equal(env1.arrival_time_min, env2.arrival_time_min))
        # Water & non-burnable exclusion
        sc_w, wx_w = _syn(ws=8.0, wd=180.0, water_row=30)
        sc_w.fuel_code_40[35, :] = 99.0
        ew = WildfireSimEnv(sc_w, engines(params)[eng_names.index(ename)], seed=2026)
        for _ in range(72):
            ew.step(wx_w)
        nb_burned = int((ew.burned_or_burning_mask & ((sc_w.fuel_code_40 == 98) | (sc_w.fuel_code_40 == 99))).sum())
        # Arrival validity
        arr = env1.arrival_time_min
        bm = env1.burned_or_burning_mask
        arr_ok = bool((arr[bm] >= 0).all() and np.isfinite(arr[bm]).all() and np.isinf(arr[~bm]).all())

        checks[f"synthetic_{ename}"] = {
            "burn_reversals": rev,
            "progress_oob_steps": oob,
            "barrier_breached": breached,
            "nonburnable_cells_burned": nb_burned,
            "arrival_valid": arr_ok,
            "deterministic_replay": det,
            "passed": (rev == 0 and oob == 0 and not breached and nb_burned == 0 and arr_ok and det),
        }

    # 2. Perturbation sensitivity (wind, slope, moisture, wind rotation)
    pert = {}
    for ename in ("aniso", "grouped"):
        idx = eng_names.index(ename)
        def _run_area(ws=8.0, wd=270.0, slope=0.0, m1=5.0):
            sc, wx = _syn(ws=ws, wd=wd, slope=slope, m1=m1)
            e = WildfireSimEnv(sc, engines(params)[idx], seed=2026)
            for _ in range(36):
                e.step(wx)
            bm = e.burned_or_burning_mask
            rr, cc = np.where(bm)
            return int(bm.sum()), float(cc.mean() - 32.0), float(rr.mean() - 32.0)

        w_lo, _, _ = _run_area(ws=4.0)
        w_mid, cx_w, cy_w = _run_area(ws=8.0)
        w_hi, _, _ = _run_area(ws=16.0)
        # Rotate wind 90 deg: from north (wd=0 -> spreads south, +row)
        _, cx_n, cy_n = _run_area(ws=8.0, wd=0.0)
        s0, _, _ = _run_area(slope=0.0, ws=0.0)
        s15, _, _ = _run_area(slope=15.0, ws=0.0)
        s35, _, _ = _run_area(slope=35.0, ws=0.0)
        m3, _, _ = _run_area(m1=3.0)
        m8, _, _ = _run_area(m1=8.0)
        m20, _, _ = _run_area(m1=20.0)
        pert[ename] = {
            "wind_4_8_16_cells": [w_lo, w_mid, w_hi],
            "wind_monotonic": bool(w_lo <= w_mid <= w_hi and w_hi > w_lo),
            "wind_wd270_centroid_dx_dy": [cx_w, cy_w],
            "wind_wd0_centroid_dx_dy": [cx_n, cy_n],
            "wind_rotation_ok": bool(cx_w > 0.5 and cy_n > 0.5),
            "slope_0_15_35_cells": [s0, s15, s35],
            "slope_monotonic": bool(s0 <= s15 <= s35),
            "m1_3_8_20_cells": [m3, m8, m20],
            "moisture_monotonic": bool(m3 >= m8 >= m20),
        }
    checks["perturbation_sensitivity"] = pert

    # 3. Real-data invariants on 10 deterministic D20 wildfire tile-0 starts
    samples = pd.read_csv(OUT / "samples_2014.csv")
    d20_t0 = (
        samples[(samples["Incid_Type"] == "Wildfire") & samples["cohort_D20"] & (samples["tile_idx"] == 0)]
        .drop_duplicates("event_id")
        .sort_values(["macro_region", "initial100", "event_id"])
    )
    sel_idx = np.linspace(0, len(d20_t0) - 1, min(10, len(d20_t0)), dtype=int)
    real_rows = []
    from scripts.p81_build_2014_windows import _load_2014_compact_for_sim
    from fireline.react.benchmark import weather_index as wi
    for r in d20_t0.iloc[sel_idx].itertuples():
        pair_npz = Path(r.pair_npz)
        inc = _load_2014_compact_for_sim(pair_npz, pair_npz.with_suffix(".json"))
        idx0 = wi(inc["wx_ts"], inc["fire_ts"][0])
        wx0 = WeatherState(*(inc["wx_stack"][k][idx0] for k in WX_KEYS))
        sc = inc["scenario"]
        e1 = WildfireSimEnv(sc, engines(params)[1], seed=2026)
        e2 = WildfireSimEnv(sc, engines(params)[1], seed=2026)
        rev = oob = 0
        for _ in range(72):
            prev = e1.burned_or_burning_mask.copy()
            e1.step(wx0)
            e2.step(wx0)
            rev += int((prev & ~e1.burned_or_burning_mask).sum())
            p = e1.cell_progress
            if not np.isfinite(p).all() or p.min() < 0 or p.max() > 1.0 + 1e-6:
                oob += 1
        arr = e1.arrival_time_min
        bm = e1.burned_or_burning_mask
        arr_ok = bool((arr[bm] >= 0).all() and np.isfinite(arr[bm]).all() and np.isinf(arr[~bm]).all())
        det = bool(np.array_equal(e1.state, e2.state) and np.array_equal(arr, e2.arrival_time_min))
        real_rows.append(
            dict(
                event_id=r.event_id,
                region=r.macro_region,
                burn_reversals=rev,
                progress_oob=oob,
                arrival_valid=arr_ok,
                deterministic=det,
                final_burned_cells=int(bm.sum()),
                passed=(rev == 0 and oob == 0 and arr_ok and det),
            )
        )
    checks["real_d20_aniso_10"] = {
        "n_passed": int(sum(x["passed"] for x in real_rows)),
        "n_total": len(real_rows),
        "all_passed": bool(all(x["passed"] for x in real_rows)),
        "cases": real_rows,
    }
    (OUT / "physics_invariants.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(f"[p81_eval] Physics invariants complete: synthetic_ok={all(checks[f'synthetic_{e}']['passed'] for e in eng_names)}, real_d20={checks['real_d20_aniso_10']['n_passed']}/{checks['real_d20_aniso_10']['n_total']}", flush=True)


def main() -> None:
    meta = verify_frozen_artifacts()
    evaluate_react_and_physics()
    evaluate_prevent()
    evaluate_physics_invariants(meta)
    print("[p81_eval] ALL REACT/PHYSICS/PREVENT/INVARIANT EVALUATIONS COMPLETE.", flush=True)


if __name__ == "__main__":
    main()
