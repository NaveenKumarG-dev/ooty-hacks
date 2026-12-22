## REACT experiments

### Observation model and training

The 23 direct fields are seed, distance, local density, slope, two upslope components, elevation, canopy, grass, shrub, timber, burnability, wind east and north, downwind alignment, dead fuel moisture at 1, 10 and 100 h, herbaceous and woody moisture, lead, initial area and issue fire radiative power. New networks exclude simulated arrival channels. The three backbone variants use the same two-level U-Net with widths 12, 24 and 48, paired 3 × 3 convolutions, four-group normalization, SiLU, max pooling, nearest upsampling, skip connections and a one-channel logit. Context changes the first convolution to admit six extra fields.

- **Augment** fits binary cross-entropy on valid resampled cells outside the initial footprint. Each mini-batch samples a right-angle rotation and optional left-right reflection. Wind and upslope components transform in Cartesian coordinates. Invert the spatial transform before applying loss. All three variants average logits over four rotations at inference.
- **Native** changes the loss to the observed support. For logit grid Z, seed S and overlap weights W, use Q = Wᵧ [sigmoid(Z) ⊙ (1 − S)] Wₓᵀ. Compute binary cross-entropy on valid free native pixels, clipping Q to [0.000001, 0.999999]. Padding contributes zero. The averaged score is a coverage approximation to binary raster occupancy. It does not identify within-pixel fire geometry.
- **Context** adds first-issue detection, line, exp(−distance to detection / 6 cells), VPD/3, six-hour VPD change/3 and a 06–18 local phase flag using UTC hour plus longitude/15. The flag approximates time of day without a solar elevation calculation. VPD in kPa is max(0, e(T) − e(Td)) with e(T) = 0.6108 exp(17.27 T / (T + 237.3)) for Celsius inputs. The six additions form one intervention. Their separate causal contributions remain unknown.

Seed 52026 for NumPy and torch. Use deterministic algorithms, CUDA mixed precision and gradient scaling, AdamW learning rate 0.002 and weight decay 0.001, batch 16, 12 epochs. Loss is a mean over valid pixels per row times normalized inverse incident row count. Three spatial group folds hold 57, 59 and 58 incidents. For each backbone fit three folds and one final model on all 2019 rows. No validation-based stopping.

Fit positive-slope Platt calibration before temporal accumulation using projected out-of-fold likelihood and L-BFGS-B, slope limits [0.01,5] and intercept [−6,6]. A weighted standardized logistic growth model with C = 0.1 uses lead, area, FRP, local physical summaries, the 99th percentile of free logits and log(1 + expected count). Context adds two detection ratios and three atmospheric or clock values. Store raw-scale coefficients. Calibration and decision selection share training predictions. These out-of-fold figures remain selection statistics, with no independent estimate of calibration error.

### Gate and decision ablations

Use running maxima for event and spatial probabilities and union accepted masks over time. Search pixel cutoffs 0.12, 0.16, 0.20, 0.24, 0.28, 0.32, 0.40 or a ranked rule, with gate 0, 0.40, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75 or 0.80. All 216 rows are in oof.csv. Optimize the earlier training utility 0.65 growth IoU + 0.35 IoU − 0.06 false growth − 0.25 Brier, subject to recall at least 0.732716, the frozen Phase 3 out-of-fold logistic gate recall. This floor uses the legacy folds and therefore sets an operating preference only.

First choose an eligible fixed decision per backbone. Compare its rank alternative at the same gate. For descending scores let Tₖ be the sum of the first k and S the total. Select the complete tied prefix maximizing Tₖ / (k + S − Tₖ). This ratio of expectations approximates IoU. It can overpredict area under dependence and has no guarantee for projected, accumulated masks. Open removes only the event gate at the selected fixed cutoff.

