"""Gate 5: Fixed 6-unit official BLACKOUT containment evaluation on CAL01."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import ARTIFACTS_DIR, CAL_SCENARIO, CHECKPOINTS, RAW_DIR, REPORTS_DIR, SEED
from fireline.blackout.containment_adapter import evaluate_containment_sequence, load_official_resources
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


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    resources_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    # Independent sanity check of the 6 official resources.
    units_check = load_official_resources(resources_df)
    assert [u.unit_id for u in units_check] == ["U1", "U2", "U3", "U4", "U5", "U6"]

    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))

    assims = []
    forecasts = []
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
            use_trend_forecast=cfg["use_trend_forecast"],
        )
        fc = generate_paired_forecast(
            assim,
            terrain,
            tmodel,
            n_ensemble=cfg["n_ensemble"],
            use_uncertainty=cfg["use_uncertainty"],
            rate_scale=cfg["rate_scale"],
            seed=cfg["seed"],
        )
        assims.append(assim)
        forecasts.append(fc)

    policies = ("none", "rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware")
    results = evaluate_containment_sequence(
        forecasts,
        assims,
        terrain,
        tmodel,
        resources_df,
        policies=policies,
        burn_duration=cfg["burn_duration"],
        rate_scale=cfg["rate_scale"],
        n_eval_worlds=24,
        seed=SEED,
    )

    payload: dict[str, Any] = {
        "scenario_id": CAL_SCENARIO,
        "checkpoints": list(CHECKPOINTS),
        "official_resources": [u.to_dict() for u in units_check],
        "config": {
            "burn_duration": cfg["burn_duration"],
            "rate_scale": cfg["rate_scale"],
            "n_eval_worlds": 24,
            "horizon_ticks_per_checkpoint": 6,
        },
        "disclaimer": (
            "Offline synthetic simulation only using the 6 mandatory official resources (U1..U6). "
            "Simulated area avoided does not establish real-world firefighting effectiveness."
        ),
        "policies": results,
    }
    (REPORTS_DIR / "containment_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("=== CAL01 FIXED 6-UNIT CONTAINMENT COMPARISON ===", flush=True)
    for pol, d in results.items():
        print(
            f"  {pol:30s}: new_cells={d['sum_eval_mean_new_burned_cells']:7.2f} "
            f"avoided={d['simulated_cells_avoided']:+6.2f} ({d['simulated_area_avoided_km2']:+.4f} km2) "
            f"std={d['mean_outcome_std_cells']:5.2f} treated={d['total_treated_cells']:2d} "
            f"util={d['capacity_utilization_pct']:4.1f}% travel={d['total_travel_km']:5.2f}km "
            f"viol={d['total_constraint_violations']} lat={d['mean_latency_ms']:6.1f}ms",
            flush=True,
        )
    print("Saved reports/blackout/containment_results.json")


if __name__ == "__main__":
    main()
