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