| name    | rule   |   threshold |    gate |   recall |   false_growth |     iou |   growth |   brier |       J | eligible   |
|:--------|:-------|------------:|--------:|---------:|---------------:|--------:|---------:|--------:|--------:|:-----------|
| augment | fixed  |     0.12000 | 0.65000 |  0.74753 |        0.39145 | 0.52222 |  0.16632 | 0.07121 | 0.24960 | True       |
| augment | rank   |     0.00000 | 0.65000 |  0.76235 |        0.39803 | 0.52376 |  0.17619 | 0.07121 | 0.25616 | True       |
| native  | fixed  |     0.12000 | 0.65000 |  0.74383 |        0.38706 | 0.53443 |  0.16973 | 0.07421 | 0.25560 | True       |
| native  | rank   |     0.00000 | 0.65000 |  0.76975 |        0.40022 | 0.52338 |  0.17817 | 0.07421 | 0.25643 | True       |
| context | fixed  |     0.12000 | 0.65000 |  0.73642 |        0.36404 | 0.53091 |  0.14712 | 0.07614 | 0.24057 | True       |
| context | rank   |     0.00000 | 0.65000 |  0.77716 |        0.36404 | 0.51604 |  0.16465 | 0.07614 | 0.24676 | True       |

The training choice, native_rank, was frozen before validation. Fixed thresholds and gates converged to 0.12 and 0.65 on all three networks. The improvement in training utility over augment_rank is small. No thresholds were changed after development scoring.

### Matched before and after

| model         |     iou |   growth |   false_growth |   recall |     hit |     mae |   direction |   n_direction |   pixel_ap |   brier |     ece |
|:--------------|--------:|---------:|---------------:|---------:|--------:|--------:|------------:|--------------:|-----------:|--------:|--------:|
| adaptive      | 0.51152 |  0.16853 |        0.36589 |  0.70821 | 0.69269 | 2.82415 |    72.61752 |           114 |    0.45355 | 0.07796 | 0.09782 |
| augment_fixed | 0.45492 |  0.16219 |        0.46484 |  0.72533 | 0.71843 | 5.87214 |    73.03468 |           122 |    0.46423 | 0.07977 | 0.10557 |
| augment_open  | 0.34443 |  0.21609 |        0.98438 |  1.00000 | 0.98506 | 6.71393 |    74.73158 |           137 |    0.46423 | 0.07977 | 0.10557 |
| augment_rank  | 0.47809 |  0.17389 |        0.46484 |  0.72533 | 0.71671 | 4.05685 |    73.52851 |           121 |    0.46423 | 0.07977 | 0.10557 |
| context_fixed | 0.45697 |  0.15672 |        0.50911 |  0.71786 | 0.70825 | 5.25341 |    70.74369 |           122 |    0.49715 | 0.08007 | 0.10451 |
| context_open  | 0.37753 |  0.21546 |        0.98438 |  0.99828 | 0.96626 | 5.66939 |    74.84164 |           139 |    0.49715 | 0.08007 | 0.10451 |
| context_rank  | 0.45669 |  0.16742 |        0.50911 |  0.71958 | 0.71342 | 4.22949 |    68.74450 |           121 |    0.49715 | 0.08007 | 0.10451 |
| direct_cal    | 0.51178 |  0.18688 |        0.71224 |  0.88120 | 0.80780 | 2.78322 |    71.66523 |           130 |    0.48397 | 0.07896 | 0.09861 |
| direct_net    | 0.45153 |  0.22204 |        0.95312 |  0.98448 | 0.93407 | 3.07841 |    72.41954 |           138 |    0.48491 | 0.07900 | 0.09709 |
| fusion        | 0.48087 |  0.19297 |        0.84375 |  0.92126 | 0.84585 | 3.02916 |    73.38575 |           131 |    0.45355 | 0.07796 | 0.09782 |
| guided_net    | 0.42264 |  0.20533 |        0.96875 |  0.99770 | 0.92861 | 3.14408 |    80.13532 |           140 |    0.41824 | 0.07952 | 0.10082 |
| joint         | 0.49307 |  0.19075 |        0.77474 |  0.92471 | 0.84126 | 2.94468 |    76.33104 |           128 |    0.45112 | 0.07769 | 0.09754 |
| native_fixed  | 0.47157 |  0.16262 |        0.44531 |  0.72114 | 0.71424 | 5.03958 |    74.60388 |           123 |    0.43679 | 0.07933 | 0.10128 |
| native_open   | 0.37877 |  0.21665 |        0.98438 |  0.99828 | 0.97028 | 5.48387 |    75.39422 |           137 |    0.43679 | 0.07933 | 0.10128 |
| native_rank   | 0.48409 |  0.17035 |        0.44531 |  0.72287 | 0.71498 | 3.58371 |    74.33972 |           123 |    0.43679 | 0.07933 | 0.10128 |
| v1            | 0.48500 |  0.17995 |        0.54427 |  0.79860 | 0.76326 | 2.97699 |    77.71969 |           129 |    0.41824 | 0.07952 | 0.10082 |
| v2            | 0.55631 |  0.14851 |        0.32812 |  0.65550 | 0.60952 | 3.03634 |    77.71975 |           118 |    0.47760 | 0.07955 | 0.08829 |
| v2_linear     | 0.54367 |  0.16373 |        0.40755 |  0.74598 | 0.68136 | 3.08073 |    77.91358 |           126 |    0.47760 | 0.07905 | 0.08971 |
| v2_open       | 0.50125 |  0.20318 |        0.74349 |  0.91149 | 0.83534 | 3.25597 |    80.06127 |           134 |    0.47760 | 0.07936 | 0.09642 |

