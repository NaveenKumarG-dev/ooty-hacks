## Independent assessment of the checkpoint

The practical objective is to identify where a fire may grow, represent the uncertainty and compare autonomous actions under limited resources. The contest material available to the team does not supply a numerical utility function. The study therefore keeps distinct criteria for missed growth, false growth, exposure, resource use, runtime and area. The organizer's original public schedule and the user-supplied extension are distinguished in the references.

**Independent baseline work.** Starting point 19b70e12fd8c853cd9337f128cba38420a9f0313 had 122 passing tests, reproduced in 15.31 s. Checked earlier archives and extracted assets, calibration choices, 70 prior paired comparisons, Oregon estimates, the expanded and hazard heads, a dispatch case and the split digest. The following is the original verification output after the baseline tests.

```text
phase3_v1 17 5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf
phase5_v2 15 031a19294d27e0e76c1c5841c8dacd3d7087f2143ef141502510d52d076a13b8
expanded_fusion 0.24 1.5
available fit       current    expanded      frozen
mean    76.278497   76.278497   78.773491
count  119.000000  119.000000  133.000000 matched incidents [ 0.1349192  -4.54623549  4.79254656]
strict pairs 233 109 fit
frozen      74.343133
expanded    77.469321
dtype: float64 [ 3.12618742 -1.1905016   7.69909205]
70 paired summaries matched
temporal lightgbm 0.2309368000929098 0.060065399170809844
temporal logistic 0.2105333076679119 0.06082257741866464
temporal season 0.1607204945043386 0.06289272369077475
temporal xgboost 0.22931119093124652 0.060049113614972574
geographic lightgbm 0.41948858437977365 0.09451146038020858
geographic logistic 0.4336129470330744 0.09469573172745387
geographic season 0.2732659743497731 0.10103288720501603
geographic xgboost 0.42888720339008396 0.09514073902038139
expanded_fusion 634 178 {'iou': 0.5563117914544825, 'growth': 0.14851231702747122, 'false_growth': 0.328125, 'brier': 0.07955367605961038, 'pixel_ap': 0.47759812153086734}
hazard 634 178 {'iou': 0.5448944590624406, 'growth': 0.1367822315881448, 'false_growth': 0.296875, 'brier': 0.08131314364270133, 'pixel_ap': 0.4364228914036326}
AZ3150111115820230701_0
matched control AZ3150111115820230701_0
```

### What previous results tell us

Phases 1 and 1.1 established a usable common grid and split. Missing observations, mixed sensor support and a sample conditioned on detected fire remain fundamental constraints. A fire archive lacks the denominator for population ignition rates. Phase 2 and 2.1 corrected numerical propagation, travel through cells, barriers and time evolution. Numerical consistency alone cannot resolve latent moisture, spotting, response activity or perimeter observations between overpasses.

The Phase 3 values below use the same 178-incident wildfire registry. Future-weather replays are excluded. The reported Brier for a deterministic mask is a squared discrepancy, with no calibration interpretation. Gated denotes the stable guided forecast. Roth denotes the grouped surface-spread comparator.

| model       |     iou |   growth |   false_growth |     mae |   direction |   pixel_ap |   brier |   n_direction |
|:------------|--------:|---------:|---------------:|--------:|------------:|-----------:|--------:|--------------:|
| aniso       | 0.49553 |  0.21350 |        0.93750 | 2.77285 |    78.77349 |    0.26255 | 0.12608 |           133 |
| direct_net  | 0.45153 |  0.22204 |        0.95312 | 3.07841 |    72.41954 |    0.48491 | 0.07900 |           138 |
| direct_tree | 0.46977 |  0.19525 |        0.89714 | 3.68448 |    80.17290 |    0.44279 | 0.08019 |           122 |
| gated       | 0.48500 |  0.17995 |        0.54427 | 2.97699 |    77.71969 |    0.41824 | 0.07952 |           129 |
| gated_ca    | 0.52757 |  0.18648 |        0.51693 | 2.69442 |    80.09678 |    0.24468 | 0.11784 |           126 |
| guided_net  | 0.42264 |  0.20533 |        0.96875 | 3.14408 |    80.13532 |    0.41824 | 0.07952 |           140 |
| guided_tree | 0.45754 |  0.20468 |        0.94141 | 3.82595 |    74.30046 |    0.45727 | 0.07967 |           128 |
| iso         | 0.52436 |  0.21017 |        0.82812 | 2.61476 |    83.12938 |    0.26630 | 0.11690 |            87 |
| persistence | 0.58102 |  0.00000 |        0.00000 | 3.06105 |     —       |    0.12643 | 0.09815 |             0 |
| roth        | 0.50099 |  0.16124 |        0.71224 | 3.32206 |    77.30031 |    0.22152 | 0.13531 |           127 |

