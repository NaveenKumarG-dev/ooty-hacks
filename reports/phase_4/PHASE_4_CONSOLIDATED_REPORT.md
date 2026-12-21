# FIRELINE | Phase 4 CONTAIN

**Independent engineering review · 21 December 2026 · offline benchmark · base fda11b8**

## Decision and evidence

The simulation, dispatch library, benchmark and compatibility examples are complete. **Proceed only to supervised offline integration testing.** No policy qualifies for field use or unattended deployment. The highest mean area saving and the most confirmed endpoints belong to different policies.

- The rolling assignment reduced mean simulated burned area from 0.672 to 0.486 km² in 12 hours. Mean paired saving was **0.187 km²**, 95% scenario bootstrap interval **0.113 to 0.268**. The ratio of these summed areas gives **27.8%**. Averaging the 36 individual percentages gives **47.4%** because tiny fires have equal weight.
- Rolling saved 0.020 km² more than greedy on average (0.004 to 0.040). It required more travel, produced two simulated unit contacts, and confirmed **zero** containments in 36 runs. Static dispatch confirmed three, including two artificial fuel pockets. No policy prevented boundary contact on the boundary fixture.
- **Preferred research candidate for reducing area** is rolling MILP with greedy fallback. For a simpler development comparator keep Hungarian. It had one contact, one confirmed endpoint and nearly identical mean area to ordinary MILP. A production recommendation is withheld pending a defensible safety model, independent scenarios, an agreed objective and validated intervention effects.
- **AI contribution is unresolved.** The four 2019 starts are training incidents. Rolling averaged 8.79% relative area reduction there and 58.44% on the 14 synthetic cases. The greedy forecast ablation slightly favored removing AI inputs. An operational performance or causal firefighting claim would exceed the evidence.

## Scope and controls

The initial working tree was clean on main. All 67 tests passed before development. The review covered the Phase 2.1 and 3 findings, frozen calibration, edge progress and checkpoint semantics, agent placeholders and the previously removed Python, TypeScript and JSON definitions in Git 9037a51. The earlier integration cleanup at fda11b8 left the Markdown contract and mock JSON as the active kit.

The binding requirements here are the supplied project constraints. Every benchmark uses 64 × 64 cells at 100 m, 40.96 km² and 10 min ticks, finite inventories and an offline CPU planner. Each run has 72 steps. The repository does not establish additional official rubric details, actual aircraft performance or verified organizer resource limits. This report cannot certify unpublished requirements. No change was made to production backend or frontend, frozen forecasts, physics implementations or previous benchmark reports. No 2024 holdout was opened. No Phase 5 work was started.

## Architecture

~~~text
initial terrain, first mask, current weather ──> WildfireSimEnv (one per policy)
                          │                          │
                          ├─> frozen REACT           ├─> checkpoint copy + 18 tick weather hold
                          └─> optional PREVENT       │                 │
                                     │               ▼                 ▼
                                     └──> remaining cells + front + arrival times + assets
                                                          │
  stock + status + four-neighbour routes ──> feasible agent / target / action bids
                                                          │
  active reservations <── dispatch <── fixed, greedy, Hungarian, MILP or rolling
           │
  movement or work during tick ──> advance physics with previous treatments
           │                                 │
           └────> check location and fuel at tick end ──> InterventionBuffer
                                                          │
                 snapshots, inventory checks, metrics <───┴─> next interval
~~~

Only the issue mask is observed on historical starts. The evolving raster is a simulation. Forecast probabilities and susceptibility enter candidate ranking only. The active engine is authoritative. Anisotropic CA uses the frozen 0.005 rate and 0.08 wind coefficient. Grouped Rothermel uses rate multiplier 0.2, wind adjustment multiplier 0.7, grass 0.25 and woody 2 with canopy adjustment. All use the existing directed 16-edge solver. No coefficients were fit for this experiment.

## Agent and inventory model

~~~text
idle → dispatched → en_route → working → cooldown → idle
idle → dispatched → returning → refilling → idle
idle → exhausted → possible emergency relocation
task invalidated → aborted → idle
outage or fire contact → out_of_service
~~~

Travel, field work, refill and cooldown are distinct intervals. A unit already at its destination begins work on its first assigned tick. Dispatched and returning may be transient. Every assignment has an ID unique within the run, one owner, one cell, status, start, deadline, dose, travel estimate, service duration, priority and purpose. Blocked movement is replanned if feasible. Infeasible work aborts and releases its target. A refill reserves depot stock before travel and returns it on abort. A delivered dose is deducted once. At every step the original inventory must equal onboard, depot, in-transit supply and cumulative consumption combined.

All values below are configurable simulation assumptions. Speed is free cells per ten minutes, work and cooldown are ticks, stocks are litres except line cells, slopes are degrees. Refill takes two ticks at the unit's own base.

| kind | action | speed | capacity | dose | work | cooldown | slope_limit | strength |
|---|---|---|---|---|---|---|---|---|
| hand_crew | control_line | 2 | 6 | 1 | 3 | 1 | 42 | 1 |
| dozer | control_line | 3 | 10 | 1 | 2 | 1 | 25 | 1 |
| engine | water | 4 | 3000 | 1000 | 1 | 1 | 20 | 65 |
| helicopter | water | 12 | 1600 | 800 | 1 | 2 | 90 | 52 |
| air_tanker | retardant | 20 | 4000 | 2000 | 1 | 3 | 90 | 0.910 |

Default deployment uses one of each, loaded at initialization, with depot additions of 12 line cells, 8,000 L water and 4,000 L retardant. The total dispatch budget is 220 reserved unit-ticks, including cooldown. Aborts do not refund time. A separate emergency allowance of 24 ticks per agent can only fund relocation. Units have no invented historical trajectories. There is no modeled road congestion, exclusive airspace, inter-agent collision avoidance, human fatigue or depot queue beyond target exclusion. Travel limits and contact thresholds are research assumptions.

### Navigation and safety

