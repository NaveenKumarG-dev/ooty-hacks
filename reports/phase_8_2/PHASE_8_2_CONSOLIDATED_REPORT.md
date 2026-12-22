# Phase 8.2 — Heterogeneous Containment Research Pilot

## Executive summary

Phase 8.2 adds a Gymnasium interface for selecting among the existing constrained CONTAIN planner modes, lifecycle event traces, and a bounded synthetic Maskable PPO pilot. It does not add resource types or change production planner defaults, containment semantics, API payloads, or frozen models. Existing finite-stock, compatibility, route, timing, budget and intervention rules remain in the simulator.

The pilot ran one 1,024-step CPU training run for each of two forecast conditions, followed by matched evaluation on seven predefined synthetic scenarios. It is an engineering feasibility exercise, not an independent incident evaluation. Neither learned policy demonstrated an advantage over the existing rolling planner in the measured aggregate results; the models are not eligible for promotion.

## Scope and reproducibility

| Item | Recorded value |
|---|---|
| Python | 3.11.9, explicitly invoked from the requested Python 3.11 installation |
| Simulation engine / horizon | Existing anisotropic CONTAIN engine; 72 ticks per episode |
| Training | Maskable PPO, CPU, seed 2026, 1,024 environment decisions per condition |
| Training cases | `slow`, `wind`, `veer`, `clusters`, `limited`, `exhaustion`, `assets` |
| Validation cases | `inaccessible`, `breach`, `boundary`, `outage`, `infeasible`, `pocket`, `corridor` |
| Conditions | No REACT prediction; frozen `phase3_v1` issue-time REACT prediction |
| Evaluation panel | 2 conditions × 7 validation scenarios × 7 policies = 98 episodes |
| Trace output | 11,961 structured lifecycle events |
| Evaluation status | Synthetic development pilot; one seed; no independent/held-out claim |

The scenario labels are disjoint between training and validation and are verified against the repository's synthetic scenario registry. The 2024 holdout and Phase 8.1 D20 cohort were not opened or used for training, selection, or tuning. Frozen archive hashes were checked by `scripts/p82_verify.py`.

## Environment and safeguards

`ContainmentPlannerEnv` has a 50-float current-state observation and four high-level actions: `physics_only`, `greedy`, `rolling`, and `nearest`. It advances the existing simulator by one replanning interval. The existing planner continues to own route feasibility, unit compatibility, budgets, inventories, deadline/arrival checks, and intervention execution. When every unit is unavailable, the deterministic physics-only action is the only unmasked action; invalid actions also fall back to that mode.

The observation includes current fire/front/growth summaries, boundary state, aggregate unit state and payload, finite depot reserves and budget, current ETA/threat summaries, available issue-time forecast summaries, current weather, and per-category availability/payload/location summaries. It does not expose a future fire mask or the later weather schedule. Missing temperature data is paired with an availability bit. The pilot reward is `-new_cells / valid_cells - 2 * new_simulated_fire_contacts - 0.01 * invalid_action_fallback`; this reward is experimental and not established as an operational objective.

`Simulation.trace` records dispatch, planning cycle, route replanning, movement, service start, completion/abort reason, outage, fire contact, and strict containment. It is separate from the legacy intervention event list and is included in checkpoint/restore. No API response schema was extended.

The existing five resource categories and `SPECS` remain engineering/simulation assumptions rather than verified field capabilities. The pilot did not add drones, finite queues, transfer/tender operations, real roads, aircraft turnaround, airspace restrictions, or real-world effectiveness coefficients. See [RESOURCE_MODEL_AND_PROVENANCE.md](./RESOURCE_MODEL_AND_PROVENANCE.md).

## Pilot results

Mean burned area in km² over seven synthetic validation scenarios; avoided area is relative to that condition's matched no-intervention baseline.

| Forecast condition | Policy | Burned km² | Avoided km² | Strict containments |
|---|---|---:|---:|---:|
| No REACT | No intervention | 0.5214 | 0.0000 | 0/7 |
| No REACT | Physics only | 0.3843 | 0.1371 | 0/7 |
| No REACT | Greedy | 0.3657 | 0.1557 | 0/7 |
| No REACT | Rolling MILP | 0.3586 | 0.1629 | 0/7 |
| No REACT | Nearest | 0.4343 | 0.0871 | 0/7 |
| No REACT | Random feasible | 0.3871 | 0.1343 | 0/7 |
| No REACT | RL-assisted | 0.3586 | 0.1629 | 0/7 |
| With REACT | No intervention | 0.5214 | 0.0000 | 0/7 |
| With REACT | Physics only | 0.3843 | 0.1371 | 0/7 |
| With REACT | Greedy | 0.3643 | 0.1571 | 0/7 |
| With REACT | Rolling MILP | 0.3643 | 0.1571 | 0/7 |
| With REACT | Nearest | 0.4171 | 0.1043 | 0/7 |
| With REACT | Random feasible | 0.3857 | 0.1357 | 0/7 |
| With REACT | RL-assisted | 0.3643 | 0.1571 | 0/7 |

All policies had zero strict containments in this small pilot. Each condition had one boundary escape among seven episodes (mean escape indicator 1/7); the learned policy's mean simulated contact count was 0/7 without REACT and 1/7 with REACT. These outcomes do not establish containment probability, statistical significance, superiority, or generalization. No confidence interval is reported because seven hand-designed synthetic cases are not a defensible independent sample.

The per-condition training runs each observed all 1,024 requested decisions. The no-REACT run took 27.63 seconds (37.06 decisions/s); the with-REACT run took 21.96 seconds (46.63 decisions/s). Mean model inference latency was 0.78 ms/decision without REACT and 0.88 ms/decision with REACT. These timings are machine- and pilot-specific.

On these measured means, RL-assisted results matched the corresponding rolling-planner means; they did not exceed the established planner. Differences between REACT conditions are small and inconsistent across policies. The no-intervention trajectories matched exactly across conditions, as expected because forecast inputs do not alter fire physics in the no-intervention baseline.

## Verification

Focused checks passed: 34 tests across the new environment, CONTAIN, and REACT physics tests. The full repository suite also passed (225 tests). The Gymnasium checker previously confirmed the observation shape and environment contract. The independent verifier checks frozen archive hashes, synthetic train/validation separation, matched panel size and policy labels, area-avoidance arithmetic, independently recounted no-intervention burned area, event trace structure, saved model hashes and deterministic action replay, plus resource conservation and reward arithmetic on a synthetic episode.

Run the pilot and verifier with the requested interpreter:

```powershell
$env:PYTHONPATH = "."
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" scripts\p82_rl_pilot.py --steps 1024 --seed 2026 --output reports\phase_8_2\pilot
& "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe" scripts\p82_verify.py
```

Outputs are in `reports/phase_8_2/pilot/`: `configuration.json`, model archives, monitor logs, `learning_curves.png`, `matched_scenarios.csv`, `event_traces.jsonl`, `results.json`, and `independent_verification.json`.

## Status and next evidence required

This work delivers opt-in research scaffolding and one completed pilot, not all requested Phase 8.2 research. A multi-seed/full-factorial study, robustness and ablation runs, independent evaluator review, and calibration against suitably governed operational evidence remain uncompleted. Resource provenance and effectiveness need separate verification. The results are not a basis for model promotion, planner-default changes, or operational use. The strict containment definition and production interfaces remain unchanged.

Literature references, verified metadata, access limitations, and restrained implementation implications are documented in [LITERATURE_EVIDENCE.md](./LITERATURE_EVIDENCE.md).
