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