One-source Dijkstra finds paths to many candidates in one pass. Positive edge weights and fixed arrival deadlines make earlier arrival preferable. Ground traversal costs 1 on roads and 1.25 + slope/30 elsewhere. Invalid, active, water, blocked and over-limit terrain is excluded. A roads-only flag is available. Air travel costs 1 per valid nonactive cell, including over ground obstacles. Four orthogonal moves avoid corner cutting. Each edge is checked on execution and costs at least one unit of speed credit. Partial credit can carry during a route, never to a new assignment. Distance increases 100 m per completed edge. The cell position representation quantizes motion to full edges.

A private simulator copy holds current weather forward up to 180 min, including fractional progress and treatments. Paths must precede modeled arrival with one tick of margin. Completion includes a cooldown allowance in its arrival deadline. Unreached cells have infinite ETA within the truncated preview, which is **unknown beyond the preview**. Routes are checked each tick. If an idle or exhausted unit faces an ETA within eight ticks, relocation searches a radius-eight square for a reachable cell with no predicted arrival in the preview. Road access, shared targets, budget, changing wind, in-flight assignments and cooldown can still defeat withdrawal. Fire contact removes the unit and increments violations. No loss of life is inferred.

### Candidate construction

At step zero and every six ticks, or on a change in mean wind speed or direction, compute a fresh arrival field and ranking. An unburned, burnable, untreated cell qualifies when water bonus is below 10 points and retardant multiplier above 0.85. Exclude claimed targets. Take up to 18 ranked cells, resolving equal scores in row-major order. Feasibility is then checked for each unit and its one configured treatment. Stationing at base is an alternative when assignments fail. Empty units seek a refill or become exhausted. Jobs expire before the horizon, after preview plus six ticks, or earlier based on predicted arrival. Jobs already in progress retain their reservation unless invalidated.

~~~text
d = Euclidean distance in cells from cumulative simulated burn
F = indicator of a front cell in a 3×3 neighborhood
U = max(0, 1 − (arrival_tick − current_tick)/30)
A = highest nonnegative asset weight in a 3×3 neighborhood
S = PREVENT relative percentile / 100
P = REACT new-burn score, G = tile growth probability, H = pixel entropy in bits
score = (2/(1+d) + 0.7 F + 2 U + G P (1 − alpha H) + 0.35 S) (1 + 2 A)
~~~

Alpha is 0.4 normally and 0.85 for rolling. Invalid or missing forecasts disable the affected branch. Scores are frozen at issue, using the next available issue-relative horizon. During this benchmark the single 12 h forecast was shared across policies. Entropy is an ambiguity heuristic. REACT was trained on historical observations with unknown suppression. It cannot simulate interventions. PREVENT is a within-grid rank with **no ignition probability**. Missing rainfall on historical windows disables PREVENT there. The homogeneous synthetic fields often yield tied ranks, so little terrain-specific signal is available.

## Optimization

Every feasible bid has a computed travel time T, work duration D, cooldown C, dose and action. The charge B = T + D + C is in ticks. The default bid value is score / (1 + 0.16 B). Refill and reposition priorities are 4 and 0.1. Vulnerable areas are protected by prioritizing real treatment tasks on or near assets. The same constraints apply to manual requests.

~~~text
maximize    sum(value[i,j] × x[i,j])
subject to  sum_j x[i,j] ≤ 1 for each free agent i
            sum_i x[i,j] ≤ 1 for each unreserved cell j
            sum(B[i,j] × x[i,j]) ≤ remaining dispatch budget
            x[i,j] ∈ {0,1} and only feasible edges exist
~~~

Availability, eligibility, loaded stock, routes, duration, cooldown, arrival deadlines and horizon are encoded by edge filtering and cost. Shared refill stock is reserved sequentially with a final quantity guard. The solver does not jointly optimize future refill cycles. Empty choices are legal. A rejected reservation can leave a unit idle until reassessment.

| Policy | Decision rule |
|---|---|
| none | No agents. Existing landscape and the breach fixture's initial line are shared. |
| static | Freeze initial priorities, ignore travel in ranking, repeatedly serve the remaining feasible list. Safety, depletion and invalidation still apply. |
| greedy | Descending feasible utility with unit, cell and budget exclusion. |
| hungarian | Rectangular assignment with zero-value idle columns followed by budget filtering. Global optimality is lost if trimming binds. |
| milp | Binary optimization above using SciPy HiGHS. |
| rolling | Repeated MILP with larger entropy discount and an extra multiplier 1 + 1/(1 + 0.15 × arrival slack) on treatment bids within preview. No bonus outside preview. |
| physics_only | Greedy with REACT and PREVENT terms disabled. |
| nearest | Greedy with 1/(1+B) for treatments within the same ranked shortlist. This isolates assignment weighting only. |

Rolling and other adaptive policies share the forecast refresh cadence. Lookahead is a no-additional-action physics rollout at the current intervention state, not a search over every future plan. MILP has a 0.3 s optimization limit and zero target relative gap. Timeout, solver failure or unusable solution falls back to deterministic greedy ordering with ID and target ties. The bound applies to the solver, excluding route computation. No solver fallback occurred during the final suite. The forced fallback and empty feasible set were tested separately.

## Causal intervention rules

Work during an interval cannot change that interval retroactively. Movement consumes the tick before work begins. The prior fire state evolves with the already active buffers. At the new boundary an agent must still occupy an eligible, unburned target and have sufficient resources. Only then can completed work affect the next propagation interval. Each line task creates one permanent 100 m cell-equivalent. Reported lengths count completed cells, not contiguous surveyed line length. No instant multi-cell wall is created. Water adds dead-fuel moisture up to the engine cap of 150 points with 90 min half-life. Retardant takes the strongest local damping and relaxes with 240 min half-life. The engine clears very small residuals. No direct extinguishing of a burning cell, retroactive loss of burned area or burnout action is permitted.

