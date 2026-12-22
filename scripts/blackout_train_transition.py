"""Gate 2: Train and compare grouped-CV local ignition transition models."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fireline.blackout.config import ARTIFACTS_DIR, RAW_DIR, REPORTS_DIR, SEED
from fireline.blackout.quality_control import clean_historical_transitions
from fireline.blackout.transition_model import train_and_select_transition_model


def main() -> None:
    raw = pd.read_csv(RAW_DIR / "core_reference/historical_transitions.csv")
    df, audit = clean_historical_transitions(raw)
    artifact, results = train_and_select_transition_model(df, n_splits=5, seed=SEED)
    out_path = ARTIFACTS_DIR / "transition_model.pkl"
    artifact.save(out_path)

    # Physical plausibility sanity checks on selected model.
    base = pd.DataFrame(
        [
            {"fuel_density": 0.2, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.8, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.1, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.4, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": -5.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": 8.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": -15.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": 20.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 100.0},
            {"fuel_density": 0.5, "moisture": 0.2, "slope_deg": 0.0, "wind_toward_target_ms": 0.0, "distance_m": 141.42},
        ]
    )
    ps = artifact.predict_probs_flat(base)
    plausibility = {
        "higher_fuel_higher_p": bool(ps[1] > ps[0]),
        "higher_moisture_lower_p": bool(ps[3] < ps[2]),
        "tailwind_higher_p": bool(ps[5] > ps[4]),
        "uphill_higher_p": bool(ps[7] > ps[6]),
        "shorter_dist_higher_p": bool(ps[8] > ps[9]),
        "probes": {
            "fuel_0.2_vs_0.8": [float(ps[0]), float(ps[1])],
            "moisture_0.1_vs_0.4": [float(ps[2]), float(ps[3])],
            "wind_-5_vs_+8": [float(ps[4]), float(ps[5])],
            "slope_-15_vs_+20": [float(ps[6]), float(ps[7])],
            "dist_100_vs_141.42": [float(ps[8]), float(ps[9])],
        },
    }

    # Sensitivity to missing moisture on rows where moisture was NaN.
    miss_df = df[df["moisture"].isna()].copy()
    p_miss = artifact.predict_probs_flat(miss_df)
    summary = {
        "selected_model": artifact.model_name,
        "feature_mode": artifact.feature_mode,
        "moisture_fill_median": artifact.moisture_fill,
        "cv_scheme": "GroupKFold(n_splits=5) grouped by scenario_id (120 groups, 12120 rows)",
        "oof_results": results,
        "coefficients_raw_scale": artifact.coefficients,
        "physical_plausibility": plausibility,
        "missing_moisture_n": int(len(miss_df)),
        "missing_moisture_mean_pred": float(p_miss.mean()),
        "missing_moisture_obs_rate": float(miss_df["ignited_next_step"].mean()),
        "audit": audit.details,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "transition_model_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