**Decision.** Keep v1. Native rank reduces false growth by 9.90 percentage points but loses 7.57 points of recall, adds 0.607 km² of area error and fails to improve growth IoU. At 12 h its growth difference is +0.00255 [−0.02215, +0.02648] with recall −0.12609 [−0.19130, −0.06522]. Ranked decisions reduce native area error compared with the fixed decision. The open versions inflate recall and fail on nearly every nongrowing case. The context model improves AP by 0.07891 but its mask has poorer overlap and larger area error. Neither study justifies switching the integrated forecast.

| model        | metric       |   n |     delta |         lo |        hi |
|:-------------|:-------------|----:|----------:|-----------:|----------:|
| augment_rank | iou          | 178 | -0.006907 |  -0.025748 |  0.012862 |
| augment_rank | growth       | 145 | -0.006052 |  -0.024304 |  0.011358 |
| augment_rank | false_growth |  64 | -0.079427 |  -0.147168 | -0.006510 |
| augment_rank | recall       | 145 | -0.073276 |  -0.099720 | -0.047414 |
| augment_rank | hit          | 145 | -0.046552 |  -0.079899 | -0.010920 |
| augment_rank | mae          | 178 |  1.079853 |   0.690230 |  1.476130 |
| augment_rank | direction    | 119 | -1.743541 | -10.070750 |  6.328985 |
| augment_rank | pixel_ap     | 145 |  0.045990 |   0.020943 |  0.072028 |
| augment_rank | brier        | 177 |  0.000248 |  -0.004516 |  0.004372 |
| augment_rank | ece          | 177 |  0.004745 |  -0.001887 |  0.011415 |
| context_rank | iou          | 178 | -0.028308 |  -0.046766 | -0.009033 |
| context_rank | growth       | 145 | -0.012522 |  -0.030792 |  0.006007 |
| context_rank | false_growth |  64 | -0.035156 |  -0.100260 |  0.028646 |
| context_rank | recall       | 145 | -0.079023 |  -0.114368 | -0.046552 |
| context_rank | hit          | 145 | -0.049836 |  -0.091215 | -0.007878 |
| context_rank | mae          | 178 |  1.252500 |   0.897354 |  1.621684 |
| context_rank | direction    | 120 | -5.718912 | -14.131571 |  2.710035 |
| context_rank | pixel_ap     | 145 |  0.078911 |   0.054428 |  0.105002 |
| context_rank | brier        | 177 |  0.000556 |  -0.000962 |  0.002055 |
| context_rank | ece          | 177 |  0.003685 |  -0.000670 |  0.007773 |
| native_rank  | iou          | 178 | -0.000912 |  -0.018383 |  0.017721 |
| native_rank  | growth       | 145 | -0.009596 |  -0.028136 |  0.008583 |
| native_rank  | false_growth |  64 | -0.098958 |  -0.162760 | -0.036426 |
| native_rank  | recall       | 145 | -0.075739 |  -0.104187 | -0.047578 |
| native_rank  | hit          | 145 | -0.048276 |  -0.083333 | -0.011494 |
| native_rank  | mae          | 178 |  0.606721 |   0.279709 |  0.944138 |
| native_rank  | direction    | 122 | -2.334872 | -11.376767 |  6.499132 |
| native_rank  | pixel_ap     | 145 |  0.018555 |  -0.010812 |  0.050192 |
| native_rank  | brier        | 177 | -0.000183 |  -0.003255 |  0.002586 |
| native_rank  | ece          | 177 |  0.000458 |  -0.004734 |  0.005591 |