~~~python
def settled(env: WildfireSimEnv) -> bool:
    """Conservative terminal test. Even spent sources can have in-flight outgoing edges."""
    if env.boundary_crossed or (env.state == 1).any():
        return False
    for k, r, c in zip(*np.where(env.cell_progress > 0)):
        dr, dc, *_ = NEIGHBORS_16[k]
        y, x = r + dr, c + dc
        if 0 <= y < 64 and 0 <= x < 64 and env.state[y, x] == 0:
            return False
    return True

    def complete(self, a: Agent):
        t = a.task
        if t.action == "refill":
            a.stock += t.quantity
            a.supplied += t.quantity
        elif t.action != "reposition":
            if self.env.state[t.target] != 0 or a.stock < t.quantity:
                self.abort(a)
                return
            r, c = t.target
            if not self.env.apply_intervention(t.action, [r], [c], a.spec.strength):
                self.abort(a)
                return
            a.stock -= t.quantity
            a.consumed += t.quantity
            self.events.append(
                dict(
                    agent_id=a.id,
                    step_index=self.now,
                    action_type=t.action,
                    rows=[r],
                    cols=[c],
                    cells_modified=1,
                    strength=a.spec.strength,
                    timestamp_utc=None,
                )
            )
        a.release(True)
~~~

The checkpoint combines the environment's RNG, directed progress, arrivals, treatment history and decay with a deep copy of planner state, route credit, reservations, task ownership, weather trigger and history. Restore on the same static scenario and engine. Timing counters are diagnostic and machine dependent. Snapshots are JSON-compatible. Full checkpoints remain trusted in-memory Python objects.

## Scenario construction and data boundaries

The 18 cases each use two engines and eight strategies, for **288 matched rollouts and 20,736 external ticks**. A separate pilot has the same count. No stochastic perturbation was added. Seed 2026 is shared. Each case is constructed once and copied per run. Engine, weather, initial cells, access maps, unit limits and starting stock are held fixed within comparisons except that the passive reference has no units. The benchmark starts each simulation with a fresh copy and disables snapshot recording for timing.

Synthetic cells use uniform model 102, 500 m elevation, 3° slope and 270° aspect except the declared changes below. Initial seed is (32,32). Fuel moisture is 5/8/11% dead and 55/80% live with 30 °C and zero preceding rainfall. Wind defaults to 10 m/s from 270° grid-relative. Road cells follow row 36 or column 28. The base for each unit is the nearest accessible cell to (36,28+i), where i is the unit index in the specification table. The vulnerable rectangle is rows 29–35 and columns 34–40, weight 1 unless varied. These are assumptions even when placed on historical terrain.

| Scenario | Change or purpose |
|---|---|
| slow | Wind 1 m/s, one-hour moisture 11%. |
| wind | Wind 21 m/s. |
| veer | 18 m/s from 270° then 0° at tick 36. No future weather enters earlier plans. |
| clusters | Second observed seed at (23,39). |
| limited | One hand crew and no extra stores. |
| exhaustion | One engine with three onboard doses, no replenishment stock. |
| inaccessible | Steep band at columns 34–39 and water traversal mask on row 35. These restrictions govern movement. |
| breach | Shared prior line at column 33, rows 19–45 except row 32, wind 22 m/s. The gap permits passage. |
| assets | Vulnerable weights increased to 5. |
| boundary | Seed at (32,62) and wind 20 m/s. |
| outage | Dozer unavailable at launch and engine removed at tick 14. |
| infeasible | Single crew with only its staging cell accessible. |
| pocket | Three burnable cells at row 32, columns 32–34, wind 4 m/s. |
| corridor | Burnable row 32, columns 24–49, wind 12 m/s. |
| Four historical starts | Hash-checked development-only Phase 2.1 compact pairs. Initial mask, terrain, fuel, FRP and issue weather from each incident. All forcing held at issue. |

| case | initial | weather mean (m/s, degrees) | 12h G | units |
|---|---|---|---|---|
| AZ3326110999720190625 | 90 | [1.21, 159.47] | 0.643 | 5 |
| AZ3525811164320190721 | 90 | [3.34, 245.04] | 0.802 | 5 |
| CA4186612267020190905 | 90 | [0.97, 170.58] | 0.819 | 5 |
| NM3361010740620190713 | 90 | [3.89, 97.18] | 0.748 | 5 |

Historical selection uses four named 2019 training starts with modest initial footprints to exercise the simulator. This is a convenience sample. No future perimeter, realized intervention or later weather is passed to the planner. The compact reader can materialize additional bands. Only issue fields and static layers are selected. No 2023 or 2024 outcomes are used. These are simulated counterfactuals, never observed incident outcomes.

### BurnMD retrospective context

The local audit scanned 18 state-level point and line shapefiles from **2019 only**, with 11,632 source rows. The processor requires a projection sidecar, a recognized EPSG:4326 or 3857 CRS and a projected-coordinate plausibility check after transformation to longitude/latitude in the western US. It requires DeleteThis = No, a target feature category and an accepted repair status (unknown, no repair needed, in use or completed/inspected). Dates come from LineDateTi or PointDateT. Missing, unparsable and outside-year dates are excluded. Day-level fields cannot establish operational availability at issue. Geometry repair uses a derived copy, rejects empty or incompatible types, and measures lengths in EPSG:5070. No retained pre-repair geometry needed correction in this filtered subset. Individual features may overlap or duplicate updates.

| FeatureCat | features | first | last | median_m | total_m |
|---|---|---|---|---|---|
| Aerial Retardant Drop | 22 | 2019-06-10 | 2019-09-04 | 1134.3 | 50165.4 |
| Completed Dozer Line | 322 | 2019-06-23 | 2019-11-24 | 488.2 | 457718.1 |
| Completed Hand Line | 88 | 2019-06-25 | 2019-10-08 | 370.4 | 70462.9 |
| Completed Line | 731 | 2019-06-08 | 2019-10-06 | 40.1 | 913331.1 |
| Dip Site | 210 | 2019-06-23 | 2019-10-31 | - | - |
| Helispot | 343 | 2019-06-24 | 2019-10-31 | - | - |
| Staging Area | 99 | 2019-08-06 | 2019-10-31 | - | - |
| Water Source | 267 | 2019-06-22 | 2019-10-08 | - | - |