Persistence can achieve cumulative IoU of 0.581 while capturing zero growth. Unrestricted neural and physical models nearly always predict spread. The original gated anisotropic alternative deserves attention because it improves area error and cumulative overlap. Its growth difference against the stable model was +0.00654 [−0.00799, +0.02031] while Brier worsened by 0.03832 and AP fell by 0.174. A single hard shape cannot supply the same graded forecast. Retain the stable probabilistic primary.

Phase 4 introduced routing, simulated services, active protections and withdrawals. Phases 5 and 5.1 exposed strong dependence on shortlist width, a difficult containment endpoint, and conflicting costs when changing the planner. The expansion by 71 usable fires from 2014 changed growth by −0.010 [−0.030, +0.010] against matched current-year BCE. That small extension cannot settle the value of diversity. Expanded anisotropic rate scaling at 0.65 cost about 0.033 growth IoU. Matching direction only where both methods have sufficient shift changes the apparent ranking. Strictly paired error increased by 3.13° [−1.19°, +7.70°] across 109 incidents. No directional win is established.

The previous second-issue and weather pilot results below concern different questions and denominators. History incorporates an observed later footprint. The 10-case GFS trial offers little support for a weather download here. Diagnostic forcing uses observation information unavailable at first issue. Dashes indicate undefined quantities.

| study   |   h | model       |   n |     iou |   growth |   false_growth |   recall |     mae |   brier |
|:--------|----:|:------------|----:|--------:|---------:|---------------:|---------:|--------:|--------:|
| later   |   0 | history     | 161 | 0.66789 |  0.20019 |        0.76923 |  0.93020 | 1.67469 | 0.05325 |
| later   |   0 | single      | 161 | 0.64775 |  0.21540 |        0.90256 |  0.96866 | 1.65671 | 0.05441 |
| weather |  12 | diagnostic  |  10 | 0.49008 |  0.05400 |        —       |  0.50000 | 3.32100 | 0.09322 |
| weather |  12 | gfs         |  10 | 0.49093 |  0.05346 |        —       |  0.50000 | 3.30300 | 0.09345 |
| weather |  12 | persistence |  10 | 0.49016 |  0.05644 |        —       |  0.50000 | 3.33900 | 0.09345 |

**Diagnosis.** The bulk of cumulative overlap can be earned by retaining the known seed. The gate identifies the decision to grow, while the spatial head determines location and extent. A good pixel ordering can coexist with false expansions, excessive area or a closed gate. Uncertain front geometry, quantized 300 m target changes, coarse observation timing and unobserved interventions limit the usefulness of new losses alone. Prior postprocessing, extra training rows, rate scaling and passive follow-up all show diminishing returns. These comparisons motivate the next experiments without proving which unmeasured variable causes individual errors.

### Physics decision and mathematical checks

Use the 16-neighbor continuous travel-time solver and 10-minute updates, retaining partial edge progress through changing conditions. Direction combines downwind and upslope vectors. In the empirical anisotropic configuration let m be the magnitude of 0.08 times the wind velocity vector plus 2 tan²(slope) times the upslope unit vector, omitting undefined aspect. Before treatment and fuel masking, the head rate in m/s is min(3, 0.005 exp(−0.04 M₁ + min(m,4))) and eccentricity is 0.85 tanh(0.6 m). M₁ is one-hour dead fuel moisture in percentage points, including local water bonus when present. A line obstructs spread, retardant damps the rate, and active sources have a 120-minute lifetime. The optional random term is off.

The [Rothermel surface-fire model](https://research.fs.usda.gov/treesearch/32533) motivates a separate fuel and environment comparator. The empirical rule above is a calibrated simulation assumption. The grouped implementation uses a simplified surface-fuel treatment and canopy adjustment. Neither provides validated crown fire, ember transport, atmospheric feedback or field suppression efficacy. Keep isotropic rate 0.004, grouped scale 0.2, wind adjustment 0.7 and grass and woody multipliers 0.25 and 2. Wavefront tests cover slowness, crossed wind and slope, persistence of edges, lines, suppression decay and weather updates. Avoid adding free coefficients when a direction gain disappears on matched support.
