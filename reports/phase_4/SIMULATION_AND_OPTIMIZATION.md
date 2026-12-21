# CONTAIN | Simulation And Optimization

[Parent review](PHASE_4_CONSOLIDATED_REPORT.md)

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