The 2,082 retained features motivate the distinction between supply points, staging and line segments. Median recorded hand and dozer segments span roughly four and five cell lengths respectively. Simulated cell counts need not connect into such segments. Point categories and observed segment scales provide a plausibility comparison only. No feature seeds the planner, no post-event geometry is assumed available at initialization, and no point is treated as a trajectory, number of units or servicing rate. Prior project audits found 2019 cross-source overlap. The sources remain separate here, with no incident joins and no raw redistribution.

## Measurement protocol

Burned area counts burning plus spent cells × 0.01 km². New area subtracts the initial footprint. Avoided area is the matched no-intervention total less the policy total. Percent reduction uses that run's total baseline area. Asset damage is weight × burned cell area in weighted km². Escape means any raster boundary contact, a conservative truncation proxy. Travel is the sum across units. Utilization divides travel plus work and refill ticks by fleet size × elapsed ticks, including unavailable units in the denominator. Task completion includes support tasks and counts unresolved tasks in the denominator. Refill demand counts assigned refill trips. Unreachable counts planning opportunities with no option plus rejected reservations. Violation counts simulated active-fire contact removals. Inventory or cumulative burn inconsistencies raise exceptions.

**Containment requires three consecutive end-of-step confirmations** with no prior boundary contact, no burning cells and no positive fractional progress on a directed edge into an unburned destination. Even a spent source may have an in-flight edge. This conservative test can delay confirmation when a blocked edge is stale. A quiet front, early boundary exit and time limit are insufficient. A natural burnout can qualify without causal suppression. Time is the last confirmation tick × 10 min. Unconfirmed observations are right-censored at 720 min. They do not receive a successful time.

## Complete final benchmark

Each engine row averages 18 scenarios. Both averages 36 runs per policy. Area columns are km², rates are fractions unless marked pct, timing is seconds. A dash denotes no observed endpoint. Separate policy panels keep suppressed area, operating cost and reliability comparable.

| engine | policy | burned_km2 | new_km2 | avoided_km2 | reduction_pct | contained | contain_min | escape | asset_km2 |
|---|---|---|---|---|---|---|---|---|---|
| aniso | greedy | 0.548 | 0.339 | 0.164 | 38.347 | 0.000 | - | 0.056 | 0.109 |
| aniso | hungarian | 0.543 | 0.334 | 0.169 | 39.092 | 0.056 | 710.000 | 0.056 | 0.107 |
| aniso | milp | 0.542 | 0.334 | 0.170 | 39.125 | 0.056 | 710.000 | 0.056 | 0.106 |
| aniso | nearest | 0.579 | 0.371 | 0.133 | 31.929 | 0.000 | - | 0.056 | 0.134 |
| aniso | none | 0.712 | 0.504 | 0.000 | 0.000 | 0.000 | - | 0.056 | 0.213 |
| aniso | physics_only | 0.546 | 0.337 | 0.167 | 38.759 | 0.000 | - | 0.056 | 0.108 |
| aniso | rolling | 0.527 | 0.319 | 0.185 | 40.956 | 0.000 | - | 0.056 | 0.111 |
| aniso | static | 0.576 | 0.368 | 0.136 | 34.015 | 0.056 | 610.000 | 0.056 | 0.107 |
| grouped | greedy | 0.463 | 0.255 | 0.169 | 50.879 | 0.000 | - | 0.056 | 0.068 |
| grouped | hungarian | 0.463 | 0.255 | 0.169 | 51.161 | 0.000 | - | 0.056 | 0.069 |
| grouped | milp | 0.463 | 0.254 | 0.170 | 51.778 | 0.000 | - | 0.056 | 0.068 |
| grouped | nearest | 0.514 | 0.306 | 0.119 | 31.043 | 0.000 | - | 0.056 | 0.110 |
| grouped | none | 0.633 | 0.424 | 0.000 | 0.000 | 0.000 | - | 0.056 | 0.197 |
| grouped | physics_only | 0.447 | 0.239 | 0.186 | 53.398 | 0.000 | - | 0.056 | 0.068 |
| grouped | rolling | 0.444 | 0.236 | 0.189 | 53.861 | 0.000 | - | 0.056 | 0.071 |
| grouped | static | 0.481 | 0.272 | 0.152 | 45.104 | 0.111 | 650.000 | 0.056 | 0.077 |
| both | greedy | 0.506 | 0.297 | 0.167 | 44.613 | 0.000 | - | 0.056 | 0.089 |
| both | hungarian | 0.503 | 0.295 | 0.169 | 45.126 | 0.028 | 710.000 | 0.056 | 0.088 |
| both | milp | 0.502 | 0.294 | 0.170 | 45.451 | 0.028 | 710.000 | 0.056 | 0.087 |
| both | nearest | 0.547 | 0.338 | 0.126 | 31.486 | 0.000 | - | 0.056 | 0.122 |
| both | none | 0.672 | 0.464 | 0.000 | 0.000 | 0.000 | - | 0.056 | 0.205 |
| both | physics_only | 0.496 | 0.288 | 0.176 | 46.078 | 0.000 | - | 0.056 | 0.088 |
| both | rolling | 0.486 | 0.277 | 0.187 | 47.409 | 0.000 | - | 0.056 | 0.091 |
| both | static | 0.528 | 0.320 | 0.144 | 39.560 | 0.083 | 636.667 | 0.056 | 0.092 |