### Lead dependence and geography

![Growth overlap, recall and false growth by lead](leads.png)

|   h | model        |   n_iou |   n_growth |   n_false_growth |     iou |   growth |   recall |   false_growth |     mae |   brier |
|----:|:-------------|--------:|-----------:|-----------------:|--------:|---------:|---------:|---------------:|--------:|--------:|
|  12 | adaptive     |     178 |        115 |               64 | 0.66852 |  0.02445 |  0.16522 |        0.07812 | 1.76435 | 0.05189 |
|  12 | context_rank |     178 |        115 |               64 | 0.54836 |  0.09133 |  0.48261 |        0.35938 | 3.04559 | 0.05254 |
|  12 | native_rank  |     178 |        115 |               64 | 0.58720 |  0.08889 |  0.43913 |        0.26562 | 2.57284 | 0.05254 |
|  12 | v1           |     178 |        115 |               64 | 0.59014 |  0.08634 |  0.56522 |        0.39062 | 1.75323 | 0.05278 |
|  12 | v2           |     178 |        115 |               64 | 0.67091 |  0.03480 |  0.30435 |        0.14062 | 1.93702 | 0.05315 |
|  24 | adaptive     |     161 |        126 |               35 | 0.43167 |  0.21454 |  0.92063 |        0.85714 | 3.06140 | 0.07967 |
|  24 | context_rank |     161 |        126 |               35 | 0.42263 |  0.15781 |  0.70238 |        0.60000 | 4.54556 | 0.08184 |
|  24 | native_rank  |     161 |        126 |               35 | 0.45981 |  0.15859 |  0.69048 |        0.51429 | 3.76742 | 0.08047 |
|  24 | v1           |     161 |        126 |               35 | 0.44326 |  0.18245 |  0.79762 |        0.74286 | 3.08096 | 0.08072 |
|  24 | v2           |     161 |        126 |               35 | 0.56281 |  0.14727 |  0.62302 |        0.34286 | 2.88168 | 0.08281 |
|  36 | adaptive     |     147 |        119 |               28 | 0.41370 |  0.23580 |  0.94118 |        0.82143 | 3.54214 | 0.09498 |
|  36 | context_rank |     147 |        119 |               28 | 0.37641 |  0.21946 |  0.86975 |        0.75000 | 5.14622 | 0.09919 |
|  36 | native_rank  |     147 |        119 |               28 | 0.38837 |  0.21725 |  0.89076 |        0.71429 | 4.44000 | 0.09776 |
|  36 | v1           |     147 |        119 |               28 | 0.39753 |  0.23038 |  0.94118 |        0.82143 | 3.75827 | 0.09702 |
|  36 | v2           |     147 |        119 |               28 | 0.47728 |  0.21267 |  0.88235 |        0.71429 | 3.58286 | 0.09623 |
|  48 | adaptive     |     136 |        113 |               23 | 0.40545 |  0.24802 |  0.93805 |        0.82609 | 3.67544 | 0.10686 |
|  48 | context_rank |     136 |        113 |               23 | 0.33682 |  0.24508 |  0.94690 |        0.91304 | 5.76165 | 0.11052 |
|  48 | native_rank  |     136 |        113 |               23 | 0.34766 |  0.24503 |  0.95575 |        0.91304 | 5.09526 | 0.11062 |
|  48 | v1           |     136 |        113 |               23 | 0.36658 |  0.25862 |  0.97345 |        0.91304 | 4.43018 | 0.10929 |
|  48 | v2           |     136 |        113 |               23 | 0.40177 |  0.25230 |  0.97345 |        0.91304 | 4.53937 | 0.10682 |

The high late false-growth fractions have limited denominators. A growing footprint, persistent proposals and changing cohort composition all affect these curves. The following panel excludes either close neighbors or cases with no free support. Native rank still trails stable growth after the 10 km exclusion.

