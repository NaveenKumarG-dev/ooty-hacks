# CONTAIN Constraint Verification Report

**Milestone 10.4.8**

## 1. Enforced Constraints

| Constraint | Enforcement Point | Verification |
|---|---|---|
| Bounds (`64×64`) & valid-cell mask | `resources.py`, `Terrain.cost()`, `inside()` | Rejected invalid cells in `test_resource_validation_rejects_invalid_without_silent_reposition` |
| Initial fire overlap | `resources.py`, `Simulation.__init__` | `eng-fire` at `(32, 32)` rejected without silent repositioning; HTTP `422` on `/runs` |
| Slope limits (`hand_crew ≤ 42°`, `dozer ≤ 25°`, `engine ≤ 20°`) | `Terrain.cost()` & `validate_fleet_on_terrain()` | `eng-steep` at 55° slope rejected; aerial `helicopter` at same cell permitted |
| Water / blocked terrain | `Terrain.cost()` | `eng-water` rejected for ground engine; aerial bypass preserved physically |
| Travel time & movement credit | `navigation.routes()` & `move()` | Edge-by-edge 4-connected Dijkstra; no teleportation |
| Arrival-time safety margin | `routes()` & `Simulation.assignable()` | Enforces `eta[p] > now + ticks + work + margin + 1 + cooldown` |
| Cooldown duration | `Agent.release()` & `Simulation.advance()` | Explicit `State.COOL` ticks counted and surfaced in telemetry |
| Resource capacity & mass conservation | `Simulation.step()` & `_check_conservation()` | **`15 / 15` runs passed** (`initial = depot + onboard + consumed + in_transit_refill`) |
| Resource exhaustion (`0` depot) | `Simulation.plan()` | `synth_exhaustion` consumed `≤ 3,000 L` onboard capacity (`3` actions), then stopped |
| Fire-contact safety removal | `Simulation.step()` | Units occupied by active fire transition to `State.OUT` and increment `violations` (observed `1` contact on Kelly `+12h` start) |
| Boundary exposure | `WildfireSimEnv.boundary_crossed` | `synth_boundary` flagged `time_constrained` with clipping warning |
| No silent repositioning | `validate_fleet_on_terrain()` | Invalid units preserve exact user-entered `(row, col)` coordinates |

## 2. Explicit Separation from BLACKOUT

- Core CONTAIN fleets (5 configurable research agent types + depot reserves) do **not** read, alter, or impersonate BLACKOUT's fixed official `U1–U6` mission constraints (`fireline/blackout/` untouched; `outputs/blackout/blackout_submission.csv` hash unchanged).

## 3. Known Constraint Notes

- Real road vector networks are not yet loaded for historical/satellite scenarios (`roads` mask is empty, so ground units traverse slope-weighted off-road terrain). Synthetic fixtures retain their nominal row-36 / col-28 road cross.
- `burnout` intervention remains unsupported (`NotImplementedError`).
- `synth_infeasible` with `standard` auto-placed fleet still allows aerial units to fly above ground blocks (`+0.05 km²`, `resource_constrained`); ground-only configurations produce `0` ground interventions.