| engine | policy | water_l | retardant_l | line_m | travel_km | utilisation | tasks | completion | refills | refill_demand |
|---|---|---|---|---|---|---|---|---|---|---|
| aniso | greedy | 7833.333 | 6333.333 | 1027.778 | 17.400 | 0.324 | 30.167 | 0.944 | 3.944 | 3.944 |
| aniso | hungarian | 7855.556 | 6333.333 | 1016.667 | 18.206 | 0.319 | 29.944 | 0.944 | 3.778 | 3.778 |
| aniso | milp | 7922.222 | 6222.222 | 1011.111 | 18.389 | 0.321 | 29.944 | 0.944 | 3.778 | 3.778 |
| aniso | nearest | 7988.889 | 6333.333 | 1027.778 | 17.961 | 0.309 | 30.111 | 0.942 | 4.111 | 4.111 |
| aniso | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| aniso | physics_only | 7911.111 | 6333.333 | 977.778 | 18.417 | 0.319 | 29.444 | 0.943 | 3.889 | 3.889 |
| aniso | rolling | 8100.000 | 6222.222 | 944.444 | 18.772 | 0.321 | 29.611 | 0.943 | 3.833 | 3.833 |
| aniso | static | 7366.667 | 6333.333 | 900.000 | 18.239 | 0.324 | 26.500 | 0.944 | 3.611 | 3.611 |
| grouped | greedy | 8311.111 | 6333.333 | 1022.222 | 18.489 | 0.314 | 29.778 | 0.944 | 4.278 | 4.278 |
| grouped | hungarian | 8355.556 | 6333.333 | 1033.333 | 18.833 | 0.316 | 30.111 | 0.944 | 4.278 | 4.278 |
| grouped | milp | 8388.889 | 6222.222 | 1022.222 | 19.017 | 0.319 | 30.056 | 0.944 | 4.389 | 4.389 |
| grouped | nearest | 8277.778 | 6333.333 | 1011.111 | 17.878 | 0.304 | 29.500 | 0.943 | 4.389 | 4.389 |
| grouped | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| grouped | physics_only | 8188.889 | 6333.333 | 988.889 | 20.156 | 0.316 | 29.556 | 0.944 | 4.222 | 4.222 |
| grouped | rolling | 8433.333 | 6222.222 | 1011.111 | 20.328 | 0.326 | 30.778 | 0.944 | 4.444 | 4.444 |
| grouped | static | 7788.889 | 6111.111 | 894.444 | 20.194 | 0.339 | 26.389 | 0.944 | 3.722 | 3.722 |
| both | greedy | 8072.222 | 6333.333 | 1025.000 | 17.944 | 0.319 | 29.972 | 0.944 | 4.111 | 4.111 |
| both | hungarian | 8105.556 | 6333.333 | 1025.000 | 18.519 | 0.318 | 30.028 | 0.944 | 4.028 | 4.028 |
| both | milp | 8155.556 | 6222.222 | 1016.667 | 18.703 | 0.320 | 30.000 | 0.944 | 4.083 | 4.083 |
| both | nearest | 8133.333 | 6333.333 | 1019.444 | 17.919 | 0.307 | 29.806 | 0.943 | 4.250 | 4.250 |
| both | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| both | physics_only | 8050.000 | 6333.333 | 983.333 | 19.286 | 0.318 | 29.500 | 0.944 | 4.056 | 4.056 |
| both | rolling | 8266.667 | 6222.222 | 977.778 | 19.550 | 0.323 | 30.194 | 0.944 | 4.139 | 4.139 |
| both | static | 7577.778 | 6222.222 | 897.222 | 19.217 | 0.332 | 26.444 | 0.944 | 3.667 | 3.667 |

| engine | policy | violations | unreachable | aborts | reroutes | fallbacks | budget_used | withdrawal_used | planner_s | total_s |
|---|---|---|---|---|---|---|---|---|---|---|
| aniso | greedy | 0.000 | 10.333 | 0.000 | 0.000 | 0.000 | 131.389 | 7.389 | 0.346 | 0.423 |
| aniso | hungarian | 0.000 | 10.389 | 0.000 | 0.000 | 0.000 | 129.778 | 7.056 | 0.335 | 0.412 |
| aniso | milp | 0.000 | 10.000 | 0.000 | 0.000 | 0.000 | 130.167 | 7.111 | 0.347 | 0.418 |
| aniso | nearest | 0.000 | 10.722 | 0.056 | 0.000 | 0.000 | 129.778 | 6.056 | 0.351 | 0.421 |
| aniso | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.066 |
| aniso | physics_only | 0.056 | 9.833 | 0.056 | 0.000 | 0.000 | 130.444 | 6.889 | 0.292 | 0.361 |
| aniso | rolling | 0.056 | 9.778 | 0.056 | 0.000 | 0.000 | 129.833 | 7.222 | 0.328 | 0.398 |
| aniso | static | 0.056 | 10.889 | 0.000 | 0.000 | 0.000 | 133.278 | 4.333 | 0.312 | 0.387 |
| grouped | greedy | 0.056 | 8.611 | 0.000 | 0.000 | 0.000 | 133.833 | 4.556 | 0.949 | 1.267 |
| grouped | hungarian | 0.056 | 8.556 | 0.000 | 0.000 | 0.000 | 134.389 | 5.056 | 0.866 | 1.162 |
| grouped | milp | 0.056 | 8.111 | 0.000 | 0.000 | 0.000 | 135.111 | 5.056 | 0.928 | 1.239 |
| grouped | nearest | 0.111 | 8.889 | 0.056 | 0.000 | 0.000 | 131.667 | 4.000 | 1.039 | 1.359 |
| grouped | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.033 |
| grouped | physics_only | 0.056 | 8.444 | 0.000 | 0.000 | 0.000 | 133.056 | 5.167 | 0.877 | 1.189 |
| grouped | rolling | 0.056 | 8.000 | 0.000 | 0.000 | 0.000 | 135.889 | 6.500 | 0.909 | 1.215 |
| grouped | static | 0.111 | 10.000 | 0.000 | 0.000 | 0.000 | 137.778 | 3.222 | 0.880 | 1.201 |
| both | greedy | 0.028 | 9.472 | 0.000 | 0.000 | 0.000 | 132.611 | 5.972 | 0.647 | 0.845 |
| both | hungarian | 0.028 | 9.472 | 0.000 | 0.000 | 0.000 | 132.083 | 6.056 | 0.601 | 0.787 |
| both | milp | 0.028 | 9.056 | 0.000 | 0.000 | 0.000 | 132.639 | 6.083 | 0.637 | 0.828 |
| both | nearest | 0.056 | 9.806 | 0.056 | 0.000 | 0.000 | 130.722 | 5.028 | 0.695 | 0.890 |
| both | none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.049 |
| both | physics_only | 0.056 | 9.139 | 0.028 | 0.000 | 0.000 | 131.750 | 6.028 | 0.585 | 0.775 |
| both | rolling | 0.056 | 8.889 | 0.028 | 0.000 | 0.000 | 132.861 | 6.861 | 0.618 | 0.807 |
| both | static | 0.083 | 10.444 | 0.000 | 0.000 | 0.000 | 135.528 | 3.778 | 0.596 | 0.794 |

