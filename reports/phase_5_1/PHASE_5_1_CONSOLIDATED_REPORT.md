# FIRELINE • Phase 5.1

## Scientific refinement and final model selection

**Checkpoint decision — retain the stable pipeline for offline integration.** No operational validation, no production integration and no authorization to evaluate the locked holdout. The freeze precedes the 24 December 2026 submission deadline.

| Question | Result | Decision |
|---|---|---|
| Why no confirmed containment? | All 93 historical-seeded 24 h results reproduced. Most static line cuts exceed stock and all trials retain pending spread. | Keep the strict endpoint. Use area, contact, asset and resource metrics alongside it. |
| Can dispatch improve? | 64 candidate cells yielded +0.0352 km² avoided at 12 h relative to combined AI. One extra simulated contact. | Preserve the 18-cell rolling default. Retain the wider shortlist and two-decision search as experiments. |
| Does calibration solve growth? | Adaptive gating lowered false growth by 17.84 percentage points but lost 9.04 points of recall. At 12 h recall was only 16.5%. | Keep Phase 3 v1. Expose the trade-off explicitly. |
| Does a second frame help? | Matched reissues reduced false alarms. Growth IoU fell slightly and the interval spans zero. | Optional only. Preserve first-observation capability. |
| Does archived forcing help? | A two-cycle pilot reduced wind error but gave no growth advantage. | Keep issue persistence. Allow validated forecast input. |
| Is PREVENT spatially transferable? | Local records improved Oregon Brier scores. They supply no evidence for true 100 m ignition probabilities. | Keep relative vulnerability and a separate circle-day estimate. |

**Evidence labels.** REACT and PREVENT are retrospective development measurements. CONTAIN outcomes are deterministic simulations. Resource capabilities and objectives are assumptions. The implications for future fires and operational decisions remain unresolved. Repeated use of 2023 prevents independent final-test claims.

**Statistics.** Rows are averaged within incident, then across incidents equally. A paired contrast first intersects identical incident, tile and horizon rows with defined scores for both methods. CIs are 2.5th and 97.5th percentiles of 5,000 paired incident resamples with replacement, seed 2026 reset per metric. Positive differences favor the named method only for higher-is-better endpoints. Parentheses give matched incident counts. A dash indicates undefined support. No multiplicity correction. Nominal intervals describe this finite development sample, excluding model-fit and simulator uncertainty. Shared weather cycles also induce dependence. Oregon uses a separate month-block calculation.

## Independent Phase 5 verification

Before changing source, the clean Phase 5 head, all five commits below, full consolidated report, configurations and manifests were inspected. The baseline suite passed 94 tests in 14.72 s. A read-only audit checked ZIP bytes, extracted model and fold bytes, the nine pre-hazard selection objectives, scale choices, all 70 signed bootstrap comparisons and the original 93-run count. The selected expanded_fusion and separate hazard network ran from released weights on all 634 rows. Four ODF scorers were reapplied in both splits. One matched control case was rerun before changes. Subsequent independent dispatch execution matched 217 overlapping outcomes including all 93 at 24 h, excluding machine timing. No Phase 5 refitting was required.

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

**Direction discrepancy resolved.** Direction needs both centroids to shift at least 50 m. Each method changes its own support. Comparing 119 expanded and 133 frozen anisotropic incidents gives 76.2785° − 78.7735° = −2.4950°. Pairing the 116 common incident averages as in Phase 5 still lets different horizons enter each mean and gives +0.1349° [−4.5462, +4.7925]. Strictly matching 233 rows across 109 incidents gives 77.4693° vs 74.3431°, or +3.1262° [−1.1905, +7.6991]. No defensible directional improvement. Availability also matters when interpreting the tables below.

The best train-only scale was 0.65 for anisotropic and 1 for iso and grouped. The Phase 5 anisotropic scale sacrificed about 0.033 growth IoU. Keep original physics. The spatial sweep maximized 0.65 growth IoU + 0.35 cumulative IoU − 0.06 false growth − 0.25 Brier. The selected v2 score used power 1.5 and cutoff 0.24. LightGBM minimized the ODF calibration log loss (0.220997). Selection by these criteria did not establish deployment superiority.

**Lock check.** Unchanged split SHA-256 is a393d4a301784145828c538fe14c5a0e3f18bc91f2f1c674466dfc4134bad085. Aggregate counts and disjoint flags were read from the existing split manifest only. Phase 3 samples used by this study span 2019 and 2023. Development readers enforce year and identity checks. No locked incident inputs were opened, no holdout inference or statistics were generated, and no test reader was enabled. This is a scoped execution and artifact audit, with no claim about external processes.

## CONTAIN • simulated causal investigation

All methods share the same 31 Phase 5 development starts, frozen anisotropic physics, synthetic asset map, road layout, issue weather, 72 active ten-minute steps and inventories unless explicitly varied. The original 11 fuel/size/wind strata and 20 hash-selected additions were kept. Four synthetic and four 2019 cases are separate checks. At 12 h dispatch and work stop. Weather and the last physical state continue to 24 and 48 h. Passive follow-up carries the 12 h resource and contact totals. The figures are scenario effects inside this simulation.

**Endpoint.** Three successive settled ticks require no boundary contact ever, no burning cell and no positive directed fraction still pointing to an unburned cell. Time is measured at confirmation. The observed_min column averages min(confirmation time, follow-up limit) in minutes. Escapes permanently preclude confirmation. They are reported separately. Unconfirmed trials have missing event time, with administrative observation through the endpoint. All 31 historical trials per resource-constrained policy are censored at each horizon. The median is unreached. A zero-width difference interval at zero events describes this resample only.

### Why 0 of 93

- Initial area ranges from 36 to 2,466 cells (median 135). The immediate orthogonal ring has 22–228 cells (median 51). The 28-cell line inventory is smaller than that ring on 26 starts. The ring is an illustration and need not be the shortest separator.
- A node-split maximum-flow diagnostic connects the initial burning vertices to the outer rim using four-neighbor burnable paths. Each unburned vertex has unit cut cost. With instantaneous access and no diagonal paths, 30 finite minimum cuts span 19–146 cells, median 39. Twenty exceed stock and 21 exceed the two constructors' 24 scheduled opportunities over 12 allocation epochs. MT4738211480620230818 already has a burning rim cell. This bounds **static geometric isolation**. It cannot prove every dynamic scenario infeasible because speed, moisture, launch lifetime and alternative mechanisms matter.
- The untreated run has 19,272 pending edges at 24 h, 13,723 from sources already spent. All 19,272 advanced or their target ignited over the next ten minutes. Across the original 93 runs the minimum pending count was 133. Zero were classified as blocked by the permanent supercover test. Ninety still had active fire. All three inactive rows share NJ3963507444620230531 and already escaped. Six rows escaped overall. Endpoint conservatism alone cannot explain the outcome.
- The implementation permits launched fractions to continue after a 120-minute source lifetime. A new source can launch again on arrival. This sustains spread even at low rates and deserves physical validation. No evidence here of a stale-edge-only false failure. Boundary contact on a cropped tile is a domain flag, with no observed escape trajectory beyond its edge.
- In a deliberately infeasible numerical control, a complete permanent ring placed at t=0 confirms 30/31 at 140 min. Leaving the last row-major ring cell open gives 3/31 by 24 h. These two rows bypass logistics and their resource columns exclude the free ring. They are excluded from policy recommendations.

### Resource and task limitations

Combined dispatch averages 10.65 completed line cells, 22.32 interventions and 3.26 completed refills. Mean latency to first treatment is 22.58 min (10–60). Some 61.26 of 61.55 initial perimeter cells pass a local line-unit terrain check on average. This is weaker than route feasibility. The combined planner records 19.16 failed option or dispatch attempts and uses 141.65 of 220 reserved work/travel ticks. A mean 3.13 agents end with less than one dose. Of 22.32 applications, 15.97 target cells that ignite by 12 h without intervention. This post-run overlap is a placement diagnostic only.

Water and retardant half-lives are assumed 90 and 240 min. Permanent line never decays. Mean within-grid peak water bonus falls from 13.18 to 0.05 percentage points between 12 and 24 h. Peak retardant effect falls from 0.276 to 0.035. These proxies, finite supply and short lists help explain why more raw budget alone has little effect.

**Assumed fleet, one of each.** Speed is free cells per tick. Work, refill and cooldown are ticks. Line inventory uses 100 m cells. Other units use liters. The shared depot holds 12 line cells, 8,000 L water and 4,000 L retardant. Simulated strength is a line switch, moisture bonus in percentage points or damping fraction. No field capability claim is attached.

| unit       | action       |   speed |   capacity |   dose |   work |   cooldown |   slope_limit |   strength | aerial   |   refill | roads_only   |
|:-----------|:-------------|--------:|-----------:|-------:|-------:|-----------:|--------------:|-----------:|:---------|---------:|:-------------|
| hand_crew  | control_line |       2 |          6 |      1 |      3 |          1 |            42 |     1.0000 | False    |        2 | False        |
| dozer      | control_line |       3 |         10 |      1 |      2 |          1 |            25 |     1.0000 | False    |        2 | False        |
| engine     | water        |       4 |       3000 |   1000 |      1 |          1 |            20 |    65.0000 | False    |        2 | False        |
| helicopter | water        |      12 |       1600 |    800 |      1 |          2 |            90 |    52.0000 | True     |        2 | False        |
| air_tanker | retardant    |      20 |       4000 |   2000 |      1 |          3 |            90 |     0.9100 | True     |        2 | False        |

**Controlled variations.** All resource changes are relative to both. budget110 and budget440 vary reserved ticks alone. delayed holds orders for six ticks. distant selects farthest valid staging from the initial burn. no_refill removes depot stock. lines_only keeps crew and dozer. twin duplicates the fleet and loaded stock with shared reserves and tick budget. slow_build doubles construction duration. top64 widens the shortlist alone. No intervention was strengthened. The size control uses nested centered squares in a constant synthetic 21 m/s grass fixture with optional AI signals off. Weather/fuel groups below use original Phase 5 issue strata and confound incident attributes.

| group   | level   |   n |   initial |    line_m |   avoided |   violations |
|:--------|:--------|----:|----------:|----------:|----------:|-------------:|
| fuel    | grass   |  12 |  175.5000 | 1308.3333 |    0.1008 |       0.2500 |
| fuel    | shrub   |   7 |  551.5714 | 1014.2857 |    0.0971 |       0.0000 |
| fuel    | timber  |  12 |  240.0000 |  850.0000 |    0.1042 |       0.0000 |
| windy   | False   |  18 |  265.5000 | 1122.2222 |    0.0833 |       0.0000 |
| windy   | True    |  13 |  312.9231 |  984.6154 |    0.1262 |       0.2308 |
| large   | False   |  15 |   63.0000 | 1246.6667 |    0.0980 |       0.1333 |
| large   | True    |  16 |  493.8750 |  893.7500 |    0.1044 |       0.0625 |

| case   | arm      |   initial |   contained |   burned_km2 |   avoided |   line_m |   travel_km |   violations |
|:-------|:---------|----------:|------------:|-------------:|----------:|---------:|------------:|-------------:|
| size0  | none     |         1 |           0 |       0.7600 |    0.0000 |        0 |      0.0000 |            0 |
| size0  | both     |         1 |           0 |       0.1100 |    0.6500 |     1900 |     18.8000 |            0 |
| size0  | sequence |         1 |           0 |       0.1300 |    0.6300 |     1700 |     20.0000 |            0 |
| size1  | none     |         9 |           0 |       1.2200 |    0.0000 |        0 |      0.0000 |            0 |
| size1  | both     |         9 |           0 |       0.3300 |    0.8900 |     1500 |     34.6000 |            0 |
| size1  | sequence |         9 |           0 |       0.4300 |    0.7900 |     1600 |     35.9000 |            0 |
| size2  | none     |        25 |           0 |       1.7600 |    0.0000 |        0 |      0.0000 |            0 |
| size2  | both     |        25 |           0 |       1.2800 |    0.4800 |     1400 |     33.4000 |            0 |
| size2  | sequence |        25 |           0 |       1.2700 |    0.4900 |     1500 |     32.6000 |            0 |

### Optimization

At each epoch maximize summed feasible option utility with binary assignment, at most one job per unit and cell and a total tick budget. Routes, terrain, inventory, cooldown, margins and predicted deadlines filter the options first. Existing rolling priority discounts cost and favors finishing near predicted arrival. Phase 4 rolling here equals Phase 5 both_u. Combined both removes only the entropy penalty. Static freezes initial rankings. Greedy and Hungarian reassign adaptively. Guarded is the previous single-plan preview. The solver has a 0.3 s limit with deterministic greedy fallback. No observed fallback on this historical panel.

Linked adds an orthogonal-front bonus and eight-neighbor adjacency to placed and assigned line before pruning. A second bonus favors closing gaps, divided by a travel and dose penalty. Sequence simulates two feasible policy sequences for up to 12 ticks with current weather held, including a second allocation and actual interventions on copies. Only the first allocation of the lower-loss sequence is executed. Costs are explicit heuristic weights in cell-equivalent units. Exposure is a projected arrival proxy. The asset column is the sum of synthetic priority weights times cell area, so it can exceed physical area.

```python
def loss(trial):
    m = trial.metrics()
    gaps = perimeter(trial.env)
    exposure = sum(trial.eta[a.pos] <= trial.now + 2 for a in trial.units.values())
    return (
        100 * m["new_km2"]
        + 180 * m["asset_km2"]
        + 0.25 * gaps.sum()
        + 0.5 * (gaps & (joins(trial.env, {}) >= 2)).sum()
        + 25 * m["violations"]
        + 2 * exposure
        + 0.18 * m["travel_km"]
        + 0.00006 * (m["water_l"] + m["retardant_l"])
        + 0.0005 * m["line_m"]
        + 0.5 * (trial.contained if trial.contained is not None else trial.now + 1)
    )
```

### Before and after • 31 starts per row

Columns are means. Violations count simulated contacts per trial. Escape and contained are fractions. Planner seconds include assignment, routing and movement logic. Resources and distance are per trial. The following table includes the two non-deployable controls sealed and gap.

|   h | model      |   contained |   observed_min |   avoided |   burned_km2 |   asset_km2 |    line_m |    water_l |   retardant_l |   travel_km |   violations |   escape |   planner_s |
|----:|:-----------|------------:|---------------:|----------:|-------------:|------------:|----------:|-----------:|--------------:|------------:|-------------:|---------:|------------:|
|  12 | both       |      0.0000 |       720.0000 |    0.1013 |       3.5577 |      1.5774 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5871 |       0.0968 |   0.0323 |      0.2314 |
|  12 | budget110  |      0.0000 |       720.0000 |    0.0794 |       3.5797 |      1.6129 |  606.4516 |  5129.0323 |     7741.9355 |     20.4806 |       0.0968 |   0.0323 |      0.2243 |
|  12 | budget440  |      0.0000 |       720.0000 |    0.1013 |       3.5577 |      1.5774 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5935 |       0.0968 |   0.0323 |      0.2320 |
|  12 | delayed    |      0.0000 |       720.0000 |    0.0881 |       3.5710 |      1.5919 | 1019.3548 |  6038.7097 |     7870.9677 |     25.0839 |       0.0645 |   0.0323 |      0.2162 |
|  12 | distant    |      0.0000 |       720.0000 |    0.0255 |       3.6335 |      1.7371 |   90.3226 |  4251.6129 |     7870.9677 |     55.4194 |       0.0000 |   0.0323 |      0.3444 |
|  12 | gap        |      0.0645 |       682.5806 |    0.7881 |       2.8710 |      1.3790 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  12 | greedy     |      0.0000 |       720.0000 |    0.0935 |       3.5655 |      1.5839 | 1048.3871 |  6587.0968 |     8000.0000 |     25.2097 |       0.1290 |   0.0323 |      0.2090 |
|  12 | guarded    |      0.0000 |       720.0000 |    0.0894 |       3.5697 |      1.6097 |  954.8387 |  6690.3226 |     7870.9677 |     24.3839 |       0.0968 |   0.0323 |      0.6427 |
|  12 | hungarian  |      0.0000 |       720.0000 |    0.0990 |       3.5600 |      1.5806 | 1058.0645 |  6683.8710 |     7870.9677 |     25.7742 |       0.0968 |   0.0323 |      0.2089 |
|  12 | lines_only |      0.0000 |       720.0000 |    0.0952 |       3.5639 |      1.5468 | 1045.1613 |     0.0000 |        0.0000 |      5.4258 |       0.0323 |   0.0323 |      0.1630 |
|  12 | linked     |      0.0000 |       720.0000 |    0.1010 |       3.5581 |      1.5855 | 1122.5806 |  6754.8387 |     8000.0000 |     25.5419 |       0.1290 |   0.0323 |      0.2333 |
|  12 | no_refill  |      0.0000 |       720.0000 |    0.0981 |       3.5610 |      1.5597 | 1067.7419 |  3051.6129 |     4000.0000 |     12.0935 |       0.0968 |   0.0323 |      0.1957 |
|  12 | none       |      0.0000 |       720.0000 |    0.0000 |       3.6590 |      1.7629 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  12 | rolling    |      0.0000 |       720.0000 |    0.0984 |       3.5606 |      1.5758 | 1054.8387 |  6883.8710 |     7870.9677 |     26.6871 |       0.1613 |   0.0323 |      0.2278 |
|  12 | sealed     |      0.9677 |       158.7097 |    0.8052 |       2.8539 |      1.3758 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  12 | sequence   |      0.0000 |       720.0000 |    0.1058 |       3.5532 |      1.5726 | 1100.0000 |  6748.3871 |     8000.0000 |     25.1258 |       0.1290 |   0.0323 |      1.3543 |
|  12 | slow_build |      0.0000 |       720.0000 |    0.0813 |       3.5777 |      1.6081 |  829.0323 |  6664.5161 |     8000.0000 |     24.8290 |       0.0968 |   0.0323 |      0.2260 |
|  12 | static     |      0.0000 |       720.0000 |    0.0916 |       3.5674 |      1.5677 |  990.3226 |  6638.7097 |     8000.0000 |     30.3806 |       0.1613 |   0.0323 |      0.1956 |
|  12 | top64      |      0.0000 |       720.0000 |    0.1365 |       3.5226 |      1.5774 | 1435.4839 |  8929.0323 |     8000.0000 |     28.7806 |       0.1290 |   0.0323 |      0.2899 |
|  12 | twin       |      0.0000 |       720.0000 |    0.1226 |       3.5365 |      1.5645 | 1306.4516 | 10316.1290 |    11677.4194 |     40.2774 |       0.2581 |   0.0323 |      0.3580 |
|  24 | both       |      0.0000 |      1440.0000 |    0.2158 |       4.8116 |      1.6935 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5871 |       0.0968 |   0.0645 |      0.2314 |
|  24 | budget110  |      0.0000 |      1440.0000 |    0.1345 |       4.8929 |      1.7984 |  606.4516 |  5129.0323 |     7741.9355 |     20.4806 |       0.0968 |   0.0645 |      0.2243 |
|  24 | budget440  |      0.0000 |      1440.0000 |    0.2158 |       4.8116 |      1.6935 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5935 |       0.0968 |   0.0645 |      0.2320 |
|  24 | delayed    |      0.0000 |      1440.0000 |    0.2042 |       4.8232 |      1.6871 | 1019.3548 |  6038.7097 |     7870.9677 |     25.0839 |       0.0645 |   0.0645 |      0.2162 |
|  24 | distant    |      0.0000 |      1440.0000 |    0.0310 |       4.9965 |      2.0290 |   90.3226 |  4251.6129 |     7870.9677 |     55.4194 |       0.0000 |   0.0645 |      0.3444 |
|  24 | gap        |      0.0968 |      1351.9355 |    2.0600 |       2.9674 |      1.3855 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  24 | greedy     |      0.0000 |      1440.0000 |    0.2094 |       4.8181 |      1.6823 | 1048.3871 |  6587.0968 |     8000.0000 |     25.2097 |       0.1290 |   0.0645 |      0.2090 |
|  24 | guarded    |      0.0000 |      1440.0000 |    0.1861 |       4.8413 |      1.7500 |  954.8387 |  6690.3226 |     7870.9677 |     24.3839 |       0.0968 |   0.0645 |      0.6427 |
|  24 | hungarian  |      0.0000 |      1440.0000 |    0.2152 |       4.8123 |      1.6742 | 1058.0645 |  6683.8710 |     7870.9677 |     25.7742 |       0.0968 |   0.0645 |      0.2089 |
|  24 | lines_only |      0.0000 |      1440.0000 |    0.2148 |       4.8126 |      1.6435 | 1045.1613 |     0.0000 |        0.0000 |      5.4258 |       0.0323 |   0.0645 |      0.1630 |
|  24 | linked     |      0.0000 |      1440.0000 |    0.2255 |       4.8019 |      1.7161 | 1122.5806 |  6754.8387 |     8000.0000 |     25.5419 |       0.1290 |   0.0645 |      0.2333 |
|  24 | no_refill  |      0.0000 |      1440.0000 |    0.2165 |       4.8110 |      1.6548 | 1067.7419 |  3051.6129 |     4000.0000 |     12.0935 |       0.0968 |   0.0645 |      0.1957 |
|  24 | none       |      0.0000 |      1440.0000 |    0.0000 |       5.0274 |      2.0629 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0645 |      0.0001 |
|  24 | rolling    |      0.0000 |      1440.0000 |    0.2123 |       4.8152 |      1.6629 | 1054.8387 |  6883.8710 |     7870.9677 |     26.6871 |       0.1613 |   0.0645 |      0.2278 |
|  24 | sealed     |      0.9677 |       181.9355 |    2.1735 |       2.8539 |      1.3758 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  24 | sequence   |      0.0000 |      1440.0000 |    0.2387 |       4.7887 |      1.6935 | 1100.0000 |  6748.3871 |     8000.0000 |     25.1258 |       0.1290 |   0.0645 |      1.3543 |
|  24 | slow_build |      0.0000 |      1440.0000 |    0.1739 |       4.8535 |      1.7452 |  829.0323 |  6664.5161 |     8000.0000 |     24.8290 |       0.0968 |   0.0645 |      0.2260 |
|  24 | static     |      0.0000 |      1440.0000 |    0.1945 |       4.8329 |      1.6871 |  990.3226 |  6638.7097 |     8000.0000 |     30.3806 |       0.1613 |   0.0645 |      0.1956 |
|  24 | top64      |      0.0000 |      1440.0000 |    0.2994 |       4.7281 |      1.6952 | 1435.4839 |  8929.0323 |     8000.0000 |     28.7806 |       0.1290 |   0.0645 |      0.2899 |
|  24 | twin       |      0.0000 |      1440.0000 |    0.2274 |       4.8000 |      1.7129 | 1306.4516 | 10316.1290 |    11677.4194 |     40.2774 |       0.2581 |   0.0645 |      0.3580 |
|  48 | both       |      0.0000 |      2880.0000 |    0.2984 |       7.8558 |      1.9790 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5871 |       0.0968 |   0.0968 |      0.2314 |
|  48 | budget110  |      0.0000 |      2880.0000 |    0.1439 |       8.0103 |      2.1871 |  606.4516 |  5129.0323 |     7741.9355 |     20.4806 |       0.0968 |   0.0968 |      0.2243 |
|  48 | budget440  |      0.0000 |      2880.0000 |    0.2984 |       7.8558 |      1.9790 | 1064.5161 |  6632.2581 |     8000.0000 |     25.5935 |       0.0968 |   0.0968 |      0.2320 |
|  48 | delayed    |      0.0000 |      2880.0000 |    0.2790 |       7.8752 |      2.0032 | 1019.3548 |  6038.7097 |     7870.9677 |     25.0839 |       0.0645 |   0.0968 |      0.2162 |
|  48 | distant    |      0.0000 |      2880.0000 |    0.0284 |       8.1258 |      2.3661 |   90.3226 |  4251.6129 |     7870.9677 |     55.4194 |       0.0000 |   0.0968 |      0.3444 |
|  48 | gap        |      0.0968 |      2652.5806 |    4.5929 |       3.5613 |      1.5887 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  48 | greedy     |      0.0000 |      2880.0000 |    0.2813 |       7.8729 |      1.9903 | 1048.3871 |  6587.0968 |     8000.0000 |     25.2097 |       0.1290 |   0.0968 |      0.2090 |
|  48 | guarded    |      0.0000 |      2880.0000 |    0.2587 |       7.8955 |      2.0484 |  954.8387 |  6690.3226 |     7870.9677 |     24.3839 |       0.0968 |   0.0968 |      0.6427 |
|  48 | hungarian  |      0.0000 |      2880.0000 |    0.2981 |       7.8561 |      1.9839 | 1058.0645 |  6683.8710 |     7870.9677 |     25.7742 |       0.0968 |   0.0968 |      0.2089 |
|  48 | lines_only |      0.0000 |      2880.0000 |    0.3158 |       7.8384 |      1.8677 | 1045.1613 |     0.0000 |        0.0000 |      5.4258 |       0.0323 |   0.0968 |      0.1630 |
|  48 | linked     |      0.0000 |      2880.0000 |    0.3065 |       7.8477 |      2.0065 | 1122.5806 |  6754.8387 |     8000.0000 |     25.5419 |       0.1290 |   0.0968 |      0.2333 |
|  48 | no_refill  |      0.0000 |      2880.0000 |    0.3268 |       7.8274 |      1.8774 | 1067.7419 |  3051.6129 |     4000.0000 |     12.0935 |       0.0968 |   0.0968 |      0.1957 |
|  48 | none       |      0.0000 |      2880.0000 |    0.0000 |       8.1542 |      2.3839 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0968 |      0.0001 |
|  48 | rolling    |      0.0000 |      2880.0000 |    0.2900 |       7.8642 |      1.9855 | 1054.8387 |  6883.8710 |     7870.9677 |     26.6871 |       0.1613 |   0.0968 |      0.2278 |
|  48 | sealed     |      0.9677 |       228.3871 |    5.3003 |       2.8539 |      1.3758 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0323 |      0.0001 |
|  48 | sequence   |      0.0000 |      2880.0000 |    0.3113 |       7.8429 |      1.9968 | 1100.0000 |  6748.3871 |     8000.0000 |     25.1258 |       0.1290 |   0.0968 |      1.3543 |
|  48 | slow_build |      0.0000 |      2880.0000 |    0.2155 |       7.9387 |      2.0839 |  829.0323 |  6664.5161 |     8000.0000 |     24.8290 |       0.0968 |   0.0968 |      0.2260 |
|  48 | static     |      0.0000 |      2880.0000 |    0.2497 |       7.9045 |      2.0177 |  990.3226 |  6638.7097 |     8000.0000 |     30.3806 |       0.1613 |   0.0968 |      0.1956 |
|  48 | top64      |      0.0000 |      2880.0000 |    0.3900 |       7.7642 |      1.9694 | 1435.4839 |  8929.0323 |     8000.0000 |     28.7806 |       0.1290 |   0.0968 |      0.2899 |
|  48 | twin       |      0.0000 |      2880.0000 |    0.3165 |       7.8377 |      1.9565 | 1306.4516 | 10316.1290 |    11677.4194 |     40.2774 |       0.2581 |   0.0968 |      0.3580 |

The 64-target variant raises 12 h avoided area from 0.1013 to 0.1365 km², with 4 contacts vs 3 and 9.68 failed attempts vs 19.16. Sequence reaches 0.1058 km², averaging 1.354 planner seconds vs 0.231. Its increment of +0.0045 km² [0.0006, 0.0090] at 12 h becomes +0.0129 [−0.0348, 0.0545] at 48 h. Linked alone provides little advantage. More options matter more than this lookahead. Without a contact improvement or any confirmed historical containment we keep the previous default.

