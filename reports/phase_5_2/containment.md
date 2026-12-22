## CONTAIN experiments

### Decision process

A fixed historical start supplies weather, masks, fuel, terrain and a 12 h Phase 3 forecast. PREVENT contributes a within-grid susceptibility signal. When local temperature and rain gradients are unavailable, their constant ranks add no measured contrast. Assets, roads, water access rules, base locations and capacities are scenario assumptions. Compare identical starts, stock, current inputs, depot limits, horizon and boundary rules. Keep four synthetic fixtures separate.

A 10-minute tick updates the traveling fire front and agent tasks. The reference **both** uses the rolling mixed-integer assignment with the top 18 targets, six-tick planning interval, 18-tick preview, a 220-tick task allowance and 24 emergency withdrawal ticks. It scores PREVENT and REACT without the entropy penalty, while the published forecast retains entropy. Travel, delayed work, resupply and available units constrain assignments. A 0.3 s solver timeout permits deterministic greedy fallback. A contact counts an exposed agent on an active cell. A weighted asset score sums the asset raster over burned cells times 0.01. These proxies are not safety certifications.

**Counterfactual.** Area avoided = burned area without action minus treated area, km², including the seed in both arms. Strict containment requires no boundary crossing, no active fire and no pending edge toward unburned cells for three consecutive ticks. A failure has no containment time. Observed minutes use the horizon as censoring time. The 24 h follow-up stops new action at 12 h and continues propagation and treatment decay, retaining the resource totals. It is neither 24 h of work nor an estimate of eventual extinction.

- **Wide** admits 64 targets. **Timed** projects arrival through the remaining active horizon without further placements. Favor finite arrivals and multiply target score by 1 + 1/(1 + max(lead,0)/18). Slack is arrival minus current tick, travel and work. Discard nonpositive or undefined slack. For water and retardant reject slack beyond two half-lives and multiply utility by 2^(−slack / half-life). Half-lives are 9 and 24 ticks respectively. Discount by 1/(1 + 0.10 travel ticks). **Line** applies the same timing screen with permanent line and support actions only. Individual ablations run without portfolio stock caps.
- **Portfolio** simulates both and then three alternatives in separate copies of the current state under current weather. Reserve stock against in-flight tasks and cap each material by reference projected consumption. Reject alternatives that worsen travel, water, retardant, line, contacts, asset loss, boundary escape, burned area, containment or time to containment at either endpoint. Break ties by area at 12 and 24 h, contacts, assets, travel and liquids. Repeat on an observed weather change. The actual state never advances during a preview.
- **Constrained** was introduced after discovering excess withdrawal spending. It adds both budget counters to the screen. This is a sequential follow-up hypothesis. The additional 24 starts were reserved for the new dispatch comparison. The development season had already been inspected for other tasks.

### Selection and audit

The legacy sample contains 31 starts chosen from fuel, size and wind strata. For another 24, sort SHA-256 of phase52 plus tile within region round-robin order, one window per incident, requiring 10 km separation from training and earlier selected windows. A pilot had aligned the filtered distances by row index, admitting a gap of roughly 0.6 km. We discarded the panel, aligned by tile, asserted the actual distances and reran it. Treat that pilot as prior exploration. The final additional 24 use the budget52 hash prefix and exclude all previous incidents, including discarded pilot IDs, with the same geographic buffer. These are new policy comparisons, never a new test set.

Original control replication matched all 248 common rows across 31 starts, four policies and two endpoints for the prior headline metrics excluding runtime. The changing-weather diagnostic reveals an observed field only at hour six, then persists it. This is a stress test of replanning, with no advance access to the shift in the policy.

### First comparison, 55 historical starts

| model     |   avoided |   burned_km2 |   violations |   asset_km2 |    line_m |   water_l |   retardant_l |   travel_km |   withdrawal_used |   budget_used |   planner_s |
|:----------|----------:|-------------:|-------------:|------------:|----------:|----------:|--------------:|------------:|------------------:|--------------:|------------:|
| both      |    0.1045 |       3.6125 |       0.0909 |      1.5382 | 1129.0909 | 7290.9091 |     7854.5455 |     26.0309 |            8.8909 |      148.7455 |      0.2652 |
| line      |    0.1533 |       3.5638 |       0.0545 |      1.4936 | 1141.8182 |    0.0000 |        0.0000 |     10.0382 |           11.1455 |       85.2000 |      0.4367 |
| none      |    0.0000 |       3.7171 |       0.0000 |      1.7509 |    0.0000 |    0.0000 |        0.0000 |      0.0000 |            0.0000 |        0.0000 |      0.0001 |
| portfolio |    0.1318 |       3.5853 |       0.0727 |      1.4900 |  989.0909 | 3421.8182 |     4218.1818 |     18.6509 |           11.2727 |      108.8000 |      2.1693 |
| sequence  |    0.1135 |       3.6036 |       0.0909 |      1.5245 | 1170.9091 | 7381.8182 |     7854.5455 |     26.0255 |            8.8182 |      152.0909 |      1.5556 |
| timed     |    0.1704 |       3.5467 |       0.1091 |      1.5436 | 1101.8182 | 5687.2727 |     7636.3636 |     28.5764 |           13.8545 |      146.3455 |      0.5406 |
| wide      |    0.1331 |       3.5840 |       0.0909 |      1.5382 | 1420.0000 | 9010.9091 |     7927.2727 |     28.8255 |            9.7273 |      175.5636 |      0.3520 |

