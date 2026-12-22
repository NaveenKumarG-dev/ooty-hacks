# Phase 8.2 Resource Model and Provenance

## Existing implementation retained

The Phase 8.2 branch extends the existing CONTAIN simulator rather than creating duplicate resource classes. The current model in `fireline/contain/units.py` already represents hand crews, dozers, engines, helicopters and fixed-wing airtankers with per-unit IDs, capability profiles, starting cells, payload, operational state, task state and finite stock. `fireline/contain/navigation.py` distinguishes ground traversal from aerial traversal and applies terrain, slope, water, blocked-cell and road constraints. `fireline/contain/simulation.py` enforces task time, shared finite depot stock, per-unit capacity, travel/work/refill/cooldown time, finite dispatch budgets, interventions, withdrawal and inventory conservation.

The current default research fleet is one of each type where the synthetic scenario permits it. Scenario fixtures can deliberately reduce the fleet, create outages, or make terrain inaccessible. This is a simulation configuration, not an observed historical deployment.

## Parameter provenance

| Parameter group | Current source | Phase 8.2 treatment |
|---|---|---|
| Resource categories and capability schema | Existing FIRELINE engineering model | Retained; no additional type duplicates existing support. |
| Speed, capacity, dose, service, cooldown, slope limit and intervention strength | Existing `SPECS` constants and selected synthetic scenario configuration | Treated as unvalidated engineering approximations, not official fleet specifications or measured effectiveness. No universal capacity was inferred from NWCG typing. |
| Per-unit identity, base, current location, stock, task, state and accumulated usage | Existing `Agent` and `Task` runtime state | Retained and exposed to the research environment as compact category summaries and normalized grid locations. |
| Ground route cost and accessibility | Existing terrain-aware route planner | Retained; no route model is claimed to represent real road networks or operational aviation procedures. |
| Aerial movement | Existing aerial grid movement | Retained as a coarse simulator abstraction. It does not model airspace, aircraft performance, drop runs, reload-base choice, dispatch approval or weather-specific aviation restrictions. |
| Water, retardant and line intervention effects | Existing Phase 2.1 intervention engine and `apply_intervention` contract | No strength or duration was increased. Effects remain simulator parameters, not empirical suppression rates. |
| Replenishment | Existing finite depot reserve, loading at each unit's own base, travel and service delay | Retained. There is no queue, finite service bay, separate water tender, water transfer, or modeled supply network. This is a known abstraction, not instantaneous/infinite supply. |
| Fireline construction and crew/dozer work | Existing one-cell intervention and finite work time | Retained. A cell-equivalent is not a verified contiguous line or a field production rate. |
| Reconnaissance drones | Not represented by the current uncertainty/observation model | Not implemented: without a sensor action that changes uncertainty, this would be cosmetic. |

## Conservation and traceability

The existing per-step inventory invariant continues to check that each action category's initial depot-plus-loaded stock equals the remaining depot balance, onboard stock, cumulative consumption and any in-flight refill reservation. New `Simulation.trace` entries record task dispatch (including route and reserved quantity), per-tick movement, service start, completion, abort reason, route replanning, simulated fire contact, unit outage, planning cycles and strict-containment confirmation. The trace is checkpointed/restored with the simulation and does not change the existing intervention event payload or application response schema.

## Resource safety boundary

Resource capabilities are not effectiveness. No real-time fire operations, human safety, aviation decisions, evacuation, dispatch authority, or operational suitability is validated by these model values. The simulation remains a research prototype for controlled counterfactual experiments.
