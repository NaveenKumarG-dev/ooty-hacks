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
