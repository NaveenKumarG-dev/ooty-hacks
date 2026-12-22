"""Section 16: Controlled CAL01 stress tests (outages, sparsity, missing weather, conflicts, delays, dupes, bad units, outliers, wind shifts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import ARTIFACTS_DIR, CAL_SCENARIO, CHECKPOINTS, RAW_DIR, REPORTS_DIR, SEED
from fireline.blackout.evaluation import binary_metrics
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact

TARGETS = ("burning_now", "affected_now", "new_affected_3", "new_affected_6")


def _score_store(
    tp_clean: pd.DataFrame,
    wp_clean: pd.DataFrame,
    terrain: Any,
    tmodel: TransitionModelArtifact,
    smodel: SensorLikelihoodModel,
    cal_truth: pd.DataFrame,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    store = CausalPacketStore(tp_clean, wp_clean)
    preds: dict[str, list[np.ndarray]] = {t: [] for t in TARGETS}
    truth: dict[str, list[np.ndarray]] = {t: [] for t in TARGETS}
    ents = []
    for ck in CHECKPOINTS:
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        assim = assimilate_state(
            pkts,
            terrain,
            tmodel,
            smodel,
            burn_duration=cfg["burn_duration"],
            rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"],
            max_step_llr=cfg["max_step_llr"],
            use_observations=cfg["use_observations"],
            use_reliability=cfg["use_reliability"],
            use_delayed=cfg["use_delayed"],
            use_robust_weather=cfg["use_robust_weather"],
        )
        fc = generate_paired_forecast(
            assim, terrain, tmodel, n_ensemble=64, use_uncertainty=True, rate_scale=cfg["rate_scale"], seed=SEED
        )
        gt = cal_truth[cal_truth["cutoff_step"] == ck].copy()
        gt["_idx"] = gt["cell_id"].str[1:].astype(int)
        gt = gt.sort_values("_idx")
        bm = gt["burnable"].values == 1
        ents.append(float(fc.entropy_affected[bm.reshape(64, 64)].mean()))
        for t in TARGETS:
            preds[t].append(getattr(fc, t).ravel()[bm])
            truth[t].append(gt[t].values.astype(int)[bm])
    out: dict[str, Any] = {"mean_entropy_affected": float(np.mean(ents))}
    for t in TARGETS:
        m = binary_metrics(np.concatenate(truth[t]), np.concatenate(preds[t]))
        out[f"{t}_brier"] = m["brier"]
        out[f"{t}_auc"] = m["roc_auc"]
    out["mean_brier"] = float(np.mean([out[f"{t}_brier"] for t in TARGETS]))
    return out


def main() -> None:
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_raw = pd.read_csv(RAW_DIR / "thermal_packets.csv")
    wp_raw = pd.read_csv(RAW_DIR / "weather_packets.csv")
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    tp_base, _ = clean_thermal_packets(tp_raw)
    wp_base, _ = clean_weather_packets(wp_raw)
    rng = np.random.default_rng(SEED)

    scenarios: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {"nominal_clean": (tp_base, wp_base)}

    # 1. Sensor outage (drop SAT_A + DRONE_B entirely).
    scenarios["outage_drop_sat_droneB"] = (
        tp_base[~tp_base["source_id"].isin(["SAT_A", "DRONE_B"])].copy(),
        wp_base,
    )
    # 2. Sparsity (keep only 25% of thermal packets).
    keep_idx = rng.random(len(tp_base)) < 0.25
    scenarios["sparsity_75pct_drop"] = (tp_base.loc[keep_idx].copy(), wp_base)
    # 3. Total thermal blackout (zero thermal packets).
    scenarios["total_thermal_blackout"] = (tp_base.iloc[0:0].copy(), wp_base)
    # 4. Missing weather (drop 80% of weather packets).
    w_keep = rng.random(len(wp_base)) < 0.20
    scenarios["weather_80pct_missing"] = (tp_base, wp_base.loc[w_keep].copy())
    # 5. Contradictory thermal injection (20% valid packets flipped to 0.98 or 0.02).
    tp_conf = tp_base.copy()
    flip = (rng.random(len(tp_conf)) < 0.20) & tp_conf["is_valid"]
    tp_conf.loc[flip, "thermal_norm"] = np.where(tp_conf.loc[flip, "thermal_norm"] > 0.5, 0.02, 0.98)
    scenarios["contradictory_20pct_flip"] = (tp_conf, wp_base)
    # 6. Extra latency (+6 steps delay on 50% of thermal packets).
    tp_del = tp_base.copy()
    dmask = rng.random(len(tp_del)) < 0.50
    tp_del.loc[dmask, "available_step"] = tp_del.loc[dmask, "available_step"] + 6
    tp_del["delay_steps"] = tp_del["available_step"] - tp_del["event_step"]
    scenarios["extra_delay_6steps_50pct"] = (tp_del, wp_base)
    # 7. Duplicate packets (double every packet through QC!).
    tp_dup_raw = pd.concat([tp_raw, tp_raw.sample(frac=0.5, random_state=SEED)], ignore_index=True)
    tp_dup_clean, _ = clean_thermal_packets(tp_dup_raw)
    scenarios["duplicates_50pct_deduped"] = (tp_dup_clean, wp_base)
    # 8. Corrupted weather outliers (15% stations injected with speed=300 km/h, dir=720 deg).
    wp_out_raw = wp_raw.copy()
    omask = rng.random(len(wp_out_raw)) < 0.15
    wp_out_raw.loc[omask, "wind_speed"] = 300.0
    wp_out_raw.loc[omask, "wind_from_deg"] = 720.0
    wp_out_clean, _ = clean_weather_packets(wp_out_raw)
    scenarios["weather_15pct_outliers"] = (tp_base, wp_out_clean)
    # 9. Invalid thermal units/sentinels (15% replaced with -999).
    tp_inv_raw = tp_raw.copy()
    imask = rng.random(len(tp_inv_raw)) < 0.15
    tp_inv_raw.loc[imask, "thermal_value"] = -999.0
    tp_inv_clean, _ = clean_thermal_packets(tp_inv_raw)
    scenarios["thermal_15pct_sentinels"] = (tp_inv_clean, wp_base)

    results: dict[str, Any] = {}
    print("=== CAL01 STRESS TESTS ===", flush=True)
    for label, (tpf, wpf) in scenarios.items():
        res = _score_store(tpf, wpf, terrain, tmodel, smodel, cal_truth, cfg)
        results[label] = res
        print(
            f"  {label:26s}: mean_brier={res['mean_brier']:.4f} "
            f"aff_br={res['affected_now_brier']:.4f} burn_br={res['burning_now_brier']:.4f} "
            f"n6_br={res['new_affected_6_brier']:.4f} ent={res['mean_entropy_affected']:.4f}",
            flush=True,
        )
    (REPORTS_DIR / "stress_test_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\nSaved reports/blackout/stress_test_results.json")


if __name__ == "__main__":
    main()