**Paired differences from both**

| model     | metric          |   n |      delta |         lo |         hi |
|:----------|:----------------|----:|-----------:|-----------:|-----------:|
| line      | avoided         |  55 |   0.048727 |   0.035818 |   0.062000 |
| line      | travel_km       |  55 | -15.992727 | -19.180227 | -13.214409 |
| line      | violations      |  55 |  -0.036364 |  -0.109091 |   0.036364 |
| line      | withdrawal_used |  55 |   2.254545 |   0.145455 |   4.163636 |
| portfolio | avoided         |  55 |   0.027273 |   0.018364 |   0.037091 |
| portfolio | travel_km       |  55 |  -7.380000 | -10.691091 |  -4.652727 |
| portfolio | violations      |  55 |  -0.018182 |  -0.054545 |   0.000000 |
| portfolio | withdrawal_used |  55 |   2.381818 |   1.054545 |   3.690909 |
| sequence  | avoided         |  55 |   0.008909 |   0.004364 |   0.014000 |
| sequence  | travel_km       |  55 |  -0.005455 |  -0.583773 |   0.685500 |
| sequence  | violations      |  55 |   0.000000 |  -0.054545 |   0.054545 |
| sequence  | withdrawal_used |  55 |  -0.072727 |  -0.709091 |   0.527273 |
| timed     | avoided         |  55 |   0.065818 |   0.052545 |   0.079273 |
| timed     | travel_km       |  55 |   2.545455 |  -1.241955 |   5.716455 |
| timed     | violations      |  55 |   0.018182 |  -0.072727 |   0.109091 |
| timed     | withdrawal_used |  55 |   4.963636 |   3.309091 |   6.654545 |
| wide      | avoided         |  55 |   0.028545 |   0.017091 |   0.041823 |
| wide      | travel_km       |  55 |   2.794545 |   1.312636 |   4.414591 |
| wide      | violations      |  55 |   0.000000 |  -0.054545 |   0.054545 |
| wide      | withdrawal_used |  55 |   0.836364 |   0.109091 |   1.636364 |

| panel    |   h |   n |    delta |       lo |       hi |
|:---------|----:|----:|---------:|---------:|---------:|
| legacy   |  12 |  31 | 0.026452 | 0.014839 | 0.039677 |
| legacy   |  24 |  31 | 0.055484 | 0.026774 | 0.089677 |
| reserve  |  12 |  24 | 0.028333 | 0.015417 | 0.042917 |
| reserve  |  24 |  24 | 0.070417 | 0.036667 | 0.107917 |
| update   |  12 |  24 | 0.022083 | 0.011250 | 0.034167 |
| update   |  24 |  24 | 0.050833 | 0.027083 | 0.078750 |
| combined |  12 |  55 | 0.027273 | 0.018364 | 0.037091 |
| combined |  24 |  55 | 0.062000 | 0.040000 | 0.087091 |

Timed improves mean area most but increases travel, contacts and withdrawal use. Line uses no liquids but increases emergency spending and depends on permanent lines. Wide increases line, water and travel. Portfolio improves mean area by 0.02727 km² at 12 h, while drawing 2.38 more withdrawal ticks [1.05, 3.69]. Lower material use alone would conceal this trade. After the update its extra area benefit averages 0.02208 km² but at least one case loses ground. Keep all four research-only. No strict containment was observed on the first 55 historical starts in either window.

**Separate synthetic checks at 12 h** — pocket, breach, veer and corridor. The small fixture set has illustrative value only.

| model     |   n_avoided |   avoided |   contained |   violations |     line_m |    water_l |   retardant_l |   travel_km |
|:----------|------------:|----------:|------------:|-------------:|-----------:|-----------:|--------------:|------------:|
| both      |           4 |   0.25250 |     0.25000 |      0.00000 | 1275.00000 | 9950.00000 |    6000.00000 |    19.40000 |
| line      |           4 |   0.30250 |     1.00000 |      0.00000 |  375.00000 |    0.00000 |       0.00000 |     2.60000 |
| none      |           4 |   0.00000 |     0.00000 |      0.00000 |    0.00000 |    0.00000 |       0.00000 |     0.00000 |
| portfolio |           4 |   0.30000 |     0.75000 |      0.00000 |  325.00000 |  400.00000 |       0.00000 |     2.65000 |
| sequence  |           4 |   0.27250 |     0.25000 |      0.00000 | 1150.00000 | 8750.00000 |    6500.00000 |    17.05000 |
| timed     |           4 |   0.27000 |     0.25000 |      0.00000 |  650.00000 | 2450.00000 |    5000.00000 |    11.40000 |
| wide      |           4 |   0.25250 |     0.25000 |      0.00000 | 1250.00000 | 9950.00000 |    6000.00000 |    18.65000 |

