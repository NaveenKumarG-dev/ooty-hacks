# CONTAIN | Scenarios And Burnmd

[Parent review](PHASE_4_CONSOLIDATED_REPORT.md)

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
