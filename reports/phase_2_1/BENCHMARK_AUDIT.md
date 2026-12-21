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
