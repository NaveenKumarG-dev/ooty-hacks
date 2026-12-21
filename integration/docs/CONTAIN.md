# Using the offline CONTAIN library

This is a research simulator. Keep the existing HTTP and UI code under the respective teams' control. No server, network dependency or autonomous command channel is required.

~~~python
import json
from fireline.contain import build, response, agent_state, compare
from fireline.predictive import Predictor

case = build("assets", Predictor("artifacts/models/phase3_v1"))
sim = case.start("aniso", "rolling", record=True)
reference = case.start("aniso", "none")
for i in range(7):
    wx = case.weather[0]
    sim.step(wx)
    reference.step(wx)
doc = response(sim, reference, case.name)
body = json.dumps(doc, allow_nan=False)
at_step_two = sim.playback(2)
checkpoint = sim.checkpoint()
sim.step(wx)
sim.restore(checkpoint)
agents = [agent_state(unit) for unit in sim.units.values()]
summary = sim.metrics()
comparison = compare(case, "grouped", ["greedy", "rolling"])
~~~

Extract [the existing model archive](../../releases/phase3_v1.zip) into `artifacts/models` for offline inference. Pass None instead of the predictor for physics-only fallback. A new organizer adapter may supply a 64×64 SimulationScenario, a WeatherState per step, a Terrain with boolean masks, an optional Prediction and an optional 0–100 susceptibility field directly to Simulation. Pass a fresh WildfireSimEnv with the intended engine. Use projected grid-relative FROM bearings. Hold weather fixed between updates.

## Input and execution

- Use fireline.contain.contract.resources(config, bases) with explicit v1 totals and a mapping from type to starting coordinates, or supply Agent(id, kind, base, spec) objects with the five v1 type names. Use dataclasses.replace on SPECS entries for speed, steepness, dose, strength, work, refill and cooldown. Each unit starts loaded. Depot reserves are extra stock keyed by control_line, water and retardant. When adapting ResourceConfig, respect each maximum count and subtract onboard amounts from scenario totals before setting reserves. Reject negative remainders. No actual inventory is inferred from BurnMD.
- Settings controls interval, horizon, lookahead, budget, emergency withdrawal allowance and solver timeout. Use `sim.request("engine-1", "water", (32, 34), wx)` on an idle eligible unit before the next tick. Other requests include control_line, retardant, refill at the base and reposition. A rejected request raises ValueError. Manual requests are single-cell jobs at the configured dose. Decompose larger interventions into separate feasible jobs. Direct instantaneous intervention or burnout is unsupported. Call `sim.unavailable(id)` for an outage.
- Inspect sim.units, sim.jobs and sim.events for current position, requests and executed treatments. Each job stores travel ticks, work, deadline, priority and reserved quantity. Route movement and field service use different ticks. Returning is en_route with a refill task on the wire. Working toward a high-weight asset retains the underlying action type and an asset rationale. Patrol is not an extra suppression mode.
- sim.snapshot() and sim.playback(index) are JSON-compatible local diagnostics with row-major fire state and internal fields, independent of wire envelopes. Playback requires record=True. Checkpoints are trusted in-memory objects for the same episode. Use matched engine, seed, initial scenario, external controls, weather sequence and step count for the baseline. Caller must ensure identical forcing.

## Wire compatibility

[Original response definition from Git 9037a51](../../tests/contracts/contain_v1.json) constrains origin to provisional_synthetic. Pass legacy_synthetic=True only for synthetic scenarios. Use the default simulated origin and version 1.1.0 for other simulation outputs. No historical event is claimed. WGS84 positions, route layers, timestamps, confidence and per-task attribution remain null where unavailable. Unverified operational assumptions keep is_provisional true. No ignition output is added.

- [Examples](../mocks/phase4/) include contain.json at step 7, final.json at step 72 and executed.json for actual treatments. The resource exhaustion example reaches its exhausted state in final.json. Recreate with `python -m scripts.examples_contain`.
- recommendations and interventions_planned include pending treatment work only. cells_modified stays zero until execution. Projection times are estimates. See executed.json for realized step and strength. Water adds moisture percentage points, retardant uses fractional damping, and line uses a permanent binary block.
- Metrics compare cumulative areas at the same tick. Progress is binary, reaching 100 only on the confirmed simulation endpoint. Resource use divides cumulative spending by total initial stock. Exhausted means at least one unit is marked exhausted. Partial feasibility can reflect earlier failed bids. FIRE_CONTACT removes an overtaken unit. Inspect the full local metrics for refused tasks and fallback counts.
- No production REST route or WS implementation is included. The attached schema covers ContainOptimizationResponse, leaving other contracts unchanged.