![Untreated and treated example beside paired intervals](containment.png)

AZ3150111115820230701 at 12 h. Navy denotes the seed, orange the additional simulated burn, teal open circles treatments and squares permanent line. The right panel uses all 31 starts.

**Separate small fixtures at 24 h.** Pocket shows that delaying the final arrival can increase time until strict confirmation. No intervention settles at 730 minutes, combined at 1,120. In the corridor, sequence settles at 400 minutes vs combined at 710. Do not extrapolate either fixture to historical fires.

| source    | arm       |   contained |   observed_min |   avoided |   burned_km2 |   asset_km2 |    line_m |    water_l |   retardant_l |   travel_km |   violations |   escape |   planner_s |
|:----------|:----------|------------:|---------------:|----------:|-------------:|------------:|----------:|-----------:|--------------:|------------:|-------------:|---------:|------------:|
| synthetic | both      |      0.5000 |      1177.5000 |    1.0425 |       0.2850 |      0.0225 | 1275.0000 |  9950.0000 |     6000.0000 |     19.4000 |       0.0000 |   0.0000 |      0.1694 |
| synthetic | greedy    |      0.5000 |      1227.5000 |    0.9175 |       0.4100 |      0.0325 | 1250.0000 |  9600.0000 |     6500.0000 |     17.2750 |       0.0000 |   0.0000 |      0.1497 |
| synthetic | guarded   |      0.5000 |      1227.5000 |    0.8725 |       0.4550 |      0.0425 | 1225.0000 | 10100.0000 |     6000.0000 |     18.8000 |       0.0000 |   0.0000 |      0.5032 |
| synthetic | hungarian |      0.5000 |      1160.0000 |    0.9475 |       0.3800 |      0.0200 | 1225.0000 |  9650.0000 |     6500.0000 |     20.2750 |       0.0000 |   0.0000 |      0.1468 |
| synthetic | linked    |      0.5000 |      1150.0000 |    1.1425 |       0.1850 |      0.0525 | 1225.0000 |  9200.0000 |     6500.0000 |     17.9500 |       0.0000 |   0.0000 |      0.1446 |
| synthetic | none      |      0.2500 |      1262.5000 |    0.0000 |       1.3275 |      0.2550 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0000 |      0.0000 |
| synthetic | rolling   |      0.5000 |      1227.5000 |    0.7400 |       0.5875 |      0.1225 | 1200.0000 | 10100.0000 |     6000.0000 |     18.9250 |       0.0000 |   0.0000 |      0.1664 |
| synthetic | sequence  |      0.5000 |      1097.5000 |    1.1450 |       0.1825 |      0.0500 | 1150.0000 |  8750.0000 |     6500.0000 |     17.0500 |       0.0000 |   0.0000 |      0.8143 |
| synthetic | static    |      0.5000 |      1080.0000 |    0.6650 |       0.6625 |      0.0700 | 1150.0000 |  9000.0000 |     6500.0000 |     21.6000 |       0.0000 |   0.0000 |      0.1432 |
| train     | both      |      0.0000 |      1440.0000 |    0.2425 |       2.8050 |      0.3825 |  825.0000 |  5600.0000 |     8000.0000 |     19.8000 |       0.0000 |   0.0000 |      0.2245 |
| train     | greedy    |      0.0000 |      1440.0000 |    0.2350 |       2.8125 |      0.3625 |  850.0000 |  5600.0000 |     8000.0000 |     18.9000 |       0.0000 |   0.0000 |      0.1905 |
| train     | guarded   |      0.0000 |      1440.0000 |    0.2325 |       2.8150 |      0.3975 |  675.0000 |  5850.0000 |     8000.0000 |     18.8000 |       0.0000 |   0.0000 |      0.5997 |
| train     | hungarian |      0.0000 |      1440.0000 |    0.2375 |       2.8100 |      0.3575 |  875.0000 |  5850.0000 |     8000.0000 |     18.3000 |       0.0000 |   0.0000 |      0.1945 |
| train     | linked    |      0.0000 |      1440.0000 |    0.3700 |       2.6775 |      0.3925 | 1025.0000 |  6250.0000 |     8000.0000 |     22.3500 |       0.0000 |   0.0000 |      0.2372 |
| train     | none      |      0.0000 |      1440.0000 |    0.0000 |       3.0475 |      0.4375 |    0.0000 |     0.0000 |        0.0000 |      0.0000 |       0.0000 |   0.0000 |      0.0001 |
| train     | rolling   |      0.0000 |      1440.0000 |    0.2500 |       2.7975 |      0.3775 |  825.0000 |  6100.0000 |     8000.0000 |     20.8500 |       0.0000 |   0.0000 |      0.2261 |
| train     | sequence  |      0.0000 |      1440.0000 |    0.3175 |       2.7300 |      0.3950 |  900.0000 |  6150.0000 |     8000.0000 |     22.8500 |       0.0000 |   0.0000 |      1.3464 |
| train     | static    |      0.0000 |      1440.0000 |    0.2025 |       2.8450 |      0.3575 |  750.0000 |  4350.0000 |     8000.0000 |     18.7000 |       0.2500 |   0.0000 |      0.1669 |

## REACT • growth, ranking and calibration

**First-issue design.** Frozen two-level U-Nets use 23 direct inputs or 28 guided inputs, including three simulated footprints and two arrival channels. The guided v1 branch adds a physics prior in logit space. v2 learns the contribution of the physics channels. Soft gating multiplies cumulative scores by a growth probability raised to 1.5. We also measured powers 1 and 0 at the same 0.24 spatial threshold to isolate score suppression.

The 2019 development-training registry has 573 lead rows from 174 wildfire incidents. Phase 3 three-fold held-out network logits and logistic scores, grouped by incident, feed new logistic heads. Heads are small postprocessors. No neural backbone was refit. These are training-only scores for selection, without a further independent calibration fold. Conditional heads fit pixels only on rows with native growth. Joint estimates multiply these conditional probabilities by the corresponding fitted growth probability. Calibration is approximate after pooling and under shift. Fusion can ignore the guided net and the anisotropic and grouped footprint bits through fitted coefficients. No fixed residual is required of this head.

For each lead, fit regularized logistic regression with C=0.5 and an intercept. Use inverse within-incident row counts, divide pixel weights by eligible pixel count, sample every seventh valid pixel and normalize weights to mean one. The first-issue event head recalibrates the original OOF logistic margin. Direct_cal uses just the direct logit. Fusion, adaptive and joint use the direct and guided logits and two optional physics bits. Adaptive varies the decision gate. Fusion and adaptive share scores. The growth-aware objective selects each next lead in temporal order by 0.65 growth IoU + 0.35 cumulative IoU − 0.08 false growth. Brier is fixed over the decisions for a given score model. Try thresholds 0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32 and 0.40. Adaptive also tries gates 0, 0.45, 0.55, 0.65, 0.75 and 0.85. All six heads froze before their 2023 scoring run. No 2023 tuning loop.

| head       |   h |   pixel |   gate |
|:-----------|----:|--------:|-------:|
| direct_cal |  12 |  0.2000 | 0.0000 |
| direct_cal |  24 |  0.2400 | 0.0000 |
| direct_cal |  36 |  0.2400 | 0.0000 |
| direct_cal |  48 |  0.2800 | 0.0000 |
| fusion     |  12 |  0.2400 | 0.0000 |
| fusion     |  24 |  0.2000 | 0.0000 |
| fusion     |  36 |  0.2000 | 0.0000 |
| fusion     |  48 |  0.4000 | 0.0000 |
| joint      |  12 |  0.2400 | 0.0000 |
| joint      |  24 |  0.2400 | 0.0000 |
| joint      |  36 |  0.2000 | 0.0000 |
| joint      |  48 |  0.4000 | 0.0000 |
| adaptive   |  12 |  0.1600 | 0.6500 |
| adaptive   |  24 |  0.2000 | 0.6500 |
| adaptive   |  36 |  0.2000 | 0.8500 |
| adaptive   |  48 |  0.4000 | 0.8500 |
| single     |  12 |  0.2400 | 0.0000 |
| single     |  24 |  0.2800 | 0.0000 |
| single     |  36 |  0.2000 | 0.0000 |
| history    |  12 |  0.1600 | 0.0000 |
| history    |  24 |  0.2800 | 0.0000 |
| history    |  36 |  0.2400 | 0.0000 |

```python
def head(z, gate, seed, cfg):
    if len(z) > len(cfg["pixels"]) or len(z) != len(gate):
        raise ValueError("Unsupported forecast length")
    g = cumulative(np.array([expit(linear(r, b)) for r, b in zip(gate, cfg["event"])]))
    q = np.stack([expit(linear(r, b)) for r, b in zip(z, cfg["pixels"])])
    if cfg["conditional"]:
        q *= g[:, None, None]
    p = cumulative(q) * (~seed)
    return p, g


def decide(p, g, cfg):
    threshold, gate = np.asarray(cfg["cuts"][: len(p)]).T
    return np.logical_or.accumulate((p >= threshold[:, None, None]) & (g >= gate)[:, None, None], axis=0)
```

**Scoring.** Use 181 first-issue tiles, 634 rows and 178 incidents on 2023 wildfire development data. Project by cell overlap to fully covered native 300 m pixels. Vote at 0.5 after thresholding on the 100 m grid. Retain the observed seed. Growth IoU and average precision (pixel_ap) require positive growth. Recall asks whether any new cell is forecast when growth occurs. Hit additionally requires correct spatial overlap. False growth asks the same any-forecast question on no-growth rows. MAE covers total area in km². Angle uses a 50 m minimum displacement and is reported with eligibility counts. Brier and ten-bin expected calibration error (ECE) use valid initially free pixels within each row, followed by incident averaging. ECE is an average of local absolute errors. The reliability figure instead pools pixels and omits bins with fewer than 30 examples.

h=0 means the all-lead incident mean. n columns list eligible incidents for each relevant endpoint. Four first-issue rows and three second-issue rows have no free support. Phase 5 counted these as true negatives by construction, so we preserve that convention here and give the exclusion sensitivity below. Brier and ECE exclude such rows. The prospective locked protocol drops them from false growth.

| model      |   h |   n |   n_growth |   n_false_growth |   n_direction |   n_brier |    iou |   growth |   false_growth |   recall |    hit |    mae |   direction |   pixel_ap |   brier |    ece |
|:-----------|----:|----:|-----------:|-----------------:|--------------:|----------:|-------:|---------:|---------------:|---------:|-------:|-------:|------------:|-----------:|--------:|-------:|
| adaptive   |   0 | 178 |        145 |               64 |           114 |       177 | 0.5115 |   0.1685 |         0.3659 |   0.7082 | 0.6927 | 2.8242 |     72.6175 |     0.4535 |  0.0780 | 0.0978 |
| direct_cal |   0 | 178 |        145 |               64 |           130 |       177 | 0.5118 |   0.1869 |         0.7122 |   0.8812 | 0.8078 | 2.7832 |     71.6652 |     0.4840 |  0.0790 | 0.0986 |
| direct_net |   0 | 178 |        145 |               64 |           138 |       177 | 0.4515 |   0.2220 |         0.9531 |   0.9845 | 0.9341 | 3.0784 |     72.4195 |     0.4849 |  0.0790 | 0.0971 |
| fusion     |   0 | 178 |        145 |               64 |           131 |       177 | 0.4809 |   0.1930 |         0.8438 |   0.9213 | 0.8459 | 3.0292 |     73.3858 |     0.4535 |  0.0780 | 0.0978 |
| guided_net |   0 | 178 |        145 |               64 |           140 |       177 | 0.4226 |   0.2053 |         0.9688 |   0.9977 | 0.9286 | 3.1441 |     80.1353 |     0.4182 |  0.0795 | 0.1008 |
| joint      |   0 | 178 |        145 |               64 |           128 |       177 | 0.4931 |   0.1908 |         0.7747 |   0.9247 | 0.8413 | 2.9447 |     76.3310 |     0.4511 |  0.0777 | 0.0975 |
| v1         |   0 | 178 |        145 |               64 |           129 |       177 | 0.4850 |   0.1799 |         0.5443 |   0.7986 | 0.7633 | 2.9770 |     77.7197 |     0.4182 |  0.0795 | 0.1008 |
| v2         |   0 | 178 |        145 |               64 |           118 |       177 | 0.5563 |   0.1485 |         0.3281 |   0.6555 | 0.6095 | 3.0363 |     77.7197 |     0.4776 |  0.0796 | 0.0883 |
| v2_linear  |   0 | 178 |        145 |               64 |           126 |       177 | 0.5437 |   0.1637 |         0.4076 |   0.7460 | 0.6814 | 3.0807 |     77.9136 |     0.4776 |  0.0790 | 0.0897 |
| v2_open    |   0 | 178 |        145 |               64 |           134 |       177 | 0.5013 |   0.2032 |         0.7435 |   0.9115 | 0.8353 | 3.2560 |     80.0613 |     0.4776 |  0.0794 | 0.0964 |
| adaptive   |  12 | 178 |        115 |               64 |            17 |       177 | 0.6685 |   0.0244 |         0.0781 |   0.1652 | 0.1391 | 1.7644 |     89.4504 |     0.3892 |  0.0519 | 0.0684 |
| direct_cal |  12 | 178 |        115 |               64 |            48 |       177 | 0.6515 |   0.0877 |         0.5781 |   0.5913 | 0.4826 | 1.7186 |     79.2526 |     0.4374 |  0.0525 | 0.0672 |
| direct_net |  12 | 178 |        115 |               64 |            93 |       177 | 0.4949 |   0.1910 |         0.9531 |   0.9652 | 0.8913 | 2.0288 |     75.1535 |     0.4387 |  0.0513 | 0.0753 |
| fusion     |  12 | 178 |        115 |               64 |            70 |       177 | 0.6345 |   0.0752 |         0.7656 |   0.7652 | 0.5522 | 1.7032 |     76.9415 |     0.3892 |  0.0519 | 0.0684 |
| guided_net |  12 | 178 |        115 |               64 |           107 |       177 | 0.4642 |   0.1427 |         0.9688 |   1.0000 | 0.8478 | 2.0043 |     85.1438 |     0.3516 |  0.0528 | 0.0805 |
| joint      |  12 | 178 |        115 |               64 |            65 |       177 | 0.6459 |   0.0720 |         0.6406 |   0.7565 | 0.5348 | 1.6905 |     77.0786 |     0.3878 |  0.0518 | 0.0692 |
| v1         |  12 | 178 |        115 |               64 |            63 |       177 | 0.5901 |   0.0863 |         0.3906 |   0.5652 | 0.4739 | 1.7532 |     84.9449 |     0.3516 |  0.0528 | 0.0805 |
| v2         |  12 | 178 |        115 |               64 |            24 |       177 | 0.6709 |   0.0348 |         0.1406 |   0.3043 | 0.2565 | 1.9370 |     69.2906 |     0.4161 |  0.0531 | 0.0587 |
| v2_linear  |  12 | 178 |        115 |               64 |            42 |       177 | 0.6669 |   0.0645 |         0.1875 |   0.4696 | 0.3609 | 1.9062 |     79.1976 |     0.4161 |  0.0525 | 0.0596 |
| v2_open    |  12 | 178 |        115 |               64 |            71 |       177 | 0.6174 |   0.1366 |         0.5781 |   0.7304 | 0.6130 | 1.9603 |     87.8726 |     0.4161 |  0.0522 | 0.0686 |
| adaptive   |  24 | 161 |        126 |               35 |           105 |       160 | 0.4317 |   0.2145 |         0.8571 |   0.9206 | 0.9048 | 3.0614 |     74.6855 |     0.4790 |  0.0797 | 0.1008 |
| direct_cal |  24 | 161 |        126 |               35 |           100 |       160 | 0.4675 |   0.2011 |         0.9429 |   0.9683 | 0.9127 | 2.7296 |     69.8215 |     0.4979 |  0.0807 | 0.1017 |
| direct_net |  24 | 161 |        126 |               35 |           108 |       160 | 0.4377 |   0.2146 |         0.9429 |   0.9841 | 0.9246 | 3.0393 |     76.5649 |     0.4985 |  0.0807 | 0.0986 |
| fusion     |  24 | 161 |        126 |               35 |           112 |       160 | 0.4118 |   0.2282 |         0.9714 |   1.0000 | 0.9762 | 3.1148 |     74.7181 |     0.4790 |  0.0797 | 0.1008 |
| guided_net |  24 | 161 |        126 |               35 |           116 |       160 | 0.4046 |   0.2209 |         0.9714 |   0.9921 | 0.9603 | 3.1726 |     76.1723 |     0.4493 |  0.0807 | 0.1019 |
| joint      |  24 | 161 |        126 |               35 |           103 |       160 | 0.4412 |   0.2226 |         0.9714 |   1.0000 | 0.9524 | 2.8009 |     79.2397 |     0.4820 |  0.0793 | 0.1007 |
| v1         |  24 | 161 |        126 |               35 |            94 |       160 | 0.4433 |   0.1824 |         0.7429 |   0.7976 | 0.7817 | 3.0810 |     75.0740 |     0.4493 |  0.0807 | 0.1019 |
| v2         |  24 | 161 |        126 |               35 |            64 |       160 | 0.5628 |   0.1473 |         0.3429 |   0.6230 | 0.5556 | 2.8817 |     78.3122 |     0.4941 |  0.0828 | 0.0905 |
| v2_linear  |  24 | 161 |        126 |               35 |            73 |       160 | 0.5445 |   0.1603 |         0.5143 |   0.6905 | 0.6270 | 2.9043 |     76.3914 |     0.4941 |  0.0818 | 0.0917 |
| v2_open    |  24 | 161 |        126 |               35 |           103 |       160 | 0.4889 |   0.2131 |         0.9429 |   0.9524 | 0.8810 | 3.0195 |     79.0541 |     0.4941 |  0.0808 | 0.0967 |
| adaptive   |  36 | 147 |        119 |               28 |           101 |       146 | 0.4137 |   0.2358 |         0.8214 |   0.9412 | 0.9244 | 3.5421 |     78.0028 |     0.5136 |  0.0950 | 0.1176 |
| direct_cal |  36 | 147 |        119 |               28 |           110 |       146 | 0.4027 |   0.2464 |         0.9643 |   1.0000 | 0.9580 | 3.6964 |     71.8531 |     0.5323 |  0.0968 | 0.1206 |
| direct_net |  36 | 147 |        119 |               28 |           110 |       146 | 0.4027 |   0.2465 |         0.9643 |   1.0000 | 0.9580 | 3.6983 |     71.9100 |     0.5332 |  0.0978 | 0.1129 |
| fusion     |  36 | 147 |        119 |               28 |           109 |       146 | 0.3707 |   0.2534 |         0.9643 |   1.0000 | 0.9748 | 4.1195 |     74.9357 |     0.5136 |  0.0950 | 0.1176 |
| guided_net |  36 | 147 |        119 |               28 |           112 |       146 | 0.3772 |   0.2427 |         0.9643 |   1.0000 | 0.9748 | 3.7932 |     76.9249 |     0.4806 |  0.0970 | 0.1138 |
| joint      |  36 | 147 |        119 |               28 |           110 |       146 | 0.3723 |   0.2532 |         0.9643 |   1.0000 | 0.9832 | 4.1636 |     74.9835 |     0.5086 |  0.0948 | 0.1171 |
| v1         |  36 | 147 |        119 |               28 |           105 |       146 | 0.3975 |   0.2304 |         0.8214 |   0.9412 | 0.9244 | 3.7583 |     77.3276 |     0.4806 |  0.0970 | 0.1138 |
| v2         |  36 | 147 |        119 |               28 |            96 |       146 | 0.4773 |   0.2127 |         0.7143 |   0.8824 | 0.8487 | 3.5829 |     77.8972 |     0.5411 |  0.0962 | 0.1071 |
| v2_linear  |  36 | 147 |        119 |               28 |           101 |       146 | 0.4559 |   0.2289 |         0.8214 |   0.9412 | 0.8992 | 3.6692 |     79.5995 |     0.5411 |  0.0955 | 0.1080 |
| v2_open    |  36 | 147 |        119 |               28 |           111 |       146 | 0.4144 |   0.2411 |         0.9643 |   0.9832 | 0.9412 | 3.9955 |     79.4447 |     0.5411 |  0.0951 | 0.1114 |
| adaptive   |  48 | 136 |        113 |               23 |            95 |       135 | 0.4054 |   0.2480 |         0.8261 |   0.9381 | 0.9204 | 3.6754 |     71.1691 |     0.5206 |  0.1069 | 0.1288 |
| direct_cal |  48 | 136 |        113 |               23 |           103 |       135 | 0.3946 |   0.2543 |         0.9565 |   1.0000 | 0.9558 | 3.9021 |     69.3332 |     0.5453 |  0.1092 | 0.1326 |
| direct_net |  48 | 136 |        113 |               23 |           104 |       135 | 0.3749 |   0.2580 |         0.9565 |   1.0000 | 0.9735 | 4.5000 |     66.5822 |     0.5457 |  0.1100 | 0.1233 |
| fusion     |  48 | 136 |        113 |               23 |           103 |       135 | 0.3750 |   0.2706 |         0.9565 |   1.0000 | 0.9735 | 4.0361 |     68.8232 |     0.5206 |  0.1069 | 0.1288 |
| guided_net |  48 | 136 |        113 |               23 |           106 |       135 | 0.3627 |   0.2626 |         0.9565 |   1.0000 | 0.9735 | 4.4011 |     74.7810 |     0.4868 |  0.1093 | 0.1242 |
| joint      |  48 | 136 |        113 |               23 |           103 |       135 | 0.3777 |   0.2720 |         0.9565 |   1.0000 | 0.9823 | 4.0391 |     68.9273 |     0.5164 |  0.1067 | 0.1280 |
| v1         |  48 | 136 |        113 |               23 |           103 |       135 | 0.3666 |   0.2586 |         0.9130 |   0.9735 | 0.9558 | 4.4302 |     75.7073 |     0.4868 |  0.1093 | 0.1242 |
| v2         |  48 | 136 |        113 |               23 |           105 |       135 | 0.4018 |   0.2523 |         0.9130 |   0.9735 | 0.9381 | 4.5394 |     72.8494 |     0.5566 |  0.1068 | 0.1200 |
| v2_linear  |  48 | 136 |        113 |               23 |           109 |       135 | 0.3902 |   0.2547 |         0.9565 |   1.0000 | 0.9646 | 4.7042 |     72.8416 |     0.5566 |  0.1068 | 0.1216 |
| v2_open    |  48 | 136 |        113 |               23 |           109 |       135 | 0.3805 |   0.2656 |         0.9565 |   1.0000 | 0.9646 | 4.9781 |     71.6203 |     0.5566 |  0.1080 | 0.1270 |

### Why the trade-off remains

Only 3,676 of 65,310 free native pixel observations are positive at 12 h (5.63%). At 48 h the count is 7,104 of 50,666 (14.02%). Short leads are sparse. The v2 gate cuts false growth from 74.35% with power zero to 32.81% with power 1.5, while growth IoU drops from 0.2032 to 0.1485. Multiplying a tile's probabilities by a positive scalar preserves within-row ranking. AP stays 0.4776 at all three powers. Long leads accumulate both scores and earlier binary decisions, and their cohort is different. The v2 false-growth rate reaches 91.30% among 23 eligible 48 h incidents. Thresholds alone cannot repair poor ranking.

Compared with v1, adaptive gains +0.0265 cumulative IoU, +0.0353 AP, −0.0016 Brier and −0.1528 km² MAE. Growth IoU changes by −0.0114 [−0.0254, +0.0022]. Recall falls by 0.0904 [0.0521, 0.1302] in magnitude. Direct U-Net's 0.2220 growth IoU comes with 95.31% false growth. The calibrated direct model loses some overlap. The joint model is better on Brier than v1 yet still gives 77.47% false growth. No defensible across-the-board replacement emerged.

![Forecast metrics and calibrated reliability](tradeoffs.png)

**Failure inspection.** In NJ3999007442620230411 at 12 h, v1 forecasts 24 new native cells for 22 observed, growth IoU 0.533 and AP 0.670. v2 gives AP 0.672, peak projected score 0.0237 and zero new cells. Removing the gate raises the peak to 0.0960 while still proposing zero. Thus the original attribution to the gate alone is too strong. Adaptive has AP 0.732 and still misses growth. The image shows the native support, navy seed, orange growth and a v2 score scale up to its cutoff. Scores shown are projected after inference.

![Matched footprint example](prediction.png)

Among growing tile-leads, zero counts no overlap, ranked requires zero overlap and AP ≥0.5, and silent requires AP ≥0.5 with no proposed new cells.

| model      |   h |   zero |   ranked |   silent |
|:-----------|----:|-------:|---------:|---------:|
| adaptive   |  12 |    100 |       32 |       32 |
| adaptive   |  24 |     12 |        4 |        4 |
| adaptive   |  36 |      9 |        4 |        4 |
| adaptive   |  48 |      9 |        3 |        3 |
| direct_cal |  12 |     60 |       19 |       19 |
| direct_cal |  24 |     12 |        1 |        1 |
| direct_cal |  36 |      5 |        0 |        0 |
| direct_cal |  48 |      5 |        0 |        0 |
| v1         |  12 |     61 |       16 |       16 |
| v1         |  24 |     28 |       10 |       10 |
| v1         |  36 |      9 |        3 |        3 |
| v1         |  48 |      5 |        1 |        1 |
| v2         |  12 |     86 |       29 |       29 |
| v2         |  24 |     57 |       19 |       19 |
| v2         |  36 |     18 |        7 |        6 |
| v2         |  48 |      7 |        2 |        2 |
| v2_open    |  12 |     45 |       12 |       12 |
| v2_open    |  24 |     15 |        1 |        1 |
| v2_open    |  36 |      7 |        1 |        1 |
| v2_open    |  48 |      4 |        0 |        0 |

**Excluding no-space rows** gives the following all-lead initial false-growth sensitivity.

| model      |   fpr_free_only |
|:-----------|----------------:|
| adaptive   |          0.3717 |
| direct_cal |          0.7235 |
| direct_net |          0.9683 |
| fusion     |          0.8571 |
| guided_net |          0.9841 |
| joint      |          0.7870 |
| v1         |          0.5529 |
| v2         |          0.3333 |
| v2_linear  |          0.4140 |
| v2_open    |          0.7553 |

### Matched second-observation forecasts

At the second observed FEDS state, exactly 12 h after the first, issue new forecasts for +12, +24 and +36 h when labels exist. Each pair sees the same current weather, current FRP, static features and current footprint. Single uses a frozen direct score, distance, local density and downwind feature. History adds log(1 + newly observed cells / previous cells), exponential proximity to the recent front and directional alignment with the previous-to-recent centroid vector. No further fire or weather observation enters these features. Both use identical fitting procedures and independently trained cutoffs. The event estimates for these ungated heads use direct score maxima and means, area and FRP, plus the recent rate for history. Because the cutoffs were learned separately the contrast covers the entire procedure.

Use 396 train rows from 147 incidents with archived fold-specific weights. Development has 453 rows on 164 tiles, 161 incidents. Earlier observations are treated as available at their stated issue times. Actual product delivery delay was not measured. History reduces false growth by 13.33 points but decreases growth IoU by 0.0152 and recall by 0.0385. There is no AP gain. These are reissues with a later starting perimeter. They do not predict the first twelve hours of the incident.

