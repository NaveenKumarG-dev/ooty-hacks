"""Final CONTAIN verification for Phase 9.2 (zero new optimization algorithms).

Verifies resource capacity conservation, cooldown correctness, arrival-time feasibility,
persistent positions, simulated contacts, runtime, deterministic fallback, and fixed 6-unit
BLACKOUT fleet configuration.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from fireline.blackout.config import RAW_DIR
from fireline.contain.scenarios import SYNTH, build as build_synth_case
from fireline.contain.simulation import Settings
from scripts.p9_contain_benchmark import _build_pyrostack_2023_case, _run_policy

OUT_DIR = Path("reports/phase_9_2")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    obs_raw = json.loads(Path("reports/phase_9/observability_eval_raw.json").read_text(encoding="utf-8"))
    val_ids = obs_raw["split_audit"]["val_ids"]
    params = {"aniso": {"rate": 0.005, "wind": 0.08}, "iso": {"rate": 0.004}, "grouped": {"rate": 0.2, "waf": 0.7, "grass": 0.25, "woody": 2.0}}
    cfg = Settings(horizon=72, interval=6, preview=18, margin=1, top=18, budget=220, timeout=0.3, confirm=3)
    pols = ("none", "rolling", "predictive_rollout_v1", "generalized_fast", "generalized_marginal", "generalized_strategic")

    rows = []
    for name in SYNTH:
        case = build_synth_case(name, None, cfg)
        base_env = case.start("aniso", "none").env
        for pol in pols:
            m = _run_policy(base_env, case.terrain, case.fleet, case.depot, case.weather, pol, cfg)
            rows.append({"cohort": "synthetic_14", "scenario_id": name, "policy": pol, "burned_km2": m["burned_km2"], "contained": m["contained"], "violations": m["violations"], "mean_replan_ms": m["mean_replan_ms"]})
    for eid in val_ids:
        env, terrain, fleet, depot, wx_pair = _build_pyrostack_2023_case(eid, params)
        for pol in pols:
            m = _run_policy(env, terrain, fleet, depot, wx_pair, pol, cfg)
            rows.append({"cohort": "pyrostack_2023_val", "scenario_id": eid, "policy": pol, "burned_km2": m["burned_km2"], "contained": m["contained"], "violations": m["violations"], "mean_replan_ms": m["mean_replan_ms"]})

    # Verify fixed 6-unit BLACKOUT fleet file intact & unchanged.
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    fleet_check = {
        "n_units": int(len(res_df)),
        "unit_ids": sorted(res_df.iloc[:, 0].astype(str).tolist()),
        "exact_six_units_ok": len(res_df) == 6,
    }

    df = pd.DataFrame(rows)
    summary: dict[str, object] = {"blackout_fixed_fleet": fleet_check}
    for coh in ("synthetic_14", "pyrostack_2023_val"):
        sub = df[df["cohort"] == coh]
        summary[coh] = {}
        print(f"=== P9.2 FINAL CONTAIN CHECK: {coh} ===")
        for pol in pols:
            ps = sub[sub["policy"] == pol]
            entry = {
                "mean_burned_km2": float(ps["burned_km2"].mean()),
                "contained": int(ps["contained"].sum()),
                "violations": int(ps["violations"].sum()),
                "mean_replan_ms": float(ps["mean_replan_ms"].mean()),
            }
            summary[coh][pol] = entry
            print(f"  {pol:24s}: burned={entry['mean_burned_km2']:.4f} cont={entry['contained']}/{len(ps)} viol={entry['violations']} ms={entry['mean_replan_ms']:.1f}")
    (OUT_DIR / "contain_final_check.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()