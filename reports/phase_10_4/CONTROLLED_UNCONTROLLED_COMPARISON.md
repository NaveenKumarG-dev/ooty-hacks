# Matched Controlled vs Uncontrolled Comparison Results

**Milestone 10.4.6** · Executed via `scripts/p10_4_verify_science.py` · Seed `2026` · Horizon `12 h` (`72 × 10 min` ticks)

Every row compares an uncontrolled baseline (`policy="none"`) and a controlled simulation using **identical** initial fire mask, grid, valid mask, terrain, fuel, constant issue-time weather, duration, seed, and propagation engine.

| Scenario | Engine / Strategy | Init (km²) | Unctrl (km²) | Ctrl (km²) | Net Avoided (km²) | New-Growth Red. | Actions | Feasibility (`t0`) | Cons. |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| `kelly_no_intervention` | `aniso` / `none` | 0.07 | 0.30 | 0.30 | +0.00 | 0.0% | 0 | `resource_constrained` | OK |
| `kelly_limited` | `aniso` / `rolling` | 0.07 | 0.30 | 0.22 | +0.08 | 34.8% | 8 | `candidate_plan_feasible` | OK |
| `kelly_standard` | `aniso` / `rolling` | 0.07 | 0.30 | 0.17 | +0.13 | 56.5% | 18 | `candidate_plan_feasible` | OK |
| `kelly_expanded` | `aniso` / `rolling` | 0.07 | 0.30 | 0.15 | +0.15 | 65.2% | 32 | `candidate_plan_feasible` | OK |
| `kelly_standard_hungarian` | `aniso` / `hungarian` | 0.07 | 0.30 | 0.17 | +0.13 | 56.5% | 18 | `candidate_plan_feasible` | OK |
| `kelly_standard_grouped` | `grouped` / `rolling` | 0.07 | 0.22 | 0.09 | +0.13 | 86.7% | 18 | `candidate_plan_feasible` | OK |
| `hist_AZ3150111115820230701` | `aniso` / `rolling` | 1.26 | 2.28 | 2.10 | +0.18 | 17.7% | 26 | `resource_constrained` | OK |
| `synth_wind` | `aniso` / `rolling` | 0.01 | 0.76 | 0.11 | +0.65 | 86.7% | 34 | `candidate_plan_feasible` | OK |
| `synth_slow` | `aniso` / `rolling` | 0.01 | 0.07 | 0.03 | +0.04 | 66.7% | 34 | `candidate_plan_feasible` | OK |
| `synth_limited` | `aniso` / `rolling` | 0.01 | 0.21 | 0.03 | +0.18 | 90.0% | 11 | `candidate_plan_feasible` | OK |
| `synth_exhaustion` | `aniso` / `rolling` | 0.01 | 0.21 | 0.19 | +0.02 | 10.0% | 3 | `resource_constrained` | OK |
| `synth_inaccessible` | `aniso` / `rolling` | 0.01 | 2.30 | 1.98 | +0.32 | 14.0% | 11 | `resource_constrained` | OK |
| `synth_infeasible` | `aniso` / `rolling` | 0.01 | 0.21 | 0.16 | +0.05 | 25.0% | 12 | `resource_constrained` | OK |
| `synth_boundary` | `aniso` / `rolling` | 0.01 | 0.19 | 0.05 | +0.14 | 77.8% | 35 | `time_constrained` | OK |
| `synth_clusters` | `aniso` / `rolling` | 0.02 | 0.42 | 0.09 | +0.33 | 82.5% | 33 | `candidate_plan_feasible` | OK |

### Key Scientific Observations

1. **Kelly Fire Day 0 T0 replay (`34` 20 m px = `1.36 ha` → `0.07 km²` model grid):**
   - Increasing fleet capacity scales avoided area monotonically (`0.00 → 0.08 → 0.13 → 0.15 km²`), while the `grouped` Rothermel physics engine shows lower uncontrolled spread (`0.22 km²`) than `aniso` (`0.30 km²`).
   - By contrast, when started from Kelly Fire's **simulated `+12h` REACT forecast frame** (`2.24 km²`, observed during first E2E pass), the standard fleet avoided only **`+0.04 km²` (`3.0%` new-growth reduction)** with `1` simulated fire-contact violation and was flagged **`resource_constrained` (capacity ratio `0.43`)** — an honest demonstration that late arrival and larger initial fronts sharply degrade effectiveness.
2. **Large historical fire (`AZ3150111115820230701`, `1.26 km²` start):** Flagged `resource_constrained`; standard 5-unit fleet reduced new growth by only `17.7%` (`+0.18 km²`).
3. **`synth_infeasible` nuance:** The auto-placed `standard` fleet includes aerial units (`helicopter`, `air_tanker`), which bypass ground `blocked` terrain masks; ground units remain strictly immobilized (`0` ground line interventions), producing only `0.05 km²` from aerial drops and retaining `resource_constrained` status.
4. **All results are research simulations** under constant issue-time weather persistence and assumed intervention half-lives (water `90 min`, retardant `240 min`).