| panel   | model        |   n_iou |   n_growth |   n_false_growth |     iou |   growth |   false_growth |   recall |     mae |   pixel_ap |   brier |
|:--------|:-------------|--------:|-----------:|-----------------:|--------:|---------:|---------------:|---------:|--------:|-----------:|--------:|
| buffer  | adaptive     |     146 |        115 |               60 | 0.52155 |  0.18232 |        0.37778 |  0.73282 | 2.70342 |    0.46982 | 0.07279 |
| buffer  | context_rank |     146 |        115 |               60 | 0.46236 |  0.17729 |        0.53056 |  0.76092 | 4.26832 |    0.51543 | 0.07465 |
| buffer  | native_rank  |     146 |        115 |               60 | 0.49206 |  0.18388 |        0.46667 |  0.77231 | 3.58775 |    0.44120 | 0.07454 |
| buffer  | v1           |     146 |        115 |               60 | 0.49222 |  0.19492 |        0.56806 |  0.83665 | 2.84789 |    0.43008 | 0.07436 |
| buffer  | v2           |     146 |        115 |               60 | 0.57434 |  0.16474 |        0.32917 |  0.67940 | 2.93581 |    0.49346 | 0.07369 |
| free    | adaptive     |     177 |        145 |               63 | 0.50876 |  0.16853 |        0.37169 |  0.70821 | 2.84011 |    0.45355 | 0.07796 |
| free    | context_rank |     177 |        145 |               63 | 0.45362 |  0.16742 |        0.51720 |  0.71958 | 4.25339 |    0.49715 | 0.08007 |
| free    | native_rank  |     177 |        145 |               63 | 0.48117 |  0.17035 |        0.45238 |  0.72287 | 3.60396 |    0.43679 | 0.07933 |
| free    | v1           |     177 |        145 |               63 | 0.48209 |  0.17995 |        0.55291 |  0.79860 | 2.99381 |    0.41824 | 0.07952 |
| free    | v2           |     177 |        145 |               63 | 0.55381 |  0.14851 |        0.33333 |  0.65550 | 3.05350 |    0.47760 | 0.07955 |

**Cluster resampling against v1.** Groups are counted only where the endpoint is defined.

| panel   | model        | metric       |   n |   groups |     delta |        lo |        hi |
|:--------|:-------------|:-------------|----:|---------:|----------:|----------:|----------:|
| all     | native_rank  | growth       | 145 |      119 | -0.009596 | -0.027622 |  0.008454 |
| all     | native_rank  | false_growth |  64 |       61 | -0.098958 | -0.163978 | -0.036290 |
| all     | native_rank  | recall       | 145 |      119 | -0.075739 | -0.106216 | -0.047003 |
| all     | native_rank  | mae          | 178 |      145 |  0.606721 |  0.292007 |  0.936193 |
| all     | native_rank  | pixel_ap     | 145 |      119 |  0.018555 | -0.012069 |  0.048600 |
| all     | context_rank | growth       | 145 |      119 | -0.012522 | -0.031209 |  0.006468 |
| all     | context_rank | false_growth |  64 |       61 | -0.035156 | -0.099206 |  0.027374 |
| all     | context_rank | recall       | 145 |      119 | -0.079023 | -0.115833 | -0.045136 |
| all     | context_rank | mae          | 178 |      145 |  1.252500 |  0.875166 |  1.625319 |
| all     | context_rank | pixel_ap     | 145 |      119 |  0.078911 |  0.054489 |  0.104152 |
| buffer  | native_rank  | growth       | 115 |       96 | -0.011044 | -0.030654 |  0.008132 |
| buffer  | native_rank  | false_growth |  60 |       57 | -0.101389 | -0.173851 | -0.036712 |
| buffer  | native_rank  | recall       | 115 |       96 | -0.064337 | -0.095607 | -0.035713 |
| buffer  | native_rank  | mae          | 146 |      122 |  0.739854 |  0.384834 |  1.111117 |
| buffer  | native_rank  | pixel_ap     | 115 |       96 |  0.011118 | -0.022122 |  0.045178 |
| buffer  | context_rank | growth       | 115 |       96 | -0.017632 | -0.037671 |  0.003014 |
| buffer  | context_rank | false_growth |  60 |       57 | -0.037500 | -0.105932 |  0.029572 |
| buffer  | context_rank | recall       | 115 |       96 | -0.075725 | -0.115865 | -0.042032 |
| buffer  | context_rank | mae          | 146 |      122 |  1.420428 |  1.018086 |  1.818666 |
| buffer  | context_rank | pixel_ap     | 115 |       96 |  0.085351 |  0.059231 |  0.114183 |

