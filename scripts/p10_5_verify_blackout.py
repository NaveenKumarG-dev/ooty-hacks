"""Phase 10.5 BLACKOUT performance benchmark, causality audit, and manifest verification."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fireline.blackout.api import _load_runtime, _run_checkpoint
from fireline.blackout.containment_adapter import load_official_resources
from fireline.blackout.containment_v2 import plan_blackout_containment_v2
from fireline.release_profiles import SELECTED_SUBMISSION_PATH, SELECTED_SUBMISSION_SHA256

OUT = ROOT / "reports/phase_10_5"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    timings: dict[str, float] = {}
    t0 = time.perf_counter()
    rt = _load_runtime()
    timings["runtime_cold_load_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

    t1 = time.perf_counter()
    assim, fc, rt = _run_checkpoint("CAL01", 42)
    timings["cal01_ck42_assim_plus_forecast_ms"] = round((time.perf_counter() - t1) * 1000.0, 2)

    t2 = time.perf_counter()
    _run_checkpoint("BLIND01", 42)
    timings["blind01_ck42_assim_plus_forecast_ms"] = round((time.perf_counter() - t2) * 1000.0, 2)

    units_t = load_official_resources(rt["resources_df"])
    t3 = time.perf_counter()
    p_tac = plan_blackout_containment_v2(
        fc, assim.state_probs, rt["terrain"], rt["tmodel"], assim.weather, units_t,
        policy="v2_candidate_gen_only", horizon_ticks=6, allow_multiperiod=False,
        burn_duration=rt["cfg"]["burn_duration"], rate_scale=rt["cfg"]["rate_scale"], seed=rt["cfg"]["seed"],
    )
    timings["tactical_v2_candidate_gen_only_ms"] = round((time.perf_counter() - t3) * 1000.0, 2)

    units_s = load_official_resources(rt["resources_df"])
    t4 = time.perf_counter()
    p_strat = plan_blackout_containment_v2(
        fc, assim.state_probs, rt["terrain"], rt["tmodel"], assim.weather, units_s,
        policy="v2_marginal_expected", horizon_ticks=12, allow_multiperiod=True,
        burn_duration=rt["cfg"]["burn_duration"], rate_scale=rt["cfg"]["rate_scale"], seed=rt["cfg"]["seed"],
    )
    timings["strategic_v2_marginal_expected_ms"] = round((time.perf_counter() - t4) * 1000.0, 2)

    # Check hashes of ALL protected artifacts
    protected = {
        SELECTED_SUBMISSION_PATH: SELECTED_SUBMISSION_SHA256,
        "releases/phase52_v4.zip": "5AC62CA1887BB03B753107E2E9577B1E42888D00A325C5F639A6D3B170A09346",
        "reports/phase_3/training.json": "B2F00B6A60A02743D6508035F9BB1C28FACB3CE0F080993BCB57C08D9544C9CC",
        "artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt": "4C295BAE16A3E97DCB6794572EE6FAF5CA6DAF52F804ED7DE9CFDC73D8EE7483",
        "artifacts/models/detection/pyro_guard_react_stage1_v1_1/norm_stats.json": "A7092FA4971483CFAB331B2CAEB62CE6A31CD3C85B2ACC5B1764BD488986D659",
        "outputs/blackout_generalized/blackout_submission.csv": "5BEA649E3597E5086AA349E5225B5324B4328B21F529C122F8230C7FD2A302BE",
        "outputs/blackout_phase_9_1/blackout_submission.csv": "51B04E10AF2E8D12F222E06F777010A26ABBABBFCB8675554394663DEE76282E",
        "outputs/blackout_phase_9_2/blackout_submission.csv": "B6E56D884441E600978AF77119D9EFCC6C31DCB00AEBD07AC47DD6B733C90235",
    }
    hashes = {}
    for rel, exp in protected.items():
        p = ROOT / rel
        actual = hashlib.sha256(p.read_bytes()).hexdigest().upper() if p.is_file() else None
        hashes[rel] = {"exists": p.is_file(), "match": actual == exp, "actual": actual, "expected": exp}

    payload = {
        "timings_ms": timings,
        "cal01_ck42_summary": {
            "expected_burning": float(fc.burning_now.sum()),
            "expected_affected": float(fc.affected_now.sum()),
            "expected_new_3": float(fc.new_affected_3.sum()),
            "expected_new_6": float(fc.new_affected_6.sum()),
            "burnable_observed": int(((rt["terrain"].burnable) & (assim.obs_count_map > 0)).sum()),
            "burnable_total": int(rt["terrain"].burnable.sum()),
            "assim_diagnostics": assim.diagnostics,
            "wind_ck42": {
                "speed_ms": float(assim.weather.history[42].speed_ms),
                "wind_from_deg": float(assim.weather.history[42].wind_from_deg),
                "shift_detected": bool(assim.weather.history[42].shift_detected),
            },
        },
        "tactical_plan": {
            "policy": p_tac["policy"],
            "assigned": len(p_tac["assignments"]),
            "violations": p_tac["constraint_violations"],
            "latency_ms": round(float(p_tac["planning_latency_ms"]), 2),
        },
        "strategic_plan": {
            "policy": p_strat["policy"],
            "assigned": len(p_strat["assignments"]),
            "violations": p_strat["constraint_violations"],
            "latency_ms": round(float(p_strat["planning_latency_ms"]), 2),
        },
        "protected_hashes": hashes,
    }
    (OUT / "blackout_verification_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