### Budget follow-up

| panel        | model       |   n_avoided |   avoided |   burned_km2 |   contained |   asset_km2 |   escape |   violations |   planner_s |
|:-------------|:------------|------------:|----------:|-------------:|------------:|------------:|---------:|-------------:|------------:|
| confirmation | both        |          24 |   0.10958 |      3.37292 |     0.00000 |     1.52292 |  0.04167 |      0.16667 |     0.28606 |
| confirmation | constrained |          24 |   0.11667 |      3.36583 |     0.04167 |     1.51250 |  0.04167 |      0.16667 |     2.11872 |
| confirmation | none        |          24 |   0.00000 |      3.48250 |     0.00000 |     1.72292 |  0.04167 |      0.00000 |     0.00006 |
| update       | both        |          24 |   0.10375 |      3.65000 |     0.00000 |     1.47500 |  0.04167 |      0.08333 |     0.17659 |
| update       | constrained |          24 |   0.10792 |      3.64583 |     0.00000 |     1.47292 |  0.04167 |      0.08333 |     2.95472 |
| update       | none        |          24 |   0.00000 |      3.75375 |     0.00000 |     1.70000 |  0.04167 |      0.00000 |     0.00005 |
| constant     | both        |          79 |   0.10608 |      3.53975 |     0.00000 |     1.53354 |  0.03797 |      0.11392 |     0.27154 |
| constant     | constrained |          79 |   0.11013 |      3.53570 |     0.01266 |     1.52848 |  0.03797 |      0.10127 |     1.86900 |
| constant     | none        |          79 |   0.00000 |      3.64582 |     0.00000 |     1.74241 |  0.03797 |      0.00000 |     0.00007 |

| panel        |   h |   n |    delta |        lo |       hi |
|:-------------|----:|----:|---------:|----------:|---------:|
| confirmation |  12 |  24 | 0.007083 |  0.002500 | 0.012500 |
| confirmation |  24 |  24 | 0.014167 |  0.003750 | 0.027500 |
| legacy       |  12 |  31 | 0.003226 |  0.000323 | 0.006774 |
| legacy       |  24 |  31 | 0.007419 |  0.000645 | 0.015484 |
| reserve      |  12 |  24 | 0.002083 | -0.000000 | 0.006250 |
| reserve      |  24 |  24 | 0.006250 | -0.000000 | 0.015833 |
| update       |  12 |  24 | 0.004167 | -0.000000 | 0.011250 |
| update       |  24 |  24 | 0.012083 |  0.001667 | 0.025833 |
| constant     |  12 |  79 | 0.004051 |  0.001899 | 0.006582 |
| constant     |  24 |  79 | 0.009114 |  0.004177 | 0.014810 |

**All constant starts.** The next table shows paired differences at 12 h. Budget spending is in ticks and planning time in seconds.

| metric          |   n |       delta |           lo |          hi |
|:----------------|----:|------------:|-------------:|------------:|
| contained       |  79 |    0.012658 |     0.000000 |    0.037975 |
| observed_min    |  79 |   -4.936709 |   -14.810127 |    0.000000 |
| avoided         |  79 |    0.004051 |     0.001899 |    0.006582 |
| burned_km2      |  79 |   -0.004051 |    -0.006582 |   -0.001899 |
| asset_km2       |  79 |   -0.005063 |    -0.010759 |   -0.000633 |
| line_m          |  79 |  -34.177215 |   -86.075949 |   -1.265823 |
| water_l         |  79 | -769.620253 | -1367.088608 | -286.012658 |
| retardant_l     |  79 | -708.860759 | -1215.189873 | -301.265823 |
| travel_km       |  79 |   -3.302532 |    -5.800063 |   -1.417690 |
| violations      |  79 |   -0.012658 |    -0.037975 |    0.000000 |
| escape          |  79 |    0.000000 |     0.000000 |    0.000000 |
| planner_s       |  79 |    1.597460 |     1.510036 |    1.687652 |
| budget_used     |  79 |  -11.493671 |   -20.025949 |   -4.682595 |
| aborts          |  79 |    0.012658 |     0.000000 |    0.037975 |
| fallbacks       |  79 |    0.000000 |     0.000000 |    0.000000 |
| withdrawal_used |  79 |   -0.683544 |    -1.278481 |   -0.215190 |

