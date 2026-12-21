# FIRELINE AI Team Integration Guide (`v1.0.0`)

## Existing Entry Points

| Capability | Module / Function |
| :--- | :--- |
| Standard sample load | `fireline.data.preprocess.load_canonical_sample_npz` + `from_canonical` |
| Compact sample load | `fireline.react.benchmark._load_incident_for_sim` |
| REACT forecast | `fireline.predictive.forecast.Predictor.predict(sc, wx, frp, hours)` |
| PREVENT susceptibility | `fireline.predictive.prevent.environmental_vulnerability(...)` |
| PREVENT fire-day proxy | `fireline.predictive.prevent.FireDayProxy.score(..., calibrated=False)` |
| Physics simulator | `fireline.react.environment.WildfireSimEnv` |

## Versioning & Invariants

- Freeze `model_version: "phase3_v1"` checksums; publish any retraining or threshold change as a new version tag.
- Emit `null` for `NaN`/`Inf`, keep row-major `64×64` orientation, and rotate true-north winds using `grid_north_offset_deg`.
- Keep `ignition_probability = null` until discovery-independent ignition data with negative weather days is available.

## Pending Phase 4 (`CONTAIN`) Decisions

1. Agent travel-speed units and terrain/road modifiers.
2. Water and retardant dose-to-suppression curves (current assumed half-lives: `90 min` / `240 min`).
3. Whether `burnout` will be implemented or excluded.
4. Canonical containment progress % formula.
5. Uncertainty-aware dispatch inputs (`gated` vs `direct_net` + entropy).
6. Final locked `2024` holdout evaluation protocol (104 wildfire incidents).
