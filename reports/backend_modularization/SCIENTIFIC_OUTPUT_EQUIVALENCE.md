# Scientific Output Equivalence — Phase 11.0

Verified pre-refactor (`baseline_before.json`) vs post-refactor (`baseline_after.json`) under identical inputs, frozen checkpoints, and deterministic seeds (`seed=2026`).

| Module / Scenario | Pre-Refactor Output | Post-Refactor Output | Exact Match |
|---|---|---|---|
| **PREVENT Kelly (`2023-08-14`)** | `57.82 Extreme`, `ignition_probability: null`, SHA-256 `8291c9b3...52ee40` | `57.82 Extreme`, `ignition_probability: null`, SHA-256 `8291c9b3...52ee40` | **EXACT_MATCH** |
| **Satellite Detection (`2023-08-15`)** | `fire_detected`, `34 px`, `1.36 ha` | `fire_detected`, `34 px`, `1.36 ha` | **EXACT_MATCH** |
| **REACT Hybrid `+48h`** | `logistic+guided_net`, `[0.07, 2.24, 2.86, 3.6, 4.62]` km² | `logistic+guided_net`, `[0.07, 2.24, 2.86, 3.6, 4.62]` km² | **EXACT_MATCH** |
| **CONTAIN `T0` (`12h`, `aniso`, `rolling`)** | `0.07 → 0.30 vs 0.17 km²`, `+0.13`, `56.52%`, `18` actions, `0` violations, `21.2 km` | `0.07 → 0.30 vs 0.17 km²`, `+0.13`, `56.52%`, `18` actions, `0` violations, `21.2 km` | **EXACT_MATCH** |
| **BLACKOUT `CAL01 ck42` state** | `113,695` B, SHA-256 `d5a9779cb5efdec3...` | `113,695` B, SHA-256 `d5a9779cb5efdec3...` | **EXACT_MATCH** |

**Overall:** **`SCIENCE_EXACT_MATCH: True`** — Zero edits were made inside `fireline/` or to any model checkpoint, cache, threshold, or official submission CSV.