**Containment times.** Static confirmed the grouped breach at 600 min and the two pocket runs at 610 and 700 min. Hungarian and MILP each confirmed the anisotropic corridor at 710 min. All remaining runs were censored. No passive run confirmed. Consequently a paired successful-time improvement cannot be estimated. Under a common 720-minute cap, average time spent awaiting confirmation decreased by 6.94 minutes with static and 0.28 minutes with Hungarian and MILP. All others were unchanged. Capping is used only to measure time under observation.

**Resource trade-off.** Rolling traveled 19.55 km per run compared with 17.94 for greedy and consumed 8,267 versus 8,072 L of water. It constructed fewer cell-equivalent metres of line. Its median saving was 0.120 km² with interquartile range 0.055–0.295. The percentage median was 51.3%. No approach eliminated all contacts. A zero escape count is impossible on some inputs when the fire already touches a boundary.

### Scenario-level distributions

Each value is km² avoided relative to the passive baseline for that engine. The passive column is replaced here with the actual no-action burned area to make each policy total reconstructible.

| case | engine | greedy | hungarian | milp | nearest | base km2 | physics_only | rolling | static |
|---|---|---|---|---|---|---|---|---|---|
| AZ3326110999720190625 | aniso | 0.23 | 0.23 | 0.23 | 0.27 | 1.57 | 0.26 | 0.26 | 0.20 |
| AZ3326110999720190625 | grouped | 0.04 | 0.03 | 0.03 | 0.09 | 1.06 | 0.04 | 0.06 | 0.03 |
| AZ3525811164320190721 | aniso | 0.11 | 0.14 | 0.14 | 0.09 | 1.64 | 0.12 | 0.15 | 0.08 |
| AZ3525811164320190721 | grouped | 0.10 | 0.11 | 0.11 | 0.11 | 1.16 | 0.11 | 0.11 | 0.09 |
| CA4186612267020190905 | aniso | 0.08 | 0.08 | 0.09 | 0.11 | 1.68 | 0.10 | 0.09 | 0.07 |
| CA4186612267020190905 | grouped | 0.14 | 0.12 | 0.12 | 0.15 | 3.56 | 0.16 | 0.12 | 0.06 |
| NM3361010740620190713 | aniso | 0.05 | 0.05 | 0.05 | 0.11 | 1.88 | 0.07 | 0.08 | 0.04 |
| NM3361010740620190713 | grouped | 0.13 | 0.14 | 0.14 | 0.39 | 2.24 | 0.27 | 0.37 | 0.10 |
| assets | aniso | 0.08 | 0.08 | 0.08 | 0.09 | 0.21 | 0.08 | 0.08 | 0.10 |
| assets | grouped | 0.16 | 0.16 | 0.16 | 0.14 | 0.19 | 0.15 | 0.16 | 0.15 |
| boundary | aniso | 0.14 | 0.14 | 0.14 | 0.07 | 0.19 | 0.12 | 0.10 | 0.15 |
| boundary | grouped | 0.02 | 0.02 | 0.02 | 0.01 | 0.04 | 0.02 | 0.02 | 0.02 |
| breach | aniso | 0.52 | 0.54 | 0.54 | 0.45 | 0.65 | 0.56 | 0.53 | 0.48 |
| breach | grouped | 0.37 | 0.37 | 0.37 | 0.10 | 0.39 | 0.37 | 0.37 | 0.37 |
| clusters | aniso | 0.14 | 0.18 | 0.18 | 0.13 | 0.42 | 0.21 | 0.29 | 0.10 |
| clusters | grouped | 0.22 | 0.22 | 0.22 | 0.18 | 0.38 | 0.31 | 0.31 | 0.27 |
| corridor | aniso | 0.03 | 0.03 | 0.03 | 0.03 | 0.06 | 0.02 | 0.03 | 0.03 |
| corridor | grouped | 0.06 | 0.06 | 0.07 | 0.06 | 0.09 | 0.06 | 0.07 | 0.07 |
| exhaustion | aniso | 0.02 | 0.02 | 0.02 | 0.02 | 0.21 | 0.02 | 0.02 | 0.02 |
| exhaustion | grouped | 0.11 | 0.11 | 0.11 | 0.07 | 0.19 | 0.12 | 0.11 | 0.12 |
| inaccessible | aniso | 0.30 | 0.30 | 0.30 | 0.05 | 2.30 | 0.14 | 0.31 | 0.03 |
| inaccessible | grouped | 0.24 | 0.24 | 0.24 | 0.02 | 0.29 | 0.25 | 0.24 | 0.23 |
| infeasible | aniso | 0.00 | 0.00 | 0.00 | 0.00 | 0.21 | 0.00 | 0.00 | 0.00 |
| infeasible | grouped | 0.00 | 0.00 | 0.00 | 0.00 | 0.19 | 0.00 | 0.00 | 0.00 |
| limited | aniso | 0.13 | 0.13 | 0.13 | 0.08 | 0.21 | 0.14 | 0.16 | 0.13 |
| limited | grouped | 0.15 | 0.15 | 0.15 | 0.05 | 0.19 | 0.15 | 0.15 | 0.06 |
| outage | aniso | 0.10 | 0.09 | 0.09 | 0.12 | 0.21 | 0.11 | 0.12 | 0.09 |
| outage | grouped | 0.15 | 0.16 | 0.16 | 0.12 | 0.19 | 0.17 | 0.17 | 0.14 |
| pocket | aniso | 0.01 | 0.01 | 0.01 | 0.01 | 0.03 | 0.01 | 0.01 | 0.01 |
| pocket | grouped | 0.01 | 0.01 | 0.01 | 0.01 | 0.02 | 0.01 | 0.01 | 0.00 |
| slow | aniso | 0.05 | 0.05 | 0.05 | 0.04 | 0.07 | 0.05 | 0.04 | 0.02 |
| slow | grouped | 0.00 | 0.00 | 0.00 | 0.00 | 0.01 | 0.00 | 0.00 | 0.00 |
| veer | aniso | 0.36 | 0.40 | 0.40 | 0.29 | 0.52 | 0.39 | 0.40 | 0.30 |
| veer | grouped | 0.73 | 0.73 | 0.73 | 0.50 | 0.76 | 0.73 | 0.73 | 0.62 |
| wind | aniso | 0.61 | 0.58 | 0.58 | 0.43 | 0.76 | 0.60 | 0.66 | 0.60 |
| wind | grouped | 0.42 | 0.42 | 0.42 | 0.14 | 0.44 | 0.42 | 0.40 | 0.41 |

