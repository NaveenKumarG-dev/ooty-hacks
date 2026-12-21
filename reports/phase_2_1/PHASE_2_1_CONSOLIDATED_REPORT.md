# FIRELINE • Phase 2.1 consolidated report

**21 December 2026 • Independent REACT audit • Windows CPU • 2024 held out**

## Decision

Use **recalibrated anisotropic CA** as the default growth baseline for the offline prototype and **grouped Rothermel** for fuel-sensitive intervention experiments. Keep isotropic CA as the low-cost benchmark. Anisotropic CA leads by only 0.0044 growth IoU over isotropic CA, with a paired 95% interval spanning zero. Isotropic CA has the lowest validation area MAE among the calibrated candidates. Persistence retains the best cumulative overlap, while predicting no growth.

Compared with the Phase 2 canopy engine, grouped Rothermel improves final IoU from 0.417 to 0.448 and growth IoU from 0.156 to 0.209. Area MAE falls from 5.35 to 3.94 km². Part of this gain comes from correcting the weather clock. Against the old engine given hourly weather, growth remains better but the direction and area improvements are uncertain. On 31 cases without growth, grouped Rothermel still expands 29 fires.

**Phase 3 verdict — conditional research readiness.** The corrected graph solver, causal hindcast loader, reproducible development benchmark and intervention interface are suitable for subsequent research. Operational release is blocked by false growth, direction errors, clipped domains, uncertain forcing and unvalidated suppression effects. Before a predictive phase, define an issue-time weather product and an independent evaluation plan, and handle separated initial clusters without reusing future boundaries. No predictive AI, agents, optimization, server or frontend work was started.

| Severity | Evidence | Resolution |
|---|---|---|
| Critical | All original wildfire validation ticks selected a later hour | Typed timestamp comparisons and hourly replay control |
| Critical | Fractional travel transferred between edges, with one-cell wall tunnelling | Per-edge progress, one heap, conservative segment checks |
| Critical | California band 1 missed both clusters | Causal pixel fallback for regenerated tiles, unchanged primary benchmark |
| High | Incorrect category and size weights, merged curing, WAF scaled twice | Six-class heat balance and single WAF scaling |
| High | Terrain masking could erase history, consumed cells could launch, restored treatments lost effect | Cumulative arrival separate from eligibility, lifetime and treatment state |
| High | Incomplete mutable cache key and late test-set guard | Content keys and pre-open development filters |
| Medium | Effective wind limit applied to wind alone, projected rotation missing | Optional resultant cap and tile-center rotation sensitivity |
| Rejected | Reverse endpoint cancellation, wrong ellipse units, GR table mismatch and fuel-caused California disappearance | Both directions, published example, table review and first-band geometry checked |

![Validation comparison](comparison.png)

## Experimental protocol and calibration

