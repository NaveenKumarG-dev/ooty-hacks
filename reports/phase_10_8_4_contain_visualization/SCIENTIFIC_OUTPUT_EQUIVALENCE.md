# Scientific Output Equivalence Verification — Phase 10.8.4

Zero backend, physics, planner, model, or configuration files were modified in Phase 10.8.4.

## 1. Deterministic Before vs After Exact Comparison (`seed=2026`, `engine=aniso`, `horizon=72`)

Comparing `baseline_outputs_before.json` (captured before any UI edits) against `baseline_outputs_after.json` across 18 `comparison_summary` fields:

| Scenario | Initial | Uncontrolled | Controlled | Net Avoided | New-Growth Red. | Violations | Match |
|---|---|---|---|---|---|---|---|
| `synth_wind` (`21 m/s`) | `0.01 km²` | `0.76 km²` | `0.11 km²` | `+0.65 km²` | `86.67%` | `0` | **EXACT_MATCH** |
| `synth_wind_none` | `0.01 km²` | `0.76 km²` | `0.76 km²` | `0.00 km²` | `0.0%` | `0` | **EXACT_MATCH** |
| `synth_limited` | `0.01 km²` | `0.21 km²` | `0.08 km²` | `+0.13 km²` | `65.0%` | `0` | **EXACT_MATCH** |
| `synth_exhaustion` | `0.01 km²` | `0.21 km²` | `0.08 km²` | `+0.13 km²` | `65.0%` | `0` | **EXACT_MATCH** |

**`EQUIVALENCE_MISMATCHES: 0`**

## 2. Kelly Fire E2E Reference Checks (`e2e_phase10_8_4_contain.mjs`)

| Scenario | Initial | Uncontrolled | Controlled | Net Avoided | New-Growth Red. | Violations |
|---|---|---|---|---|---|---|
| Kelly `T0` observed proxy | `0.07 km²` | `0.30 km²` | `0.17 km²` | `+0.13 km²` | `56.5%` | `0` |
| Kelly `+12h` delayed simulated | `2.24 km²` | `3.56 km²` | `3.52 km²` | `+0.04 km²` | `3.0%` | `1` |

## 3. Protected Artifacts SHA-256 (`8 / 8` exact match)

All 8 protected model weights, release archives, and `outputs/blackout/blackout_submission.csv` (`1,755,302` B, `a47446a4...1150a`) matched byte size and SHA-256 identically.