![Replay-verified final simulation crops](footprints.png)

The line in the breach fixture is already present at launch and contributes zero to crew production. A test verifies that passive fire crosses the gap without burning a line cell. Treatments are discrete cells, and disconnected green cells do not form a verified barrier.

### Paired effects and failure analysis

For each metric the analysis subtracts the reference within case and engine. For pooled estimates it averages the two engine differences **inside each scenario** before resampling 18 scenarios with replacement 5,000 times using seed 2026. Intervals use the 2.5th and 97.5th percentiles. Greater and less count scenario-average wins and losses in area saved, omitting ties. These are descriptive sensitivities to case composition. The scenarios are designed, partly related and reused for design decisions. This is neither an independent generalization estimate nor a multiplicity-adjusted significance test.

| policy | reference | n | delta | lo | hi | greater | less |
|---|---|---|---|---|---|---|---|
| static | none | 18 | 0.1442 | 0.0814 | 0.2170 | 17 | 0 |
| greedy | none | 18 | 0.1669 | 0.0978 | 0.2464 | 17 | 0 |
| greedy | physics_only | 18 | -0.0092 | -0.0242 | 0.0056 | 5 | 10 |
| greedy | nearest | 18 | 0.0411 | 0.0000 | 0.0883 | 12 | 3 |
| hungarian | none | 18 | 0.1694 | 0.0997 | 0.2497 | 17 | 0 |
| milp | none | 18 | 0.1700 | 0.1003 | 0.2503 | 17 | 0 |
| rolling | none | 18 | 0.1869 | 0.1131 | 0.2678 | 17 | 0 |
| rolling | static | 18 | 0.0428 | 0.0197 | 0.0686 | 13 | 3 |
| rolling | greedy | 18 | 0.0200 | 0.0042 | 0.0403 | 11 | 3 |
| rolling | physics_only | 18 | 0.0108 | 0.0003 | 0.0225 | 11 | 5 |
| rolling | nearest | 18 | 0.0611 | 0.0225 | 0.1044 | 12 | 3 |
| rolling | milp | 18 | 0.0169 | 0.0022 | 0.0356 | 8 | 3 |
| physics_only | none | 18 | 0.1761 | 0.1058 | 0.2556 | 17 | 0 |
| nearest | none | 18 | 0.1258 | 0.0783 | 0.1781 | 17 | 0 |

![Scenario-paired bootstrap comparisons](effects.png)

- Rolling lost 0.04 km² against greedy on anisotropic boundary, 0.02 each on grouped wind and the grouped California seed, and 0.01 on anisotropic slow. On the boundary run it also incurred contact. One assignment optimizer cannot be preferred for every objective.
- Greedy saved 0.0411 km² more than travel-focused nearest on average within the same shortlist. The lower interval reaches approximately zero. Greedy with AI saved 0.0092 km² **less** than greedy physics-only, interval −0.0242 to +0.0056. Rolling changes assignment, timing weights and uncertainty together. Its results cannot isolate an entropy effect.
- The infeasible fixture had no improvement under any policy. Rolling confirmed no containment. An intervention preventing spread for the duration may still leave fractional propagation in flight.
- The development pilot recorded 159 agent contacts. Following this failure the simulator added a finite relocation reserve, continuing threat refresh when normal budget runs out and extra arrival slack for cooldown. The rerun recorded 12 contacts. These changes are confounded and were selected after seeing the pilot. The pilot is preserved as a diagnostic, not an independent control.
- Remaining contacts comprise two on anisotropic boundary (rolling and physics_only), seven on grouped CA4186612267020190905 (all active strategies), and three on NM3361010740620190713 (static on both engines and nearest on grouped). Movement overrun, negative inventory and premature treatment are separately guarded. Successful numeric checks do not establish operational safety.

### Engineering verification and compute

The final suite passed **85 of 85 tests** in 14.78 s on Windows with Python 3.11.9 and pytest 9.0.2. This includes all 67 original tests and 18 new items. The new suite checks travel credit, terrain and water barriers, active deadlines, rerouting, horizon and rejection, task exclusivity, depletion, refill reservations, outage rollback, cooldown, matched treatment effects and decay, untouched prior intervals, restored replay, fallback, exhausted withdrawal, boundary handling, line gaps, invalid forecasts and contract serialization. The full test ledger is [tests.txt](tests.txt).