The repository started at `3e8d973` on main. The audit covered Phase 1 and 1.1 reports and schemas, compact storage, masks, v2 split logic, weather resampling, Phase 2 code, both runners, tests, retained artifacts and history. The [organizer site](https://ootyhacks.hackhere.in/) identifies The Fireline and describes on-site disclosure. The [public portal](https://ootyhacks.hackhere.in/final) did not expose a full rubric. This review uses the supplied 24 December extension and repository contract of 64×64 cells at 100 m, 40.96 km² and a 10 min external tick. Official scoring, unseen fields and other unpublished conditions are unverified.

**Integrity.** Selection used only 174 wildfire incidents from 2019. Evaluation used 178 wildfire and 85 prescribed incidents from 2023, with no prescribed refitting. Assignment metadata was read to filter the chronological CONUS partition. Only development payloads were opened. The original script’s guard checked year after loading arrays. Replay validates year and path before calling the archived loader. The revised path guard checks standard development filenames before opening sidecars, then verifies identity before arrays. The 437-row development ledger records both SHA-256 hashes, splits and timing checks. This inventory supports reproduction. No independent OS file-access log was available. No locked raw or compact 2024 example was requested, plotted or evaluated. No split was edited. The 2019 real adapter fixture with wind omitted replaces the old 2024 integration test. Synthetic calendar labels in schema and partition tests are inert.

**Matched design.** Archive the original code into a separate ignored directory. Reuse its reported selected parameters and replay all main models, four ablations and prescribed transfer. For the five archived per-incident models all 890 rows agreed exactly across 11 available scientific fields, including missingness. The old 18-point training sweep was superseded by the revised train-only grid. The old weather bug invalidates physical interpretations of that sweep. The replay includes 2,824 runs with additional hourly controls. The revised evaluation includes 3,273 runs.

- `original_*` uses the archived clock for exact replication. `hourly_*` uses the same archived code and forces nanosecond weather timestamps. Compare `hourly_canopy_waf` to `same_input` for identical hourly arrays, bearings, initial states, targets and horizons. The latter uses revised physics and solver, canopy enabled, ROS 0.2, WAF scale 0.7 and the optional limit. `fixed` adds the projected rotation. `no_canopy_fixed` removes the canopy proxy. `raw` uses unscaled revised physics without the optional limit. `iso_fixed` and `aniso_fixed` carry over the original CA parameters.
- Only band 1 initializes the simulator. Latest hourly weather at or before simulation time is used with zero-order hold. The original imputation defaults are retained for invalid weather (calm, dead moistures 10/12/14%, live 100%). The static elevation/slope mask controls domain eligibility. Target-specific fire validity is used only for scoring. The first four native 12 h observations after issue, or fewer if the sequence ends earlier, give 622 wildfire and 285 prescribed targets. The final wildfire distribution is 17/14/11/136 cases at 12/24/36/48 h. Retain initial positives on conflict. Preserve identical legacy windows in the primary comparison. No synthetic 10-minute historical labels.
- Fit by J = ½ mean final IoU + ½ mean growth IoU on cases with observed growth. Deterministic 3-fold assignment uses the integer SHA-256 of the event ID modulo 3 (58/53/63 incidents). For each family select the maximum J on the other two folds. Pool held-out scores, then reselect each family’s parameters on all 174. The grouped family must exceed global out-of-fold J by 0.005 to warrant its additional contrast. This is a design choice, without external preregistration. The previous report already exposed 2023 outcomes. Validation is development evidence.
- 53 configurations × 174 = 9,222 incident runs. Isotropic speeds 0.0005/0.001/0.0015/0.002/0.003/0.004/0.005 m/s. Empirical anisotropic base 0.001/0.002/0.003/0.005/0.01 m/s × wind 0.04/0.08, slope 2 and moisture 0.04. Its head speed is base × exp(−0.04 M1%) × exp(min(4, vector magnitude)), with eccentricity 0.85 tanh(0.6 magnitude). Rothermel ROS scales 0.025/0.05/0.1/0.2/0.4/0.8 × WAF 0.35/0.7/1.0 with canopy. Test uniform versus one fixed contrast of GR ×0.25 and SH/TU/TL ×2, leaving GS/SB unchanged. This is a hypothesis about discontinuous grass cover and slow woody spread at 100 m. The factors are empirical. No independent shrub multiplier was fit.
- Coalesce constant forcing during calibration only, 720 min for isotropic and 60 min for hourly fields. Reuse unscaled Rothermel fields before clipping at 3 m/s. In 44 deterministic cross-checks (every 17th sorted incident × four selected configurations), final predicted area agreed to the cell and IoU to 10⁻¹² with conventional 10-minute runs. Full validation uses 10-minute steps.

| Family | Held-out final | Held-out growth | Held-out MAE km² | Held-out J | Full train choice | Full train J |
|---|---:|---:|---:|---:|---|---:|
| Isotropic | .447 | .194 | 3.19 | .3203 | .004 m/s | .3287 |
| Anisotropic | .444 | .208 | 3.16 | .3257 | .005 m/s, .08 | .3340 |
| Uniform | .470 | .146 | 3.38 | .3083 | .20, .35 | .3209 |
| Grouped | .441 | .189 | 4.41 | .3150 | .20, .70 | .3203 |

The .0067 held-out improvement narrowly passes the complexity rule. The global WAF optimum remains on the new lower boundary. The grouped model has higher training area error and a slightly lower full-training J. Neither WAF nor the spread scales should be read as identified physiological parameters.

## Scientific benchmarks

Means give each incident equal weight. Final IoU = TP/(TP+FP+FN), Dice = 2TP/(2TP+FP+FN), precision = TP/(TP+FP), recall = TP/(TP+FN). Both empty scores one. A one-sided empty prediction scores zero. Growth removes the initial fire from each footprint, then selects incidents with observed additions. The observation validity mask applies to both sides. Area bias is predicted minus observed cells times 0.01 km². MAE averages absolute differences. Signed errors can cancel. Tables give total-footprint scores unless marked growth.

### Wildfire validation • 178 incidents, 147 with observed growth

The first table includes the original models, time controls, revised fixed settings, train-selected candidates and revised ablations. J uses the same two terms as calibration. The last four controls and grid_wind change only the selected grouped model. The optional limit is on in fixed settings and off in the calibrated candidates.

| Engine | IoU | Growth | Dice | Prec | Recall | MAE km² | Bias km² | J |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| original_persistence | 0.497 | 0.000 | 0.591 | 0.994 | 0.497 | 4.130 | -4.130 | 0.248 |
| original_isotropic_ca | 0.356 | 0.226 | 0.491 | 0.424 | 0.820 | 6.071 | 4.846 | 0.291 |
| original_anisotropic_ca | 0.281 | 0.191 | 0.402 | 0.308 | 0.907 | 14.982 | 14.579 | 0.236 |
| original_rothermel_uncal | 0.294 | 0.185 | 0.415 | 0.361 | 0.865 | 16.470 | 15.447 | 0.239 |
| original_rothermel_cal | 0.404 | 0.156 | 0.534 | 0.656 | 0.663 | 6.084 | 1.950 | 0.280 |
| original_canopy_waf | 0.417 | 0.156 | 0.547 | 0.677 | 0.652 | 5.348 | 1.083 | 0.287 |
| original_no_slope | 0.403 | 0.123 | 0.527 | 0.691 | 0.635 | 6.248 | 1.508 | 0.263 |
| original_no_wind | 0.461 | 0.134 | 0.585 | 0.778 | 0.596 | 3.374 | -2.163 | 0.298 |
| original_no_wind_limit | 0.404 | 0.156 | 0.534 | 0.655 | 0.663 | 6.090 | 1.963 | 0.280 |
| hourly_anisotropic_ca | 0.277 | 0.187 | 0.397 | 0.298 | 0.910 | 15.001 | 14.737 | 0.232 |
| hourly_rothermel_uncal | 0.283 | 0.200 | 0.404 | 0.313 | 0.904 | 17.275 | 16.863 | 0.241 |
| hourly_rothermel_cal | 0.411 | 0.173 | 0.539 | 0.645 | 0.671 | 5.397 | 1.586 | 0.292 |
| hourly_canopy_waf | 0.425 | 0.175 | 0.554 | 0.673 | 0.653 | 4.601 | 0.434 | 0.300 |
| same_input | 0.419 | 0.192 | 0.551 | 0.638 | 0.678 | 4.759 | 1.156 | 0.305 |
| fixed | 0.420 | 0.192 | 0.552 | 0.639 | 0.679 | 4.753 | 1.152 | 0.306 |
| no_canopy_fixed | 0.417 | 0.190 | 0.548 | 0.634 | 0.680 | 4.830 | 1.281 | 0.303 |
| iso_fixed | 0.404 | 0.244 | 0.547 | 0.522 | 0.757 | 3.802 | 1.212 | 0.324 |
| aniso_fixed | 0.338 | 0.224 | 0.472 | 0.388 | 0.851 | 7.751 | 7.004 | 0.281 |
| raw | 0.272 | 0.192 | 0.393 | 0.294 | 0.925 | 18.353 | 17.993 | 0.232 |
| persistence | 0.497 | 0.000 | 0.591 | 0.994 | 0.497 | 4.130 | -4.130 | 0.248 |
| iso | 0.432 | 0.243 | 0.574 | 0.590 | 0.720 | 3.327 | -0.212 | 0.338 |
| aniso | 0.430 | 0.248 | 0.572 | 0.574 | 0.735 | 3.433 | 0.291 | 0.339 |
| uniform | 0.446 | 0.179 | 0.576 | 0.702 | 0.642 | 3.719 | -0.759 | 0.312 |
| grouped | 0.448 | 0.209 | 0.585 | 0.663 | 0.684 | 3.941 | -0.188 | 0.328 |
| grid_wind | 0.447 | 0.207 | 0.584 | 0.662 | 0.682 | 3.940 | -0.195 | 0.327 |
| no_wind | 0.488 | 0.168 | 0.613 | 0.765 | 0.639 | 3.602 | -1.715 | 0.328 |
| no_slope | 0.456 | 0.198 | 0.592 | 0.707 | 0.655 | 3.786 | -0.948 | 0.327 |
| no_canopy | 0.448 | 0.207 | 0.585 | 0.663 | 0.682 | 3.952 | -0.187 | 0.328 |
| limit | 0.448 | 0.209 | 0.585 | 0.663 | 0.683 | 3.938 | -0.192 | 0.328 |

### Boundaries, time and efficiency

Chamfer is the average of both directed mean nearest-edge distances. H95 is the larger of the two directed 95th percentiles. Four-connected erosion defines raster edges. Both distances use metres and exclude empty edges, leaving 177 wildfires. The 300 m column gives majority-vote 3×3 tile blocks over 63×63 cells, a proxy with a different origin possible from the native grid. The first-observation growth column conditions on growth by 12 h. Boundary is the fraction of rollouts reaching a tile edge. Timings include simulation and scoring, excluding input preparation. Batch contention and cold compilation affect timings. See also the serial comparison below.

| Engine | Chamfer | H95 | 300 m | 12 h IoU | 12 h growth | Boundary | ms/run | ms/step |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| original_persistence | 421.358 | 1395.338 | 0.496 | 0.697 | 0.000 | 0.067 | 53.176 | 0.208 |
| original_isotropic_ca | 586.833 | 1283.157 | 0.356 | 0.529 | 0.176 | 0.135 | 1087.681 | 4.239 |
| original_anisotropic_ca | 812.560 | 1861.409 | 0.280 | 0.430 | 0.209 | 0.466 | 1345.535 | 5.250 |
| original_rothermel_uncal | 791.328 | 2155.081 | 0.294 | 0.379 | 0.136 | 0.663 | 2443.719 | 9.687 |
| original_rothermel_cal | 485.203 | 1488.254 | 0.406 | 0.581 | 0.080 | 0.258 | 2348.046 | 9.189 |
| original_canopy_waf | 462.020 | 1412.583 | 0.418 | 0.602 | 0.073 | 0.225 | 2408.434 | 9.402 |
| original_no_slope | 496.734 | 1519.433 | 0.403 | 0.582 | 0.064 | 0.258 | 2398.615 | 9.367 |
| original_no_wind | 406.708 | 1272.740 | 0.463 | 0.667 | 0.042 | 0.079 | 2337.432 | 9.095 |
| original_no_wind_limit | 485.899 | 1490.409 | 0.406 | 0.580 | 0.080 | 0.264 | 2402.180 | 9.362 |
| hourly_anisotropic_ca | 825.293 | 1818.352 | 0.277 | 0.431 | 0.220 | 0.404 | 1383.822 | 5.344 |
| hourly_rothermel_uncal | 828.381 | 2209.183 | 0.285 | 0.373 | 0.165 | 0.719 | 2513.446 | 9.844 |
| hourly_rothermel_cal | 467.357 | 1432.359 | 0.412 | 0.590 | 0.081 | 0.230 | 2406.071 | 9.357 |
| hourly_canopy_waf | 442.364 | 1341.562 | 0.424 | 0.610 | 0.073 | 0.185 | 2422.715 | 9.409 |
| same_input | 447.167 | 1348.500 | 0.420 | 0.588 | 0.095 | 0.230 | 250.100 | 1.012 |
| fixed | 446.410 | 1348.642 | 0.420 | 0.588 | 0.095 | 0.230 | 251.511 | 1.019 |
| no_canopy_fixed | 450.547 | 1360.163 | 0.419 | 0.585 | 0.096 | 0.236 | 250.644 | 1.013 |
| iso_fixed | 493.328 | 1194.090 | 0.405 | 0.547 | 0.173 | 0.107 | 67.704 | 0.277 |
| aniso_fixed | 634.580 | 1392.088 | 0.338 | 0.489 | 0.216 | 0.208 | 172.833 | 0.700 |
| raw | 855.323 | 2273.046 | 0.273 | 0.354 | 0.166 | 0.747 | 257.951 | 1.042 |
| persistence | 421.358 | 1395.338 | 0.496 | 0.697 | 0.000 | 0.067 | 38.304 | 0.159 |
| iso | 451.426 | 1194.936 | 0.432 | 0.591 | 0.116 | 0.090 | 76.832 | 0.312 |
| aniso | 455.915 | 1193.816 | 0.429 | 0.578 | 0.136 | 0.101 | 168.794 | 0.681 |
| uniform | 410.611 | 1255.861 | 0.448 | 0.624 | 0.079 | 0.135 | 243.595 | 0.982 |
| grouped | 419.657 | 1270.210 | 0.458 | 0.616 | 0.097 | 0.152 | 248.208 | 1.001 |
| grid_wind | 420.587 | 1272.347 | 0.457 | 0.615 | 0.095 | 0.152 | 240.711 | 0.974 |
| no_wind | 394.063 | 1281.767 | 0.496 | 0.659 | 0.057 | 0.107 | 240.574 | 0.973 |
| no_slope | 411.540 | 1252.415 | 0.468 | 0.632 | 0.075 | 0.135 | 241.223 | 0.973 |
| no_canopy | 419.904 | 1271.215 | 0.458 | 0.615 | 0.094 | 0.152 | 238.865 | 0.967 |
| limit | 419.480 | 1269.798 | 0.458 | 0.616 | 0.097 | 0.146 | 248.725 | 1.010 |

### Growth mechanisms and restraint

The first three columns measure growth on 147 wildfires. A zero-growth prediction receives zero growth precision there. The last three columns use the 31 cases with no observed additions. False growth is the fraction with predicted area above initial area. Growth-only classification columns absent from legacy outputs are left blank. The archived prescribed-burn analysis is kept separate.

| Engine | Growth Dice | Growth prec | Growth recall | Still IoU | Still MAE km² | False growth |
| --- | --- | --- | --- | --- | --- | --- |
| original_isotropic_ca | 0.348 | — | — | 0.240 | 7.095 | 1.000 |
| original_canopy_waf | 0.245 | — | — | 0.507 | 4.736 | 0.903 |
| hourly_canopy_waf | 0.273 | — | — | 0.513 | 3.248 | 0.935 |
| persistence | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| iso | 0.369 | 0.427 | 0.514 | 0.362 | 2.856 | 1.000 |
| aniso | 0.374 | 0.417 | 0.541 | 0.363 | 2.936 | 1.000 |
| raw | 0.296 | 0.214 | 0.874 | 0.159 | 20.309 | 1.000 |
| fixed | 0.299 | 0.458 | 0.425 | 0.476 | 3.774 | 0.935 |
| uniform | 0.280 | 0.484 | 0.344 | 0.569 | 1.946 | 0.935 |
| grouped | 0.325 | 0.467 | 0.423 | 0.515 | 2.204 | 0.935 |
| no_wind | 0.264 | 0.476 | 0.305 | 0.713 | 0.934 | 0.806 |
| no_slope | 0.311 | 0.501 | 0.371 | 0.539 | 1.799 | 0.935 |

The revised grouped model trades higher growth precision (0.467 vs 0.417) for much lower recall (0.423 vs 0.541) than anisotropic CA. Uniform scaling suppresses recall further. Unscaled Rothermel covers most growth but also burns too much surrounding land. Even constant-speed isotropic CA at the old 0.005 m/s drops MAE from 6.07 to 3.80 with corrected numerics and eligibility. Missing suppression alone cannot explain the Phase 2 errors.

### Paired uncertainty and directional eligibility

Each entry is the row’s first model minus the second on identical incidents. Draw 5,000 paired incident bootstrap samples with replacement, seed 2026, percentile bounds 2.5 and 97.5. Final and MAE use 178, growth 147. Direction measures the angle between initial-to-final centroid displacements only when both are at least half a cell and all masks are nonempty. Pairwise intersection sizes differ. Lower distances, MAE and direction errors are preferable. Intervals are exploratory, conditional on fitted parameters, without multiplicity or regional clustering corrections.

| A − B | Δ final | Δ growth | Δ MAE km² | Δ direction ° |
| --- | --- | --- | --- | --- |
| hourly_canopy_waf − original_canopy_waf | +0.008 [-0.011, +0.026] | +0.018 [+0.005, +0.032] | -0.747 [-1.279, -0.235] | -4.701 [-10.756, +1.227] n=95 |
| same_input − hourly_canopy_waf | -0.006 [-0.016, +0.003] | +0.017 [+0.006, +0.027] | +0.158 [-0.132, +0.444] | +0.293 [-3.933, +4.701] n=104 |
| fixed − same_input | +0.001 [-0.000, +0.002] | +0.001 [-0.000, +0.002] | -0.006 [-0.019, +0.006] | -0.089 [-1.127, +0.938] n=117 |
| grouped − fixed | +0.028 [+0.007, +0.049] | +0.016 [-0.003, +0.035] | -0.811 [-1.525, -0.125] | -1.899 [-7.898, +3.848] n=112 |
| grouped − uniform | +0.002 [-0.017, +0.020] | +0.030 [+0.010, +0.048] | +0.223 [-0.255, +0.716] | -1.338 [-8.485, +5.665] n=108 |
| grouped − hourly_canopy_waf | +0.023 [-0.001, +0.045] | +0.034 [+0.011, +0.056] | -0.659 [-1.420, +0.110] | -2.915 [-11.130, +5.411] n=107 |
| grouped − original_canopy_waf | +0.031 [+0.002, +0.058] | +0.053 [+0.028, +0.076] | -1.406 [-2.379, -0.475] | -11.753 [-20.917, -2.758] n=102 |
| grouped − iso | +0.016 [-0.006, +0.038] | -0.035 [-0.053, -0.017] | +0.614 [+0.080, +1.220] | +0.474 [-15.717, +17.796] n=32 |
| grouped − aniso | +0.018 [-0.001, +0.039] | -0.039 [-0.057, -0.023] | +0.509 [+0.008, +1.069] | +1.043 [-4.852, +7.088] n=89 |
| grouped − original_isotropic_ca | +0.092 [+0.064, +0.121] | -0.018 [-0.040, +0.004] | -2.130 [-2.928, -1.300] | +1.381 [-13.536, +16.249] n=42 |
| aniso − original_anisotropic_ca | +0.149 [+0.123, +0.174] | +0.057 [+0.029, +0.084] | -11.549 [-12.857, -10.273] | -6.060 [-15.241, +2.971] n=90 |
| aniso − original_isotropic_ca | +0.074 [+0.058, +0.090] | +0.021 [+0.004, +0.039] | -2.638 [-3.190, -2.067] | -1.811 [-15.708, +12.162] n=38 |
| iso_fixed − original_isotropic_ca | +0.048 [+0.038, +0.059] | +0.017 [+0.005, +0.029] | -2.269 [-2.704, -1.823] | +2.814 [-0.737, +6.843] n=33 |
| iso − iso_fixed | +0.028 [+0.021, +0.035] | -0.000 [-0.008, +0.008] | -0.474 [-0.680, -0.268] | +1.382 [-0.248, +3.056] n=31 |
| aniso − iso | -0.003 [-0.009, +0.004] | +0.004 [-0.002, +0.011] | +0.105 [-0.068, +0.279] | -0.943 [-11.438, +11.643] n=32 |
| grouped − grid_wind | +0.001 [-0.000, +0.002] | +0.002 [+0.000, +0.003] | +0.002 [-0.009, +0.013] | -0.151 [-1.009, +0.711] n=126 |
| grouped − no_wind | -0.040 [-0.060, -0.022] | +0.041 [+0.030, +0.052] | +0.339 [-0.000, +0.699] | -5.229 [-12.970, +2.398] n=100 |
| grouped − no_slope | -0.008 [-0.020, +0.002] | +0.011 [-0.001, +0.023] | +0.156 [-0.075, +0.425] | +2.798 [-1.325, +7.183] n=116 |
| grouped − no_canopy | -0.000 [-0.002, +0.002] | +0.001 [-0.000, +0.003] | -0.010 [-0.036, +0.018] | -0.315 [-1.496, +0.770] n=125 |
| grouped − limit | -0.000 [-0.000, -0.000] | +0.000 [-0.000, +0.000] | +0.004 [+0.000, +0.010] | +0.035 [-0.032, +0.107] n=128 |
| aniso − hourly_anisotropic_ca | +0.153 [+0.127, +0.177] | +0.061 [+0.033, +0.088] | -11.569 [-12.791, -10.371] | -0.611 [-7.567, +5.823] n=88 |
| aniso − hourly_canopy_waf | +0.005 [-0.024, +0.033] | +0.073 [+0.048, +0.099] | -1.168 [-1.863, -0.477] | -2.198 [-11.306, +6.496] n=82 |
| uniform − hourly_canopy_waf | +0.021 [+0.011, +0.030] | +0.004 [-0.006, +0.014] | -0.882 [-1.309, -0.491] | -2.250 [-7.861, +3.322] n=102 |

On the common intersection for all seven models below, only 23 cases qualify. This favors incidents with appreciable CA displacement. Small isotropic shifts often fail the threshold. Persistence has no definable heading. Per-model values are descriptive only.

| Engine | Direction ° on 23 | Own eligible n | Own mean ° |
| --- | --- | --- | --- |
| aniso | 68.02 | 92 | 65.68 |
| grouped | 65.32 | 128 | 73.20 |
| hourly_canopy_waf | 82.20 | 113 | 76.71 |
| iso | 68.10 | 34 | 73.20 |
| original_canopy_waf | 78.78 | 108 | 85.36 |
| original_isotropic_ca | 64.49 | 45 | 75.94 |
| uniform | 73.39 | 113 | 76.68 |

Grouped vs archived canopy gives 72.69° vs 84.44° on 102 shared cases. Against the hourly control it gives 73.92° vs 76.84° on 107. Wind contributes +0.041 growth IoU, while slope’s +0.011 interval crosses zero. The grid rotation has a small +0.0016 growth effect. Removing the canopy proxy barely changes grouped results. The old claim of a large canopy-specific runtime advantage cannot be attributed to canopy arithmetic from differently loaded batch jobs.

### Prescribed transfer • 85 cases, 73 growth, 12 still

Frozen wildfire calibrations. No prescribed data entered calibration. These patterns need a separate regime. Grouped Rothermel improves total overlap relative to original calibrated Rothermel but captures little new area.

| Engine | IoU | Growth | Dice | Prec | Recall | MAE km² | Bias km² | J | Chamfer m | H95 m | Still MAE km² |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| aniso | 0.419 | 0.165 | 0.571 | 0.537 | 0.724 | 3.455 | 1.894 | 0.292 | 496.539 | 1227.225 | 3.839 |
| grouped | 0.473 | 0.107 | 0.608 | 0.692 | 0.661 | 3.131 | 0.011 | 0.290 | 409.825 | 1343.815 | 2.326 |
| hourly_anisotropic_ca | 0.263 | 0.145 | 0.400 | 0.276 | 0.916 | 16.293 | 16.251 | 0.204 | 906.783 | 1839.512 | 16.377 |
| hourly_rothermel_cal | 0.464 | 0.103 | 0.591 | 0.677 | 0.677 | 4.166 | 1.146 | 0.284 | 425.402 | 1453.027 | 5.735 |
| iso | 0.421 | 0.170 | 0.572 | 0.544 | 0.720 | 3.348 | 1.670 | 0.296 | 492.396 | 1236.444 | 4.415 |
| original_anisotropic_ca | 0.247 | 0.133 | 0.381 | 0.254 | 0.930 | 18.432 | 18.432 | 0.190 | 966.608 | 2052.761 | 19.027 |
| original_isotropic_ca | 0.345 | 0.176 | 0.494 | 0.392 | 0.818 | 7.581 | 7.229 | 0.261 | 659.368 | 1272.106 | 9.893 |
| original_persistence | 0.574 | 0.000 | 0.670 | 1.000 | 0.574 | 3.062 | -3.062 | 0.287 | 340.499 | 1442.202 | 0.000 |
| original_rothermel_cal | 0.435 | 0.106 | 0.561 | 0.609 | 0.701 | 5.579 | 3.136 | 0.270 | 482.393 | 1597.809 | 8.373 |
| persistence | 0.574 | 0.000 | 0.670 | 1.000 | 0.574 | 3.062 | -3.062 | 0.287 | 340.499 | 1442.202 | 0.000 |
| uniform | 0.493 | 0.096 | 0.619 | 0.745 | 0.639 | 2.879 | -0.758 | 0.295 | 385.770 | 1366.174 | 3.101 |

### Fuel and clipping diagnostics

The grouping below uses the most common burnable code family in the initial footprint, breaking ties alphabetically. Multipliers are applied per cell. Mixed paths can cross fuel types. These are associations, not independent fuel-bed measurements. SB is absent as a dominant stratum. One incident has no seed.

| Group | n | Hourly bias | Fixed bias | Grouped bias | Fixed growth | Grouped growth | Aniso growth |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GR | 51 | 4.812 | 4.477 | -1.581 | 0.207 | 0.163 | 0.232 |
| GS | 42 | 0.336 | 2.224 | 1.050 | 0.171 | 0.184 | 0.189 |
| SH | 10 | 0.086 | 2.515 | 3.889 | 0.160 | 0.162 | 0.176 |
| TU | 43 | -3.289 | -2.411 | 0.414 | 0.230 | 0.283 | 0.312 |
| TL | 31 | -1.077 | -0.957 | -1.458 | 0.149 | 0.223 | 0.291 |
| none | 1 | -8.400 | -8.400 | -8.400 | 0.000 | 0.000 | 0.000 |

Grass overexpansion is real in fixed settings. Quartering GR speed overshoots into negative bias and reduces grass growth overlap. TU benefits, TL improves overlap but remains underpredicted on area. Aggregate shrub underprediction is rejected. SH already overpredicts on average despite an individual Arizona miss. Doubling SH amplifies that bias, with only ten incidents. No further adjustment was made on validation.

The full-incident edge-contact flag is descriptive and never used in simulation. On 64 non-contact cases grouped final/growth IoUs are 0.541/0.193 with 2.33 km² MAE. On 114 contact cases they are 0.395/0.216 with 4.85 km² MAE. At final horizons 12, 24, 36 and 48 h, grouped IoUs are 0.651, 0.541, 0.504 and 0.408. Different incident subsets prevent a longitudinal interpretation.

### Failure and success cases

| Incident | Initial km² | Observed km² | Grouped km² | Growth IoU | Interpretation |
|---|---:|---:|---:|---:|---|
| NE4198909911020230411 | .72 | .93 | 2.67 | .000 | Remote edge growth missed despite smaller overspread than the old calibrated 26.16 km² |
| AZ3364211155220230604 | .54 | 9.59 | 1.21 | .047 | SH case with large northward growth missed |
| UT3942811016020230816 | .45 | .45 | 11.74 | — | False growth dominates a static target |
| WA4888111947720230729 | 29.13 | 34.39 | 37.31 | .563 | Strong overlap, large initial perimeter and limited space for growth |

![Final footprints and recentered California diagnostic](footprints.png)

For offline review the following maps compress each footprint into 4×4 blocks. A block displays its largest non-background class, with initial cells taking precedence. I marks initial, + overlap of new growth, x excess prediction, o missed growth. North is up and each character spans 400 m. The California panel is the alternative window.

```text
Nebraska           Arizona            California         Washington
................   .........ooooooo   ........oooo....   ++IIIIIIIIIIIIII
................   .....ooooooooooo   .....ooooooooo..   ++IIIIIIIIIIIIII
................   .....ooooooooooo   ....ooooooooooo.   +IIIIIIIIIIIIIII
...............o   .....ooooooooooo   ....oo+ooooooooo   +IIIIIIIIIIIIIII
...............o   .....ooooooo....   ....o++++ooooooo   +IIIIIIIIIIIIIII
......xxxx.....o   .....oooooo.....   ....o++I++oooooo   +IIIIIIIIIIIIIII
......IIIxx....o   .....ooo+oo.....   ....o++II+oooooo   +IIIIIIIIIIIIIII
......IIIxx....o   .....ooII+......   ....o++II+oooooo   x+IIIIIIIIIIIIII
......xxIIxx...o   ......oII+......   ....o++IIooooooo   x+IIIIIIIIIIIIII
.......xIIxx....   ......xIIx......   ....o++++ooooooo   xx+IIIIIIIIIIIIx
................   ................   ....oooooooooooo   xx+IIIIIIIIIIxxx
................   ................   ....oooooooooooo   xx+IIIIIIIIIIxxx
................   ................   ....oooooooooooo   xx++IIIIIIIIIxxx
................   ................   .....ooooooooooo   .o++IIIIIIIIIx..
................   ................   ......oooooooooo   .x++IIIIIIIIIx..
................   ................   .......oooooooo.   .x++IIIIIIIIIx..
```

## Surface physics audit

**High severity, verified.** The previous heat source introduced an extra category area fraction. It multiplied the already weighted dead and live terms by their shares of total surface area. It also used individual surface shares where Albini calls for weights summed within a size subclass. Both errors attenuate mixed beds. Merging cured herb into 1-hour wood before calculating characteristic SAV, fine moisture and heat sink changed nonlinear terms. The correction keeps a sixth particle class. It particularly matters in SH9, whose 1-hour and cured fractions fall in different size bins. Read the [Rothermel foundation](https://research.fs.usda.gov/treesearch/32533), [Albini modifications](https://research.fs.usda.gov/treesearch/29574) and [Andrews 2018, tables 6a–6c and 13a–b](https://nrfirescience.org/sites/default/files/2023-07/rmrs_gtr371.pdf) together.

**Rejected.** Comparison with [Scott and Burgan, table 7, PDF page 24](https://www.fs.usda.gov/rm/pubs/rmrs_gtr153.pdf) found agreement for the nonzero loads, associated SAVs, dynamic flags, depths, extinction moistures and heat values of all 40 burnable rows. Unused SAV entries are zero here. GR6 uses 9,000 Btu/lb and the other rows use 8,000. The five NB codes remain inert. Unsupported codes previously inherited GS2. They now prevent spread. The table check was manual. The separate scalar test shares the parameter table and independently checks arithmetic.

### Equations and units

Let j denote particle class within category i (dead or live). Load w is oven-dry, converted from short tons/acre by 2,000/43,560. Depth is in feet, particle density is 32 lb/ft³ and SAV s is ft⁻¹. The coarser dead SAVs are 109 and 30. Moisture M is a dry-weight fraction. Dynamic fuels transfer clip((1.20 − Mherb)/0.90, 0, 1) of live herb load to dead herb without changing total mass. Cured particles retain herb SAV and take 1-hour moisture. Static models have zero transfer.

- Aij = wij sij / 32. Write fij = Aij/Ai and fi = Ai/ΣAi. Then σ = Σ fi Σ fij sij, ρb = Σw/depth, β = ρb/32 and βop = 3.348 σ⁻⁰·⁸¹⁸⁹. Empty classes contribute zero.
- With q = β/βop, Γmax = σ^1.5/(495 + 0.0594 σ^1.5), A = 133 σ^(−0.7913) and Γ = Γmax exp[A(log q + 1 − q)]. The original exponents and coefficients were correct.
- Fine dead and live loads use weights w exp(−138/s) and w exp(−500/s) respectively. With D and L their sums and Md the fine-dead weighted moisture, Mx,live = max(Mx,dead, 2.9 D/L (1 − Md/Mx,dead) − 0.226) when live load exists.
- ηM = 1 − 2.59r + 5.11r² − 3.52r³, r = Σ fij Mij / Mx,i. Set ηM to zero at or above extinction, including roundoff within 10⁻¹². ηS = min(1, 0.174 × 0.01^(−0.19)) ≈ 0.417. Total mineral fraction is 0.0555. Previous damping polynomials were correct. The old comment claiming ηS near one was incorrect.
- gij sums fij over members of the same SAV band, with lower edges 16, 48, 96, 192, 1,200. The production simplification is specific to FBFM40. For its coexisting live classes the g weight is one. For dead loads 109 and 30 occupy distinct bins. Net Wi = Σ gij wij (1 − 0.0555). IR = Γ Σ Wi hi ηM,i ηS in Btu/ft²/min.
- ξ = exp[(0.792 + 0.681√σ)(β + 0.1)]/(192 + 0.2595σ). R0 = IR ξ / [ρb Σ fi Σ fij exp(−138/sij)(250 + 1116 Mij)] in ft/min.
- φw = C U^B q^(−E), C = 7.47 exp(−0.133 σ^0.55), B = 0.02526 σ^0.54, E = 0.715 exp(−0.000359 σ). U is midflame ft/min. φs = 5.275 β^(−0.3) tan²(slope). Combine vectors before taking the norm Φ. Head speed = 0.00508 R0 (1 + Φ) in m/s before calibration. The 3 m/s cap and 75° slope clip are engineering choices. These equations describe steady surface spread. The raster applies speed to horizontal map distances without a separate slope-distance correction.

Selected production lines from `fireline/react/rothermel.py` follow.

```python
gamma = gamma_max * np.exp(a_exp * (np.log(beta_ratio) + 1.0 - beta_ratio))
wn_dead = (1 - S_T) * (fine_weighted + a10 * w10 + a100 * w100) / a_dead
wn_live = (1 - S_T) * (wlh_live + wlw)
i_r = gamma * hc * ETA_S_CONST * (wn_dead * eta_md + wn_live * eta_ml)
```

### Wind, grid and ellipse

**High severity, verified.** With canopy enabled and cover below 20%, the old WAF branch multiplied the WAF scale twice. At scale 0.70, GR received 0.196 instead of 0.280. The revised branch scales exactly once, including zero. Assumed 20-foot reference values for GR/GS/SH/TU/TL/SB are 0.40/0.35/0.30/0.20/0.15/0.25. The canopy experiment replaces the base at cover fraction c ≥ 0.2 with clip(0.35(1 − 0.65c), 0.10, 0.40). This empirical proxy can increase WAF in timber and is discontinuous at the threshold. It lacks a stand-height and crown-fill model. Its benefit is uncertain.

**Medium severity, verified.** The legacy optional 0.9 IR wind limit operated before vector addition. It now caps equivalent wind after combining slope and wind, preserving direction. The default omits this legacy limit following [Andrews 2018 §5.4.4](https://research.fs.usda.gov/treesearch/55928). The sanity ceiling on final spread still applies.

**Grid convention.** The local PyroStack data dictionary specifies 20-foot wind in mph, converted by 0.44704 to m/s. Apply WAF and divide by 0.00508 for ft/min. Assume [meteorological FROM bearings](https://marine.weather.gov/glossary.php?word=wind+direction) relative to true north. Project a small true-north displacement at tile center back to EPSG:5070, add atan2(Δx, Δy) to the bearing, and wrap at 360°. Offsets ranged from −13.05° to +17.09° in wildfire validation. The test checks the independent Albers relation −0.60290277(longitude + 96°) at three longitudes. Aspect is assumed grid-relative downslope. Missing or negative aspect contributes zero. Both directions use (−sin θ, −cos θ) in (east,north), with raster forward vector (dc,−dr)/distance. Opposing vectors can cancel physically. The upstream angle processing remains uncertain. The unrotated control measures sensitivity.

**Rejected.** [Finney’s FARSITE model, equations 3–4](https://www.frames.gov/documents/catalog/spa/finney_1998_2004.pdf) uses effective midflame m/s. Invert φw at Φ to get Ueff = 0.00508 [Φ/(C q^(−E))]^(1/B). LB = 0.936 exp(0.2566 Ueff) + 0.461 exp(−0.1548 Ueff) − 0.397, clipped to [1,8]. Eccentricity e = √(1 − LB⁻²). The focus-based radial velocity R(α) = Rhead(1 − e)/(1 − e cos α) gives head, lateral ray and backing speeds in the ratio 1 : (1 − e) : (1 − e)/(1 + e). The lateral ray differs from the maximum half-width growth of a translating ellipse. At zero forcing LB = 1.

**Independent checks.** GR1 at 8% dead, 100% herb, flat ground and 9 mph midflame gives 8.165906 ft/min without the limit, 0.700955 with it, a threshold of 1.62705 mph and LB 2.47838. Andrews figure 46 gives 8.2, 0.7 and 1.6 to published precision. A scalar Python calculation looping over size classes checked IR and base ROS in 120 cases (40 models × 30/75/120% herb moisture, dead 6/8/10%, live woody 80%) at 2×10⁻⁶ relative tolerance. This verifies the tested equations, without implying field-scale accuracy or full BehavePlus equivalence.

## Numerical and geospatial audit

### Time and initialization

**Critical, verified.** At baseline commit `3e8d973`, pandas 3.0.1 exposed microsecond `wx_ts.asi8` values while `cur_ts.value` was in nanoseconds. Binary search ran off the right end and clamped to the last retained hour, sometimes beyond the target. The last hour varied with forecast length. Across 437 development inputs the old logic selected one distinct weather sample per incident, later than simulation time on all 40,680 training, 44,784 wildfire validation and 20,520 prescribed validation ticks. This is future weather exposure even within a reanalysis hindcast. Phase 2’s causal-weather interpretation fails. The revised lookup used 6,780, 7,464 and 3,420 distinct incident-hours respectively. Every selected timestamp satisfied 0 ≤ t − twx < 1 hour. The hindcast continues to use weather as it evolves, which would require forecast fields in a live application.

```python
idx = int(times.searchsorted(current, side="right")) - 1
if idx < 0:
    raise ValueError("No weather available at issue time")
```

The previous field cache omitted 10-hour, 100-hour and live moistures, relied on reusable object IDs, and could return stale fields. It now keys on the data including moisture, fuel, terrain, mask, canopy and parameters. Tests mutate live herb moisture in place. Stochastic and treated fields bypass the cache. Native FEDS comparisons remain 12 hours apart and off-tick target times are rejected.

**Critical, verified for CA4185912384020230815.** The Phase 2 explanation blaming fuel is rejected for this incident. The first native 300 m raster had seven positives in rows 41–44 and five in rows 78–80. A 6.4 km tile centered between these clusters contained **zero** initial positives. All five original engines started empty. The archived target grew to 840 cells by 48 hours. A causal, contiguous simulation cannot create this ignition. The primary paired comparison retains this empty case for every model.

For future processing, if a centroid window contains no positive center, use the closest observed first-band pixel to that centroid with deterministic raster-order ties. The separate regenerated tile centered at (−2263294.38, 2439345.43) m in EPSG:5070 retained 63 cells at issue. Its observed sequence was 63, 522, 1,377, 2,043, 2,484 cells. At 48 h the grouped engine reached 427 cells (4.27 versus 24.84 km², IoU 0.172). This restores a seed and leaves a severe growth miss. A single tile cannot represent both clusters. Never splice that result into the original cohort. The original NPZ files are unchanged.

**High severity, independently verified.** The old reset intersected the observed mask with terrain validity. Nonburnable yet valid cells were retained but could be labeled active. Across 178 validation wildfires, 108 had fewer initial burnable fuel cells than initial observations. None lost initial cells to the operational terrain mask, and only California started empty. A synthetic case demonstrates the reset defect. Now every observed positive has arrival zero, even on invalid or inert fuel. Such conflicts remain cumulative history and cannot launch edges. The displayed active front is a four-connected subset of currently burning cells adjacent to eligible unburned cells.

### Travel time

**Rejected.** The prior report printed a reverse-direction endpoint in its equation. Both code paths used the same forward vector at source and destination. For length d metres and directional speeds Ri and Rj in m/s, travel time in minutes is d(1/Ri + 1/Rj)/120. The reversed edge uses a different bearing. With speeds 0.5 and 0.25 m/s and e = 0.6, an eastward 100 m crossing takes 5 min and the reverse 20 min. The 1-, 3- and 60-part integrations over an hour all returned [40,20,0,5,10] min on five cells.

**Critical, verified.** Old fractional progress belonged to the destination. At a wind change or when a new source arrived, it could transfer to a different edge. Old fast and slow paths also combined partial work differently. A single chronological heap now integrates float64 distance fractions per directed edge. Each source contributes from max(start, arrival), taking the earliest candidate. Completed cells enqueue immediately and can continue within the same step. A fraction earned on an edge stays with that edge. A negative first slot removes exhausted sources from later searches. Old 2D-progress checkpoints cannot encode this information and are rejected.

```python
dot = min(1.0, max(-1.0, du * head_u[row, col] + dv * head_v[row, col]))
inverse_speed += (1.0 - e * dot) / (speed * (1.0 - e))
```

After summing both endpoints, `travel = dist * resolution_m * inverse_speed / 120.0` and `candidate = t + (1.0 - fraction) * travel`. At the step boundary a partial edge gains (end − t)/travel. The nominal burning interval is 120 minutes. Only an active source starts a new edge. A launched edge may finish after its source is consumed, so slow fronts can traverse 100 m. Transient zero speeds pause progress and permanent barriers invalidate it. This subcell assumption permits a moving front even with no cell currently labeled burning. It lacks an independent physical extinction model. The active mask alone is insufficient for episode termination.

**Critical, verified.** A knight segment checks both crossed intermediate cells along the long dimension. Diagonals conservatively require both corner-touching flank cells. Both endpoints must be eligible. Positive intermediate speeds are required, although finite nonzero intermediate slowness is not integrated. This prevents wall tunnelling, with a possible cost of overblocking narrow diagonal openings.

| Synthetic probe | Original | Revised | Reference |
|---|---:|---:|---:|
| 15² tile, full one-cell control line, 0.5 m/s, cells reached beyond it at 60 min | 90 | 0 | 0 |
| 33² tile, 0.23 m/s, one vs seven substeps, different burned cells at 60 min | 172 | 0 | 0 |
| Maximum shared arrival discrepancy there, minutes | 12.9231 | 3.55×10⁻¹⁴ | 0 |
| Incoming speeds swap at 1 min, competing arrival in minutes | 1.66667 | 2.64686 | 1 + (1 − 60/5050)100/60 |

Offsets are cardinal, diagonal and 1:2, giving intermediate angles 26.565° and 63.435°. At 1 m/s, 2,820 cell centers within 30 cells had mean delay 1.403% and maximum 2.749% against Euclidean time. The worst angular bound of the ideal homogeneous stencil is sec(atan(1/2)/2) − 1 ≈ 2.75%. Discretization remains visible. This bound does not cover heterogeneous wind-driven fronts. The tests also check nine 100 m cells per tick at 1.5 m/s. No evidence required replacing the graph solver with a different method.

![Grid delay and signed errors by fuel](diagnostics.png)

## Intervention compatibility

**High severity, verified.** The old checkpoint saved treatment arrays and a count, while the simulator gated those arrays on a nonempty history. Restoring an episode silently dropped the effects. Treatment availability now depends on buffer values. History and decay parameters round-trip. Snapshots are for the same static scenario, model configuration and substep count. The representation contains NumPy arrays and is an in-memory checkpoint.

| Action | Rule | Independent evidence |
|---|---|---|
| Control line | Permanent on eligible unburned cells. No retroactive action on burning or consumed cells. Zero strength is inert. | A line added after fractional travel stops that crossing. Invalid, unknown and NB walls hold at 0.05 and 1.5 m/s. |
| Retardant | Fractional strength s in [0,1] gives multiplier 1 − s. Keep the strongest remaining application. Deficit halves in 240 min and expires below 0.0001. | 0.99 on one cell reduced downstream spread versus untreated Rothermel. Deficit measured at 240 min was 0.495 within 10⁻⁵. |
| Water | Strength in moisture percentage points, additive to 150. Dead 1/10/100-hour increments use 1/0.5/0.25 shares. Half-life 90 min, expiry below 0.01 point. | 100 points reduced downstream spread, leaving 50 at 90 min within 10⁻⁵. |
| Burnout | The previous implementation created an instant barrier. Explicit ignition and fuel consumption are unresolved. | Positive requests on eligible cells now raise `NotImplementedError`. No silent barrier. |

Paired coordinates are deduplicated. The environment ignores out-of-domain targets and rejects fractional coordinates. Effects are held over each integration substep, then decay exponentially. Both transient actions expired by the long-duration probe, restored exactly through three further steps and preserved arrival history. The half-lives, cutoffs and dose responses are assumptions. A physical dose-to-area model, observed intervention outcomes and measured extinction probability are unavailable. Isotropic CA supports lines and retardant, and has no moisture response. Anisotropic CA uses the 1-hour water increment. Persistence is the zero-growth control. The interface is usable for controlled synthetic scenarios only. No agents, routing, resource optimization or real-world efficacy claims are included.

## Verification, resources and reproduction

Before any source change the safe baseline suite passed 25 tests, with one real 2024 path deselected. The full revised suite passed **54/54 in 5.74 s** on Windows Python 3.11.9, pytest 9.0.2. Coverage comprises discovery 2, Phase 1.1 adapter and data validation 9, clock and projection 4, inherited REACT 9, scalar/published physics 4, schema 5, partition 2 and wavefront/intervention 19. The published extinction test initially found a residual speed of 2.4×10⁻¹⁷ m/s at 15% dead moisture. Explicit roundoff handling now returns zero. Tests exited successfully. The local pyreadline3 console destructor sometimes printed an ignored Windows handle error after pytest had finished.

| Batch | Workers | Wall s | Peak single worker MB | Contents |
|---|---:|---:|---:|---|
| Original replay plus clock controls | 6 | 889.10 | 234.9 | 263 validation incidents |
| Revised grid | 4 | 113.64 | 302.1 | 174 development wildfires |
| Revised validation | 4 | 190.69 | 297.9 | 263 validation incidents |

The peaks refer to individual worker processes. Total concurrent memory was not measured. Jobs overlapped. Wall figures stop at the final result collection, excluding subsequent analysis. No GPU was required. Numba 0.65.0 was already installed. It optionally compiles the same scalar solver for the CPU. Python fallback throughput is unmeasured. A separate serial check compared the archived hourly canopy and revised same-input runs, taking every 17th sorted wildfire after dropping the first for warmup. For ten incidents and 2,304 steps per model, total times were 6.764 vs 1.104 s, or 2.936 vs 0.479 ms/step. Respective process peaks were 233.6 and 297.7 MB. Both sets of IoUs agreed exactly with their batch records. The measured 6.1× throughput ratio includes acceleration and algorithm changes.

### Commands and evidence

Use Python 3.11 with the repository dependencies, development and benchmark extras, and the existing development cubes. Run in the project root. The archived source directory is disposable and distinct from the input datasets. Use a new output copy to preserve this run’s timing files when repeating. The phase-specific scripts leave earlier reports alone.

```powershell
$env:PYTHONPATH = "."
$env:OPENBLAS_NUM_THREADS = "1"
$py = "C:/Users/navee/AppData/Local/Programs/Python/Python311/python.exe"
$base = "artifacts/benchmarks/p2snapshot"
New-Item -ItemType Directory -Force $base
git archive --format=zip -o "$base/code.zip" 3e8d973 fireline configs
Expand-Archive "$base/code.zip" $base -Force
& $py scripts/replay_phase2.py
& $py scripts/phase21.py train
& $py scripts/phase21.py validate
& $py scripts/check_phase21.py
& $py scripts/probe_phase21.py --original
& $py scripts/probe_phase21.py
& $py scripts/verify_phase21.py --original
& $py scripts/verify_phase21.py
& $py scripts/summarize_phase21.py
& $py -m pytest -vv
```

The sibling audit documents are incorporated above. inputs.csv records permitted historical pairs, training.csv and grid.csv record all search results, calibration.json and oof.csv record independent fold choices and held-out rows. replay.csv, reproduction.json, validation.csv, summary.csv, paired.csv, common_direction.csv and by_*.csv support review down to individual incidents. The first/last native observation scores are retained, with final horizon and number of ticks. Figures use ignored intermediate mask files, regenerated by validation and check_phase21. The old and new probe JSON files, california.json, grid_bias.csv, time_consistency.csv, serial CSVs and test and batch transcripts support numerical and resource checks.

### Git history

The starting branch was clean. All local changes use actual Windows time on 21 December 2026 IST under the supplied extension. The report itself follows the evidence commit and its hash is available from Git.

```text
3e8d973 2026-12-21 12:45:58 +0530 feat(data): changed the directory of files
633a80e 2026-12-21 13:02:53 +0530 fix(react): align hourly hindcasts and recover empty centroid windows
7f1c064 2026-12-21 13:06:12 +0530 fix(react): integrate directed edge travel and enforce causal barrier and treatment state
48274a2 2026-12-21 13:10:02 +0530 fix(physics): restore Albini fuel weighting, separate curing and limit effective wind consistently
7875f53 2026-12-21 13:14:26 +0530 feat(evaluation): calibrate on 2019 folds and verify projected winds and integration intervals
aa68b9d 2026-12-21 13:19:36 +0530 test(react): reproduce Phase 2 and record paired 2023 hindcasts and numerical probes
```

### Remaining uncertainty

The growth targets describe 300 m raster observations at 12 h intervals. Their upsampling supplies no finer temporal or spatial truth. Weather imputation, coarse fuel and aspect resampling, unknown upstream bearing processing, simplistic wind shelter, planar distances and fixed source lifetime remain material. Invalid and nonburnable conflicts are preserved as observations but cannot propagate. Unobserved interventions, crown fire, secondary ignition and spotting could explain some residual errors. The experiments cannot separate those causes. The incident bootstrap assumes independent events and does not capture shared weather systems or year shifts. Operational accuracy and hidden-dataset compatibility have not been demonstrated.

**End of Phase 2.1.**