| model   |   h |   n |   n_growth |   n_false_growth |   n_direction |   n_brier |    iou |   growth |   false_growth |   recall |    hit |    mae |   direction |   pixel_ap |   brier |    ece |
|:--------|----:|----:|-----------:|-----------------:|--------------:|----------:|-------:|---------:|---------------:|---------:|-------:|-------:|------------:|-----------:|--------:|-------:|
| history |   0 | 161 |        117 |               65 |            81 |       160 | 0.6679 |   0.2002 |         0.7692 |   0.9302 | 0.8896 | 1.6747 |     81.7898 |     0.4834 |  0.0533 | 0.0705 |
| single  |   0 | 161 |        117 |               65 |            78 |       160 | 0.6478 |   0.2154 |         0.9026 |   0.9687 | 0.9259 | 1.6567 |     75.7002 |     0.4859 |  0.0544 | 0.0740 |
| history |  12 | 161 |         97 |               65 |            55 |       160 | 0.7026 |   0.2051 |         0.7538 |   0.9124 | 0.8763 | 1.3718 |     78.9523 |     0.4753 |  0.0382 | 0.0498 |
| single  |  12 | 161 |         97 |               65 |            42 |       160 | 0.7636 |   0.1598 |         0.8000 |   0.9072 | 0.8299 | 1.1516 |     65.5693 |     0.4771 |  0.0387 | 0.0518 |
| history |  24 | 147 |        104 |               44 |            57 |       146 | 0.6641 |   0.2086 |         0.6818 |   0.9135 | 0.8942 | 1.6711 |     77.8622 |     0.5062 |  0.0580 | 0.0790 |
| single  |  24 | 147 |        104 |               44 |            37 |       146 | 0.5998 |   0.2471 |         0.9773 |   1.0000 | 0.9808 | 1.7657 |     69.1120 |     0.5223 |  0.0595 | 0.0831 |
| history |  36 | 136 |        102 |               34 |            71 |       135 | 0.5991 |   0.2149 |         0.7353 |   0.9608 | 0.9118 | 2.1693 |     81.7472 |     0.5107 |  0.0736 | 0.0931 |
| single  |  36 | 136 |        102 |               34 |            48 |       135 | 0.5148 |   0.2593 |         0.9706 |   1.0000 | 0.9902 | 2.3704 |     79.6704 |     0.5173 |  0.0752 | 0.0976 |

| model   |   fpr_free_only |
|:--------|----------------:|
| history |          0.7812 |
| single  |          0.9167 |

## Archived forecast pilot • 10 incidents, two cycles