The 288-run benchmark took **91.75 s wall time**, with three worker processes, one Torch thread each, deterministic weather and no training. Phase 3 weights were checksum-verified before constructing cases. All inference was CPU-based on the RTX 4050 laptop. Small 64² fields and discrete routing favored CPU execution. No GPU speed-up or peak memory measurement is claimed. Summed step time was 207.93 worker-seconds, of which 157.65 covered planning and agent movement. Timers exclude scenario preparation and model loading. The slowest run used 2.80 step-loop seconds. Twelve replays matched reported burned area, line, travel, contacts and both consumables before rendering the maps.

## Integration and reproducibility

The existing simplified API kit remains available. New optional [1.1 schema](../../integration/contracts/contain_v1_1.schema.json) admits simulated origin. Legacy synthetic examples retain contract_version 1.0.0, provisional_synthetic, is_provisional=true and the original field names. Tests validate the original and new fixtures against the response schema extracted from 9037a51 and the compatible extension. No REST, TypeScript runtime or WebSocket server has been added. The adapter exports agent_state, response and explicit ResourceConfig conversion through contract.resources. Returning maps to en_route with a refill task. Repositioning covers staging and withdrawal. Asset protection retains the actual treatment type. Estimates of action-level area saved, attribution confidence, geocoordinates and timestamps remain null when unknown. Progress is 0 or 100. Planned effects have zero modified cells until executed. The local snapshot has additional state for offline playback. Historical output uses the simulated origin.

**Actual recommendation and metrics at step 7** from the synthetic asset case, extracted from the full [compatible response](../../integration/mocks/phase4/firefighting_intervention/contain.json).

~~~json
{
  "recommendations": [
    {
      "recommendation_id": "job-00006",
      "agent_id": "engine-1",
      "agent_type": "engine",
      "action_type": "water",
      "target_cells": [
        [
          33,
          34
        ]
      ],
      "start_step": 7,
      "estimated_cost_water_l": 1000,
      "estimated_cost_retardant_l": 0,
      "estimated_area_saved_km2": null,
      "confidence": null,
      "rationale": "asset"
    }
  ],
  "metrics": {
    "horizon_steps": 7,
    "horizon_hours": 1.1666666666666667,
    "baseline_burned_cells": 1,
    "baseline_burned_area_km2": 0.01,
    "intervention_burned_cells": 1,
    "intervention_burned_area_km2": 0.01,
    "burned_area_avoided_km2": 0.0,
    "burned_area_avoided_pct": 0.0,
    "containment_progress_pct": 0.0,
    "water_utilization_pct": 14.285714285714286,
    "retardant_utilization_pct": 25.0,
    "line_utilization_pct": 7.142857142857143,
    "resource_exhausted": false
  }
}
~~~

**Offline example**

~~~python
from fireline.contain import build, response
from fireline.predictive import Predictor

case = build("assets", Predictor("artifacts/models/phase3_v1"))
sim = case.start("aniso", "rolling", record=True)
base = case.start("aniso", "none")
for _ in range(7):
    sim.step(case.weather[0])
    base.step(case.weather[0])
document = response(sim, base, case.name)
snapshot = sim.playback(3)
checkpoint = sim.checkpoint()
sim.restore(checkpoint)
~~~

Use Python 3.11 with project ML, benchmark and development dependencies. Unpack the existing phase3_v1 archive into artifacts/models if absent. Historical runs require the original 2019 compact pairs and their ledger. The independent retrospective audit requires local BurnMD. Run the following from the repository root in a separate checkout to regenerate the version-specific output files. Timing columns vary. The initial pilot is archived, not overwritten by these commands.

~~~text
python -m pytest -vv
python -m scripts.burnmd_contain
python -m scripts.benchmark_contain
python -m scripts.report_contain
python -m scripts.examples_contain
~~~

See [integration details](../../integration/docs/CONTAIN.md), [manifest](manifest.json), [runs](runs.csv), [summary](summary.csv), [distribution](distribution.csv), [paired contrasts](paired.csv), [source cohorts](cohorts.csv), [BurnMD inventory](burnmd_files.csv), [feature statistics](burnmd.csv), [pilot](pilot/runs.csv) and [benchmark log](benchmark.txt). The generated examples include step 7 plans, final comparisons and execution logs for intervention, limited resources and exhaustion. Differences are recorded in the [changelog](../../integration/docs/CONTRACT_CHANGELOG.md).

## Git history and readiness

Implementation commits from base fda11b8 through the last results commit, before this report's documentation commit.

~~~text
08cd2b8 feat(contain): define resource states and time-constrained terrain routes
7b7e2e0 feat(contain): score threats and solve budgeted dispatch with deterministic fallback
015799d feat(contain): execute causal treatments, resupply, replay and rolling dispatch
ad1457f feat(eval): benchmark matched dispatch and reserve travel for exposed units
f299bab feat(integration): provide offline CONTAIN adapters and verified v1 scenario responses
6fb009f feat(eval): record paired containment trials, bootstrap effects and replay-checked maps
~~~

| Requirement | Status |
|---|---|
| Domain, tick, offline limited resources | Implemented and benchmarked under supplied constraints |
| Five types, movement, jobs, interventions, replenishment and checkpoints | Implemented with scenario assumptions and guarded state transitions |
| Baselines, assignment, constrained optimization, lookahead, uncertainty | Implemented, with deterministic fallback and matched sensitivity analysis |
| Legacy integration | Compatible synthetic envelopes tested. Live simulation origin requires the documented optional extension |
| BurnMD | Retrospective geometry and date review only |
| Validated safety, causal effectiveness, official scoring | Unresolved |
| Frozen assets and locked test | Preserved |

**Phase 5 readiness is conditional.** An isolated evaluator can consume snapshots and run comparisons. Before considering active deployment, validate exposure and escape rules, fire response to applied dose, terrain and air access, real resupply logistics, scenario representativeness and independent forecast utility. Freeze policies and success criteria before any future independent evaluation. No locked evaluation, model retraining, production integration or Phase 5 work was performed.