| model       |     line_m |    water_l |   retardant_l |   travel_km |   withdrawal_used |   budget_used |
|:------------|-----------:|-----------:|--------------:|------------:|------------------:|--------------:|
| both        | 1108.86076 | 7511.39241 |    7898.73418 |    25.80000 |           9.40506 |     148.36709 |
| constrained | 1074.68354 | 6741.77215 |    7189.87342 |    22.49747 |           8.72152 |     136.87342 |
| none        |    0.00000 |    0.00000 |       0.00000 |     0.00000 |           0.00000 |       0.00000 |

**Additional service diagnostics**

| model       |    tasks |   refills |   aborts |   completion |   unreachable |   utilisation |   fallbacks |
|:------------|---------:|----------:|---------:|-------------:|--------------:|--------------:|------------:|
| both        | 32.25316 |   3.54430 |  0.02532 |      0.99879 |      17.08861 |       0.33509 |     0.00000 |
| constrained | 30.05063 |   3.20253 |  0.03797 |      0.97210 |      20.17722 |       0.30956 |     0.00000 |
| none        |  0.00000 |   0.00000 |  0.00000 |      0.00000 |       0.00000 |       0.00000 |     0.00000 |

The constrained controller retained both on 59 of 79 starts and chose wide on 10, timed on five and line on five. It improved 13 fires by 12 h, tied the others and avoided an additional 0.32 km² in total. At 24 h 15 improved and the total difference was 0.72 km². Mean additional avoided area is **0.405 ha** at 12 h [0.190, 0.658] and **0.911 ha** at 24 h [0.418, 1.481]. The 78-group interval at 12 h is [0.192, 0.654] ha. The 24 additional starts alone show +0.708 ha [0.250, 1.250] at 12 h. An average improvement below one 100 m cell reflects many tied cases.

All screened costs were equal or lower per case at both endpoints under fixed forcing. Contacts fell from nine to eight. The change is too sparse to establish safer operation. Completion fell, failed assignments increased and aborts rose from two to three. The unreachable field counts planning failures including lack of eligible options and rejected dispatches. The screen does not constrain all service outcomes. Planning rose from 0.272 to 1.869 seconds per 12 h episode. No mixed-integer fallback occurred in this comparison.

Only TX3527110039220230331_0 met the strict endpoint under constrained, at 330 minutes, versus no baseline completion. The difference of 1/79 has a bootstrap interval including zero. Censored time changes mainly reflect this one case. **There is insufficient evidence of an improved containment rate.**

![Historical starting state simulation and policy contrasts](dispatch.png)

Left and center are cropped 100 m cells from AZ3150111115820230701_0 at 12 h. The first selector kept both, which reduced simulated area by 0.03 km² against no action. Crosses indicate recorded placements. Right shows the stricter selector against both. Shift reuses the reserve 24 and is excluded from the 79 constant-weather observations.

**After an unannounced hour-six change**

| metric          |   n |       delta |           lo |         hi |
|:----------------|----:|------------:|-------------:|-----------:|
| contained       |  24 |    0.000000 |     0.000000 |   0.000000 |
| observed_min    |  24 |    0.000000 |     0.000000 |   0.000000 |
| avoided         |  24 |    0.004167 |    -0.000000 |   0.011250 |
| burned_km2      |  24 |   -0.004167 |    -0.011250 |   0.000000 |
| asset_km2       |  24 |   -0.002083 |    -0.006250 |   0.000000 |
| line_m          |  24 |   16.666667 |     0.000000 |  50.000000 |
| water_l         |  24 | -483.333333 | -1100.208333 | -25.000000 |
| retardant_l     |  24 | -166.666667 |  -500.000000 |   0.000000 |
| travel_km       |  24 |   -1.441667 |    -3.412604 |  -0.091563 |
| violations      |  24 |    0.000000 |     0.000000 |   0.000000 |
| escape          |  24 |    0.000000 |     0.000000 |   0.000000 |
| planner_s       |  24 |    2.778129 |     2.625153 |   2.939670 |
| budget_used     |  24 |   -4.833333 |   -10.459375 |  -0.416667 |
| aborts          |  24 |    0.000000 |     0.000000 |   0.000000 |
| fallbacks       |  24 |    0.000000 |     0.000000 |   0.000000 |
| withdrawal_used |  24 |    0.083333 |     0.000000 |   0.250000 |

With revised weather, one case used more line and one spent more withdrawal ticks. Average line and withdrawal use increased. Replanning compares alternatives from the new state, so it cannot undo earlier commitments. The 12 h area interval reaches zero. Constant-weather previews use the same simulator as evaluation, making the projected constraint advantage partly mechanical. Prefer constrained only for offline comparisons with known fixed forcing. Keep both as the integration default.
