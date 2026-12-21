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