**Regional growth IoU.** n counts all regional incidents. Small groups such as Great Basin are particularly uncertain. The new native model loses ground in California and the southern plains while showing higher sample means in the Southwest and Pacific Northwest. No geographic routing rule was fitted.

| region           |   n |   context_rank |   native_rank |      v1 |
|:-----------------|----:|---------------:|--------------:|--------:|
| california       |  24 |        0.16640 |       0.17357 | 0.21000 |
| east_other       |  10 |        0.25092 |       0.21386 | 0.24063 |
| great_basin      |   2 |        0.41415 |       0.40738 | 0.40230 |
| northern_rockies |  20 |        0.22024 |       0.20392 | 0.21637 |
| pacific_nw       |  27 |        0.20908 |       0.23474 | 0.22014 |
| plains_south     |  38 |        0.09174 |       0.08252 | 0.10902 |
| rockies_sw       |  11 |        0.10049 |       0.14888 | 0.18100 |
| southwest        |  46 |        0.16431 |       0.16760 | 0.15264 |

### Diagnostic failure and reliability

![New Jersey native-grid predictions](forecast.png)

New Jersey incident NJ3999007442620230411, +12 h. A 20 × 20 native grid at 300 m spacing. The previous report's example is also the largest paired growth loss here. The stable mask recovers part of the 22 new observed pixels. Native rank proposes none. Context rank proposes 41, with substantial excess to the north. This illustrates failure mechanics and intentionally emphasizes an extreme case. Aggregate tables establish frequency.

**Largest losses and gains in incident growth IoU**

| event_id              |   native_rank |      v1 |    delta |
|:----------------------|--------------:|--------:|---------:|
| NJ3999007442620230411 |       0.00000 | 0.53333 | -0.53333 |
| CA4155812376120230815 |       0.15441 | 0.38741 | -0.23300 |
| MT4836711395520230730 |       0.22793 | 0.44273 | -0.21480 |
| AZ3384911150820230722 |       0.14158 | 0.34860 | -0.20702 |
| CA4185912384020230815 |       0.45859 | 0.21630 |  0.24229 |
| WA4803411723020230818 |       0.43961 | 0.16995 |  0.26965 |
| OR4480811995920230706 |       0.40851 | 0.12170 |  0.28681 |
| NJ3963507444620230531 |       0.43080 | 0.00000 |  0.43080 |

**Pooled probability reliability.** The final native bin has very little support. Apparent high-score overconfidence should be interpreted with these counts.

| model        |   bin |      n |   observed |   predicted |
|:-------------|------:|-------:|-----------:|------------:|
| context_rank |     0 | 154476 |    0.04758 |     0.05951 |
| context_rank |     1 |  58467 |    0.16835 |     0.13716 |
| context_rank |     2 |  11099 |    0.29111 |     0.23876 |
| context_rank |     3 |   3386 |    0.41288 |     0.34133 |
| context_rank |     4 |   1268 |    0.50158 |     0.44140 |
| context_rank |     5 |    570 |    0.63158 |     0.54500 |
| context_rank |     6 |    188 |    0.69149 |     0.64319 |
| context_rank |     7 |     62 |    0.82258 |     0.74163 |
| context_rank |     8 |     12 |    0.91667 |     0.82437 |
| native_rank  |     0 | 159161 |    0.04534 |     0.04996 |
| native_rank  |     1 |  39941 |    0.15771 |     0.13987 |
| native_rank  |     2 |  14798 |    0.25017 |     0.24390 |
| native_rank  |     3 |   7382 |    0.31753 |     0.34463 |
| native_rank  |     4 |   3993 |    0.38668 |     0.44496 |
| native_rank  |     5 |   2273 |    0.42939 |     0.54561 |
| native_rank  |     6 |   1383 |    0.46927 |     0.64547 |
| native_rank  |     7 |    495 |    0.47677 |     0.73819 |
| native_rank  |     8 |     95 |    0.43158 |     0.83169 |
| native_rank  |     9 |      7 |    0.28571 |     0.94347 |