[NOAA GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) offers global coverage. Its [1° pressure product](https://www.nco.ncep.noaa.gov/pmb/products/gfs/) is inexpensive to subset at three-hour leads. [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) offers 3 km hourly updates, preferable for a finer US study at greater storage and preprocessing cost. No HRRR files were downloaded. Both require matching the original cycle and release to the fire issue. Treating the analysis valid at a future time as a forecast would leak information.

Choose the two most frequent distinct 2023 development issue times, one tile per incident, five incidents each. The 31 March 12 UTC GFS cycle used f006–f018, latest archive timestamp 15:36:19 before the 19 UTC issue. The 16 August 00 UTC cycle used f009–f018, latest timestamp 03:38:12 before 09 UTC. Nine byte-range GRIB subsets totaled 2,785,414 B excluding indexes. Check cycle and validity in band tags. The later of object and index Last-Modified serves as a conservative availability proxy for these files. It is an archive observation, without an operational delivery guarantee.

Sample the nearest 1° point to each projected tile center, convert earth-relative U/V to speed and meteorological from-direction with grid rotation, and carry the last valid archived lead forward for less than three hours. Inference requires timezone-aware initialization ≤ availability ≤ issue and exact hourly validity covering each step. Forecast kind, shape, continuity, speed and direction are validated. The caller remains responsible for source provenance. Only the 10 m wind replaces persisted forcing in the simulated channels. The instantaneous network inputs stay fixed. Moistures remain at issue values. 2 m temperature, humidity and precipitation were extracted for feasibility. Accumulation periods vary and were retained as metadata. No unsupported moisture or wind-height conversion was fitted. Historical replay uses subsequent analysis wind and moisture as a diagnostic only.

| model       |   h |   n |   n_growth |   n_false_growth |   n_direction |   n_brier |    iou |   growth |   false_growth |   recall |    hit |    mae |   direction |   pixel_ap |   brier |    ece |
|:------------|----:|----:|-----------:|-----------------:|--------------:|----------:|-------:|---------:|---------------:|---------:|-------:|-------:|------------:|-----------:|--------:|-------:|
| diagnostic  |  12 |  10 |         10 |                0 |             5 |        10 | 0.4901 |   0.0540 |            — |   0.5000 | 0.5000 | 3.3210 |     61.5164 |     0.3061 |  0.0932 | 0.0970 |
| gfs         |  12 |  10 |         10 |                0 |             5 |        10 | 0.4909 |   0.0535 |            — |   0.5000 | 0.5000 | 3.3030 |     61.9153 |     0.2969 |  0.0934 | 0.0982 |
| persistence |  12 |  10 |         10 |                0 |             5 |        10 | 0.4902 |   0.0564 |            — |   0.5000 | 0.5000 | 3.3390 |     61.6954 |     0.2968 |  0.0935 | 0.0990 |

Wind-speed MAE against the archived analysis fell from 2.8805 to 1.2590 m/s. The mean absolute change in v1 pixel scores was 0.00349. GFS growth IoU changed −0.00298 [−0.01228, +0.00254]. Replay also failed to improve growth. All ten events grew, so there is no false-alarm denominator. Nominal incident intervals cannot capture independent cycle variation with two cycles. This is a feasibility check. Keep issue persistence.

## PREVENT • geographic calibration and reporting coverage

The extended registry matched every original column and row before joining causes. Among 13,528 usable starts there are 10,198 Human, 3,306 Lightning and 24 Under Invest. Exclusions involve dates, chronology and bounding coordinates. Of the retained starts 2,731 have identical ignition and discovery timestamps, a warning about imputed or coarse times. Coordinate digits do not establish accuracy. No validated horizontal error distribution is supplied. Among 5,699 circle memberships 4,363 occur June–September. A ±1 km annulus about each 40 km boundary contains 433 records across sites, including points just outside. This quantifies sensitivity to placement. It is not evidence of a 1 km error model.

| site      | season   |    n |   human |   lightning |   uncertain |   edge1km |   rounded |
|:----------|:---------|-----:|--------:|------------:|------------:|----------:|----------:|
| medford   | Jun-Sep  | 1580 |    1154 |         426 |           0 |       145 |         4 |
| medford   | Oct-May  |  457 |     426 |          31 |           0 |        35 |         0 |
| roseburg  | Jun-Sep  |  720 |     569 |         150 |           1 |        47 |         2 |
| roseburg  | Oct-May  |  205 |     187 |          17 |           1 |        12 |         1 |
| klamath   | Jun-Sep  |  425 |     255 |         169 |           1 |        31 |         1 |
| klamath   | Oct-May  |  131 |     122 |           9 |           0 |        11 |         0 |
| bend      | Jun-Sep  |  201 |     138 |          63 |           0 |         6 |         0 |
| bend      | Oct-May  |   92 |      85 |           7 |           0 |         9 |         0 |
| pendleton | Jun-Sep  |   92 |      55 |          37 |           0 |         8 |         0 |
| pendleton | Oct-May  |   16 |      16 |           0 |           0 |         0 |         0 |
| eugene    | Jun-Sep  |  596 |     544 |          50 |           2 |        40 |         0 |
| eugene    | Oct-May  |  201 |     199 |           2 |           0 |        12 |         0 |
| burns     | Jun-Sep  |    7 |       2 |           5 |           0 |         2 |         0 |
| burns     | Oct-May  |    1 |       1 |           0 |           0 |         0 |         0 |
| baker     | Jun-Sep  |  143 |      42 |         101 |           0 |        17 |         0 |
| baker     | Oct-May  |   22 |      17 |           5 |           0 |         1 |         0 |
| coos      | Jun-Sep  |  396 |     391 |           5 |           0 |        20 |         1 |
| coos      | Oct-May  |  148 |     147 |           1 |           0 |         5 |         0 |
| hillsboro | Jun-Sep  |  203 |     189 |          13 |           1 |        27 |         0 |
| hillsboro | Oct-May  |   63 |      61 |           2 |           0 |         5 |         0 |

**Models.** LightGBM was fitted on eight sites in 2010–17 and calibrated in 2018–19. Medford and Pendleton were unseen by that model. The p rows give the original predictions. Local fits one odds intercept per site on 2018–19, shrinking the mean target toward the original mean with 365 pseudo-days. Solve mean(sigmoid(logit(p)+b)) = (observed count + 365 × mean(p))/(days + 365). The 365-day strength is a fixed modeling assumption. Geographic local uses previously unused site records and measures adaptation. Only the original p row is zero-shot. Both score 2020–23, with temporal reporting for the eight familiar sites. Retain the full natural calendar. The outside flag is the share of records with any predictor outside the original training range. It is a warning only. The separate geographic flag always marks the two transfer sites.

| split      | site      | season   | method   |     n |   prevalence |   score |   brier |    ece |     ap |    auc |   outside |
|:-----------|:----------|:---------|:---------|------:|-------------:|--------:|--------:|-------:|-------:|-------:|----------:|
| geographic | All       | All      | p        |  2922 |       0.1239 |  0.0700 |  0.0945 | 0.0539 | 0.4195 | 0.8494 |    0.0195 |
| geographic | All       | All      | local    |  2922 |       0.1239 |  0.1084 |  0.0790 | 0.0299 | 0.4819 | 0.8961 |    0.0195 |
| temporal   | All       | All      | p        | 11688 |       0.0720 |  0.0723 |  0.0601 | 0.0031 | 0.2309 | 0.8166 |    0.0069 |
| temporal   | All       | All      | local    | 11688 |       0.0720 |  0.0727 |  0.0585 | 0.0074 | 0.2708 | 0.8401 |    0.0069 |
| geographic | medford   | All      | p        |  1461 |       0.2320 |  0.0899 |  0.1718 | 0.1421 | 0.4992 | 0.8196 |    0.0349 |
| geographic | medford   | All      | local    |  1461 |       0.2320 |  0.1857 |  0.1424 | 0.0491 | 0.4992 | 0.8196 |    0.0349 |
| geographic | pendleton | All      | p        |  1461 |       0.0157 |  0.0501 |  0.0173 | 0.0343 | 0.0611 | 0.8048 |    0.0041 |
| geographic | pendleton | All      | local    |  1461 |       0.0157 |  0.0311 |  0.0155 | 0.0153 | 0.0611 | 0.8048 |    0.0041 |
| temporal   | baker     | All      | p        |  1461 |       0.0315 |  0.0519 |  0.0300 | 0.0204 | 0.1051 | 0.8167 |    0.0000 |
| temporal   | baker     | All      | local    |  1461 |       0.0315 |  0.0277 |  0.0292 | 0.0038 | 0.1051 | 0.8167 |    0.0000 |
| temporal   | bend      | All      | p        |  1461 |       0.0465 |  0.0625 |  0.0454 | 0.0251 | 0.0960 | 0.7095 |    0.0014 |
| temporal   | bend      | All      | local    |  1461 |       0.0465 |  0.0559 |  0.0448 | 0.0205 | 0.0960 | 0.7095 |    0.0014 |
| temporal   | burns     | All      | p        |  1461 |       0.0007 |  0.0343 |  0.0026 | 0.0337 | 0.0036 | 0.8110 |    0.0329 |
| temporal   | burns     | All      | local    |  1461 |       0.0007 |  0.0114 |  0.0009 | 0.0107 | 0.0036 | 0.8110 |    0.0329 |
| temporal   | coos      | All      | p        |  1461 |       0.1034 |  0.0885 |  0.0823 | 0.0156 | 0.2694 | 0.8025 |    0.0000 |
| temporal   | coos      | All      | local    |  1461 |       0.1034 |  0.1035 |  0.0820 | 0.0075 | 0.2694 | 0.8025 |    0.0000 |
| temporal   | eugene    | All      | p        |  1461 |       0.1437 |  0.1002 |  0.1066 | 0.0436 | 0.3668 | 0.8145 |    0.0000 |
| temporal   | eugene    | All      | local    |  1461 |       0.1437 |  0.1387 |  0.1039 | 0.0178 | 0.3668 | 0.8145 |    0.0000 |
| temporal   | hillsboro | All      | p        |  1461 |       0.0397 |  0.0879 |  0.0422 | 0.0482 | 0.1068 | 0.8067 |    0.0007 |
| temporal   | hillsboro | All      | local    |  1461 |       0.0397 |  0.0624 |  0.0380 | 0.0227 | 0.1068 | 0.8067 |    0.0007 |
| temporal   | klamath   | All      | p        |  1461 |       0.0746 |  0.0587 |  0.0670 | 0.0244 | 0.1495 | 0.7339 |    0.0110 |
| temporal   | klamath   | All      | local    |  1461 |       0.0746 |  0.0623 |  0.0669 | 0.0215 | 0.1495 | 0.7339 |    0.0110 |
| temporal   | roseburg  | All      | p        |  1461 |       0.1355 |  0.0942 |  0.1044 | 0.0413 | 0.3179 | 0.8004 |    0.0096 |
| temporal   | roseburg  | All      | local    |  1461 |       0.1355 |  0.1199 |  0.1022 | 0.0200 | 0.3179 | 0.8004 |    0.0096 |
| geographic | All       | Jun-Sep  | p        |   976 |       0.2623 |  0.1440 |  0.1889 | 0.1183 | 0.4635 | 0.7331 |    0.0574 |
| geographic | All       | Jun-Sep  | local    |   976 |       0.2623 |  0.2151 |  0.1509 | 0.0666 | 0.5244 | 0.8203 |    0.0574 |
| geographic | All       | Oct-May  | p        |  1946 |       0.0545 |  0.0329 |  0.0472 | 0.0216 | 0.3061 | 0.8501 |    0.0005 |
| geographic | All       | Oct-May  | local    |  1946 |       0.0545 |  0.0549 |  0.0429 | 0.0151 | 0.3466 | 0.8917 |    0.0005 |
| temporal   | All       | Jun-Sep  | p        |  3904 |       0.1496 |  0.1578 |  0.1189 | 0.0122 | 0.2655 | 0.7075 |    0.0200 |
| temporal   | All       | Jun-Sep  | local    |  3904 |       0.1496 |  0.1588 |  0.1149 | 0.0099 | 0.3137 | 0.7460 |    0.0200 |
| temporal   | All       | Oct-May  | p        |  7784 |       0.0330 |  0.0294 |  0.0306 | 0.0052 | 0.1126 | 0.8170 |    0.0004 |
| temporal   | All       | Oct-May  | local    |  7784 |       0.0330 |  0.0295 |  0.0302 | 0.0070 | 0.1328 | 0.8418 |    0.0004 |

Medford prevalence is 23.20% vs Pendleton 1.57%. The original means were 8.99% and 5.01%. Adapted means become 18.57% and 3.11%. Location shifts explain part of the calibration gap. Applying an odds intercept preserves within-site ranking, so the pooled AP gain reflects cross-site ordering. The original model's temporal ECE of 0.0031 rises to 0.0074 despite better Brier. Even after adjustment Burns remains far above its observed frequency. A feature-range test misses much of this prevalence shift.

Paired local minus original Brier differences are −0.01554 [−0.02137, −0.01023] geographic and −0.00158 [−0.00229, −0.00095] temporal. Resample the 48 year-month blocks with replacement 5,000 times per split, retaining all sites and weighting by days. This preserves within-month dependence only. Two transfer sites cannot establish spatial generalization. The local mode stays optional. Human and lightning counts are descriptive. Daily district coverage, true absences, geolocation uncertainty, source-specific exposure and cause ascertainment remain unresolved.

![Study-site calibration](sites.png)

Keep relative vulnerability, recorded circle-day probability, applicability and uncertainty separate. A probability of at least one recorded event anywhere inside a circle cannot be divided by its area to estimate latent cell ignition. The cell field remains null.

## Dataset card • Phase 5.1

| Source | Footprint and permitted use in this study | Limitations and terms |
|---|---|---|
| [PyroStack v1, Kondur et al.](https://zenodo.org/records/20434804) | Historical FEDS, fuels, terrain and weather. Phase 3 cached 2019 wildfire training and 2023 development only. 174 and 178 incidents. | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transformed to 100 m windows. Labels scored on 300 m support. Initial anchoring and partial domains limit interpretation. |
| [Oregon ODF occurrence](https://data.oregon.gov/resource/fa7z-shhx) | Same 13,667 rows for 2010–23, adding human/lightning and general cause. SHA-256 60c451ec3d75a4bb4e543c2f62657121dcb420c394bcec3b5fc4524d94003d9f. Exact URL in odf.txt. | No explicit license field in cached Socrata metadata. No raw records redistributed. Verify downstream reuse terms. [ODF jurisdiction](https://www.oregon.gov/odf/fire/Pages/firestats.aspx) and [estimated times](https://gisapps.odf.oregon.gov/data/metadata/historicFires.pdf#page=8) limit ascertainment. |
| [NASA Langley POWER](https://registry.opendata.aws/nasa-power/) | Daily point data from December 2009 through 2023. Ten centers and URLs in reports/phase_5/odf_sources.json. Lagged features through D−2, no case-control sampling. | CC BY 4.0. Derived retrospective point features, with no guarantee of live release by issue. |
| [NOAA GFS via NODD](https://registry.opendata.aws/noaa-gfs-bdp-pds/) | Two 2023 cycles, nine GRIB subsets. URLs, SHA-256, accumulation intervals, byte offsets and release proxies recorded in gfs_sources.json. Point extracts in gfs.csv. | NODD public use. Transformed wind fields, highly coarse spatial support. No implied NOAA endorsement. |

The Oregon calendar includes all 51,130 site-days. ODF labels count reported estimated starts in a 40 km circle. No record means no recorded start. Fires outside protected land, delayed reports and location errors may be missing or misclassified. The static 1 km boundary band is a sensitivity diagnostic with no implied error distribution. No confidential locations or records are included in the models.

**Expansion decision.** Phase 5 added 71 usable 2014 events and 234 samples. The paired change from expanded vs current BCE was −0.010 growth IoU [−0.030, +0.010] and +0.010 cumulative IoU [−0.009, +0.029]. The new controlled evidence points to thresholding, lead time and site prevalence. It does not establish a training diversity bottleneck. No additional PyroStack years were acquired. All prior raw and derived data stay in place.

## Model card • Frozen choices and scope

| Component | Stable selection | Optional research modes | Fallback and limits |
|---|---|---|---|
| REACT | phase3_v1 logistic + guided_net, issue persistence. Platt slopes / intercepts 0.422280 / 0.577986 and 0.845357 / −0.175627. Gate ≥0.67 and pixels ≥0.20. Full precision in manifest. | phase5_v2 expanded_fusion (1.106420, 0.097985), power 1.5 and cutoff 0.24. phase51_v3 initial direct_cal, fusion, joint and adaptive. Later single and history use T+12 as new issue. | Reject incomplete or mistimed forecasts. Explicitly request persistence and label it on fallback. Missing prior frame can use the single head at the same second issue. No substitution for test scoring. |
| Physics | Frozen aniso 0.005 with wind 0.08, iso 0.004, grouped Rothermel ROS 0.2, WAF 0.7 with canopy, grass 0.25 and woody 2.0. | No new physics promoted. | Each 100 m simulation tick represents ten minutes. Physics is deterministic given inputs. |
| PREVENT | within_grid_rank_v1, cell ignition_probability remains null. | phase5_v2 calibrated LightGBM recorded estimated starts, phase51_v3 local odds adjustment. | Restrict to ten Oregon study circles. Suppress outside coverage. Use the relative map independently of circle probabilities. |
| CONTAIN | Phase 4 rolling MILP, Phase 5 both signal configuration, 18 candidate cells, 220 task ticks. | rolling with entropy penalty, linked, sequence, top64 and untreated control. | Deterministic greedy if solver fails. Missing optional signals contribute zero. Retain strict confirmation and finite inventory. No real deployment advice. |

**Operating boundary.** The 2023 cohort has been inspected. Results measure development behavior. Pixel entropy is Bernoulli entropy of the published score. It does not quantify model error, weather uncertainty or intervention effectiveness. The five-unit scenario, speeds, doses, stocks, replenishment times, synthetic assets, travel and decay rules are assumptions. Human review is required for interpretation. No operational safety or efficacy validation exists.

## Engineering checks, official scope and readiness

**Regression.** 122 passed in 14.85s. All 94 baseline tests are preserved. The 28 additional cases check confirmation, open gaps, resource changes, private rollouts, delay, vertex cuts, motion, temporal prefixes, probability bounds, guarded weather times, site adaptation cutoffs, archive extraction, checksum failure, schema compatibility and selected policy equivalence. The fresh offline extraction test loads all three versions. The shared scopes frontend/ and backend/ have no checkpoint diff.

| Measurement | Execution evidence |
|---|---|
| Hardware | NVIDIA GeForce RTX 4050 Laptop GPU, Python 3.11.9, torch 2.5.1+cu121. Three CPU workers for dispatch. No added runtime dependency. |
| Simulation | 2,157 case-policy-endpoint rows, 112.37 s wall time. Extra edge probe 5.15 s. Planner times appear per arm above. |
| REACT | Head fitting and input preparation 28.29 s, peak allocated CUDA tensors 116,745,728 bytes. Scoring 31.47 s, peak 350,776,832 bytes. GPU batches for frozen feature extraction. CPU per tile for exact Phase 3 comparison. |
| Precision check | Batched CUDA v1 changed mean MAE by 0.000253 km² relative to the archived CPU result. The final comparator uses the original CPU path and reproduces 2.976994 km². No model tuning followed this discrepancy. |
| Weather and ODF | Pilot extraction plus forecasting 3.65 s after download. Site audit and calibration about 0.64 s after input staging. |
| Wire examples | Single CPU examples on 2019 AR3584609352320190422. Stable 440 ms and adaptive 157 ms, including first-call overhead. These measurements are order-dependent. New-cell counts 0/315/407/516 vs 0/266/266/266. |

**Freeze.** The versioned release has 28 verified inference files and an embedded selection manifest. Archive size 3,342,237 bytes. Archive SHA-256 a3cd51df0bb249f09b41cfbd704add20911078d90c9b4de44b02315441ceea88. Manifest SHA-256 777231f83ba04bc79553dec79bb511631146a0f4046b84b681e5f0060414406d. The local program checks all three model families, dispatch adapter and generated v1 examples. The previous release files, experimental results and calibration choices remain accessible. Use explicit model identifiers. Inference requires the installed project environment.

### Official requirement mapping

This assessment uses the repository's Phase 1 and Phase 3 requirement mapping and the supplied checkpoint brief. It does not constitute external organizer acceptance.

| Requirement | Evidence and boundary |
|---|---|
| 64 × 64 at 100 m and 10 min | 40.96 km² simulator, ten-minute transitions, separate 12-hour observation support. |
| PREVENT | Environmental ranking available. Partial probability coverage only for defined Oregon recorded starts. Cell ignition unresolved. |
| REACT | Offline calibrated network and physics outputs with uncertainty and native scoring. Causal weather pilot and matched reissues available. |
| CONTAIN | Receding-horizon assignment with travel, supplies, interventions and strict endpoint. Simulated area changes only. Historical confirmation remains zero. |
| Hidden organizer inputs | Existing canonical adapters and strict shape and timing requirements kept. First-frame inference preserved. Unseen payloads remain untested. |
| Integrity and timing | Dated development before the submission deadline, cumulative masks, no new 2024 processing and no production UI or API changes. |

**Verdict.** Ready for offline handoff under the stated limitations. Scientific readiness is conditional. The primary predictor loses short-lead growth, weather evidence is small, the occurrence model is jurisdiction-specific and simulated containment is unconfirmed in the historical panel. These are material constraints on interpretation. Stop at Phase 5.1.

## Frozen evaluation protocol • authorization pending

**Status is locked.** This document grants no permission. No test runner is supplied. Evaluate only after the owner explicitly authorizes the single locked run. Do not use development readers to bypass the guard.

1. Before any test read, archive the authorization, exact clean code commit, environment and hashes of this protocol, split manifest, selection manifest and release. Verify the frozen bytes. Abort on drift. Record any technical failure and obtain a new decision before a restart. The designated split is chronological CONUS weather-ready v2. Aggregate inventory gives 203 test incidents, 104 wildfire and 99 prescribed. Membership is fixed. Only wildfire is primary. Report prescribed separately as transfer evidence.
2. Freeze **phase3_v1 logistic + guided_net** as the only learned primary. Comparators are persistence of the observed perimeter and the three frozen Phase 2.1 engines. No retuning, alternate seeds, subgroup model choice, future forcing, adaptive heads, second-issue methods or suppression. Use issue weather persistence. The other models in the archive are for development and demonstrations only. Neither Oregon occurrence nor simulated counterfactuals have a matching test target in FEDS.
3. Use the first observed footprint only. Reproduce the Phase 3 window rule at 64 × 64, 100 m north-up, ten-minute simulation ticks. Retain occupied legacy windows. Cover missed eight-connected initial components from observed centroids as in scripts/build_phase3.py. Use no future location to place windows. Keep all windows of each incident together. Require a valid observed seed, usable georeferencing, required channels, and weather at or before issue less than an hour old. Record exclusions with reasons, split counts and horizon coverage before scoring. Missing predictions on eligible rows are failures to report, never silent exclusions or substitutions.
4. Score consecutive available exact +12, +24, +36 and +48 h observations, stopping at the first missing or irregular step. Use only fully covered 300 m native cells valid at issue and target. Vote projected 100 m cumulative masks at overlap fraction ≥0.5, union the native issue mask, and project probabilities by area weights. Empty valid domains are missing. Keep no-free-space rows for cumulative IoU and area only, disclose counts, and use the same predeclared no-space convention for every comparator. Keep all no-growth rows that have free support. No fabricated ten-minute labels.
5. Co-primary endpoints are growth IoU on growing rows and false-growth fraction on nongrowing rows. Use the valid domain outside the initial footprint for new area. IoU is intersection divided by union. A positive forecast has any predicted new cell. Secondary metrics are cumulative IoU, growth recall, fraction hitting an observed new pixel, absolute total area error in km² (0.09 times the absolute native cell count difference), and unsigned centroid-angle error in degrees when both shifts are at least 50 m. Report direction coverage. For probabilities report average precision on positive rows and Brier and ten-bin equal-width ECE on all free support. ECE sums bin fractions times absolute mean forecast minus observed fraction, with 1 in the last bin. Give reliability counts and pooled bin means. Deterministic masks have no probability calibration claim.
6. For each endpoint average eligible window-lead rows within incident first, then equally across incidents. Also repeat within each horizon. Give counts for every denominator, failure log, means, raw per-incident results, and 95% percentile bootstrap intervals, 5,000 incident draws with replacement from sorted IDs using NumPy default_rng(2026) reset for each statistic. For paired deltas intersect valid incident, window and lead keys before averaging differences. Report absolute values as well as signed deltas versus each fixed comparator. No pooled cohort headline, multiplicity-based winner search or post-test model changes. Report hardware, latency, exclusions, all null results and deviations alongside the original freeze.

## Reproduction and integration

Use the existing repository and Python 3.11 environment. Verify the archive against reports/phase_5_1/release.json before extraction. Extract releases/phase51_v3.zip into an empty directory. It contains the phase3_v1 and phase5_v2 inference weights and phase51_v3 heads, site parameters and model_selection.json. The repository supplies the Python runtime code. No training data, downloads, network access or CUDA are required for inference. Fail closed on corruption.

```python
from pathlib import Path
import json
from fireline.selection.offline import verify, load_model, dispatch, react_v1

root = Path("unpacked")
manifest = json.loads((root / "model_selection.json").read_text())
verify(root, manifest)
stable = load_model(root=root)
candidate = load_model("phase51_v3", root, "adaptive")
# Inputs come from the existing canonical adapter.
p = stable.predict(scenario, issue_weather, frp, hours=48)
wire = react_v1(matching_envelope, p, stable, measured_ms)
sim = dispatch(case, "both")
```

The envelope must describe the same issue, grid, footprint and horizons. Adapter fields preserve v1 including hourly_series for an accepted forecast. The 1.1 simulation response remains available in fireline.contain.contract. The legacy fixture uses the existing v1 synthetic schema. Examples under integration/mocks/phase51 include a stable and experimental forecast, simulated response, circle estimate and uncertainty metadata. Existing routes and consumers are unchanged.

**Offline reanalysis.** From the repository root with PYTHONPATH set to the root, run the following modules with python -m in order. Each writes its own Phase 5.1 outputs except the read-only audit. Use a separate research checkout to regenerate outputs. Preserve the freeze by comparing new hashes before replacing anything.

1. scripts.p51_verify reads cached Phase 3 and 5 artifacts, CPU controls and frozen checkpoints.
2. scripts.p51_dispatch and scripts.p51_edges require local compact development cubes, cached tensors, Phase 3/5 registry tables and original models.
3. scripts.p51_heads uses original 2019 out-of-fold logits and fold weights. scripts.p51_score reads frozen heads and development tensors. These are separate invocations.
4. scripts.p51_weather uses the included point extract. Optional scripts.p51_archive downloads only the documented NOAA subsets. Use scripts.p51_weather --extract to regenerate the points with rasterio. scripts.p51_odf requires the original calendar and the exact odf.txt URL saved as artifacts/phase5/odf51.csv. Fail on registry drift.
5. scripts.p51_stats, scripts.p51_figures and scripts.p51_release regenerate comparisons, visuals and weights. Run python -m pytest -v -o "addopts=" for regression. scripts.p51_report builds the reports from completed outputs using Markdown and tabulate for reporting only.

Runtime and optimization timing are machine dependent. Stable forecast selection and contracts are frozen. A locked-test runner is deliberately absent.

## Exact Git lineage

Implementation and test history from Phase 4 checkpoint 746c44a through the report generator and final numerical verification. The documentation-only publication containing this report is identified externally by Git to avoid a self-referential commit hash.

```text
c93bed47c03d15466309264bdefcadc94efc153a feat(prevent): estimate Oregon recorded starts and verify versioned forecast inputs
378f068e9069f3a9bfcbfdf93b82c4b96d96ed39 feat(validation): measure physics recalibration, intervention lookahead and matched AI ablations
33fc031492b914bb08188b3520903f95ab379ff3 feat(react): evaluate multi-horizon losses, soft gates and learned physics fusion
f074a52bdf262d388a14ac3d01527da0e8536ca1 feat(release): finalize phase5_v2 bundle, ODF helper, hazard study and integration mocks
f417ca697b21aa70bce462794ef77b3f0c5ad89c docs(phase5): add dataset/model cards, release guide and consolidated report
aaafdec20dfd5045627ff30c6891c597bcd753e1 test(validation): reproduce frozen Phase 5 results and align direction support
019d7ab150c2063c31428ef7b757dfb3fbf52dcf feat(contain): audit strict endpoints and benchmark connected dispatch with two-step search
1dd7cd0f843e1e885526feb88be48f1d4463fcf7 feat(react): calibrate horizon-specific growth forecasts and compare FEDS history and archived GFS forcing
e810e5bc561b29fd41a4c57d9da4bd83d7e94584 feat(prevent): quantify geographic shift and evaluate known-site calibration with recorded causes
7624b9bddc0503fc96e3d4568eea35fb01fdf192 feat(release): freeze offline model selection, verify wire contracts and publish paired benchmarks
73746fa3885907a9eff88b588416b80a58f83268 test(contain): bound line feasibility and trace unresolved edges through another tick
631b32ea37bc522c5b94e397d314f4626a6e4e8c docs(validation): freeze evaluation protocol, cards and reproducible scientific report generator
```

## Statistical appendix • incident-paired 95% intervals

Each entry is model minus ref, followed by its percentile interval and eligible matched incident count. h=0 names the all-lead mean. Repeated zero differences in strict confirmation and observed time reflect the shared censoring limit. Resource units are meters, liters and kilometers as indicated. Timing is in seconds. The instantaneous sealed and gap controls are numerical probes and omit the counterfactual construction cost.

### REACT and weather • iou, growth, false_growth, recall

| study   |   h | ref         | model      | iou                              | growth                           | false_growth                    | recall                           |
|:--------|----:|:------------|:-----------|:---------------------------------|:---------------------------------|:--------------------------------|:---------------------------------|
| initial |   0 | v1          | adaptive   | +0.0265 [+0.0131, +0.0402] (178) | -0.0114 [-0.0254, +0.0022] (145) | -0.1784 [-0.2682, -0.0990] (64) | -0.0904 [-0.1302, -0.0521] (145) |
| initial |   0 | v1          | direct_cal | +0.0268 [+0.0087, +0.0446] (178) | +0.0069 [-0.0102, +0.0244] (145) | +0.1680 [+0.0560, +0.2773] (64) | +0.0826 [+0.0341, +0.1328] (145) |
| initial |   0 | v1          | direct_net | -0.0335 [-0.0565, -0.0110] (178) | +0.0421 [+0.0245, +0.0602] (145) | +0.4089 [+0.2930, +0.5208] (64) | +0.1859 [+0.1385, +0.2362] (145) |
| initial |   0 | v1          | fusion     | -0.0041 [-0.0218, +0.0120] (178) | +0.0130 [-0.0005, +0.0263] (145) | +0.2995 [+0.1966, +0.4076] (64) | +0.1227 [+0.0758, +0.1718] (145) |
| initial |   0 | v1          | guided_net | -0.0624 [-0.0834, -0.0424] (178) | +0.0254 [+0.0173, +0.0342] (145) | +0.4245 [+0.3177, +0.5299] (64) | +0.1991 [+0.1496, +0.2526] (145) |
| initial |   0 | v1          | joint      | +0.0081 [-0.0080, +0.0226] (178) | +0.0108 [-0.0036, +0.0246] (145) | +0.2305 [+0.1393, +0.3268] (64) | +0.1261 [+0.0842, +0.1720] (145) |
| initial |   0 | v1          | v2         | +0.0713 [+0.0461, +0.0979] (178) | -0.0314 [-0.0502, -0.0135] (145) | -0.2161 [-0.3229, -0.1094] (64) | -0.1431 [-0.1960, -0.0908] (145) |
| initial |   0 | v1          | v2_linear  | +0.0587 [+0.0346, +0.0836] (178) | -0.0162 [-0.0354, +0.0023] (145) | -0.1367 [-0.2461, -0.0260] (64) | -0.0526 [-0.1023, -0.0046] (145) |
| initial |   0 | v1          | v2_open    | +0.0163 [-0.0081, +0.0406] (178) | +0.0232 [+0.0017, +0.0443] (145) | +0.1992 [+0.0768, +0.3216] (64) | +0.1129 [+0.0575, +0.1678] (145) |
| initial |   0 | v2          | adaptive   | -0.0448 [-0.0666, -0.0232] (178) | +0.0200 [+0.0037, +0.0366] (145) | +0.0378 [-0.0430, +0.1094] (64) | +0.0527 [+0.0047, +0.1021] (145) |
| initial |   0 | v2          | direct_cal | -0.0445 [-0.0678, -0.0234] (178) | +0.0384 [+0.0221, +0.0546] (145) | +0.3841 [+0.2904, +0.4818] (64) | +0.2257 [+0.1753, +0.2768] (145) |
| initial |   0 | v2          | direct_net | -0.1048 [-0.1360, -0.0750] (178) | +0.0735 [+0.0536, +0.0940] (145) | +0.6250 [+0.5286, +0.7214] (64) | +0.3290 [+0.2727, +0.3859] (145) |
| initial |   0 | v2          | fusion     | -0.0754 [-0.1027, -0.0495] (178) | +0.0445 [+0.0259, +0.0624] (145) | +0.5156 [+0.4062, +0.6263] (64) | +0.2658 [+0.2157, +0.3195] (145) |
| initial |   0 | v2          | guided_net | -0.1337 [-0.1674, -0.1014] (178) | +0.0568 [+0.0371, +0.0765] (145) | +0.6406 [+0.5312, +0.7422] (64) | +0.3422 [+0.2859, +0.4008] (145) |
| initial |   0 | v2          | joint      | -0.0632 [-0.0882, -0.0395] (178) | +0.0422 [+0.0244, +0.0602] (145) | +0.4466 [+0.3385, +0.5560] (64) | +0.2692 [+0.2178, +0.3237] (145) |
| initial |   0 | v2          | v1         | -0.0713 [-0.0979, -0.0461] (178) | +0.0314 [+0.0135, +0.0502] (145) | +0.2161 [+0.1094, +0.3229] (64) | +0.1431 [+0.0908, +0.1960] (145) |
| initial |   0 | v2          | v2_linear  | -0.0126 [-0.0182, -0.0074] (178) | +0.0152 [+0.0107, +0.0199] (145) | +0.0794 [+0.0391, +0.1276] (64) | +0.0905 [+0.0615, +0.1224] (145) |
| initial |   0 | v2          | v2_open    | -0.0551 [-0.0740, -0.0370] (178) | +0.0547 [+0.0406, +0.0699] (145) | +0.4154 [+0.3216, +0.5143] (64) | +0.2560 [+0.2085, +0.3054] (145) |
| initial |  12 | v1          | adaptive   | +0.0784 [+0.0455, +0.1136] (178) | -0.0619 [-0.0842, -0.0414] (115) | -0.3125 [-0.4219, -0.2031] (64) | -0.4000 [-0.4870, -0.3130] (115) |
| initial |  12 | v1          | direct_cal | +0.0614 [+0.0311, +0.0926] (178) | +0.0014 [-0.0244, +0.0281] (115) | +0.1875 [+0.0312, +0.3438] (64) | +0.0261 [-0.0696, +0.1304] (115) |
| initial |  12 | v1          | direct_net | -0.0952 [-0.1338, -0.0562] (178) | +0.1047 [+0.0820, +0.1274] (115) | +0.5625 [+0.4375, +0.6875] (64) | +0.4000 [+0.3043, +0.4957] (115) |
| initial |  12 | v1          | fusion     | +0.0443 [+0.0147, +0.0732] (178) | -0.0112 [-0.0361, +0.0131] (115) | +0.3750 [+0.2344, +0.5000] (64) | +0.2000 [+0.0957, +0.3043] (115) |
| initial |  12 | v1          | guided_net | -0.1260 [-0.1619, -0.0906] (178) | +0.0563 [+0.0393, +0.0748] (115) | +0.5781 [+0.4531, +0.6875] (64) | +0.4348 [+0.3476, +0.5217] (115) |
| initial |  12 | v1          | joint      | +0.0558 [+0.0284, +0.0831] (178) | -0.0144 [-0.0392, +0.0097] (115) | +0.2500 [+0.1250, +0.3750] (64) | +0.1913 [+0.0957, +0.2870] (115) |
| initial |  12 | v1          | v2         | +0.0808 [+0.0434, +0.1184] (178) | -0.0515 [-0.0771, -0.0269] (115) | -0.2500 [-0.3750, -0.1250] (64) | -0.2609 [-0.3652, -0.1565] (115) |
| initial |  12 | v1          | v2_linear  | +0.0767 [+0.0400, +0.1148] (178) | -0.0218 [-0.0485, +0.0052] (115) | -0.2031 [-0.3281, -0.0781] (64) | -0.0957 [-0.2000, +0.0087] (115) |
| initial |  12 | v1          | v2_open    | +0.0273 [-0.0112, +0.0662] (178) | +0.0503 [+0.0156, +0.0859] (115) | +0.1875 [+0.0156, +0.3438] (64) | +0.1652 [+0.0522, +0.2783] (115) |
| initial |  12 | v2          | adaptive   | -0.0024 [-0.0195, +0.0173] (178) | -0.0104 [-0.0263, +0.0048] (115) | -0.0625 [-0.1250, -0.0156] (64) | -0.1391 [-0.2174, -0.0609] (115) |
| initial |  12 | v2          | direct_cal | -0.0194 [-0.0415, +0.0038] (178) | +0.0529 [+0.0284, +0.0784] (115) | +0.4375 [+0.3125, +0.5625] (64) | +0.2870 [+0.1826, +0.3913] (115) |
| initial |  12 | v2          | direct_net | -0.1760 [-0.2201, -0.1330] (178) | +0.1562 [+0.1319, +0.1804] (115) | +0.8125 [+0.7188, +0.9062] (64) | +0.6609 [+0.5739, +0.7478] (115) |
| initial |  12 | v2          | fusion     | -0.0364 [-0.0616, -0.0110] (178) | +0.0404 [+0.0181, +0.0633] (115) | +0.6250 [+0.5000, +0.7500] (64) | +0.4609 [+0.3652, +0.5565] (115) |
| initial |  12 | v2          | guided_net | -0.2067 [-0.2541, -0.1615] (178) | +0.1078 [+0.0818, +0.1332] (115) | +0.8281 [+0.7188, +0.9219] (64) | +0.6957 [+0.6087, +0.7826] (115) |
| initial |  12 | v2          | joint      | -0.0250 [-0.0477, -0.0012] (178) | +0.0372 [+0.0152, +0.0602] (115) | +0.5000 [+0.3594, +0.6406] (64) | +0.4522 [+0.3565, +0.5391] (115) |
| initial |  12 | v2          | v1         | -0.0808 [-0.1184, -0.0434] (178) | +0.0515 [+0.0269, +0.0771] (115) | +0.2500 [+0.1250, +0.3750] (64) | +0.2609 [+0.1565, +0.3652] (115) |
| initial |  12 | v2          | v2_linear  | -0.0041 [-0.0114, +0.0030] (178) | +0.0297 [+0.0180, +0.0431] (115) | +0.0469 [+0.0000, +0.1094] (64) | +0.1652 [+0.1043, +0.2348] (115) |
| initial |  12 | v2          | v2_open    | -0.0535 [-0.0784, -0.0298] (178) | +0.1018 [+0.0738, +0.1329] (115) | +0.4375 [+0.3125, +0.5625] (64) | +0.4261 [+0.3391, +0.5133] (115) |
| initial |  24 | v1          | adaptive   | -0.0116 [-0.0344, +0.0074] (161) | +0.0321 [+0.0154, +0.0515] (126) | +0.1143 [+0.0286, +0.2286] (35) | +0.1230 [+0.0714, +0.1826] (126) |
| initial |  24 | v1          | direct_cal | +0.0243 [-0.0070, +0.0546] (161) | +0.0186 [-0.0068, +0.0454] (126) | +0.2000 [+0.0571, +0.3429] (35) | +0.1706 [+0.1071, +0.2421] (126) |
| initial |  24 | v1          | direct_net | -0.0055 [-0.0376, +0.0249] (161) | +0.0321 [+0.0079, +0.0581] (126) | +0.2000 [+0.0571, +0.3429] (35) | +0.1865 [+0.1230, +0.2579] (126) |
| initial |  24 | v1          | fusion     | -0.0315 [-0.0627, -0.0050] (161) | +0.0457 [+0.0258, +0.0677] (126) | +0.2286 [+0.0857, +0.3714] (35) | +0.2024 [+0.1349, +0.2778] (126) |
| initial |  24 | v1          | guided_net | -0.0387 [-0.0696, -0.0130] (161) | +0.0384 [+0.0223, +0.0573] (126) | +0.2286 [+0.0857, +0.3714] (35) | +0.1944 [+0.1310, +0.2659] (126) |
| initial |  24 | v1          | joint      | -0.0021 [-0.0295, +0.0220] (161) | +0.0402 [+0.0202, +0.0630] (126) | +0.2286 [+0.0857, +0.3714] (35) | +0.2024 [+0.1349, +0.2778] (126) |
| initial |  24 | v1          | v2         | +0.1196 [+0.0782, +0.1618] (161) | -0.0352 [-0.0615, -0.0076] (126) | -0.4000 [-0.5714, -0.2286] (35) | -0.1746 [-0.2619, -0.0952] (126) |
| initial |  24 | v1          | v2_linear  | +0.1013 [+0.0627, +0.1403] (161) | -0.0222 [-0.0479, +0.0040] (126) | -0.2286 [-0.4000, -0.0571] (35) | -0.1071 [-0.1905, -0.0278] (126) |
| initial |  24 | v1          | v2_open    | +0.0456 [+0.0089, +0.0792] (161) | +0.0306 [+0.0031, +0.0608] (126) | +0.2000 [+0.0571, +0.3429] (35) | +0.1548 [+0.0833, +0.2302] (126) |
| initial |  24 | v2          | adaptive   | -0.1311 [-0.1757, -0.0873] (161) | +0.0673 [+0.0355, +0.0976] (126) | +0.5143 [+0.3429, +0.6857] (35) | +0.2976 [+0.2103, +0.3889] (126) |
| initial |  24 | v2          | direct_cal | -0.0953 [-0.1338, -0.0593] (161) | +0.0538 [+0.0239, +0.0840] (126) | +0.6000 [+0.4286, +0.7714] (35) | +0.3452 [+0.2619, +0.4325] (126) |
| initial |  24 | v2          | direct_net | -0.1251 [-0.1681, -0.0844] (161) | +0.0673 [+0.0353, +0.0991] (126) | +0.6000 [+0.4286, +0.7714] (35) | +0.3611 [+0.2778, +0.4484] (126) |
| initial |  24 | v2          | fusion     | -0.1510 [-0.1977, -0.1058] (161) | +0.0809 [+0.0475, +0.1133] (126) | +0.6286 [+0.4571, +0.7714] (35) | +0.3770 [+0.2976, +0.4603] (126) |
| initial |  24 | v2          | guided_net | -0.1582 [-0.2052, -0.1126] (161) | +0.0736 [+0.0420, +0.1036] (126) | +0.6286 [+0.4571, +0.7714] (35) | +0.3690 [+0.2857, +0.4563] (126) |
| initial |  24 | v2          | joint      | -0.1216 [-0.1644, -0.0815] (161) | +0.0754 [+0.0434, +0.1065] (126) | +0.6286 [+0.4571, +0.7714] (35) | +0.3770 [+0.2976, +0.4603] (126) |
| initial |  24 | v2          | v1         | -0.1196 [-0.1618, -0.0782] (161) | +0.0352 [+0.0076, +0.0615] (126) | +0.4000 [+0.2286, +0.5714] (35) | +0.1746 [+0.0952, +0.2619] (126) |
| initial |  24 | v2          | v2_linear  | -0.0183 [-0.0287, -0.0087] (161) | +0.0130 [+0.0049, +0.0220] (126) | +0.1714 [+0.0571, +0.2857] (35) | +0.0675 [+0.0278, +0.1151] (126) |
| initial |  24 | v2          | v2_open    | -0.0739 [-0.1040, -0.0457] (161) | +0.0658 [+0.0418, +0.0920] (126) | +0.6000 [+0.4286, +0.7429] (35) | +0.3294 [+0.2500, +0.4127] (126) |
| initial |  36 | v1          | adaptive   | +0.0162 [+0.0043, +0.0281] (147) | +0.0054 [-0.0085, +0.0203] (119) | +0.0000 [+0.0000, +0.0000] (28) | +0.0000 [+0.0000, +0.0000] (119) |
| initial |  36 | v1          | direct_cal | +0.0052 [-0.0234, +0.0312] (147) | +0.0161 [-0.0062, +0.0388] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0588 [+0.0168, +0.1008] (119) |
| initial |  36 | v1          | direct_net | +0.0052 [-0.0234, +0.0312] (147) | +0.0161 [-0.0062, +0.0389] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0588 [+0.0168, +0.1008] (119) |
| initial |  36 | v1          | fusion     | -0.0268 [-0.0540, -0.0043] (147) | +0.0230 [+0.0081, +0.0384] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0588 [+0.0168, +0.1008] (119) |
| initial |  36 | v1          | guided_net | -0.0203 [-0.0462, -0.0002] (147) | +0.0123 [+0.0029, +0.0238] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0588 [+0.0168, +0.1008] (119) |
| initial |  36 | v1          | joint      | -0.0253 [-0.0522, -0.0027] (147) | +0.0228 [+0.0066, +0.0391] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0588 [+0.0168, +0.1008] (119) |
| initial |  36 | v1          | v2         | +0.0798 [+0.0444, +0.1163] (147) | -0.0177 [-0.0462, +0.0111] (119) | -0.1071 [-0.2500, +0.0357] (28) | -0.0588 [-0.1261, +0.0084] (119) |
| initial |  36 | v1          | v2_linear  | +0.0584 [+0.0252, +0.0919] (147) | -0.0015 [-0.0286, +0.0261] (119) | +0.0000 [-0.1429, +0.1429] (28) | +0.0000 [-0.0588, +0.0588] (119) |
| initial |  36 | v1          | v2_open    | +0.0168 [-0.0130, +0.0450] (147) | +0.0107 [-0.0151, +0.0370] (119) | +0.1429 [+0.0357, +0.2857] (28) | +0.0420 [-0.0084, +0.0924] (119) |
| initial |  36 | v2          | adaptive   | -0.0636 [-0.0975, -0.0312] (147) | +0.0231 [-0.0040, +0.0502] (119) | +0.1071 [-0.0357, +0.2500] (28) | +0.0588 [-0.0084, +0.1261] (119) |
| initial |  36 | v2          | direct_cal | -0.0745 [-0.1113, -0.0397] (147) | +0.0338 [+0.0075, +0.0614] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1176 [+0.0672, +0.1765] (119) |
| initial |  36 | v2          | direct_net | -0.0746 [-0.1113, -0.0397] (147) | +0.0338 [+0.0075, +0.0615] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1176 [+0.0672, +0.1765] (119) |
| initial |  36 | v2          | fusion     | -0.1066 [-0.1489, -0.0671] (147) | +0.0408 [+0.0119, +0.0700] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1176 [+0.0672, +0.1765] (119) |
| initial |  36 | v2          | guided_net | -0.1001 [-0.1420, -0.0606] (147) | +0.0300 [+0.0027, +0.0578] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1176 [+0.0672, +0.1765] (119) |
| initial |  36 | v2          | joint      | -0.1050 [-0.1463, -0.0659] (147) | +0.0405 [+0.0116, +0.0699] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1176 [+0.0672, +0.1765] (119) |
| initial |  36 | v2          | v1         | -0.0798 [-0.1163, -0.0444] (147) | +0.0177 [-0.0111, +0.0462] (119) | +0.1071 [-0.0357, +0.2500] (28) | +0.0588 [-0.0084, +0.1261] (119) |
| initial |  36 | v2          | v2_linear  | -0.0214 [-0.0365, -0.0087] (147) | +0.0163 [+0.0080, +0.0259] (119) | +0.1071 [+0.0000, +0.2143] (28) | +0.0588 [+0.0168, +0.1011] (119) |
| initial |  36 | v2          | v2_open    | -0.0629 [-0.0929, -0.0361] (147) | +0.0284 [+0.0083, +0.0513] (119) | +0.2500 [+0.1071, +0.4286] (28) | +0.1008 [+0.0504, +0.1597] (119) |
| initial |  48 | v1          | adaptive   | +0.0389 [+0.0160, +0.0652] (136) | -0.0106 [-0.0303, +0.0101] (113) | -0.0870 [-0.2174, +0.0000] (23) | -0.0354 [-0.0708, -0.0088] (113) |
| initial |  48 | v1          | direct_cal | +0.0280 [+0.0050, +0.0501] (136) | -0.0043 [-0.0270, +0.0189] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | direct_net | +0.0083 [-0.0132, +0.0282] (136) | -0.0007 [-0.0206, +0.0204] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | fusion     | +0.0084 [-0.0092, +0.0220] (136) | +0.0120 [-0.0006, +0.0258] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | guided_net | -0.0039 [-0.0183, +0.0056] (136) | +0.0040 [+0.0000, +0.0113] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | joint      | +0.0111 [-0.0066, +0.0257] (136) | +0.0134 [-0.0007, +0.0287] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | v2         | +0.0352 [+0.0056, +0.0634] (136) | -0.0063 [-0.0323, +0.0196] (113) | +0.0000 [-0.1304, +0.1304] (23) | +0.0000 [-0.0354, +0.0354] (113) |
| initial |  48 | v1          | v2_linear  | +0.0236 [-0.0025, +0.0468] (136) | -0.0040 [-0.0283, +0.0198] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v1          | v2_open    | +0.0139 [-0.0112, +0.0370] (136) | +0.0069 [-0.0171, +0.0312] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | adaptive   | +0.0037 [-0.0217, +0.0314] (136) | -0.0043 [-0.0303, +0.0218] (113) | -0.0870 [-0.2174, +0.0000] (23) | -0.0354 [-0.0885, +0.0088] (113) |
| initial |  48 | v2          | direct_cal | -0.0072 [-0.0297, +0.0139] (136) | +0.0020 [-0.0189, +0.0240] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | direct_net | -0.0269 [-0.0493, -0.0059] (136) | +0.0057 [-0.0155, +0.0272] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | fusion     | -0.0268 [-0.0517, -0.0026] (136) | +0.0183 [-0.0058, +0.0428] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | guided_net | -0.0391 [-0.0654, -0.0135] (136) | +0.0103 [-0.0153, +0.0358] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | joint      | -0.0241 [-0.0485, -0.0007] (136) | +0.0197 [-0.0033, +0.0435] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | v1         | -0.0352 [-0.0634, -0.0056] (136) | +0.0063 [-0.0196, +0.0323] (113) | +0.0000 [-0.1304, +0.1304] (23) | +0.0000 [-0.0354, +0.0354] (113) |
| initial |  48 | v2          | v2_linear  | -0.0116 [-0.0204, -0.0046] (136) | +0.0024 [-0.0028, +0.0075] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| initial |  48 | v2          | v2_open    | -0.0212 [-0.0408, -0.0024] (136) | +0.0132 [-0.0045, +0.0318] (113) | +0.0435 [+0.0000, +0.1304] (23) | +0.0265 [+0.0000, +0.0619] (113) |
| later   |   0 | single      | history    | +0.0201 [-0.0030, +0.0452] (161) | -0.0152 [-0.0394, +0.0086] (117) | -0.1333 [-0.2154, -0.0564] (65) | -0.0385 [-0.0727, -0.0071] (117) |
| later   |  12 | single      | history    | -0.0610 [-0.0809, -0.0416] (161) | +0.0453 [+0.0131, +0.0774] (97)  | -0.0462 [-0.1231, +0.0308] (65) | +0.0052 [-0.0515, +0.0619] (97)  |
| later   |  24 | single      | history    | +0.0643 [+0.0329, +0.0992] (147) | -0.0385 [-0.0659, -0.0129] (104) | -0.2955 [-0.4318, -0.1591] (44) | -0.0865 [-0.1442, -0.0385] (104) |
| later   |  36 | single      | history    | +0.0843 [+0.0459, +0.1236] (136) | -0.0444 [-0.0669, -0.0235] (102) | -0.2353 [-0.3824, -0.0882] (34) | -0.0392 [-0.0784, -0.0098] (102) |
| weather |  12 | persistence | diagnostic | -0.0001 [-0.0023, +0.0026] (10)  | -0.0024 [-0.0124, +0.0050] (10)  | —                               | +0.0000 [+0.0000, +0.0000] (10)  |
| weather |  12 | persistence | gfs        | +0.0008 [-0.0015, +0.0034] (10)  | -0.0030 [-0.0123, +0.0025] (10)  | —                               | +0.0000 [+0.0000, +0.0000] (10)  |

### REACT and weather • hit, mae, direction, pixel_ap

| study   |   h | ref         | model      | hit                              | mae                              | direction                          | pixel_ap                         |
|:--------|----:|:------------|:-----------|:---------------------------------|:---------------------------------|:-----------------------------------|:---------------------------------|
| initial |   0 | v1          | adaptive   | -0.0706 [-0.1072, -0.0345] (145) | -0.1528 [-0.3059, -0.0015] (178) | -2.0262 [-6.8206, +2.5266] (112)   | +0.0353 [+0.0261, +0.0450] (145) |
| initial |   0 | v1          | direct_cal | +0.0445 [+0.0009, +0.0877] (145) | -0.1938 [-0.4230, +0.0300] (178) | -6.5426 [-15.2791, +1.9488] (122)  | +0.0657 [+0.0403, +0.0918] (145) |
| initial |   0 | v1          | direct_net | +0.1708 [+0.1221, +0.2224] (145) | +0.1014 [-0.1488, +0.3461] (178) | -6.0605 [-14.5284, +2.4385] (128)  | +0.0667 [+0.0412, +0.0931] (145) |
| initial |   0 | v1          | fusion     | +0.0826 [+0.0414, +0.1237] (145) | +0.0522 [-0.0882, +0.1916] (178) | -2.8703 [-7.1390, +1.2023] (122)   | +0.0353 [+0.0261, +0.0450] (145) |
| initial |   0 | v1          | guided_net | +0.1654 [+0.1209, +0.2126] (145) | +0.1671 [+0.0239, +0.3146] (178) | +0.0000 [+0.0000, +0.0000] (129)   | +0.0000 [+0.0000, +0.0000] (145) |
| initial |   0 | v1          | joint      | +0.0780 [+0.0425, +0.1142] (145) | -0.0323 [-0.1639, +0.0982] (178) | -1.4182 [-5.4657, +2.6798] (120)   | +0.0329 [+0.0234, +0.0428] (145) |
| initial |   0 | v1          | v2         | -0.1537 [-0.2029, -0.1037] (145) | +0.0593 [-0.3328, +0.5022] (178) | +3.4603 [-4.5684, +11.3863] (115)  | +0.0594 [+0.0331, +0.0873] (145) |
| initial |   0 | v1          | v2_linear  | -0.0819 [-0.1296, -0.0345] (145) | +0.1037 [-0.3026, +0.5653] (178) | +2.8914 [-4.6541, +10.5747] (121)  | +0.0594 [+0.0331, +0.0873] (145) |
| initial |   0 | v1          | v2_open    | +0.0721 [+0.0158, +0.1290] (145) | +0.2790 [-0.1973, +0.8052] (178) | +2.3490 [-4.7523, +9.5460] (125)   | +0.0594 [+0.0331, +0.0873] (145) |
| initial |   0 | v2          | adaptive   | +0.0832 [+0.0366, +0.1297] (145) | -0.2122 [-0.6366, +0.1478] (178) | -6.5286 [-14.7025, +1.4469] (105)  | -0.0241 [-0.0515, +0.0014] (145) |
| initial |   0 | v2          | direct_cal | +0.1983 [+0.1477, +0.2494] (145) | -0.2531 [-0.6385, +0.0828] (178) | -8.1897 [-17.4841, +0.9087] (112)  | +0.0064 [-0.0236, +0.0357] (145) |
| initial |   0 | v2          | direct_net | +0.3245 [+0.2648, +0.3838] (145) | +0.0421 [-0.3319, +0.3854] (178) | -11.0498 [-20.2845, -2.0919] (116) | +0.0073 [-0.0226, +0.0368] (145) |
| initial |   0 | v2          | fusion     | +0.2363 [+0.1842, +0.2898] (145) | -0.0072 [-0.4439, +0.3676] (178) | -5.3648 [-13.5190, +2.3122] (113)  | -0.0241 [-0.0515, +0.0014] (145) |
| initial |   0 | v2          | guided_net | +0.3191 [+0.2608, +0.3802] (145) | +0.1077 [-0.3542, +0.5308] (178) | -3.3315 [-10.8846, +4.3106] (118)  | -0.0594 [-0.0873, -0.0331] (145) |
| initial |   0 | v2          | joint      | +0.2317 [+0.1786, +0.2863] (145) | -0.0917 [-0.5187, +0.2615] (178) | -3.9568 [-10.8700, +3.0492] (112)  | -0.0265 [-0.0535, -0.0011] (145) |
| initial |   0 | v2          | v1         | +0.1537 [+0.1037, +0.2029] (145) | -0.0593 [-0.5022, +0.3328] (178) | -3.4603 [-11.3863, +4.5684] (115)  | -0.0594 [-0.0873, -0.0331] (145) |
| initial |   0 | v2          | v2_linear  | +0.0718 [+0.0460, +0.0994] (145) | +0.0444 [-0.0118, +0.1018] (178) | -0.6059 [-1.9816, +0.6943] (115)   | +0.0000 [+0.0000, +0.0000] (145) |
| initial |   0 | v2          | v2_open    | +0.2258 [+0.1799, +0.2744] (145) | +0.2196 [-0.0094, +0.4628] (178) | -1.2925 [-4.8678, +1.8441] (117)   | +0.0000 [+0.0000, +0.0000] (145) |
| initial |  12 | v1          | adaptive   | -0.3348 [-0.4261, -0.2435] (115) | +0.0111 [-0.1380, +0.1593] (178) | -3.3284 [-9.1462, +1.5983] (17)    | +0.0375 [+0.0262, +0.0490] (115) |
| initial |  12 | v1          | direct_cal | +0.0087 [-0.0870, +0.1043] (115) | -0.0346 [-0.1835, +0.1206] (178) | -17.0474 [-33.7192, +0.7243] (35)  | +0.0857 [+0.0462, +0.1258] (115) |
| initial |  12 | v1          | direct_net | +0.4174 [+0.3217, +0.5130] (115) | +0.2756 [+0.0364, +0.5092] (178) | -12.5108 [-27.0953, +2.5555] (57)  | +0.0871 [+0.0479, +0.1269] (115) |
| initial |  12 | v1          | fusion     | +0.0783 [-0.0261, +0.1739] (115) | -0.0501 [-0.2015, +0.1039] (178) | -7.0243 [-17.1043, +1.9991] (45)   | +0.0375 [+0.0262, +0.0490] (115) |
| initial |  12 | v1          | guided_net | +0.3739 [+0.2870, +0.4609] (115) | +0.2510 [+0.0758, +0.4288] (178) | +0.0000 [+0.0000, +0.0000] (63)    | +0.0000 [+0.0000, +0.0000] (115) |
| initial |  12 | v1          | joint      | +0.0609 [-0.0348, +0.1478] (115) | -0.0627 [-0.2088, +0.0817] (178) | -3.1557 [-12.1310, +5.0190] (44)   | +0.0362 [+0.0243, +0.0481] (115) |
| initial |  12 | v1          | v2         | -0.2174 [-0.3217, -0.1130] (115) | +0.1838 [-0.1292, +0.5704] (178) | -21.9194 [-40.0804, -4.6707] (19)  | +0.0645 [+0.0234, +0.1054] (115) |
| initial |  12 | v1          | v2_linear  | -0.1130 [-0.2174, -0.0087] (115) | +0.1529 [-0.1939, +0.5835] (178) | -6.2390 [-23.3319, +11.6941] (32)  | +0.0645 [+0.0234, +0.1054] (115) |
| initial |  12 | v1          | v2_open    | +0.1391 [+0.0261, +0.2522] (115) | +0.2071 [-0.2253, +0.7129] (178) | -0.8336 [-13.2897, +12.1899] (45)  | +0.0645 [+0.0234, +0.1054] (115) |
| initial |  12 | v2          | adaptive   | -0.1174 [-0.2000, -0.0435] (115) | -0.1727 [-0.5332, +0.0971] (178) | +19.8130 [-5.1979, +47.2318] (12)  | -0.0269 [-0.0666, +0.0134] (115) |
| initial |  12 | v2          | direct_cal | +0.2261 [+0.1304, +0.3130] (115) | -0.2184 [-0.5656, +0.0508] (178) | +1.3019 [-16.9268, +23.7019] (17)  | +0.0213 [-0.0208, +0.0602] (115) |
| initial |  12 | v2          | direct_net | +0.6348 [+0.5478, +0.7217] (115) | +0.0918 [-0.2462, +0.3979] (178) | -11.6257 [-26.3671, +3.2774] (23)  | +0.0226 [-0.0194, +0.0617] (115) |
| initial |  12 | v2          | fusion     | +0.2957 [+0.1913, +0.4000] (115) | -0.2338 [-0.5906, +0.0460] (178) | +9.5899 [-8.3575, +28.6499] (23)   | -0.0269 [-0.0666, +0.0134] (115) |
| initial |  12 | v2          | guided_net | +0.5913 [+0.4870, +0.6870] (115) | +0.0672 [-0.3281, +0.4146] (178) | +14.9347 [+0.2043, +30.5529] (24)  | -0.0645 [-0.1054, -0.0234] (115) |
| initial |  12 | v2          | joint      | +0.2783 [+0.1739, +0.3739] (115) | -0.2465 [-0.5971, +0.0248] (178) | +9.9021 [-8.0039, +28.8154] (23)   | -0.0282 [-0.0685, +0.0123] (115) |
| initial |  12 | v2          | v1         | +0.2174 [+0.1130, +0.3217] (115) | -0.1838 [-0.5704, +0.1292] (178) | +21.9194 [+4.6707, +40.0804] (19)  | -0.0645 [-0.1054, -0.0234] (115) |
| initial |  12 | v2          | v2_linear  | +0.1043 [+0.0522, +0.1652] (115) | -0.0308 [-0.0971, +0.0415] (178) | -3.6439 [-10.4626, +1.9135] (24)   | +0.0000 [+0.0000, +0.0000] (115) |
| initial |  12 | v2          | v2_open    | +0.3565 [+0.2696, +0.4435] (115) | +0.0233 [-0.2265, +0.2837] (178) | +7.3111 [-1.6228, +17.6646] (24)   | +0.0000 [+0.0000, +0.0000] (115) |
| initial |  24 | v1          | adaptive   | +0.1230 [+0.0714, +0.1826] (126) | -0.0196 [-0.1644, +0.1269] (161) | -1.6082 [-6.7181, +2.7872] (91)    | +0.0297 [+0.0194, +0.0418] (126) |
| initial |  24 | v1          | direct_cal | +0.1310 [+0.0635, +0.2024] (126) | -0.3513 [-0.6378, -0.0774] (161) | -2.5569 [-12.6568, +7.8376] (83)   | +0.0486 [+0.0203, +0.0794] (126) |
| initial |  24 | v1          | direct_net | +0.1429 [+0.0794, +0.2143] (126) | -0.0416 [-0.3013, +0.2191] (161) | +4.1177 [-6.9295, +14.8975] (88)   | +0.0492 [+0.0211, +0.0802] (126) |
| initial |  24 | v1          | fusion     | +0.1944 [+0.1310, +0.2659] (126) | +0.0338 [-0.1669, +0.2426] (161) | -1.5740 [-6.7188, +2.8867] (91)    | +0.0297 [+0.0194, +0.0418] (126) |
| initial |  24 | v1          | guided_net | +0.1786 [+0.1151, +0.2500] (126) | +0.0917 [-0.1017, +0.2924] (161) | +0.0000 [+0.0000, +0.0000] (94)    | +0.0000 [+0.0000, +0.0000] (126) |
| initial |  24 | v1          | joint      | +0.1706 [+0.1111, +0.2381] (126) | -0.2801 [-0.4430, -0.1096] (161) | -0.9751 [-5.8370, +4.1955] (83)    | +0.0326 [+0.0212, +0.0452] (126) |
| initial |  24 | v1          | v2         | -0.2262 [-0.3056, -0.1508] (126) | -0.1993 [-0.6602, +0.3008] (161) | +2.0102 [-9.3192, +13.8161] (59)   | +0.0447 [+0.0167, +0.0747] (126) |
| initial |  24 | v1          | v2_linear  | -0.1548 [-0.2302, -0.0794] (126) | -0.1766 [-0.6409, +0.3251] (161) | +0.6415 [-10.9638, +11.9934] (65)  | +0.0447 [+0.0167, +0.0747] (126) |
| initial |  24 | v1          | v2_open    | +0.0992 [+0.0238, +0.1786] (126) | -0.0615 [-0.5685, +0.4869] (161) | +6.3953 [-3.3433, +16.4469] (84)   | +0.0447 [+0.0167, +0.0747] (126) |
| initial |  24 | v2          | adaptive   | +0.3492 [+0.2659, +0.4365] (126) | +0.1797 [-0.3128, +0.6493] (161) | -5.0760 [-17.3944, +6.5817] (60)   | -0.0150 [-0.0427, +0.0110] (126) |
| initial |  24 | v2          | direct_cal | +0.3571 [+0.2698, +0.4444] (126) | -0.1520 [-0.5616, +0.2231] (161) | -7.1345 [-17.9774, +3.8013] (63)   | +0.0038 [-0.0267, +0.0355] (126) |
| initial |  24 | v2          | direct_net | +0.3690 [+0.2857, +0.4563] (126) | +0.1576 [-0.2600, +0.5521] (161) | -4.6483 [-16.2903, +6.3634] (62)   | +0.0044 [-0.0255, +0.0360] (126) |
| initial |  24 | v2          | fusion     | +0.4206 [+0.3373, +0.5079] (126) | +0.2331 [-0.2765, +0.7086] (161) | -4.2364 [-16.0011, +7.7110] (63)   | -0.0150 [-0.0427, +0.0110] (126) |
| initial |  24 | v2          | guided_net | +0.4048 [+0.3214, +0.4921] (126) | +0.2910 [-0.2415, +0.7675] (161) | -1.3422 [-12.3348, +9.7177] (62)   | -0.0447 [-0.0747, -0.0167] (126) |
| initial |  24 | v2          | joint      | +0.3968 [+0.3135, +0.4841] (126) | -0.0808 [-0.5400, +0.3366] (161) | -0.4591 [-13.1533, +12.3241] (60)  | -0.0121 [-0.0392, +0.0137] (126) |
| initial |  24 | v2          | v1         | +0.2262 [+0.1508, +0.3056] (126) | +0.1993 [-0.3008, +0.6602] (161) | -2.0102 [-13.8161, +9.3192] (59)   | -0.0447 [-0.0747, -0.0167] (126) |
| initial |  24 | v2          | v2_linear  | +0.0714 [+0.0317, +0.1190] (126) | +0.0226 [-0.0699, +0.1213] (161) | -1.4198 [-4.5337, +1.5292] (61)    | +0.0000 [+0.0000, +0.0000] (126) |
| initial |  24 | v2          | v2_open    | +0.3254 [+0.2460, +0.4087] (126) | +0.1378 [-0.1264, +0.4190] (161) | +0.1813 [-5.8769, +5.4107] (64)    | +0.0000 [+0.0000, +0.0000] (126) |
| initial |  36 | v1          | adaptive   | +0.0000 [+0.0000, +0.0000] (119) | -0.2161 [-0.4953, +0.0661] (147) | +0.3142 [-5.5514, +5.8470] (98)    | +0.0331 [+0.0189, +0.0481] (119) |
| initial |  36 | v1          | direct_cal | +0.0336 [-0.0084, +0.0840] (119) | -0.0618 [-0.4329, +0.3307] (147) | -6.1701 [-17.6364, +4.7630] (99)   | +0.0518 [+0.0246, +0.0801] (119) |
| initial |  36 | v1          | direct_net | +0.0336 [-0.0084, +0.0840] (119) | -0.0600 [-0.4304, +0.3322] (147) | -6.1068 [-17.5666, +4.7843] (99)   | +0.0526 [+0.0256, +0.0810] (119) |
| initial |  36 | v1          | fusion     | +0.0504 [+0.0168, +0.0924] (119) | +0.3612 [+0.0648, +0.6594] (147) | +0.2070 [-4.8765, +5.6949] (98)    | +0.0331 [+0.0189, +0.0481] (119) |
| initial |  36 | v1          | guided_net | +0.0504 [+0.0168, +0.0924] (119) | +0.0349 [-0.1476, +0.2167] (147) | +0.0000 [+0.0000, +0.0000] (105)   | +0.0000 [+0.0000, +0.0000] (119) |
| initial |  36 | v1          | joint      | +0.0588 [+0.0168, +0.1008] (119) | +0.4053 [+0.1047, +0.7059] (147) | -0.4564 [-5.7132, +4.8274] (99)    | +0.0280 [+0.0140, +0.0425] (119) |
| initial |  36 | v1          | v2         | -0.0756 [-0.1429, -0.0084] (119) | -0.1754 [-0.7543, +0.4307] (147) | +6.8304 [-2.4189, +16.4589] (88)   | +0.0606 [+0.0295, +0.0931] (119) |
| initial |  36 | v1          | v2_linear  | -0.0252 [-0.0924, +0.0336] (119) | -0.0891 [-0.6695, +0.5229] (147) | +8.1423 [-1.0475, +17.2050] (92)   | +0.0606 [+0.0295, +0.0931] (119) |
| initial |  36 | v1          | v2_open    | +0.0168 [-0.0420, +0.0756] (119) | +0.2372 [-0.3664, +0.8768] (147) | +4.1960 [-5.0767, +13.7409] (101)  | +0.0606 [+0.0295, +0.0931] (119) |
| initial |  36 | v2          | adaptive   | +0.0756 [+0.0084, +0.1429] (119) | -0.0407 [-0.5817, +0.4745] (147) | -3.4455 [-11.9002, +4.9246] (83)   | -0.0275 [-0.0577, +0.0016] (119) |
| initial |  36 | v2          | direct_cal | +0.1092 [+0.0588, +0.1681] (119) | +0.1136 [-0.3478, +0.5504] (147) | -8.9452 [-20.2793, +1.9960] (92)   | -0.0088 [-0.0365, +0.0184] (119) |
| initial |  36 | v2          | direct_net | +0.1092 [+0.0588, +0.1681] (119) | +0.1154 [-0.3466, +0.5514] (147) | -8.8772 [-20.2312, +2.0170] (92)   | -0.0080 [-0.0358, +0.0195] (119) |
| initial |  36 | v2          | fusion     | +0.1261 [+0.0672, +0.1849] (119) | +0.5366 [-0.0689, +1.1033] (147) | -2.3784 [-10.3123, +5.8386] (92)   | -0.0275 [-0.0577, +0.0016] (119) |
| initial |  36 | v2          | guided_net | +0.1261 [+0.0672, +0.1849] (119) | +0.2103 [-0.4090, +0.7944] (147) | -5.4874 [-14.5722, +3.5931] (93)   | -0.0606 [-0.0931, -0.0295] (119) |
| initial |  36 | v2          | joint      | +0.1345 [+0.0756, +0.2017] (119) | +0.5807 [+0.0057, +1.1235] (147) | -3.7153 [-11.4158, +3.6875] (92)   | -0.0326 [-0.0626, -0.0037] (119) |
| initial |  36 | v2          | v1         | +0.0756 [+0.0084, +0.1429] (119) | +0.1754 [-0.4307, +0.7543] (147) | -6.8304 [-16.4589, +2.4189] (88)   | -0.0606 [-0.0931, -0.0295] (119) |
| initial |  36 | v2          | v2_linear  | +0.0504 [+0.0168, +0.0924] (119) | +0.0863 [-0.0055, +0.1806] (147) | +1.3066 [-0.8229, +3.3825] (95)    | +0.0000 [+0.0000, +0.0000] (119) |
| initial |  36 | v2          | v2_open    | +0.0924 [+0.0420, +0.1513] (119) | +0.4127 [+0.1120, +0.7218] (147) | -1.9595 [-6.2253, +1.8426] (94)    | +0.0000 [+0.0000, +0.0000] (119) |
| initial |  48 | v1          | adaptive   | -0.0354 [-0.0708, -0.0088] (113) | -0.7547 [-1.1753, -0.3418] (136) | -0.0813 [-6.0445, +5.4422] (93)    | +0.0338 [+0.0198, +0.0495] (113) |
| initial |  48 | v1          | direct_cal | +0.0000 [-0.0354, +0.0354] (113) | -0.5281 [-1.0532, +0.0083] (136) | -3.7269 [-14.1654, +6.4474] (96)   | +0.0584 [+0.0288, +0.0904] (113) |
| initial |  48 | v1          | direct_net | +0.0177 [+0.0000, +0.0442] (113) | +0.0698 [-0.5102, +0.6730] (136) | -7.3353 [-17.0832, +2.2268] (97)   | +0.0589 [+0.0281, +0.0925] (113) |
| initial |  48 | v1          | fusion     | +0.0177 [+0.0000, +0.0442] (113) | -0.3941 [-0.6482, -0.1426] (136) | -0.5193 [-5.8936, +4.6363] (97)    | +0.0338 [+0.0198, +0.0495] (113) |
| initial |  48 | v1          | guided_net | +0.0177 [+0.0000, +0.0442] (113) | -0.0291 [-0.1727, +0.0913] (136) | +0.0000 [+0.0000, +0.0000] (103)   | +0.0000 [+0.0000, +0.0000] (113) |
| initial |  48 | v1          | joint      | +0.0265 [+0.0000, +0.0619] (113) | -0.3911 [-0.6648, -0.1125] (136) | -1.7047 [-6.5087, +2.8369] (97)    | +0.0296 [+0.0155, +0.0454] (113) |
| initial |  48 | v1          | v2         | -0.0177 [-0.0619, +0.0265] (113) | +0.1092 [-0.5761, +0.8464] (136) | -0.2857 [-9.1076, +8.7353] (99)    | +0.0698 [+0.0368, +0.1060] (113) |
| initial |  48 | v1          | v2_linear  | +0.0088 [-0.0265, +0.0442] (113) | +0.2740 [-0.4308, +1.0357] (136) | -1.0586 [-10.2016, +8.0088] (102)  | +0.0698 [+0.0368, +0.1060] (113) |
| initial |  48 | v1          | v2_open    | +0.0088 [-0.0265, +0.0442] (113) | +0.5479 [-0.1932, +1.3507] (136) | -0.8337 [-10.1449, +8.4563] (102)  | +0.0698 [+0.0368, +0.1060] (113) |
| initial |  48 | v2          | adaptive   | -0.0177 [-0.0708, +0.0354] (113) | -0.8639 [-1.5493, -0.2177] (136) | -1.5414 [-10.1971, +7.7414] (91)   | -0.0360 [-0.0696, -0.0052] (113) |
| initial |  48 | v2          | direct_cal | +0.0177 [-0.0265, +0.0619] (113) | -0.6373 [-1.1859, -0.0840] (136) | -4.2825 [-14.9959, +7.0361] (98)   | -0.0113 [-0.0390, +0.0142] (113) |
| initial |  48 | v2          | direct_net | +0.0354 [+0.0088, +0.0708] (113) | -0.0394 [-0.5635, +0.4884] (136) | -9.8434 [-19.6953, +0.3297] (99)   | -0.0109 [-0.0391, +0.0152] (113) |
| initial |  48 | v2          | fusion     | +0.0354 [+0.0088, +0.0708] (113) | -0.5033 [-1.1670, +0.1125] (136) | -1.0479 [-9.4068, +7.3853] (99)    | -0.0360 [-0.0696, -0.0052] (113) |
| initial |  48 | v2          | guided_net | +0.0354 [+0.0088, +0.0708] (113) | -0.1383 [-0.8725, +0.5443] (136) | +0.4226 [-8.2780, +8.8922] (101)   | -0.0698 [-0.1060, -0.0368] (113) |
| initial |  48 | v2          | joint      | +0.0442 [+0.0088, +0.0885] (113) | -0.5003 [-1.1323, +0.0913] (136) | -3.2752 [-11.3545, +4.2154] (98)   | -0.0402 [-0.0739, -0.0092] (113) |
| initial |  48 | v2          | v1         | +0.0177 [-0.0265, +0.0619] (113) | -0.1092 [-0.8464, +0.5761] (136) | +0.2857 [-8.7353, +9.1076] (99)    | -0.0698 [-0.1060, -0.0368] (113) |
| initial |  48 | v2          | v2_linear  | +0.0265 [+0.0000, +0.0619] (113) | +0.1648 [+0.0754, +0.2574] (136) | -1.3566 [-2.6166, -0.0588] (104)   | +0.0000 [+0.0000, +0.0000] (113) |
| initial |  48 | v2          | v2_open    | +0.0265 [+0.0000, +0.0619] (113) | +0.4387 [+0.1873, +0.6886] (136) | -0.5053 [-3.3906, +2.3416] (104)   | +0.0000 [+0.0000, +0.0000] (113) |
| later   |   0 | single      | history    | -0.0363 [-0.0848, +0.0114] (117) | +0.0180 [-0.1265, +0.1616] (161) | +4.2765 [-9.3767, +17.4248] (65)   | -0.0025 [-0.0277, +0.0256] (117) |
| later   |  12 | single      | history    | +0.0464 [-0.0206, +0.1134] (97)  | +0.2202 [+0.0352, +0.4019] (161) | +3.9725 [-15.4484, +22.9329] (31)  | -0.0018 [-0.0335, +0.0341] (97)  |
| later   |  24 | single      | history    | -0.0865 [-0.1442, -0.0385] (104) | -0.0946 [-0.2526, +0.0542] (147) | +7.5523 [-8.6043, +24.7974] (28)   | -0.0161 [-0.0387, +0.0075] (104) |
| later   |  36 | single      | history    | -0.0784 [-0.1324, -0.0343] (102) | -0.2012 [-0.4355, +0.0397] (136) | -2.9044 [-19.2357, +12.0717] (43)  | -0.0067 [-0.0294, +0.0180] (102) |
| weather |  12 | persistence | diagnostic | +0.0000 [+0.0000, +0.0000] (10)  | -0.0180 [-0.0630, +0.0180] (10)  | -0.1789 [-2.0753, +1.9928] (5)     | +0.0092 [-0.0027, +0.0300] (10)  |
| weather |  12 | persistence | gfs        | +0.0000 [+0.0000, +0.0000] (10)  | -0.0360 [-0.0810, +0.0000] (10)  | +0.2200 [-2.4466, +2.8685] (5)     | +0.0000 [-0.0056, +0.0051] (10)  |

### REACT and weather • brier, ece

| study   |   h | ref         | model      | brier                            | ece                              |
|:--------|----:|:------------|:-----------|:---------------------------------|:---------------------------------|
| initial |   0 | v1          | adaptive   | -0.0016 [-0.0025, -0.0007] (177) | -0.0030 [-0.0050, -0.0011] (177) |
| initial |   0 | v1          | direct_cal | -0.0006 [-0.0022, +0.0011] (177) | -0.0022 [-0.0061, +0.0015] (177) |
| initial |   0 | v1          | direct_net | -0.0005 [-0.0022, +0.0012] (177) | -0.0037 [-0.0076, -0.0001] (177) |
| initial |   0 | v1          | fusion     | -0.0016 [-0.0025, -0.0007] (177) | -0.0030 [-0.0050, -0.0011] (177) |
| initial |   0 | v1          | guided_net | +0.0000 [+0.0000, +0.0000] (177) | +0.0000 [+0.0000, +0.0000] (177) |
| initial |   0 | v1          | joint      | -0.0018 [-0.0030, -0.0007] (177) | -0.0033 [-0.0056, -0.0009] (177) |
| initial |   0 | v1          | v2         | +0.0000 [-0.0040, +0.0037] (177) | -0.0125 [-0.0195, -0.0054] (177) |
| initial |   0 | v1          | v2_linear  | -0.0005 [-0.0049, +0.0037] (177) | -0.0111 [-0.0182, -0.0037] (177) |
| initial |   0 | v1          | v2_open    | -0.0002 [-0.0059, +0.0057] (177) | -0.0044 [-0.0123, +0.0042] (177) |
| initial |   0 | v2          | adaptive   | -0.0016 [-0.0050, +0.0020] (177) | +0.0095 [+0.0028, +0.0161] (177) |
| initial |   0 | v2          | direct_cal | -0.0006 [-0.0039, +0.0031] (177) | +0.0103 [+0.0039, +0.0165] (177) |
| initial |   0 | v2          | direct_net | -0.0006 [-0.0037, +0.0031] (177) | +0.0088 [+0.0027, +0.0145] (177) |
| initial |   0 | v2          | fusion     | -0.0016 [-0.0050, +0.0020] (177) | +0.0095 [+0.0028, +0.0161] (177) |
| initial |   0 | v2          | guided_net | -0.0000 [-0.0037, +0.0040] (177) | +0.0125 [+0.0054, +0.0195] (177) |
| initial |   0 | v2          | joint      | -0.0019 [-0.0052, +0.0015] (177) | +0.0093 [+0.0027, +0.0155] (177) |
| initial |   0 | v2          | v1         | -0.0000 [-0.0037, +0.0040] (177) | +0.0125 [+0.0054, +0.0195] (177) |
| initial |   0 | v2          | v2_linear  | -0.0005 [-0.0012, +0.0003] (177) | +0.0014 [+0.0002, +0.0027] (177) |
| initial |   0 | v2          | v2_open    | -0.0002 [-0.0029, +0.0031] (177) | +0.0081 [+0.0039, +0.0126] (177) |
| initial |  12 | v1          | adaptive   | -0.0009 [-0.0017, +0.0000] (177) | -0.0120 [-0.0145, -0.0096] (177) |
| initial |  12 | v1          | direct_cal | -0.0003 [-0.0018, +0.0012] (177) | -0.0132 [-0.0167, -0.0099] (177) |
| initial |  12 | v1          | direct_net | -0.0015 [-0.0026, -0.0004] (177) | -0.0052 [-0.0079, -0.0026] (177) |
| initial |  12 | v1          | fusion     | -0.0009 [-0.0017, +0.0000] (177) | -0.0120 [-0.0145, -0.0096] (177) |
| initial |  12 | v1          | guided_net | +0.0000 [+0.0000, +0.0000] (177) | +0.0000 [+0.0000, +0.0000] (177) |
| initial |  12 | v1          | joint      | -0.0010 [-0.0018, -0.0001] (177) | -0.0112 [-0.0138, -0.0087] (177) |
| initial |  12 | v1          | v2         | +0.0004 [-0.0027, +0.0031] (177) | -0.0218 [-0.0287, -0.0152] (177) |
| initial |  12 | v1          | v2_linear  | -0.0003 [-0.0037, +0.0028] (177) | -0.0209 [-0.0276, -0.0142] (177) |
| initial |  12 | v1          | v2_open    | -0.0006 [-0.0054, +0.0044] (177) | -0.0119 [-0.0191, -0.0040] (177) |
| initial |  12 | v2          | adaptive   | -0.0013 [-0.0037, +0.0018] (177) | +0.0098 [+0.0043, +0.0151] (177) |
| initial |  12 | v2          | direct_cal | -0.0007 [-0.0030, +0.0023] (177) | +0.0086 [+0.0034, +0.0136] (177) |
| initial |  12 | v2          | direct_net | -0.0018 [-0.0040, +0.0005] (177) | +0.0166 [+0.0108, +0.0224] (177) |
| initial |  12 | v2          | fusion     | -0.0013 [-0.0037, +0.0018] (177) | +0.0098 [+0.0043, +0.0151] (177) |
| initial |  12 | v2          | guided_net | -0.0004 [-0.0031, +0.0027] (177) | +0.0218 [+0.0152, +0.0287] (177) |
| initial |  12 | v2          | joint      | -0.0013 [-0.0037, +0.0015] (177) | +0.0106 [+0.0051, +0.0158] (177) |
| initial |  12 | v2          | v1         | -0.0004 [-0.0031, +0.0027] (177) | +0.0218 [+0.0152, +0.0287] (177) |
| initial |  12 | v2          | v2_linear  | -0.0006 [-0.0014, +0.0002] (177) | +0.0009 [-0.0003, +0.0023] (177) |
| initial |  12 | v2          | v2_open    | -0.0009 [-0.0040, +0.0025] (177) | +0.0099 [+0.0052, +0.0148] (177) |
| initial |  24 | v1          | adaptive   | -0.0010 [-0.0018, -0.0003] (160) | -0.0011 [-0.0026, +0.0005] (160) |
| initial |  24 | v1          | direct_cal | -0.0001 [-0.0018, +0.0017] (160) | -0.0002 [-0.0042, +0.0037] (160) |
| initial |  24 | v1          | direct_net | -0.0000 [-0.0019, +0.0019] (160) | -0.0033 [-0.0077, +0.0010] (160) |
| initial |  24 | v1          | fusion     | -0.0010 [-0.0018, -0.0003] (160) | -0.0011 [-0.0026, +0.0005] (160) |
| initial |  24 | v1          | guided_net | +0.0000 [+0.0000, +0.0000] (160) | +0.0000 [+0.0000, +0.0000] (160) |
| initial |  24 | v1          | joint      | -0.0014 [-0.0027, -0.0003] (160) | -0.0012 [-0.0035, +0.0012] (160) |
| initial |  24 | v1          | v2         | +0.0021 [-0.0023, +0.0063] (160) | -0.0114 [-0.0199, -0.0027] (160) |
| initial |  24 | v1          | v2_linear  | +0.0011 [-0.0036, +0.0058] (160) | -0.0102 [-0.0186, -0.0014] (160) |
| initial |  24 | v1          | v2_open    | +0.0001 [-0.0059, +0.0068] (160) | -0.0052 [-0.0140, +0.0050] (160) |
| initial |  24 | v2          | adaptive   | -0.0031 [-0.0071, +0.0009] (160) | +0.0103 [+0.0022, +0.0181] (160) |
| initial |  24 | v2          | direct_cal | -0.0022 [-0.0059, +0.0017] (160) | +0.0112 [+0.0034, +0.0185] (160) |
| initial |  24 | v2          | direct_net | -0.0021 [-0.0058, +0.0016] (160) | +0.0081 [+0.0007, +0.0150] (160) |
| initial |  24 | v2          | fusion     | -0.0031 [-0.0071, +0.0009] (160) | +0.0103 [+0.0022, +0.0181] (160) |
| initial |  24 | v2          | guided_net | -0.0021 [-0.0063, +0.0023] (160) | +0.0114 [+0.0027, +0.0199] (160) |
| initial |  24 | v2          | joint      | -0.0035 [-0.0073, +0.0003] (160) | +0.0102 [+0.0022, +0.0177] (160) |
| initial |  24 | v2          | v1         | -0.0021 [-0.0063, +0.0023] (160) | +0.0114 [+0.0027, +0.0199] (160) |
| initial |  24 | v2          | v2_linear  | -0.0010 [-0.0019, -0.0000] (160) | +0.0012 [-0.0003, +0.0028] (160) |
| initial |  24 | v2          | v2_open    | -0.0020 [-0.0052, +0.0018] (160) | +0.0062 [+0.0014, +0.0111] (160) |
| initial |  36 | v1          | adaptive   | -0.0020 [-0.0040, -0.0002] (146) | +0.0038 [+0.0002, +0.0072] (146) |
| initial |  36 | v1          | direct_cal | -0.0002 [-0.0027, +0.0022] (146) | +0.0068 [+0.0014, +0.0121] (146) |
| initial |  36 | v1          | direct_net | +0.0008 [-0.0016, +0.0033] (146) | -0.0009 [-0.0061, +0.0043] (146) |
| initial |  36 | v1          | fusion     | -0.0020 [-0.0040, -0.0002] (146) | +0.0038 [+0.0002, +0.0072] (146) |
| initial |  36 | v1          | guided_net | +0.0000 [+0.0000, +0.0000] (146) | +0.0000 [+0.0000, +0.0000] (146) |
| initial |  36 | v1          | joint      | -0.0022 [-0.0044, -0.0003] (146) | +0.0033 [-0.0004, +0.0069] (146) |
| initial |  36 | v1          | v2         | -0.0008 [-0.0063, +0.0040] (146) | -0.0067 [-0.0153, +0.0019] (146) |
| initial |  36 | v1          | v2_linear  | -0.0016 [-0.0072, +0.0034] (146) | -0.0059 [-0.0144, +0.0028] (146) |
| initial |  36 | v1          | v2_open    | -0.0019 [-0.0084, +0.0037] (146) | -0.0024 [-0.0119, +0.0070] (146) |
| initial |  36 | v2          | adaptive   | -0.0012 [-0.0056, +0.0034] (146) | +0.0105 [+0.0019, +0.0190] (146) |
| initial |  36 | v2          | direct_cal | +0.0006 [-0.0034, +0.0054] (146) | +0.0134 [+0.0057, +0.0213] (146) |
| initial |  36 | v2          | direct_net | +0.0016 [-0.0025, +0.0068] (146) | +0.0058 [-0.0010, +0.0128] (146) |
| initial |  36 | v2          | fusion     | -0.0012 [-0.0056, +0.0034] (146) | +0.0105 [+0.0019, +0.0190] (146) |
| initial |  36 | v2          | guided_net | +0.0008 [-0.0040, +0.0063] (146) | +0.0067 [-0.0019, +0.0153] (146) |
| initial |  36 | v2          | joint      | -0.0014 [-0.0055, +0.0030] (146) | +0.0099 [+0.0017, +0.0182] (146) |
| initial |  36 | v2          | v1         | +0.0008 [-0.0040, +0.0063] (146) | +0.0067 [-0.0019, +0.0153] (146) |
| initial |  36 | v2          | v2_linear  | -0.0008 [-0.0015, -0.0001] (146) | +0.0008 [-0.0008, +0.0023] (146) |
| initial |  36 | v2          | v2_open    | -0.0011 [-0.0034, +0.0011] (146) | +0.0043 [-0.0002, +0.0084] (146) |
| initial |  48 | v1          | adaptive   | -0.0024 [-0.0049, -0.0001] (135) | +0.0046 [+0.0000, +0.0092] (135) |
| initial |  48 | v1          | direct_cal | -0.0001 [-0.0033, +0.0031] (135) | +0.0084 [+0.0011, +0.0156] (135) |
| initial |  48 | v1          | direct_net | +0.0007 [-0.0025, +0.0038] (135) | -0.0009 [-0.0074, +0.0056] (135) |
| initial |  48 | v1          | fusion     | -0.0024 [-0.0049, -0.0001] (135) | +0.0046 [+0.0000, +0.0092] (135) |
| initial |  48 | v1          | guided_net | +0.0000 [+0.0000, +0.0000] (135) | +0.0000 [+0.0000, +0.0000] (135) |
| initial |  48 | v1          | joint      | -0.0026 [-0.0052, -0.0001] (135) | +0.0038 [-0.0011, +0.0087] (135) |
| initial |  48 | v1          | v2         | -0.0025 [-0.0095, +0.0040] (135) | -0.0042 [-0.0147, +0.0069] (135) |
| initial |  48 | v1          | v2_linear  | -0.0025 [-0.0097, +0.0044] (135) | -0.0026 [-0.0134, +0.0089] (135) |
| initial |  48 | v1          | v2_open    | -0.0013 [-0.0091, +0.0063] (135) | +0.0028 [-0.0091, +0.0150] (135) |
| initial |  48 | v2          | adaptive   | +0.0000 [-0.0054, +0.0055] (135) | +0.0088 [-0.0011, +0.0185] (135) |
| initial |  48 | v2          | direct_cal | +0.0024 [-0.0029, +0.0083] (135) | +0.0126 [+0.0037, +0.0215] (135) |
| initial |  48 | v2          | direct_net | +0.0032 [-0.0024, +0.0096] (135) | +0.0033 [-0.0051, +0.0119] (135) |
| initial |  48 | v2          | fusion     | +0.0000 [-0.0054, +0.0055] (135) | +0.0088 [-0.0011, +0.0185] (135) |
| initial |  48 | v2          | guided_net | +0.0025 [-0.0040, +0.0095] (135) | +0.0042 [-0.0069, +0.0147] (135) |
| initial |  48 | v2          | joint      | -0.0001 [-0.0054, +0.0052] (135) | +0.0080 [-0.0016, +0.0172] (135) |
| initial |  48 | v2          | v1         | +0.0025 [-0.0040, +0.0095] (135) | +0.0042 [-0.0069, +0.0147] (135) |
| initial |  48 | v2          | v2_linear  | +0.0000 [-0.0006, +0.0006] (135) | +0.0017 [+0.0003, +0.0030] (135) |
| initial |  48 | v2          | v2_open    | +0.0012 [-0.0007, +0.0032] (135) | +0.0071 [+0.0031, +0.0111] (135) |
| later   |   0 | single      | history    | -0.0012 [-0.0023, -0.0002] (160) | -0.0035 [-0.0055, -0.0017] (160) |
| later   |  12 | single      | history    | -0.0005 [-0.0009, -0.0001] (160) | -0.0020 [-0.0031, -0.0010] (160) |
| later   |  24 | single      | history    | -0.0015 [-0.0030, -0.0001] (146) | -0.0041 [-0.0067, -0.0015] (146) |
| later   |  36 | single      | history    | -0.0017 [-0.0037, +0.0001] (135) | -0.0045 [-0.0080, -0.0011] (135) |
| weather |  12 | persistence | diagnostic | -0.0002 [-0.0010, +0.0006] (10)  | -0.0020 [-0.0049, +0.0004] (10)  |
| weather |  12 | persistence | gfs        | -0.0000 [-0.0008, +0.0007] (10)  | -0.0008 [-0.0024, +0.0006] (10)  |

### Dispatch • contained, observed_min, avoided, burned_km2

| study    |   h | ref     | model      | contained                       | observed_min                             | avoided                         | burned_km2                      |
|:---------|----:|:--------|:-----------|:--------------------------------|:-----------------------------------------|:--------------------------------|:--------------------------------|
| dispatch |  12 | both    | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0219 [-0.0329, -0.0129] (31) | +0.0219 [+0.0129, +0.0329] (31) |
| dispatch |  12 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) |
| dispatch |  12 | both    | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0132 [-0.0239, -0.0032] (31) | +0.0132 [+0.0032, +0.0239] (31) |
| dispatch |  12 | both    | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0758 [-0.0965, -0.0555] (31) | +0.0758 [+0.0555, +0.0965] (31) |
| dispatch |  12 | both    | gap        | +0.0645 [+0.0000, +0.1613] (31) | -37.4194 [-93.5484, +0.0000] (31)        | +0.6868 [+0.5087, +0.8961] (31) | -0.6868 [-0.8961, -0.5087] (31) |
| dispatch |  12 | both    | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0077 [-0.0148, -0.0023] (31) | +0.0077 [+0.0023, +0.0148] (31) |
| dispatch |  12 | both    | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0119 [-0.0197, -0.0045] (31) | +0.0119 [+0.0045, +0.0197] (31) |
| dispatch |  12 | both    | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0023 [-0.0065, +0.0013] (31) | +0.0023 [-0.0013, +0.0065] (31) |
| dispatch |  12 | both    | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0061 [-0.0177, +0.0045] (31) | +0.0061 [-0.0045, +0.0177] (31) |
| dispatch |  12 | both    | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0003 [-0.0065, +0.0061] (31) | +0.0003 [-0.0061, +0.0065] (31) |
| dispatch |  12 | both    | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0032 [-0.0110, +0.0035] (31) | +0.0032 [-0.0035, +0.0110] (31) |
| dispatch |  12 | both    | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.1013 [-0.1265, -0.0768] (31) | +0.1013 [+0.0768, +0.1265] (31) |
| dispatch |  12 | both    | rolling    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0029 [-0.0090, +0.0026] (31) | +0.0029 [-0.0026, +0.0090] (31) |
| dispatch |  12 | both    | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -561.2903 [-580.0000, -523.8710] (31)    | +0.7039 [+0.5235, +0.9145] (31) | -0.7039 [-0.9145, -0.5235] (31) |
| dispatch |  12 | both    | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0045 [+0.0006, +0.0090] (31) | -0.0045 [-0.0090, -0.0006] (31) |
| dispatch |  12 | both    | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0200 [-0.0297, -0.0123] (31) | +0.0200 [+0.0123, +0.0297] (31) |
| dispatch |  12 | both    | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0097 [-0.0200, -0.0003] (31) | +0.0097 [+0.0003, +0.0200] (31) |
| dispatch |  12 | both    | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0352 [+0.0187, +0.0535] (31) | -0.0352 [-0.0535, -0.0187] (31) |
| dispatch |  12 | both    | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0213 [+0.0097, +0.0339] (31) | -0.0213 [-0.0339, -0.0097] (31) |
| dispatch |  12 | rolling | both       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0029 [-0.0026, +0.0090] (31) | -0.0029 [-0.0090, +0.0026] (31) |
| dispatch |  12 | rolling | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0190 [-0.0281, -0.0106] (31) | +0.0190 [+0.0106, +0.0281] (31) |
| dispatch |  12 | rolling | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0029 [-0.0026, +0.0090] (31) | -0.0029 [-0.0090, +0.0026] (31) |
| dispatch |  12 | rolling | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0103 [-0.0190, -0.0010] (31) | +0.0103 [+0.0010, +0.0190] (31) |
| dispatch |  12 | rolling | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0729 [-0.0939, -0.0529] (31) | +0.0729 [+0.0529, +0.0939] (31) |
| dispatch |  12 | rolling | gap        | +0.0645 [+0.0000, +0.1613] (31) | -37.4194 [-93.5484, +0.0000] (31)        | +0.6897 [+0.5106, +0.9003] (31) | -0.6897 [-0.9003, -0.5106] (31) |
| dispatch |  12 | rolling | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0048 [-0.0097, +0.0000] (31) | +0.0048 [-0.0000, +0.0097] (31) |
| dispatch |  12 | rolling | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0090 [-0.0171, -0.0013] (31) | +0.0090 [+0.0013, +0.0171] (31) |
| dispatch |  12 | rolling | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0006 [-0.0035, +0.0055] (31) | -0.0006 [-0.0055, +0.0035] (31) |
| dispatch |  12 | rolling | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0032 [-0.0126, +0.0058] (31) | +0.0032 [-0.0058, +0.0126] (31) |
| dispatch |  12 | rolling | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0026 [-0.0032, +0.0097] (31) | -0.0026 [-0.0097, +0.0032] (31) |
| dispatch |  12 | rolling | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0003 [-0.0074, +0.0065] (31) | +0.0003 [-0.0065, +0.0074] (31) |
| dispatch |  12 | rolling | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0984 [-0.1219, -0.0752] (31) | +0.0984 [+0.0752, +0.1219] (31) |
| dispatch |  12 | rolling | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -561.2903 [-580.0000, -523.8710] (31)    | +0.7068 [+0.5265, +0.9184] (31) | -0.7068 [-0.9184, -0.5265] (31) |
| dispatch |  12 | rolling | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0074 [+0.0023, +0.0132] (31) | -0.0074 [-0.0132, -0.0023] (31) |
| dispatch |  12 | rolling | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0171 [-0.0268, -0.0090] (31) | +0.0171 [+0.0090, +0.0268] (31) |
| dispatch |  12 | rolling | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0068 [-0.0171, +0.0026] (31) | +0.0068 [-0.0026, +0.0171] (31) |
| dispatch |  12 | rolling | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0381 [+0.0206, +0.0568] (31) | -0.0381 [-0.0568, -0.0206] (31) |
| dispatch |  12 | rolling | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0242 [+0.0119, +0.0377] (31) | -0.0242 [-0.0377, -0.0119] (31) |
| dispatch |  24 | both    | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0813 [-0.1135, -0.0510] (31) | +0.0813 [+0.0510, +0.1135] (31) |
| dispatch |  24 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) |
| dispatch |  24 | both    | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0116 [-0.0355, +0.0103] (31) | +0.0116 [-0.0103, +0.0355] (31) |
| dispatch |  24 | both    | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.1848 [-0.2423, -0.1313] (31) | +0.1848 [+0.1313, +0.2423] (31) |
| dispatch |  24 | both    | gap        | +0.0968 [+0.0000, +0.1935] (31) | -88.0645 [-213.8710, +0.0000] (31)       | +1.8442 [+1.4048, +2.3539] (31) | -1.8442 [-2.3539, -1.4048] (31) |
| dispatch |  24 | both    | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0065 [-0.0232, +0.0116] (31) | +0.0065 [-0.0116, +0.0232] (31) |
| dispatch |  24 | both    | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0297 [-0.0494, -0.0126] (31) | +0.0297 [+0.0126, +0.0494] (31) |
| dispatch |  24 | both    | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0006 [-0.0197, +0.0184] (31) | +0.0006 [-0.0184, +0.0197] (31) |
| dispatch |  24 | both    | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0010 [-0.0245, +0.0207] (31) | +0.0010 [-0.0207, +0.0245] (31) |
| dispatch |  24 | both    | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0097 [-0.0129, +0.0329] (31) | -0.0097 [-0.0329, +0.0129] (31) |
| dispatch |  24 | both    | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0006 [-0.0135, +0.0148] (31) | -0.0006 [-0.0148, +0.0135] (31) |
| dispatch |  24 | both    | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2158 [-0.2755, -0.1597] (31) | +0.2158 [+0.1597, +0.2755] (31) |
| dispatch |  24 | both    | rolling    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0035 [-0.0248, +0.0197] (31) | +0.0035 [-0.0197, +0.0248] (31) |
| dispatch |  24 | both    | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -1258.0645 [-1300.0000, -1174.1935] (31) | +1.9577 [+1.5135, +2.4791] (31) | -1.9577 [-2.4791, -1.5135] (31) |
| dispatch |  24 | both    | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0229 [+0.0032, +0.0435] (31) | -0.0229 [-0.0435, -0.0032] (31) |
| dispatch |  24 | both    | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0419 [-0.0642, -0.0226] (31) | +0.0419 [+0.0226, +0.0642] (31) |
| dispatch |  24 | both    | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0213 [-0.0500, +0.0042] (31) | +0.0213 [-0.0042, +0.0500] (31) |
| dispatch |  24 | both    | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0835 [+0.0423, +0.1271] (31) | -0.0835 [-0.1271, -0.0423] (31) |
| dispatch |  24 | both    | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0116 [-0.0155, +0.0381] (31) | -0.0116 [-0.0381, +0.0155] (31) |
| dispatch |  24 | rolling | both       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0035 [-0.0197, +0.0248] (31) | -0.0035 [-0.0248, +0.0197] (31) |
| dispatch |  24 | rolling | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0777 [-0.1074, -0.0500] (31) | +0.0777 [+0.0500, +0.1074] (31) |
| dispatch |  24 | rolling | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0035 [-0.0197, +0.0248] (31) | -0.0035 [-0.0248, +0.0197] (31) |
| dispatch |  24 | rolling | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0081 [-0.0245, +0.0100] (31) | +0.0081 [-0.0100, +0.0245] (31) |
| dispatch |  24 | rolling | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.1813 [-0.2361, -0.1319] (31) | +0.1813 [+0.1319, +0.2361] (31) |
| dispatch |  24 | rolling | gap        | +0.0968 [+0.0000, +0.1935] (31) | -88.0645 [-213.8710, +0.0000] (31)       | +1.8477 [+1.4106, +2.3604] (31) | -1.8477 [-2.3604, -1.4106] (31) |
| dispatch |  24 | rolling | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0029 [-0.0148, +0.0107] (31) | +0.0029 [-0.0107, +0.0148] (31) |
| dispatch |  24 | rolling | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0261 [-0.0529, -0.0010] (31) | +0.0261 [+0.0010, +0.0529] (31) |
| dispatch |  24 | rolling | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0029 [-0.0081, +0.0158] (31) | -0.0029 [-0.0158, +0.0081] (31) |
| dispatch |  24 | rolling | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0026 [-0.0207, +0.0261] (31) | -0.0026 [-0.0261, +0.0207] (31) |
| dispatch |  24 | rolling | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0132 [-0.0142, +0.0413] (31) | -0.0132 [-0.0413, +0.0142] (31) |
| dispatch |  24 | rolling | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0042 [-0.0197, +0.0265] (31) | -0.0042 [-0.0265, +0.0197] (31) |
| dispatch |  24 | rolling | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2123 [-0.2668, -0.1613] (31) | +0.2123 [+0.1613, +0.2668] (31) |
| dispatch |  24 | rolling | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -1258.0645 [-1300.0000, -1174.1935] (31) | +1.9613 [+1.5132, +2.4849] (31) | -1.9613 [-2.4849, -1.5132] (31) |
| dispatch |  24 | rolling | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0265 [-0.0010, +0.0552] (31) | -0.0265 [-0.0552, +0.0010] (31) |
| dispatch |  24 | rolling | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0384 [-0.0597, -0.0197] (31) | +0.0384 [+0.0197, +0.0597] (31) |
| dispatch |  24 | rolling | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0177 [-0.0371, +0.0016] (31) | +0.0177 [-0.0016, +0.0371] (31) |
| dispatch |  24 | rolling | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0871 [+0.0448, +0.1303] (31) | -0.0871 [-0.1303, -0.0448] (31) |
| dispatch |  24 | rolling | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0152 [-0.0087, +0.0419] (31) | -0.0152 [-0.0419, +0.0087] (31) |
| dispatch |  48 | both    | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.1545 [-0.2310, -0.0890] (31) | +0.1545 [+0.0890, +0.2310] (31) |
| dispatch |  48 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) |
| dispatch |  48 | both    | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0194 [-0.0558, +0.0132] (31) | +0.0194 [-0.0132, +0.0558] (31) |
| dispatch |  48 | both    | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2700 [-0.3787, -0.1761] (31) | +0.2700 [+0.1761, +0.3787] (31) |
| dispatch |  48 | both    | gap        | +0.0968 [+0.0000, +0.1935] (31) | -227.4194 [-505.4839, +0.0000] (31)      | +4.2945 [+3.4015, +5.2865] (31) | -4.2945 [-5.2865, -3.4015] (31) |
| dispatch |  48 | both    | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0171 [-0.0739, +0.0345] (31) | +0.0171 [-0.0345, +0.0739] (31) |
| dispatch |  48 | both    | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0397 [-0.0732, -0.0129] (31) | +0.0397 [+0.0129, +0.0732] (31) |
| dispatch |  48 | both    | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0003 [-0.0516, +0.0510] (31) | +0.0003 [-0.0510, +0.0516] (31) |
| dispatch |  48 | both    | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0174 [-0.0539, +0.0803] (31) | -0.0174 [-0.0803, +0.0539] (31) |
| dispatch |  48 | both    | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0081 [-0.0513, +0.0619] (31) | -0.0081 [-0.0619, +0.0513] (31) |
| dispatch |  48 | both    | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0284 [-0.0065, +0.0665] (31) | -0.0284 [-0.0665, +0.0065] (31) |
| dispatch |  48 | both    | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2984 [-0.4097, -0.2019] (31) | +0.2984 [+0.2019, +0.4097] (31) |
| dispatch |  48 | both    | rolling    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0084 [-0.0568, +0.0458] (31) | +0.0084 [-0.0458, +0.0568] (31) |
| dispatch |  48 | both    | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -2651.6129 [-2740.0000, -2474.8387] (31) | +5.0019 [+4.0650, +6.0439] (31) | -5.0019 [-6.0439, -4.0650] (31) |
| dispatch |  48 | both    | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0129 [-0.0348, +0.0545] (31) | -0.0129 [-0.0545, +0.0348] (31) |
| dispatch |  48 | both    | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0829 [-0.1326, -0.0410] (31) | +0.0829 [+0.0410, +0.1326] (31) |
| dispatch |  48 | both    | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0487 [-0.1165, +0.0110] (31) | +0.0487 [-0.0110, +0.1165] (31) |
| dispatch |  48 | both    | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0916 [+0.0497, +0.1377] (31) | -0.0916 [-0.1377, -0.0497] (31) |
| dispatch |  48 | both    | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0181 [-0.0342, +0.0681] (31) | -0.0181 [-0.0681, +0.0342] (31) |
| dispatch |  48 | rolling | both       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0084 [-0.0458, +0.0568] (31) | -0.0084 [-0.0568, +0.0458] (31) |
| dispatch |  48 | rolling | budget110  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.1461 [-0.2100, -0.0894] (31) | +0.1461 [+0.0894, +0.2100] (31) |
| dispatch |  48 | rolling | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0084 [-0.0458, +0.0568] (31) | -0.0084 [-0.0568, +0.0458] (31) |
| dispatch |  48 | rolling | delayed    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0110 [-0.0458, +0.0210] (31) | +0.0110 [-0.0210, +0.0458] (31) |
| dispatch |  48 | rolling | distant    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2616 [-0.3581, -0.1748] (31) | +0.2616 [+0.1748, +0.3581] (31) |
| dispatch |  48 | rolling | gap        | +0.0968 [+0.0000, +0.1935] (31) | -227.4194 [-505.4839, +0.0000] (31)      | +4.3029 [+3.4060, +5.2910] (31) | -4.3029 [-5.2910, -3.4060] (31) |
| dispatch |  48 | rolling | greedy     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0087 [-0.0461, +0.0252] (31) | +0.0087 [-0.0252, +0.0461] (31) |
| dispatch |  48 | rolling | guarded    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0313 [-0.0832, +0.0155] (31) | +0.0313 [-0.0155, +0.0832] (31) |
| dispatch |  48 | rolling | hungarian  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0081 [-0.0142, +0.0323] (31) | -0.0081 [-0.0323, +0.0142] (31) |
| dispatch |  48 | rolling | lines_only | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0258 [-0.0477, +0.0981] (31) | -0.0258 [-0.0981, +0.0477] (31) |
| dispatch |  48 | rolling | linked     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0165 [-0.0500, +0.0823] (31) | -0.0165 [-0.0823, +0.0500] (31) |
| dispatch |  48 | rolling | no_refill  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0368 [-0.0248, +0.0952] (31) | -0.0368 [-0.0952, +0.0248] (31) |
| dispatch |  48 | rolling | none       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.2900 [-0.3881, -0.2016] (31) | +0.2900 [+0.2016, +0.3881] (31) |
| dispatch |  48 | rolling | sealed     | +0.9677 [+0.9032, +1.0000] (31) | -2651.6129 [-2740.0000, -2474.8387] (31) | +5.0103 [+4.0731, +6.0516] (31) | -5.0103 [-6.0516, -4.0731] (31) |
| dispatch |  48 | rolling | sequence   | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0213 [-0.0452, +0.0881] (31) | -0.0213 [-0.0881, +0.0452] (31) |
| dispatch |  48 | rolling | slow_build | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0745 [-0.1190, -0.0358] (31) | +0.0745 [+0.0358, +0.1190] (31) |
| dispatch |  48 | rolling | static     | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | -0.0403 [-0.0936, +0.0103] (31) | +0.0403 [-0.0103, +0.0936] (31) |
| dispatch |  48 | rolling | top64      | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.1000 [+0.0310, +0.1626] (31) | -0.1000 [-0.1626, -0.0310] (31) |
| dispatch |  48 | rolling | twin       | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)          | +0.0265 [-0.0219, +0.0739] (31) | -0.0265 [-0.0739, +0.0219] (31) |

### Dispatch • asset_km2, line_m, water_l, retardant_l

| study    |   h | ref     | model      | asset_km2                       | line_m                                  | water_l                                  | retardant_l                              |
|:---------|----:|:--------|:-----------|:--------------------------------|:----------------------------------------|:-----------------------------------------|:-----------------------------------------|
| dispatch |  12 | both    | budget110  | +0.0355 [+0.0161, +0.0581] (31) | -458.0645 [-574.2742, -335.4839] (31)   | -1503.2258 [-2154.8387, -909.6774] (31)  | -258.0645 [-516.1290, -64.5161] (31)     |
| dispatch |  12 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)         | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | delayed    | +0.0145 [-0.0129, +0.0355] (31) | -45.1613 [-103.2258, +16.1290] (31)     | -593.5484 [-1174.1935, -129.0323] (31)   | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  12 | both    | distant    | +0.1597 [+0.1032, +0.2194] (31) | -974.1935 [-1183.8710, -767.7419] (31)  | -2380.6452 [-3213.0645, -1606.2903] (31) | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  12 | both    | gap        | -0.1984 [-0.2888, -0.1226] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  12 | both    | greedy     | +0.0065 [-0.0065, +0.0194] (31) | -16.1290 [-51.6129, +16.1290] (31)      | -45.1613 [-290.3226, +154.8387] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | guarded    | +0.0323 [+0.0113, +0.0565] (31) | -109.6774 [-187.0968, -38.7097] (31)    | +58.0645 [-193.5484, +309.6774] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  12 | both    | hungarian  | +0.0032 [-0.0081, +0.0145] (31) | -6.4516 [-38.7097, +22.5806] (31)       | +51.6129 [+0.0000, +154.8387] (31)       | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  12 | both    | lines_only | -0.0306 [-0.0565, -0.0048] (31) | -19.3548 [-70.9677, +22.5806] (31)      | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  12 | both    | linked     | +0.0081 [-0.0065, +0.0210] (31) | +58.0645 [+19.3548, +100.0000] (31)     | +122.5806 [-135.4839, +374.1935] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | no_refill  | -0.0177 [-0.0323, -0.0032] (31) | +3.2258 [-35.4839, +41.9355] (31)       | -3580.6452 [-4290.3226, -2909.5161] (31) | -4000.0000 [-4000.0000, -4000.0000] (31) |
| dispatch |  12 | both    | none       | +0.1855 [+0.1226, +0.2516] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  12 | both    | rolling    | -0.0016 [-0.0129, +0.0097] (31) | -9.6774 [-45.1613, +29.0323] (31)       | +251.6129 [+83.8710, +451.7742] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  12 | both    | sealed     | -0.2016 [-0.2920, -0.1258] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  12 | both    | sequence   | -0.0048 [-0.0129, +0.0032] (31) | +35.4839 [+3.2258, +70.9677] (31)       | +116.1290 [-103.2258, +354.8387] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | slow_build | +0.0306 [+0.0161, +0.0484] (31) | -235.4839 [-303.2258, -170.9677] (31)   | +32.2581 [+0.0000, +96.7742] (31)        | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | static     | -0.0097 [-0.0258, +0.0065] (31) | -74.1935 [-132.2581, -16.0484] (31)     | +6.4516 [-367.7419, +335.4839] (31)      | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | top64      | -0.0000 [-0.0048, +0.0048] (31) | +370.9677 [+216.1290, +541.9355] (31)   | +2296.7742 [+1477.4194, +3212.9032] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | both    | twin       | -0.0129 [-0.0355, +0.0081] (31) | +241.9355 [+109.6774, +374.1935] (31)   | +3683.8710 [+3006.4516, +4341.9355] (31) | +3677.4194 [+3290.3226, +4000.0000] (31) |
| dispatch |  12 | rolling | both       | +0.0016 [-0.0097, +0.0129] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | budget110  | +0.0371 [+0.0113, +0.0677] (31) | -448.3871 [-570.9677, -325.8065] (31)   | -1754.8387 [-2400.0000, -1161.2903] (31) | -129.0323 [-451.6129, +258.0645] (31)    |
| dispatch |  12 | rolling | budget440  | +0.0016 [-0.0097, +0.0129] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | delayed    | +0.0161 [-0.0145, +0.0419] (31) | -35.4839 [-83.8710, +19.3548] (31)      | -845.1613 [-1412.9032, -393.3871] (31)   | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | rolling | distant    | +0.1613 [+0.1032, +0.2242] (31) | -964.5161 [-1174.2742, -748.3871] (31)  | -2632.2581 [-3477.4194, -1851.6129] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | rolling | gap        | -0.1968 [-0.2871, -0.1226] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  12 | rolling | greedy     | +0.0081 [-0.0016, +0.0177] (31) | -6.4516 [-51.6129, +35.4839] (31)       | -296.7742 [-567.7419, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | guarded    | +0.0339 [+0.0145, +0.0565] (31) | -100.0000 [-174.1935, -35.4839] (31)    | -193.5484 [-464.5161, +38.7097] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | rolling | hungarian  | +0.0048 [-0.0032, +0.0129] (31) | +3.2258 [-35.4839, +35.4839] (31)       | -200.0000 [-380.6452, -51.6129] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  12 | rolling | lines_only | -0.0290 [-0.0548, -0.0048] (31) | -9.6774 [-64.5161, +41.9355] (31)       | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  12 | rolling | linked     | +0.0097 [-0.0032, +0.0210] (31) | +67.7419 [+19.3548, +119.3548] (31)     | -129.0323 [-406.4516, +135.4839] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | no_refill  | -0.0161 [-0.0339, +0.0016] (31) | +12.9032 [-29.0323, +54.8387] (31)      | -3832.2581 [-4516.1290, -3174.1935] (31) | -3870.9677 [-4000.0000, -3612.9032] (31) |
| dispatch |  12 | rolling | none       | +0.1871 [+0.1226, +0.2565] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  12 | rolling | sealed     | -0.2000 [-0.2903, -0.1258] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  12 | rolling | sequence   | -0.0032 [-0.0113, +0.0048] (31) | +45.1613 [-12.9032, +106.4516] (31)     | -135.4839 [-374.1935, +77.4194] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | slow_build | +0.0323 [+0.0145, +0.0516] (31) | -225.8065 [-296.7742, -161.2903] (31)   | -219.3548 [-419.5161, -51.6129] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | static     | -0.0081 [-0.0242, +0.0081] (31) | -64.5161 [-125.8065, +0.0000] (31)      | -245.1613 [-690.3226, +141.9355] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | top64      | +0.0016 [-0.0097, +0.0129] (31) | +380.6452 [+219.3548, +554.8387] (31)   | +2045.1613 [+1212.9032, +2974.1935] (31) | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  12 | rolling | twin       | -0.0113 [-0.0323, +0.0097] (31) | +251.6129 [+125.8065, +380.6452] (31)   | +3432.2581 [+2709.6774, +4135.4839] (31) | +3806.4516 [+3483.8710, +4000.0000] (31) |
| dispatch |  24 | both    | budget110  | +0.1048 [+0.0565, +0.1565] (31) | -458.0645 [-574.2742, -335.4839] (31)   | -1503.2258 [-2154.8387, -909.6774] (31)  | -258.0645 [-516.1290, -64.5161] (31)     |
| dispatch |  24 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)         | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | delayed    | -0.0065 [-0.0419, +0.0242] (31) | -45.1613 [-103.2258, +16.1290] (31)     | -593.5484 [-1174.1935, -129.0323] (31)   | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  24 | both    | distant    | +0.3355 [+0.2113, +0.4742] (31) | -974.1935 [-1183.8710, -767.7419] (31)  | -2380.6452 [-3213.0645, -1606.2903] (31) | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  24 | both    | gap        | -0.3081 [-0.4419, -0.1919] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  24 | both    | greedy     | -0.0113 [-0.0710, +0.0274] (31) | -16.1290 [-51.6129, +16.1290] (31)      | -45.1613 [-290.3226, +154.8387] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | guarded    | +0.0565 [+0.0161, +0.1065] (31) | -109.6774 [-187.0968, -38.7097] (31)    | +58.0645 [-193.5484, +309.6774] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  24 | both    | hungarian  | -0.0194 [-0.0823, +0.0274] (31) | -6.4516 [-38.7097, +22.5806] (31)       | +51.6129 [+0.0000, +154.8387] (31)       | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  24 | both    | lines_only | -0.0500 [-0.1194, +0.0275] (31) | -19.3548 [-70.9677, +22.5806] (31)      | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  24 | both    | linked     | +0.0226 [-0.0210, +0.0661] (31) | +58.0645 [+19.3548, +100.0000] (31)     | +122.5806 [-135.4839, +374.1935] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | no_refill  | -0.0387 [-0.0726, -0.0065] (31) | +3.2258 [-35.4839, +41.9355] (31)       | -3580.6452 [-4290.3226, -2909.5161] (31) | -4000.0000 [-4000.0000, -4000.0000] (31) |
| dispatch |  24 | both    | none       | +0.3694 [+0.2355, +0.5129] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  24 | both    | rolling    | -0.0306 [-0.1000, +0.0177] (31) | -9.6774 [-45.1613, +29.0323] (31)       | +251.6129 [+83.8710, +451.7742] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  24 | both    | sealed     | -0.3177 [-0.4516, -0.2016] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  24 | both    | sequence   | +0.0000 [-0.0419, +0.0306] (31) | +35.4839 [+3.2258, +70.9677] (31)       | +116.1290 [-103.2258, +354.8387] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | slow_build | +0.0516 [+0.0097, +0.0919] (31) | -235.4839 [-303.2258, -170.9677] (31)   | +32.2581 [+0.0000, +96.7742] (31)        | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | static     | -0.0065 [-0.0565, +0.0452] (31) | -74.1935 [-132.2581, -16.0484] (31)     | +6.4516 [-367.7419, +335.4839] (31)      | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | top64      | +0.0016 [-0.0032, +0.0081] (31) | +370.9677 [+216.1290, +541.9355] (31)   | +2296.7742 [+1477.4194, +3212.9032] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | both    | twin       | +0.0194 [-0.0274, +0.0677] (31) | +241.9355 [+109.6774, +374.1935] (31)   | +3683.8710 [+3006.4516, +4341.9355] (31) | +3677.4194 [+3290.3226, +4000.0000] (31) |
| dispatch |  24 | rolling | both       | +0.0306 [-0.0177, +0.1000] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | budget110  | +0.1355 [+0.0548, +0.2371] (31) | -448.3871 [-570.9677, -325.8065] (31)   | -1754.8387 [-2400.0000, -1161.2903] (31) | -129.0323 [-451.6129, +258.0645] (31)    |
| dispatch |  24 | rolling | budget440  | +0.0306 [-0.0177, +0.1000] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | delayed    | +0.0242 [-0.0210, +0.0758] (31) | -35.4839 [-83.8710, +19.3548] (31)      | -845.1613 [-1412.9032, -393.3871] (31)   | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | rolling | distant    | +0.3661 [+0.2258, +0.5226] (31) | -964.5161 [-1174.2742, -748.3871] (31)  | -2632.2581 [-3477.4194, -1851.6129] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | rolling | gap        | -0.2774 [-0.3839, -0.1806] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  24 | rolling | greedy     | +0.0194 [-0.0081, +0.0484] (31) | -6.4516 [-51.6129, +35.4839] (31)       | -296.7742 [-567.7419, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | guarded    | +0.0871 [+0.0226, +0.1677] (31) | -100.0000 [-174.1935, -35.4839] (31)    | -193.5484 [-464.5161, +38.7097] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | rolling | hungarian  | +0.0113 [-0.0097, +0.0339] (31) | +3.2258 [-35.4839, +35.4839] (31)       | -200.0000 [-380.6452, -51.6129] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  24 | rolling | lines_only | -0.0194 [-0.0823, +0.0548] (31) | -9.6774 [-64.5161, +41.9355] (31)       | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  24 | rolling | linked     | +0.0532 [-0.0016, +0.1290] (31) | +67.7419 [+19.3548, +119.3548] (31)     | -129.0323 [-406.4516, +135.4839] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | no_refill  | -0.0081 [-0.0629, +0.0581] (31) | +12.9032 [-29.0323, +54.8387] (31)      | -3832.2581 [-4516.1290, -3174.1935] (31) | -3870.9677 [-4000.0000, -3612.9032] (31) |
| dispatch |  24 | rolling | none       | +0.4000 [+0.2532, +0.5597] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  24 | rolling | sealed     | -0.2871 [-0.3952, -0.1903] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  24 | rolling | sequence   | +0.0306 [-0.0032, +0.0677] (31) | +45.1613 [-12.9032, +106.4516] (31)     | -135.4839 [-374.1935, +77.4194] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | slow_build | +0.0823 [+0.0210, +0.1661] (31) | -225.8065 [-296.7742, -161.2903] (31)   | -219.3548 [-419.5161, -51.6129] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | static     | +0.0242 [-0.0258, +0.0823] (31) | -64.5161 [-125.8065, +0.0000] (31)      | -245.1613 [-690.3226, +141.9355] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | top64      | +0.0323 [-0.0145, +0.1016] (31) | +380.6452 [+219.3548, +554.8387] (31)   | +2045.1613 [+1212.9032, +2974.1935] (31) | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  24 | rolling | twin       | +0.0500 [+0.0016, +0.1048] (31) | +251.6129 [+125.8065, +380.6452] (31)   | +3432.2581 [+2709.6774, +4135.4839] (31) | +3806.4516 [+3483.8710, +4000.0000] (31) |
| dispatch |  48 | both    | budget110  | +0.2081 [+0.0984, +0.3435] (31) | -458.0645 [-574.2742, -335.4839] (31)   | -1503.2258 [-2154.8387, -909.6774] (31)  | -258.0645 [-516.1290, -64.5161] (31)     |
| dispatch |  48 | both    | budget440  | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31)         | +0.0000 [+0.0000, +0.0000] (31)          | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | delayed    | +0.0242 [-0.0048, +0.0516] (31) | -45.1613 [-103.2258, +16.1290] (31)     | -593.5484 [-1174.1935, -129.0323] (31)   | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  48 | both    | distant    | +0.3871 [+0.2323, +0.5678] (31) | -974.1935 [-1183.8710, -767.7419] (31)  | -2380.6452 [-3213.0645, -1606.2903] (31) | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  48 | both    | gap        | -0.3903 [-0.5516, -0.2371] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  48 | both    | greedy     | +0.0113 [-0.0661, +0.0790] (31) | -16.1290 [-51.6129, +16.1290] (31)      | -45.1613 [-290.3226, +154.8387] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | guarded    | +0.0694 [-0.0194, +0.1645] (31) | -109.6774 [-187.0968, -38.7097] (31)    | +58.0645 [-193.5484, +309.6774] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  48 | both    | hungarian  | +0.0048 [-0.0355, +0.0419] (31) | -6.4516 [-38.7097, +22.5806] (31)       | +51.6129 [+0.0000, +154.8387] (31)       | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  48 | both    | lines_only | -0.1113 [-0.2742, +0.0306] (31) | -19.3548 [-70.9677, +22.5806] (31)      | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  48 | both    | linked     | +0.0274 [-0.0532, +0.1306] (31) | +58.0645 [+19.3548, +100.0000] (31)     | +122.5806 [-135.4839, +374.1935] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | no_refill  | -0.1016 [-0.2355, -0.0065] (31) | +3.2258 [-35.4839, +41.9355] (31)       | -3580.6452 [-4290.3226, -2909.5161] (31) | -4000.0000 [-4000.0000, -4000.0000] (31) |
| dispatch |  48 | both    | none       | +0.4048 [+0.2403, +0.5903] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  48 | both    | rolling    | +0.0065 [-0.0435, +0.0548] (31) | -9.6774 [-45.1613, +29.0323] (31)       | +251.6129 [+83.8710, +451.7742] (31)     | -129.0323 [-387.0968, +0.0000] (31)      |
| dispatch |  48 | both    | sealed     | -0.6032 [-0.8065, -0.4113] (31) | -1064.5161 [-1264.5161, -848.3871] (31) | -6632.2581 [-7709.6774, -5574.1935] (31) | -8000.0000 [-8000.0000, -8000.0000] (31) |
| dispatch |  48 | both    | sequence   | +0.0177 [-0.0452, +0.0919] (31) | +35.4839 [+3.2258, +70.9677] (31)       | +116.1290 [-103.2258, +354.8387] (31)    | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | slow_build | +0.1048 [+0.0210, +0.2000] (31) | -235.4839 [-303.2258, -170.9677] (31)   | +32.2581 [+0.0000, +96.7742] (31)        | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | static     | +0.0387 [-0.1081, +0.1855] (31) | -74.1935 [-132.2581, -16.0484] (31)     | +6.4516 [-367.7419, +335.4839] (31)      | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | top64      | -0.0097 [-0.0226, +0.0016] (31) | +370.9677 [+216.1290, +541.9355] (31)   | +2296.7742 [+1477.4194, +3212.9032] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | both    | twin       | -0.0226 [-0.1081, +0.0597] (31) | +241.9355 [+109.6774, +374.1935] (31)   | +3683.8710 [+3006.4516, +4341.9355] (31) | +3677.4194 [+3290.3226, +4000.0000] (31) |
| dispatch |  48 | rolling | both       | -0.0065 [-0.0548, +0.0435] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | budget110  | +0.2016 [+0.1000, +0.3178] (31) | -448.3871 [-570.9677, -325.8065] (31)   | -1754.8387 [-2400.0000, -1161.2903] (31) | -129.0323 [-451.6129, +258.0645] (31)    |
| dispatch |  48 | rolling | budget440  | -0.0065 [-0.0548, +0.0435] (31) | +9.6774 [-29.0323, +45.1613] (31)       | -251.6129 [-451.7742, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | delayed    | +0.0177 [-0.0371, +0.0726] (31) | -35.4839 [-83.8710, +19.3548] (31)      | -845.1613 [-1412.9032, -393.3871] (31)   | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | rolling | distant    | +0.3806 [+0.2371, +0.5339] (31) | -964.5161 [-1174.2742, -748.3871] (31)  | -2632.2581 [-3477.4194, -1851.6129] (31) | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | rolling | gap        | -0.3968 [-0.5581, -0.2500] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  48 | rolling | greedy     | +0.0048 [-0.0662, +0.0661] (31) | -6.4516 [-51.6129, +35.4839] (31)       | -296.7742 [-567.7419, -83.8710] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | guarded    | +0.0629 [-0.0032, +0.1403] (31) | -100.0000 [-174.1935, -35.4839] (31)    | -193.5484 [-464.5161, +38.7097] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | rolling | hungarian  | -0.0016 [-0.0710, +0.0597] (31) | +3.2258 [-35.4839, +35.4839] (31)       | -200.0000 [-380.6452, -51.6129] (31)     | +0.0000 [+0.0000, +0.0000] (31)          |
| dispatch |  48 | rolling | lines_only | -0.1177 [-0.2629, +0.0129] (31) | -9.6774 [-64.5161, +41.9355] (31)       | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  48 | rolling | linked     | +0.0210 [-0.0532, +0.1113] (31) | +67.7419 [+19.3548, +119.3548] (31)     | -129.0323 [-406.4516, +135.4839] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | no_refill  | -0.1081 [-0.2226, -0.0161] (31) | +12.9032 [-29.0323, +54.8387] (31)      | -3832.2581 [-4516.1290, -3174.1935] (31) | -3870.9677 [-4000.0000, -3612.9032] (31) |
| dispatch |  48 | rolling | none       | +0.3984 [+0.2468, +0.5613] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  48 | rolling | sealed     | -0.6097 [-0.8065, -0.4242] (31) | -1054.8387 [-1261.2903, -841.9355] (31) | -6883.8710 [-7935.4839, -5832.2581] (31) | -7870.9677 [-8000.0000, -7612.9032] (31) |
| dispatch |  48 | rolling | sequence   | +0.0113 [-0.0371, +0.0677] (31) | +45.1613 [-12.9032, +106.4516] (31)     | -135.4839 [-374.1935, +77.4194] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | slow_build | +0.0984 [+0.0323, +0.1742] (31) | -225.8065 [-296.7742, -161.2903] (31)   | -219.3548 [-419.5161, -51.6129] (31)     | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | static     | +0.0323 [-0.0855, +0.1597] (31) | -64.5161 [-125.8065, +0.0000] (31)      | -245.1613 [-690.3226, +141.9355] (31)    | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | top64      | -0.0161 [-0.0629, +0.0274] (31) | +380.6452 [+219.3548, +554.8387] (31)   | +2045.1613 [+1212.9032, +2974.1935] (31) | +129.0323 [+0.0000, +387.0968] (31)      |
| dispatch |  48 | rolling | twin       | -0.0290 [-0.0935, +0.0355] (31) | +251.6129 [+125.8065, +380.6452] (31)   | +3432.2581 [+2709.6774, +4135.4839] (31) | +3806.4516 [+3483.8710, +4000.0000] (31) |

### Dispatch • travel_km, violations, escape, planner_s

| study    |   h | ref     | model      | travel_km                          | violations                      | escape                          | planner_s                       |
|:---------|----:|:--------|:-----------|:-----------------------------------|:--------------------------------|:--------------------------------|:--------------------------------|
| dispatch |  12 | both    | budget110  | -5.1065 [-6.9259, -3.4192] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0071 [-0.0270, +0.0108] (31) |
| dispatch |  12 | both    | budget440  | +0.0065 [+0.0000, +0.0194] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0006 [-0.0092, +0.0089] (31) |
| dispatch |  12 | both    | delayed    | -0.5032 [-2.3294, +1.2677] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0152 [-0.0252, -0.0060] (31) |
| dispatch |  12 | both    | distant    | +29.8323 [+25.1032, +34.0489] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1130 [+0.0837, +0.1404] (31) |
| dispatch |  12 | both    | gap        | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2314 [-0.2589, -0.2044] (31) |
| dispatch |  12 | both    | greedy     | -0.3774 [-1.3678, +0.5742] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0224 [-0.0314, -0.0146] (31) |
| dispatch |  12 | both    | guarded    | -1.2032 [-2.3065, -0.1968] (31)    | +0.0000 [-0.0968, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4112 [+0.3747, +0.4503] (31) |
| dispatch |  12 | both    | hungarian  | +0.1871 [-0.3807, +0.7387] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0225 [-0.0299, -0.0164] (31) |
| dispatch |  12 | both    | lines_only | -20.1613 [-24.8745, -16.2450] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0684 [-0.0835, -0.0537] (31) |
| dispatch |  12 | both    | linked     | -0.0452 [-0.9516, +0.8840] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0019 [-0.0083, +0.0102] (31) |
| dispatch |  12 | both    | no_refill  | -13.4935 [-16.7710, -10.7096] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0499, -0.0229] (31) |
| dispatch |  12 | both    | none       | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  12 | both    | rolling    | +1.1000 [+0.3258, +1.9806] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0036 [-0.0114, +0.0026] (31) |
| dispatch |  12 | both    | sealed     | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  12 | both    | sequence   | -0.4613 [-1.0774, +0.1259] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1229 [+1.0203, +1.2282] (31) |
| dispatch |  12 | both    | slow_build | -0.7581 [-1.5744, -0.0323] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0054 [-0.0163, +0.0059] (31) |
| dispatch |  12 | both    | static     | +4.7935 [+2.6127, +7.3743] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0465, -0.0254] (31) |
| dispatch |  12 | both    | top64      | +3.1935 [+1.2031, +5.4484] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0585 [+0.0412, +0.0755] (31) |
| dispatch |  12 | both    | twin       | +14.6903 [+11.1968, +18.6971] (31) | +0.1613 [+0.0323, +0.3548] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1265 [+0.0874, +0.1699] (31) |
| dispatch |  12 | rolling | both       | -1.1000 [-1.9806, -0.3258] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0036 [-0.0026, +0.0114] (31) |
| dispatch |  12 | rolling | budget110  | -6.2065 [-8.3001, -4.2742] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0035 [-0.0202, +0.0121] (31) |
| dispatch |  12 | rolling | budget440  | -1.0935 [-1.9774, -0.3226] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0042 [-0.0038, +0.0118] (31) |
| dispatch |  12 | rolling | delayed    | -1.6032 [-3.6873, +0.4550] (31)    | -0.0968 [-0.2258, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0116 [-0.0212, -0.0021] (31) |
| dispatch |  12 | rolling | distant    | +28.7323 [+23.5419, +33.3098] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1166 [+0.0855, +0.1475] (31) |
| dispatch |  12 | rolling | gap        | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  12 | rolling | greedy     | -1.4774 [-2.6065, -0.4065] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0188 [-0.0244, -0.0127] (31) |
| dispatch |  12 | rolling | guarded    | -2.3032 [-3.4453, -1.2967] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4149 [+0.3790, +0.4534] (31) |
| dispatch |  12 | rolling | hungarian  | -0.9129 [-1.6678, -0.2097] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0189 [-0.0238, -0.0146] (31) |
| dispatch |  12 | rolling | lines_only | -21.2613 [-26.4968, -16.9419] (31) | -0.1290 [-0.2581, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0648 [-0.0800, -0.0508] (31) |
| dispatch |  12 | rolling | linked     | -1.1452 [-2.4484, +0.0550] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0055 [-0.0026, +0.0137] (31) |
| dispatch |  12 | rolling | no_refill  | -14.5935 [-18.2969, -11.4772] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0451, -0.0204] (31) |
| dispatch |  12 | rolling | none       | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  12 | rolling | sealed     | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  12 | rolling | sequence   | -1.5613 [-2.6616, -0.6000] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1265 [+1.0227, +1.2305] (31) |
| dispatch |  12 | rolling | slow_build | -1.8581 [-3.0227, -0.8386] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0018 [-0.0126, +0.0093] (31) |
| dispatch |  12 | rolling | static     | +3.6935 [+1.1999, +6.7131] (31)    | +0.0000 [-0.1290, +0.1290] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0421, -0.0221] (31) |
| dispatch |  12 | rolling | top64      | +2.0935 [+0.0548, +4.4806] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0621 [+0.0436, +0.0800] (31) |
| dispatch |  12 | rolling | twin       | +13.5903 [+10.3254, +17.2645] (31) | +0.0968 [-0.0645, +0.2903] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1301 [+0.0889, +0.1753] (31) |
| dispatch |  24 | both    | budget110  | -5.1065 [-6.9259, -3.4192] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0071 [-0.0270, +0.0108] (31) |
| dispatch |  24 | both    | budget440  | +0.0065 [+0.0000, +0.0194] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0006 [-0.0092, +0.0089] (31) |
| dispatch |  24 | both    | delayed    | -0.5032 [-2.3294, +1.2677] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0152 [-0.0252, -0.0060] (31) |
| dispatch |  24 | both    | distant    | +29.8323 [+25.1032, +34.0489] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1130 [+0.0837, +0.1404] (31) |
| dispatch |  24 | both    | gap        | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | -0.0323 [-0.0968, +0.0000] (31) | -0.2314 [-0.2589, -0.2044] (31) |
| dispatch |  24 | both    | greedy     | -0.3774 [-1.3678, +0.5742] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0224 [-0.0314, -0.0146] (31) |
| dispatch |  24 | both    | guarded    | -1.2032 [-2.3065, -0.1968] (31)    | +0.0000 [-0.0968, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4112 [+0.3747, +0.4503] (31) |
| dispatch |  24 | both    | hungarian  | +0.1871 [-0.3807, +0.7387] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0225 [-0.0299, -0.0164] (31) |
| dispatch |  24 | both    | lines_only | -20.1613 [-24.8745, -16.2450] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0684 [-0.0835, -0.0537] (31) |
| dispatch |  24 | both    | linked     | -0.0452 [-0.9516, +0.8840] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0019 [-0.0083, +0.0102] (31) |
| dispatch |  24 | both    | no_refill  | -13.4935 [-16.7710, -10.7096] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0499, -0.0229] (31) |
| dispatch |  24 | both    | none       | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  24 | both    | rolling    | +1.1000 [+0.3258, +1.9806] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0036 [-0.0114, +0.0026] (31) |
| dispatch |  24 | both    | sealed     | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | -0.0323 [-0.0968, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  24 | both    | sequence   | -0.4613 [-1.0774, +0.1259] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1229 [+1.0203, +1.2282] (31) |
| dispatch |  24 | both    | slow_build | -0.7581 [-1.5744, -0.0323] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0054 [-0.0163, +0.0059] (31) |
| dispatch |  24 | both    | static     | +4.7935 [+2.6127, +7.3743] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0465, -0.0254] (31) |
| dispatch |  24 | both    | top64      | +3.1935 [+1.2031, +5.4484] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0585 [+0.0412, +0.0755] (31) |
| dispatch |  24 | both    | twin       | +14.6903 [+11.1968, +18.6971] (31) | +0.1613 [+0.0323, +0.3548] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1265 [+0.0874, +0.1699] (31) |
| dispatch |  24 | rolling | both       | -1.1000 [-1.9806, -0.3258] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0036 [-0.0026, +0.0114] (31) |
| dispatch |  24 | rolling | budget110  | -6.2065 [-8.3001, -4.2742] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0035 [-0.0202, +0.0121] (31) |
| dispatch |  24 | rolling | budget440  | -1.0935 [-1.9774, -0.3226] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0042 [-0.0038, +0.0118] (31) |
| dispatch |  24 | rolling | delayed    | -1.6032 [-3.6873, +0.4550] (31)    | -0.0968 [-0.2258, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0116 [-0.0212, -0.0021] (31) |
| dispatch |  24 | rolling | distant    | +28.7323 [+23.5419, +33.3098] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1166 [+0.0855, +0.1475] (31) |
| dispatch |  24 | rolling | gap        | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | -0.0323 [-0.0968, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  24 | rolling | greedy     | -1.4774 [-2.6065, -0.4065] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0188 [-0.0244, -0.0127] (31) |
| dispatch |  24 | rolling | guarded    | -2.3032 [-3.4453, -1.2967] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4149 [+0.3790, +0.4534] (31) |
| dispatch |  24 | rolling | hungarian  | -0.9129 [-1.6678, -0.2097] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0189 [-0.0238, -0.0146] (31) |
| dispatch |  24 | rolling | lines_only | -21.2613 [-26.4968, -16.9419] (31) | -0.1290 [-0.2581, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0648 [-0.0800, -0.0508] (31) |
| dispatch |  24 | rolling | linked     | -1.1452 [-2.4484, +0.0550] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0055 [-0.0026, +0.0137] (31) |
| dispatch |  24 | rolling | no_refill  | -14.5935 [-18.2969, -11.4772] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0451, -0.0204] (31) |
| dispatch |  24 | rolling | none       | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  24 | rolling | sealed     | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | -0.0323 [-0.0968, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  24 | rolling | sequence   | -1.5613 [-2.6616, -0.6000] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1265 [+1.0227, +1.2305] (31) |
| dispatch |  24 | rolling | slow_build | -1.8581 [-3.0227, -0.8386] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0018 [-0.0126, +0.0093] (31) |
| dispatch |  24 | rolling | static     | +3.6935 [+1.1999, +6.7131] (31)    | +0.0000 [-0.1290, +0.1290] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0421, -0.0221] (31) |
| dispatch |  24 | rolling | top64      | +2.0935 [+0.0548, +4.4806] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0621 [+0.0436, +0.0800] (31) |
| dispatch |  24 | rolling | twin       | +13.5903 [+10.3254, +17.2645] (31) | +0.0968 [-0.0645, +0.2903] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1301 [+0.0889, +0.1753] (31) |
| dispatch |  48 | both    | budget110  | -5.1065 [-6.9259, -3.4192] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0071 [-0.0270, +0.0108] (31) |
| dispatch |  48 | both    | budget440  | +0.0065 [+0.0000, +0.0194] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0006 [-0.0092, +0.0089] (31) |
| dispatch |  48 | both    | delayed    | -0.5032 [-2.3294, +1.2677] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0152 [-0.0252, -0.0060] (31) |
| dispatch |  48 | both    | distant    | +29.8323 [+25.1032, +34.0489] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1130 [+0.0837, +0.1404] (31) |
| dispatch |  48 | both    | gap        | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | -0.0645 [-0.1613, +0.0000] (31) | -0.2314 [-0.2589, -0.2044] (31) |
| dispatch |  48 | both    | greedy     | -0.3774 [-1.3678, +0.5742] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0224 [-0.0314, -0.0146] (31) |
| dispatch |  48 | both    | guarded    | -1.2032 [-2.3065, -0.1968] (31)    | +0.0000 [-0.0968, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4112 [+0.3747, +0.4503] (31) |
| dispatch |  48 | both    | hungarian  | +0.1871 [-0.3807, +0.7387] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0225 [-0.0299, -0.0164] (31) |
| dispatch |  48 | both    | lines_only | -20.1613 [-24.8745, -16.2450] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0684 [-0.0835, -0.0537] (31) |
| dispatch |  48 | both    | linked     | -0.0452 [-0.9516, +0.8840] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0019 [-0.0083, +0.0102] (31) |
| dispatch |  48 | both    | no_refill  | -13.4935 [-16.7710, -10.7096] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0499, -0.0229] (31) |
| dispatch |  48 | both    | none       | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  48 | both    | rolling    | +1.1000 [+0.3258, +1.9806] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0036 [-0.0114, +0.0026] (31) |
| dispatch |  48 | both    | sealed     | -25.5871 [-30.2259, -21.6677] (31) | -0.0968 [-0.2581, +0.0000] (31) | -0.0645 [-0.1613, +0.0000] (31) | -0.2314 [-0.2589, -0.2043] (31) |
| dispatch |  48 | both    | sequence   | -0.4613 [-1.0774, +0.1259] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1229 [+1.0203, +1.2282] (31) |
| dispatch |  48 | both    | slow_build | -0.7581 [-1.5744, -0.0323] (31)    | +0.0000 [+0.0000, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0054 [-0.0163, +0.0059] (31) |
| dispatch |  48 | both    | static     | +4.7935 [+2.6127, +7.3743] (31)    | +0.0645 [+0.0000, +0.1613] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0358 [-0.0465, -0.0254] (31) |
| dispatch |  48 | both    | top64      | +3.1935 [+1.2031, +5.4484] (31)    | +0.0323 [+0.0000, +0.0968] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0585 [+0.0412, +0.0755] (31) |
| dispatch |  48 | both    | twin       | +14.6903 [+11.1968, +18.6971] (31) | +0.1613 [+0.0323, +0.3548] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1265 [+0.0874, +0.1699] (31) |
| dispatch |  48 | rolling | both       | -1.1000 [-1.9806, -0.3258] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0036 [-0.0026, +0.0114] (31) |
| dispatch |  48 | rolling | budget110  | -6.2065 [-8.3001, -4.2742] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0035 [-0.0202, +0.0121] (31) |
| dispatch |  48 | rolling | budget440  | -1.0935 [-1.9774, -0.3226] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0042 [-0.0038, +0.0118] (31) |
| dispatch |  48 | rolling | delayed    | -1.6032 [-3.6873, +0.4550] (31)    | -0.0968 [-0.2258, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0116 [-0.0212, -0.0021] (31) |
| dispatch |  48 | rolling | distant    | +28.7323 [+23.5419, +33.3098] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1166 [+0.0855, +0.1475] (31) |
| dispatch |  48 | rolling | gap        | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | -0.0645 [-0.1613, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  48 | rolling | greedy     | -1.4774 [-2.6065, -0.4065] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0188 [-0.0244, -0.0127] (31) |
| dispatch |  48 | rolling | guarded    | -2.3032 [-3.4453, -1.2967] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.4149 [+0.3790, +0.4534] (31) |
| dispatch |  48 | rolling | hungarian  | -0.9129 [-1.6678, -0.2097] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0189 [-0.0238, -0.0146] (31) |
| dispatch |  48 | rolling | lines_only | -21.2613 [-26.4968, -16.9419] (31) | -0.1290 [-0.2581, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0648 [-0.0800, -0.0508] (31) |
| dispatch |  48 | rolling | linked     | -1.1452 [-2.4484, +0.0550] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0055 [-0.0026, +0.0137] (31) |
| dispatch |  48 | rolling | no_refill  | -14.5935 [-18.2969, -11.4772] (31) | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0451, -0.0204] (31) |
| dispatch |  48 | rolling | none       | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  48 | rolling | sealed     | -26.6871 [-31.7774, -22.4709] (31) | -0.1613 [-0.3226, -0.0323] (31) | -0.0645 [-0.1613, +0.0000] (31) | -0.2278 [-0.2558, -0.2009] (31) |
| dispatch |  48 | rolling | sequence   | -1.5613 [-2.6616, -0.6000] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +1.1265 [+1.0227, +1.2305] (31) |
| dispatch |  48 | rolling | slow_build | -1.8581 [-3.0227, -0.8386] (31)    | -0.0645 [-0.1613, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0018 [-0.0126, +0.0093] (31) |
| dispatch |  48 | rolling | static     | +3.6935 [+1.1999, +6.7131] (31)    | +0.0000 [-0.1290, +0.1290] (31) | +0.0000 [+0.0000, +0.0000] (31) | -0.0322 [-0.0421, -0.0221] (31) |
| dispatch |  48 | rolling | top64      | +2.0935 [+0.0548, +4.4806] (31)    | -0.0323 [-0.0968, +0.0000] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.0621 [+0.0436, +0.0800] (31) |
| dispatch |  48 | rolling | twin       | +13.5903 [+10.3254, +17.2645] (31) | +0.0968 [-0.0645, +0.2903] (31) | +0.0000 [+0.0000, +0.0000] (31) | +0.1301 [+0.0889, +0.1753] (31) |

### Frozen weight and parameter files

| file                           | SHA256                                                           |
|:-------------------------------|:-----------------------------------------------------------------|
| phase3_v1/config.json          | 32a78df8e14b1ed12c75f8d6d2629204e227613082ebc3e2c1a6b1eb4d3670ef |
| phase3_v1/direct_net.pt        | fed0fda5a968358da18c763404dacd981ebf2cbf78b164a77b2e6c45348a8882 |
| phase3_v1/direct_tree.txt      | 2248f921baa75a604f06367b10057c8957a4c9ee0421e6011e6bd02088996b0d |
| phase3_v1/guided_net.pt        | 3828a8e65e9ca6203e9bce3af77519a1435a72137394505caa345e8d5b12e138 |
| phase3_v1/guided_tree.txt      | 481306a6d32fd530d8c0085765350a29477dd93414cb5cf61e0836c38bea70a5 |
| phase3_v1/lightgbm.txt         | b7e28c4f43854cbc76b84db51e1fee352dffe7f83daf1c3d0ef2f7f2a959c496 |
| phase3_v1/logistic.json        | 59ce5bb4259d5d7ed2eb4d734195a25619b1d59e50fde2d07d63e1cad74c8291 |
| phase3_v1/xgboost.ubj          | b88bfdfc84a83f129f5c5ce3051392bf6272024bf32c991e91bd3af45298abf6 |
| phase3_v1/prevent.json         | 5eeb5ec0475ad8b4e501dcef441f7349839c76f83028366e8811cea7f50f0fd8 |
| phase3_v1/prevent_lightgbm.txt | 019be25fc2bf5eb7d576f6d92d2b3c3acfe5f836e3aea965eb07a83750c9a81e |
| phase3_v1/prevent_xgboost.ubj  | 881eb6844ffa5db672171a5660ee38da1316df480739a5b846796c91812936b7 |
| phase5_v2/current_bce.pt       | 43f8cd4a46e938d4d018025417ba6152f1230cf864cdfc43aeffdad85dfd661c |
| phase5_v2/current_fusion.pt    | ed9e5b15eaab4892aae6c8f4cfa293b936774226a3a744726b96d4f4c2aae389 |
| phase5_v2/expanded_bce.pt      | ac7fb3ab893b374636589fd6b992fe73131b177b2e2cfebf4c3a82ee2070fb01 |
| phase5_v2/expanded_boundary.pt | a3e3d21ef0f955c2c89fa40567a154109d9bde86823929af55dd4fd7892aef41 |
| phase5_v2/expanded_dice.pt     | 7efe5e053c3e423d2adea3e866408983a9797121c9839b3cf9185766fcf25bf4 |
| phase5_v2/expanded_fixed.pt    | 33ffbeb5f3b956c0729c866dc0806847fe4adc8667fc6ae379cc49ce3878069f |
| phase5_v2/expanded_focal.pt    | 0654a24922aef8196f89b5edd9d8054caa0c8728ff9a9ed0039df11213d33b53 |
| phase5_v2/expanded_fusion.pt   | b4e448befdcd432ea2110ad3bee625ea9aa22f3bc66492280d761c0d00a2323b |
| phase5_v2/expanded_hard.pt     | 2722d8f679df681cd53804f3e40f8150f1bdd64e0d5d34bcee969b14aef1ca50 |
| phase5_v2/hazard.json          | 6bfbcccc659087ba6a8eae6db47359152740a023af4500addd7de98c6c95395d |
| phase5_v2/hazard.pt            | 2b1b355ced95efefb61de14e92b5de554a861e048b8c0582d569060564f65bbb |
| phase5_v2/odf.json             | c68484c2cf40e3fe40bd240a8c2f2209cb2a68cf760ad62165d1cd5af2a7a44a |
| phase5_v2/odf.txt              | 46e3635cc4a19731ed823d029d0f4adefc7bbf85bcfbb8b32e0a903c8aaa63cf |
| phase5_v2/odf.ubj              | 12fbe3f510d48a95f6f25d323d3c4a332260e5b5e613faa164e262df6ce0c159 |
| phase5_v2/spatial.json         | 160d3fcda3633a4ffdfe314115e026118a228d46e1b95feeeb9b0cd4550588f2 |
| phase51_v3/heads.json          | 0afd8a8964f000839c6ac4b09dad524fd1b1f502bb4c6a701fb7a854090cb476 |
| phase51_v3/sites.json          | 6b669ae0b167a52cd29d145beb91e9a99aaa70c14cb70a3742c83f70b3c6b1db |

### Candidate coefficients and local odds offsets

The last coefficient is the intercept. First-issue feature ordering and gate inputs are given in the architecture section. Reissue pixel order is direct logit, distance, density, downwind, then rate, proximity and alignment for history. Reissue event ordering is maximum and mean logit, area, maximum FRP and optionally rate.

```json
{
  "heads": {
    "direct_cal": {
      "conditional": false,
      "event": [
        [
          0.25648058303852184,
          0.2842442057848073
        ],
        [
          0.5929652475989051,
          0.6909049598914786
        ],
        [
          0.4398153531173339,
          0.9102810494088704
        ],
        [
          0.3098284959197475,
          1.0484892678580782
        ]
      ],
      "pixels": [
        [
          0.6600619872762907,
          -1.1564638665510156
        ],
        [
          0.7732760531095885,
          -0.39937709468351706
        ],
        [
          0.7405290424597648,
          -0.21923447902597631
        ],
        [
          0.6306416351626974,
          -0.3729694856578586
        ]
      ],
      "cuts": [
        [
          0.2,
          0
        ],
        [
          0.24,
          0
        ],
        [
          0.24,
          0
        ],
        [
          0.28,
          0
        ]
      ]
    },
    "fusion": {
      "conditional": false,
      "event": [
        [
          0.25648058303852184,
          0.2842442057848073
        ],
        [
          0.5929652475989051,
          0.6909049598914786
        ],
        [
          0.4398153531173339,
          0.9102810494088704
        ],
        [
          0.3098284959197475,
          1.0484892678580782
        ]
      ],
      "pixels": [
        [
          0.19891462351346478,
          0.6652729056043264,
          -0.03022280607067378,
          0.2051438975166165,
          -0.5107579576106578
        ],
        [
          0.2468620686867855,
          0.7135824720551419,
          0.06439971341693128,
          0.19313681533865842,
          0.08715922408519768
        ],
        [
          0.32135987679623373,
          0.5295975495274418,
          0.24769106791200624,
          0.09719247683920076,
          0.0335373745660269
        ],
        [
          0.21884328160490812,
          0.5431365969706726,
          0.25486800772584084,
          0.12588047990258125,
          -0.1494782583726581
        ]
      ],
      "cuts": [
        [
          0.24,
          0
        ],
        [
          0.2,
          0
        ],
        [
          0.2,
          0
        ],
        [
          0.4,
          0
        ]
      ]
    },
    "joint": {
      "conditional": true,
      "event": [
        [
          0.25648058303852184,
          0.2842442057848073
        ],
        [
          0.5929652475989051,
          0.6909049598914786
        ],
        [
          0.4398153531173339,
          0.9102810494088704
        ],
        [
          0.3098284959197475,
          1.0484892678580782
        ]
      ],
      "pixels": [
        [
          0.2123342829938392,
          0.6755597624606686,
          0.06985267121914401,
          0.16643542833342878,
          0.18337652180095354
        ],
        [
          0.2802774430951961,
          0.7159513960261655,
          0.22851613611733465,
          0.0892773842468448,
          0.496011405557369
        ],
        [
          0.33717032491621624,
          0.5299834894135593,
          0.3217010004554053,
          0.047531924946154665,
          0.30358542419122403
        ],
        [
          0.28972233788137586,
          0.4927541577127601,
          0.3836857846229983,
          0.0507332063663616,
          0.10942055809003824
        ]
      ],
      "cuts": [
        [
          0.24,
          0
        ],
        [
          0.24,
          0
        ],
        [
          0.2,
          0
        ],
        [
          0.4,
          0
        ]
      ]
    },
    "adaptive": {
      "conditional": false,
      "event": [
        [
          0.25648058303852184,
          0.2842442057848073
        ],
        [
          0.5929652475989051,
          0.6909049598914786
        ],
        [
          0.4398153531173339,
          0.9102810494088704
        ],
        [
          0.3098284959197475,
          1.0484892678580782
        ]
      ],
      "pixels": [
        [
          0.19891462351346478,
          0.6652729056043264,
          -0.03022280607067378,
          0.2051438975166165,
          -0.5107579576106578
        ],
        [
          0.2468620686867855,
          0.7135824720551419,
          0.06439971341693128,
          0.19313681533865842,
          0.08715922408519768
        ],
        [
          0.32135987679623373,
          0.5295975495274418,
          0.24769106791200624,
          0.09719247683920076,
          0.0335373745660269
        ],
        [
          0.21884328160490812,
          0.5431365969706726,
          0.25486800772584084,
          0.12588047990258125,
          -0.1494782583726581
        ]
      ],
      "cuts": [
        [
          0.16,
          0.65
        ],
        [
          0.2,
          0.65
        ],
        [
          0.2,
          0.85
        ],
        [
          0.4,
          0.85
        ]
      ]
    },
    "single": {
      "conditional": false,
      "event": [
        [
          0.5698751235650483,
          -0.4403645659928496,
          -0.4257064454914237,
          0.5094036746081088,
          -0.900732681252652
        ],
        [
          0.5719216483092426,
          -0.07093627771209021,
          -0.3328774862388635,
          0.3941063835050281,
          0.6053952256839541
        ],
        [
          0.511358290147847,
          -0.1550119718752703,
          -0.3297467264981397,
          0.694230554588713,
          0.5348249678838566
        ]
      ],
      "pixels": [
        [
          0.3267686412916898,
          -2.1677095347406015,
          1.904102826951059,
          0.2597603777962584,
          -1.355245132784499
        ],
        [
          0.1715895594073207,
          -1.7165892613182712,
          3.2322588443422684,
          0.16187443947041674,
          -1.2053989975057617
        ],
        [
          0.14630880536566387,
          -1.702079718492876,
          2.9164555953851132,
          0.3654504305689209,
          -1.00786899406448
        ]
      ],
      "cuts": [
        [
          0.24,
          0
        ],
        [
          0.28,
          0
        ],
        [
          0.2,
          0
        ]
      ]
    },
    "history": {
      "conditional": false,
      "event": [
        [
          0.5637096188789353,
          -0.45967464507397016,
          -0.4546027523577806,
          0.4182209726015749,
          0.12553811097381343,
          -0.9704853051036008
        ],
        [
          0.5689541591298873,
          -0.08238661105351129,
          -0.3503636745134226,
          0.3453802835813482,
          0.07461092420752985,
          0.5637255917176752
        ],
        [
          0.5119541622098401,
          -0.2398933047940883,
          -0.44520763320960244,
          0.35667266273759307,
          0.5248507213046394,
          0.23865388138457505
        ]
      ],
      "pixels": [
        [
          0.3142143964038355,
          -1.8914460072576498,
          0.8326502245043124,
          0.29490224356929745,
          -0.08815369764391444,
          1.4176363264924727,
          0.010583021355024976,
          -1.6248962681012138
        ],
        [
          0.1517120136783993,
          -1.373185940820221,
          1.6751993475916722,
          0.21478424109311064,
          0.005974019954241281,
          1.8764939089276242,
          -0.02822322317805254,
          -1.6405927418925643
        ],
        [
          0.1201763674310938,
          -1.328573319015843,
          1.4161127113744967,
          0.4471677113939592,
          0.11546086308867293,
          1.8787619724033229,
          0.023174939248499428,
          -1.55118990506529
        ]
      ],
      "cuts": [
        [
          0.16,
          0
        ],
        [
          0.28,
          0
        ],
        [
          0.24,
          0
        ]
      ]
    }
  },
  "initial": [
    "adaptive",
    "fusion",
    "joint",
    "direct_cal"
  ],
  "second": [
    "history",
    "single"
  ],
  "cut_order": [
    "pixel",
    "event"
  ],
  "coefficient_order": "design matrix columns then intercept",
  "sites": {
    "ranges": {
      "sin": [
        -0.9999994220246924,
        0.9999855506507186
      ],
      "cos": [
        -0.9999791929590824,
        0.9999907524084426
      ],
      "weekend": [
        0,
        1
      ],
      "T2M_MAX": [
        -16.1,
        40.21
      ],
      "RH2M": [
        20.21,
        100.0
      ],
      "WS10M": [
        0.45,
        13.58
      ],
      "PRECTOTCORR": [
        0.0,
        86.56
      ],
      "rain7": [
        0.0,
        254.97000000000003
      ],
      "rain30": [
        0.02,
        555.25
      ],
      "heat7": [
        -10.414285714285713,
        36.93714285714286
      ],
      "rh7": [
        27.235714285714288,
        99.86285714285714
      ]
    },
    "offset": {
      "baker": -0.6865025509001959,
      "bend": -0.12748453918474958,
      "burns": -1.1451263882420306,
      "coos": 0.19757212165737958,
      "eugene": 0.43680884169098005,
      "hillsboro": -0.4154300210172481,
      "klamath": 0.0672422947129705,
      "medford": 0.9773382214399249,
      "pendleton": -0.518093593969816,
      "roseburg": 0.30891081435493495
    },
    "prior_days": 365,
    "fit_years": [
      2018,
      2019
    ]
  }
}
```
