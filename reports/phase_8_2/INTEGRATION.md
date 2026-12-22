# Phase 8.2 Experimental Integration Note

## Status

The learning environment is opt-in and not connected to FastAPI, WebSockets, frontend messages, session restoration APIs, or the production planner default. Existing v1/v1.1 contracts and the default rolling planner remain unchanged.

The optional package set is isolated in the `rl` extra. Install it only for research:

```powershell
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" -m pip install "gymnasium>=1.0,<1.3" "stable-baselines3>=2.7,<2.8" "sb3-contrib>=2.7,<2.8"
$env:PYTHONPATH = "."
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" scripts\p82_rl_pilot.py --steps 1024 --seed 2026 --output reports\phase_8_2\pilot
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" scripts\p82_verify.py
```

The extra is bounded below Stable-Baselines3 2.8 because the later dependency set requests PyTorch 2.8 or newer, which would replace the installed CUDA PyTorch 2.5.1 stack. The selected 2.7.x packages accept PyTorch 2.5.1.

## Environment contract

`ContainmentPlannerEnv` wraps a fresh existing `Case`/`Simulation`; it does not implement a separate fire transition. `reset(seed=..., options={"case_index": ...})` makes scenario selection reproducible. Each `step(action)` selects one high-level mode and advances at most one existing replanning interval. The engine can terminate only on the existing strict containment result or truncate at the configured horizon.

The 50-value observation consists of normalized current burn/front and recent growth summaries; boundary state; aggregate unit states and inventories; depot reserves and dispatch budget; current ETA/threat summaries; issue-time REACT/PREVENT summaries when supplied; current weather summary; and per-resource-category availability, payload and normalized grid location. It does not expose a future fire mask or future weather schedule. Missing optional temperature is represented by a neutral value plus a separate availability bit.

| Action index | Existing planner mode |
|---:|---|
| 0 | `physics_only` |
| 1 | `greedy` |
| 2 | `rolling` |
| 3 | `nearest` |

These are strategic mode choices, not direct agent-to-pixel assignments. The existing constrained planner remains responsible for task compatibility, routing, deadline/arrival checks, finite inventory, dispatch budget, movement validation and intervention execution. When there are no units or every unit is out of service, only the deterministic `physics_only` fallback is unmasked. Every action is checked independently; invalid or masked actions fall back to `physics_only`.

The frozen pilot reward is `-new_cells / valid_cells - 2 * new_fire_contacts - 0.01 * invalid_action_fallback`. It includes no per-task bonus and does not replace hard simulator constraints. Resource-use efficiency, asset weighting, intervention efficacy uncertainty and reward-hacking under broader action spaces are not acceptance-tested by this pilot.

`checkpoint()`/`restore()` preserve simulation and RNG state. `Simulation.trace` records planner/task/movement/intervention lifecycle events separately from the legacy intervention event list and is included in simulation checkpoints. No new fields are added to application JSON responses.

## Compatibility and limitations

- The evaluation scenario manifest is synthetic-only; it is not a training/evaluation split of historical incidents.
- The `with_react` condition uses a frozen issue-time prediction generated from each synthetic initial state. It is not refreshed after interventions; any later reuse is subject to distribution shift.
- Current aircraft, crew, engine, dozer, depot and intervention values remain simulation assumptions. The pilot neither validates nor changes them.
- No production promotion, operational use, cross-geographic generalization, or real-world containment probability is implied.
