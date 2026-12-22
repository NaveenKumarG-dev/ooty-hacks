"""Gate 7: Post-freeze evaluation-only BLACKOUT run using Phase 9.2 Robust Bayesian Engine.

- Loads ONLY `artifacts/phase_9_2/frozen_configuration.json` (zero BLACKOUT fitting/tuning!).
- Writes NEW blind submission to `outputs/blackout_phase_9_2/blackout_submission.csv`.
- Leaves `outputs/blackout/` (P1), `outputs/blackout_generalized/` (P9), and `outputs/blackout_phase_9_1/` (P9.1) byte-for-byte untouched!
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
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from fireline.blackout.config import BLIND_SCENARIOS, CAL_SCENARIO, CHECKPOINTS, GRID_H, GRID_W, RAW_DIR, rc_to_cell_id
from fireline.observability.blackout_adapter import build_blackout_packet_store, load_blackout_terrain_adapter
from fireline.observability.reconstruction import GenericSensorModel
from fireline.observability.regime_adaptive import PhysicalRegime, forecast_multi_regime, run_multi_regime_filter

FROZEN_CFG = Path("artifacts/phase_9_2/frozen_configuration.json")
OUT_DIR = Path("outputs/blackout_phase_9_2")
REP_DIR = Path("reports/phase_9_2")


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _metrics(yt: np.ndarray, yp: np.ndarray) -> dict[str, Any]:
    ypc = np.clip(yp, 1e-12, 1.0 - 1e-12)
    pred = (yp >= 0.5).astype(int)
    tp = int(((pred == 1) & (yt == 1)).sum())
    fp = int(((pred == 1) & (yt == 0)).sum())
    fn = int(((pred == 0) & (yt == 1)).sum())
    return {
        "n": int(len(yt)), "pos": int(yt.sum()),
        "brier": float(brier_score_loss(yt, yp)),
        "log_loss": float(log_loss(yt, ypc, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(yt, yp)) if len(np.unique(yt)) == 2 else None,
        "ap": float(average_precision_score(yt, yp)) if len(np.unique(yt)) == 2 else None,
        "iou": float(tp / max(1, tp + fp + fn)),
        "f1": float(2 * tp / max(1, 2 * tp + fp + fn)),
    }


def main() -> None:
    t0 = perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REP_DIR.mkdir(parents=True, exist_ok=True)

    cfg = json.loads(FROZEN_CFG.read_text(encoding="utf-8"))
    assert cfg["blackout_bundle_used_for_training_or_tuning"] is False
    assert cfg["locked_2024_accessed"] is False
    assert cfg["d20_2014_accessed"] is False
    regimes = tuple(PhysicalRegime(**r) for r in cfg["regimes"])
    inf_kw = dict(cfg["inference_kwargs"])
    sm_d = cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability={},  # Unknown BLACKOUT sensors strictly use conservative r_unknown prior!
        r_unknown=sm_d["r_unknown"], conflict_penalty=sm_d["conflict_penalty"],
    )

    terrain = load_blackout_terrain_adapter(RAW_DIR / "core_reference/terrain.csv")
    store = build_blackout_packet_store(RAW_DIR / "thermal_packets.csv", RAW_DIR / "weather_packets.csv")
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    cell_ids = np.array([rc_to_cell_id(r, c) for r in range(GRID_H) for c in range(GRID_W)])
    init_mask = np.zeros((GRID_H, GRID_W), dtype=bool)
    init_mask[2015 // GRID_W, 2015 % GRID_W] = True

    def _run_one(st, scen: str, ck: int, n_ens: int | None = None):
        snap = st.get_available(scen, ck)
        rf = run_multi_regime_filter(
            snap, terrain, init_mask, smodel,
            regimes=regimes, dt_min=cfg["dt_min"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            adaptive_weights=True, **inf_kw,
        )
        fc = forecast_multi_regime(
            rf, terrain, h1_steps=3, h2_steps=6,
            n_ensemble=int(n_ens or cfg["n_ensemble"]), dt_min=cfg["dt_min"], seed=cfg["seed"],
        )
        return rf, fc

    print(f"=== PHASE 9.2 POST-FREEZE EVALUATION-ONLY BLIND RUN ({cfg['selected_method_name']}) ===", flush=True)
    blind_frames = []
    mut_ok: dict[str, bool] = {}
    regime_logs: dict[str, Any] = {}
    for scen in BLIND_SCENARIOS:
        s_frames = []
        for ck in CHECKPOINTS:
            rf, fc = _run_one(store, scen, ck)
            b = np.round(fc.burning_now.ravel(), 8)
            a = np.maximum(np.round(fc.affected_now.ravel(), 8), b)
            n3 = np.clip(np.round(fc.new_affected_h1.ravel(), 8), 0.0, 1.0 - a)
            n6 = np.clip(np.maximum(np.round(fc.new_affected_h2.ravel(), 8), n3), 0.0, 1.0 - a)
            s_frames.append(pd.DataFrame({
                "scenario_id": scen, "cutoff_step": ck, "cell_id": cell_ids,
                "burning_now": b, "affected_now": a, "new_affected_3": n3, "new_affected_6": n6,
            }))
            keys = [r.regime_id for r in regimes]
            doms = [max(keys, key=lambda k: row[k]) for row in rf.weight_history]
            sw = sum(1 for i in range(1, len(doms)) if doms[i] != doms[i - 1])
            regime_logs[f"{scen}_ck{ck}"] = {
                "dominant": rf.diagnostics["dominant_regime"],
                "weights": rf.regime_weights,
                "switches": sw,
                "max_eff_ll_span_nats": rf.diagnostics["max_eff_ll_span_nats"],
                "E_aff": float(a.sum()), "E_burn": float(b.sum()), "E_new6": float(n6.sum()),
            }
            print(f"  {scen} ck={ck}: dom={rf.diagnostics['dominant_regime']:11s} sw={sw:2d} E[burn]={b.sum():5.1f} E[aff]={a.sum():6.1f} E[n6]={n6.sum():5.1f}", flush=True)
            _, fc_0 = _run_one(store, scen, ck, n_ens=64)
            _, fc_c = _run_one(store.with_perturbed_unavailable(scen, ck, drop_all=False), scen, ck, n_ens=64)
            _, fc_d = _run_one(store.with_perturbed_unavailable(scen, ck, drop_all=True), scen, ck, n_ens=64)
            mut_ok[f"{scen}_ck{ck}"] = bool(np.array_equal(fc_0.affected_now, fc_c.affected_now) and np.array_equal(fc_0.affected_now, fc_d.affected_now))
        df_s = pd.concat(s_frames, ignore_index=True)
        df_s.to_csv(OUT_DIR / f"{scen}_predictions.csv", index=False)
        blind_frames.append(df_s)

    sub = pd.concat(blind_frames, ignore_index=True)
    sub_path = OUT_DIR / "blackout_submission.csv"
    sub.to_csv(sub_path, index=False)

    arr = sub[["burning_now", "affected_now", "new_affected_3", "new_affected_6"]].to_numpy(dtype=np.float64)
    idx = sub["cell_id"].str[1:].astype(int).to_numpy()
    nonb = ~terrain.burnable.ravel()[idx]
    val = {
        "row_count": int(len(sub)),
        "row_count_ok": len(sub) == 40960,
        "unique_keys_ok": not sub.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any(),
        "no_nan_ok": bool(not sub.isna().any().any()),
        "finite_ok": bool(np.isfinite(arr).all()),
        "bounds_ok": bool((arr >= 0.0).all() and (arr <= 1.0).all()),
        "burn_le_aff_ok": bool((arr[:, 0] <= arr[:, 1] + 1e-12).all()),
        "new3_le_new6_ok": bool((arr[:, 2] <= arr[:, 3] + 1e-12).all()),
        "new6_plus_aff_le_1_ok": bool((arr[:, 3] + arr[:, 1] <= 1.0 + 1e-12).all()),
        "rock_zero_ok": bool((arr[nonb] == 0.0).all()),
    }
    val["all_passed"] = all(v for k, v in val.items() if k.endswith("_ok"))
    assert val["all_passed"], f"Validation failed: {val}"

    print("\n=== POST-FREEZE EVALUATION-ONLY CAL01 CHECK ===", flush=True)
    targets = ("burning_now", "affected_now", "new_affected_3", "new_affected_6")
    yt_all = {t: [] for t in targets}
    yp_all = {t: [] for t in targets}
    for ck in CHECKPOINTS:
        rf, fc = _run_one(store, CAL_SCENARIO, ck)
        _, fc_0 = _run_one(store, CAL_SCENARIO, ck, n_ens=64)
        _, fc_c = _run_one(store.with_perturbed_unavailable(CAL_SCENARIO, ck, drop_all=False), CAL_SCENARIO, ck, n_ens=64)
        mut_ok[f"CAL01_ck{ck}"] = bool(np.array_equal(fc_0.affected_now, fc_c.affected_now))
        keys = [r.regime_id for r in regimes]
        doms = [max(keys, key=lambda k: row[k]) for row in rf.weight_history]
        sw = sum(1 for i in range(1, len(doms)) if doms[i] != doms[i - 1])
        regime_logs[f"CAL01_ck{ck}"] = {
            "dominant": rf.diagnostics["dominant_regime"], "weights": rf.regime_weights,
            "switches": sw, "max_eff_ll_span_nats": rf.diagnostics["max_eff_ll_span_nats"],
            "E_aff": float(fc.affected_now.sum()), "E_burn": float(fc.burning_now.sum()), "E_new6": float(fc.new_affected_h2.sum()),
        }
        print(f"  CAL01 ck={ck}: dom={rf.diagnostics['dominant_regime']:11s} sw={sw:2d} E[burn]={fc.burning_now.sum():5.1f} E[aff]={fc.affected_now.sum():6.1f} E[n6]={fc.new_affected_h2.sum():5.1f}", flush=True)
        gt = cal_truth[cal_truth["cutoff_step"] == ck].copy()
        gt["_idx"] = gt["cell_id"].str[1:].astype(int)
        gt = gt.sort_values("_idx")
        bm = gt["burnable"].values == 1
        for t, pa in (("burning_now", fc.burning_now.ravel()), ("affected_now", fc.affected_now.ravel()), ("new_affected_3", fc.new_affected_h1.ravel()), ("new_affected_6", fc.new_affected_h2.ravel())):
            yt_all[t].append(gt[t].values.astype(int)[bm])
            yp_all[t].append(pa[bm])

    cm = {t: _metrics(np.concatenate(yt_all[t]), np.concatenate(yp_all[t])) for t in targets}
    cm["mean_brier"] = float(np.mean([cm[t]["brier"] for t in targets]))
    cm["mean_log_loss"] = float(np.mean([cm[t]["log_loss"] for t in targets]))
    cm["mean_roc_auc"] = float(np.mean([cm[t]["roc_auc"] for t in targets]))
    cm["mean_ap"] = float(np.mean([cm[t]["ap"] for t in targets]))
    print(f"\n  PHASE 9.2 CAL01 (ZERO BLACKOUT TRAINING/TUNING!): Brier={cm['mean_brier']:.4f} LL={cm['mean_log_loss']:.4f} AP={cm['mean_ap']:.4f} AUC={cm['mean_roc_auc']:.4f}", flush=True)

    # Verify ALL THREE previous blind submission files remain byte-for-byte intact!
    p1_sha = _sha256(Path("outputs/blackout/blackout_submission.csv"))
    p9_sha = _sha256(Path("outputs/blackout_generalized/blackout_submission.csv"))
    p91_sha = _sha256(Path("outputs/blackout_phase_9_1/blackout_submission.csv"))
    assert p1_sha == "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"
    assert p9_sha.startswith("5BEA649E3597E508")
    assert p91_sha == "51B04E10AF2E8D12F222E06F777010A26ABBABBFCB8675554394663DEE76282E"

    out_json = {
        "generated_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "selected_method_name": cfg["selected_method_name"],
        "frozen_config_sha256": _sha256(FROZEN_CFG),
        "submission_path": sub_path.as_posix(),
        "submission_sha256": _sha256(sub_path),
        "prior_submissions_intact": {
            "phase_1": p1_sha,
            "phase_9": p9_sha,
            "phase_9_1": p91_sha,
        },
        "validation": val,
        "mutation_invariance_15_ckpts": mut_ok,
        "all_mutation_invariant": all(mut_ok.values()),
        "regime_logs": regime_logs,
        "cal01_eval_only_metrics": cm,
        "wall_s": perf_counter() - t0,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")
    (REP_DIR / "blackout_p92_eval.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")
    print(f"\nSaved {sub_path} (40,960 rows, sha256={out_json['submission_sha256'][:16]}...) in {out_json['wall_s']:.1f}s")


if __name__ == "__main__":
    main()