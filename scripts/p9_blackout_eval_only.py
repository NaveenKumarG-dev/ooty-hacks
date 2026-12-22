"""Gate 8: Frozen evaluation-only execution of generalized Phase 9 model on THE BLACKOUT.

STRICT SEPARATION:
- Reads ONLY frozen `artifacts/phase_9/generalized_frozen_config.json` (trained on PyroStack 2019).
- NEVER fits, calibrates, or tunes on CAL01, BLIND01, BLIND02, or BLACKOUT historical_transitions.csv.
- Writes NEW submission artifact to `outputs/blackout_generalized/blackout_submission.csv`.
- Leaves Phase 1's `outputs/blackout/blackout_submission.csv` completely untouched!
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
from fireline.blackout.containment_adapter import load_official_resources
from fireline.blackout.containment_v2 import CELL_KM2, build_matched_ensemble, evaluate_schedule_crn, plan_blackout_containment_v2
from fireline.observability.blackout_adapter import (
    build_blackout_packet_store,
    load_blackout_terrain_adapter,
    run_frozen_generalized_blackout,
)
from fireline.observability.reconstruction import GenericTransitionModel

OUT_DIR = Path("outputs/blackout_generalized")
REP_DIR = Path("reports/phase_9")
FROZEN_CFG = Path("artifacts/phase_9/generalized_frozen_config.json")
SUB_COLS = ["scenario_id", "cutoff_step", "cell_id", "burning_now", "affected_now", "new_affected_3", "new_affected_6"]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _metrics(yt: np.ndarray, yp: np.ndarray) -> dict[str, Any]:
    ypc = np.clip(yp, 1e-12, 1.0 - 1e-12)
    return {
        "n": int(len(yt)),
        "pos": int(yt.sum()),
        "brier": float(brier_score_loss(yt, yp)),
        "log_loss": float(log_loss(yt, ypc, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(yt, yp)) if len(np.unique(yt)) == 2 else None,
        "ap": float(average_precision_score(yt, yp)) if len(np.unique(yt)) == 2 else None,
    }


def main() -> None:
    t0 = perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REP_DIR.mkdir(parents=True, exist_ok=True)

    cfg = json.loads(FROZEN_CFG.read_text(encoding="utf-8"))
    assert cfg["blackout_bundle_used_for_training_or_tuning"] is False
    assert cfg["locked_2024_accessed"] is False
    assert cfg["d20_2014_accessed"] is False
    # Verify frozen transition model hash matches manifest before execution!
    actual_tm_sha = _sha256(Path(cfg["transition_model_path"]))
    assert actual_tm_sha == cfg["transition_model_sha256"], "Frozen transition model hash mismatch!"

    terrain = load_blackout_terrain_adapter(RAW_DIR / "core_reference/terrain.csv")
    store = build_blackout_packet_store(RAW_DIR / "thermal_packets.csv", RAW_DIR / "weather_packets.csv")
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    cell_ids = np.array([rc_to_cell_id(r, c) for r in range(GRID_H) for c in range(GRID_W)])

    # 1. Generate NEW blind submission (40,960 rows) in outputs/blackout_generalized/
    blind_frames = []
    mutation_ok: dict[str, bool] = {}
    print("=== PHASE 9 FROZEN EVALUATION-ONLY BLIND EXECUTION ===", flush=True)
    for scen in BLIND_SCENARIOS:
        scen_frames = []
        for ck in CHECKPOINTS:
            rec, fc = run_frozen_generalized_blackout(FROZEN_CFG, store, terrain, scen, ck)
            # Post-rounding strict invariant check.
            b = np.round(fc.burning_now.ravel(), 8)
            a = np.maximum(np.round(fc.affected_now.ravel(), 8), b)
            n3 = np.clip(np.round(fc.new_affected_h1.ravel(), 8), 0.0, 1.0 - a)
            n6 = np.clip(np.maximum(np.round(fc.new_affected_h2.ravel(), 8), n3), 0.0, 1.0 - a)
            scen_frames.append(pd.DataFrame({
                "scenario_id": scen, "cutoff_step": ck, "cell_id": cell_ids,
                "burning_now": b, "affected_now": a, "new_affected_3": n3, "new_affected_6": n6,
            }))
            print(f"  {scen} ck={ck}: E[burn]={b.sum():.1f} E[aff]={a.sum():.1f} E[n3]={n3.sum():.1f} E[n6]={n6.sum():.1f} shifts={rec.weather.diagnostics['n_detected_shifts']}", flush=True)

            # Future-packet mutation invariance check (drop unavailable + corrupt unavailable)!
            st_c = store.with_perturbed_unavailable(scen, ck, drop_all=False)
            _, fc_c = run_frozen_generalized_blackout(FROZEN_CFG, st_c, terrain, scen, ck)
            st_d = store.with_perturbed_unavailable(scen, ck, drop_all=True)
            _, fc_d = run_frozen_generalized_blackout(FROZEN_CFG, st_d, terrain, scen, ck)
            mutation_ok[f"{scen}_ck{ck}"] = bool(
                np.array_equal(fc.burning_now, fc_c.burning_now) and np.array_equal(fc.burning_now, fc_d.burning_now)
                and np.array_equal(fc.affected_now, fc_c.affected_now) and np.array_equal(fc.affected_now, fc_d.affected_now)
                and np.array_equal(fc.new_affected_h1, fc_c.new_affected_h1) and np.array_equal(fc.new_affected_h2, fc_c.new_affected_h2)
            )
        df_s = pd.concat(scen_frames, ignore_index=True)
        df_s.to_csv(OUT_DIR / f"{scen}_predictions.csv", index=False)
        blind_frames.append(df_s)

    sub = pd.concat(blind_frames, ignore_index=True)
    sub_path = OUT_DIR / "blackout_submission.csv"
    sub.to_csv(sub_path, index=False)

    # Validate submission invariants independently.
    pcols = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
    arr = sub[pcols].to_numpy(dtype=np.float64)
    idx = sub["cell_id"].str[1:].astype(int).to_numpy()
    nonb = ~terrain.burnable.ravel()[idx]
    val_checks = {
        "row_count": int(len(sub)),
        "row_count_ok": len(sub) == 40960,
        "columns_ok": list(sub.columns) == SUB_COLS,
        "unique_keys_ok": not sub.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any(),
        "no_nan_ok": bool(not sub.isna().any().any()),
        "finite_ok": bool(np.isfinite(arr).all()),
        "bounds_ok": bool((arr >= 0.0).all() and (arr <= 1.0).all()),
        "burn_le_aff_ok": bool((arr[:, 0] <= arr[:, 1] + 1e-12).all()),
        "new3_le_new6_ok": bool((arr[:, 2] <= arr[:, 3] + 1e-12).all()),
        "new6_plus_aff_le_1_ok": bool((arr[:, 3] + arr[:, 1] <= 1.0 + 1e-12).all()),
        "rock_zero_ok": bool((arr[nonb] == 0.0).all()),
        "all_mutation_invariant": all(mutation_ok.values()),
    }
    val_checks["all_passed"] = all(v for k, v in val_checks.items() if k.endswith("_ok") or k == "all_mutation_invariant")
    assert val_checks["all_passed"], f"Generalized blind validation failed: {val_checks}"

    # 2. Strictly POST-FREEZE evaluation-only run on CAL01 (ZERO tuning!).
    print("\n=== POST-FREEZE EVALUATION-ONLY CAL01 CHECK (ZERO TUNING) ===", flush=True)
    targets = ("burning_now", "affected_now", "new_affected_3", "new_affected_6")
    yt_all = {t: [] for t in targets}
    yp_all = {t: [] for t in targets}
    cal_mut_ok = {}
    for ck in CHECKPOINTS:
        rec, fc = run_frozen_generalized_blackout(FROZEN_CFG, store, terrain, CAL_SCENARIO, ck)
        st_c = store.with_perturbed_unavailable(CAL_SCENARIO, ck, drop_all=False)
        _, fc_c = run_frozen_generalized_blackout(FROZEN_CFG, st_c, terrain, CAL_SCENARIO, ck)
        cal_mut_ok[f"CAL01_ck{ck}"] = bool(np.array_equal(fc.affected_now, fc_c.affected_now) and np.array_equal(fc.new_affected_h2, fc_c.new_affected_h2))
        gt = cal_truth[cal_truth["cutoff_step"] == ck].copy()
        gt["_idx"] = gt["cell_id"].str[1:].astype(int)
        gt = gt.sort_values("_idx")
        bm = gt["burnable"].values == 1
        for t, p_arr in (
            ("burning_now", fc.burning_now.ravel()),
            ("affected_now", fc.affected_now.ravel()),
            ("new_affected_3", fc.new_affected_h1.ravel()),
            ("new_affected_6", fc.new_affected_h2.ravel()),
        ):
            yt_all[t].append(gt[t].values.astype(int)[bm])
            yp_all[t].append(p_arr[bm])

    cal_metrics = {t: _metrics(np.concatenate(yt_all[t]), np.concatenate(yp_all[t])) for t in targets}
    cal_metrics["mean_brier"] = float(np.mean([cal_metrics[t]["brier"] for t in targets]))
    cal_metrics["mean_log_loss"] = float(np.mean([cal_metrics[t]["log_loss"] for t in targets]))
    cal_metrics["mean_roc_auc"] = float(np.mean([cal_metrics[t]["roc_auc"] for t in targets]))
    cal_metrics["mean_ap"] = float(np.mean([cal_metrics[t]["ap"] for t in targets]))
    print(f"  GEN CAL01 (eval-only): Brier={cal_metrics['mean_brier']:.4f} LL={cal_metrics['mean_log_loss']:.4f} AP={cal_metrics['mean_ap']:.4f} AUC={cal_metrics['mean_roc_auc']:.4f}", flush=True)
    for t in targets:
        print(f"    {t:15s}: Brier={cal_metrics[t]['brier']:.4f} AUC={cal_metrics[t]['roc_auc']:.4f} AP={cal_metrics[t]['ap']:.4f}", flush=True)

    # Confirm Phase 1 original blind submission untouched!
    p1_sub_sha = _sha256(Path("outputs/blackout/blackout_submission.csv"))
    assert p1_sub_sha == "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"

    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "frozen_config_id": cfg["config_id"],
        "frozen_config_sha256": _sha256(FROZEN_CFG),
        "generalized_submission_path": str(sub_path),
        "generalized_submission_sha256": _sha256(sub_path),
        "phase1_original_submission_sha256_intact": p1_sub_sha,
        "submission_validation": val_checks,
        "mutation_invariance_15_ckpts": {**cal_mut_ok, **mutation_ok},
        "cal01_post_freeze_eval_only_metrics": cal_metrics,
        "wall_s": perf_counter() - t0,
        "prior_exposure_note": (
            "Team previously examined CAL01/BLACKOUT inputs in Phases 1-2. This Phase 9 configuration "
            "was independently trained on PyroStack 2019 + synthetic corruptions and frozen prior to "
            "BLACKOUT evaluation-only execution (zero BLACKOUT parameter fitting)."
        ),
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (REP_DIR / "blackout_generalized_eval.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nSaved {sub_path} (40,960 rows, sha256={manifest['generalized_submission_sha256'][:16]}...) in {manifest['wall_s']:.1f}s")


if __name__ == "__main__":
    main()
