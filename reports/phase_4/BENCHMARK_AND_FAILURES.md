# CONTAIN | Benchmark And Failures

[Parent review](PHASE_4_CONSOLIDATED_REPORT.md)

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
