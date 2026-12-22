## PREVENT and recorded starts

The primary map remains a relative vulnerability percentile within the current grid. On valid burnable cells, rank heat, negative precipitation, fuel-adjusted wind, slope, negative one-hour moisture relative to extinction moisture, and combined fine fuel load. Assign each percentile as 100 × (mean rank − 0.5) / count and rank the sum again. Maximum absolute change when omitting one factor measures sensitivity. Because the reference distribution changes with the window, two equal percentiles can represent very different absolute conditions. The earlier UCI fire-day proxy has a different target and population and cannot serve as a matched benchmark. The Oregon experiment asks about an agency record by day inside a fixed circle. No transfer to a 100 m ignition probability is supported.

**Fit.** For day-of-year phase θ = 2π day / 365.25, include sin θ, cos θ, sin 2θ, cos 2θ and a weekend flag. The known-site design adds a site intercept and interactions with sin θ and cos θ for each of ten sites. Weather adds maximum temperature, relative humidity, wind speed and log(1 + precipitation) at D−2, seven-day mean heat and humidity, and log(1 + rain sum) over seven and thirty days. Center features, scale the global terms to unit variance and keep the site block at its natural scale. Fit logistic regression with L2 penalty, C = 1, tolerance 1e−8 and up to 1,000 iterations. Convert coefficients to raw units for deployment. No threshold is fitted. Report calibrated scores as probabilities of a recorded start with coverage caveats.

**Comparators.** Original is the Phase 5 LightGBM. Adapted is the Phase 5.1 correction using site history. Season omits weather. Site_weather adds the lagged fields. Eight_only removes local terms and excludes Medford and Pendleton in fitting. Leave_one fits separate weather and seasonal models excluding the scored site, with no local terms. Geographic labels identify the original pair of withheld locations. Adapted and site_weather have prior local information, so their scores there represent known-site evaluation. Eight_only and original give the matched geographic comparison on that pair.

| group      | model        |     n |     obs |   score |   brier |     ece |      ap |     auc |   logloss |
|:-----------|:-------------|------:|--------:|--------:|--------:|--------:|--------:|--------:|----------:|
| all        | original     | 14610 | 0.08234 | 0.07182 | 0.06695 | 0.01053 | 0.26189 | 0.82298 |   0.23106 |
| all        | adapted      | 14610 | 0.08234 | 0.07986 | 0.06258 | 0.00384 | 0.34615 | 0.85905 |   0.21356 |
| all        | season       | 14610 | 0.08234 | 0.07724 | 0.06237 | 0.00690 | 0.35423 | 0.85623 |   0.21382 |
| all        | site_weather | 14610 | 0.08234 | 0.08122 | 0.06161 | 0.00523 | 0.36462 | 0.86456 |   0.20949 |
| all        | eight_only   | 14610 | 0.08234 | 0.06757 | 0.06787 | 0.01821 | 0.24042 | 0.81807 |   0.23432 |
| all        | leave_one    | 14610 | 0.08234 | 0.07947 | 0.07139 | 0.02099 | 0.20382 | 0.78435 |   0.24879 |
| geographic | original     |  2922 | 0.12389 | 0.06999 | 0.09451 | 0.05390 | 0.41949 | 0.84938 |   0.30455 |
| geographic | adapted      |  2922 | 0.12389 | 0.10842 | 0.07898 | 0.02988 | 0.48191 | 0.89608 |   0.25027 |
| geographic | season       |  2922 | 0.12389 | 0.12066 | 0.07603 | 0.00861 | 0.49623 | 0.89518 |   0.24347 |
| geographic | site_weather |  2922 | 0.12389 | 0.12391 | 0.07410 | 0.01038 | 0.50837 | 0.90240 |   0.23683 |
| geographic | eight_only   |  2922 | 0.12389 | 0.06064 | 0.09630 | 0.06325 | 0.43806 | 0.85430 |   0.31050 |
| geographic | leave_one    |  2922 | 0.12389 | 0.06438 | 0.09818 | 0.05951 | 0.36895 | 0.82893 |   0.31883 |
| temporal   | original     | 11688 | 0.07195 | 0.07227 | 0.06007 | 0.00312 | 0.23094 | 0.81662 |   0.21268 |
| temporal   | adapted      | 11688 | 0.07195 | 0.07272 | 0.05849 | 0.00740 | 0.27075 | 0.84006 |   0.20438 |
| temporal   | season       | 11688 | 0.07195 | 0.06638 | 0.05895 | 0.00842 | 0.25448 | 0.83334 |   0.20641 |
| temporal   | site_weather | 11688 | 0.07195 | 0.07055 | 0.05848 | 0.00806 | 0.26494 | 0.84264 |   0.20265 |
| temporal   | eight_only   | 11688 | 0.07195 | 0.06930 | 0.06077 | 0.00886 | 0.21441 | 0.81080 |   0.21527 |
| temporal   | leave_one    | 11688 | 0.07195 | 0.08324 | 0.06470 | 0.03086 | 0.18630 | 0.77640 |   0.23128 |

**Brier differences with paired month intervals**

| group      | model        | ref      |     delta |        lo |        hi |
|:-----------|:-------------|:---------|----------:|----------:|----------:|
| all        | site_weather | original | -0.005349 | -0.007447 | -0.003470 |
| all        | site_weather | adapted  | -0.000978 | -0.001772 | -0.000324 |
| all        | site_weather | season   | -0.000761 | -0.001304 | -0.000244 |
| all        | leave_one    | original |  0.004439 |  0.002668 |  0.006479 |
| all        | eight_only   | original |  0.000918 |  0.000441 |  0.001460 |
| geographic | site_weather | original | -0.020411 | -0.028942 | -0.012933 |
| geographic | site_weather | adapted  | -0.004876 | -0.008290 | -0.002044 |
| geographic | site_weather | season   | -0.001933 | -0.003457 | -0.000487 |
| geographic | leave_one    | original |  0.003669 |  0.001807 |  0.005748 |
| geographic | eight_only   | original |  0.001784 |  0.000334 |  0.003307 |
| temporal   | site_weather | original | -0.001583 | -0.002381 | -0.000912 |
| temporal   | site_weather | adapted  | -0.000004 | -0.000462 |  0.000444 |
| temporal   | site_weather | season   | -0.000468 | -0.000945 | -0.000021 |
| temporal   | leave_one    | original |  0.004631 |  0.002774 |  0.006747 |
| temporal   | eight_only   | original |  0.000701 |  0.000291 |  0.001174 |

![Pixel calibration and Oregon circle-level Brier differences](calibration.png)

The left chart pools spread pixels. The right chart compares the daily site and weather model with the odds correction. Intervals are unadjusted for multiple comparisons.

| group     | model        | ref     |     delta |        lo |        hi |
|:----------|:-------------|:--------|----------:|----------:|----------:|
| baker     | site_weather | adapted |  0.000160 | -0.000673 |  0.000910 |
| bend      | site_weather | adapted | -0.000824 | -0.001779 |  0.000062 |
| burns     | site_weather | adapted | -0.000200 | -0.000283 | -0.000125 |
| coos      | site_weather | adapted | -0.000492 | -0.001434 |  0.000477 |
| eugene    | site_weather | adapted |  0.001331 | -0.000365 |  0.003292 |
| hillsboro | site_weather | adapted | -0.000553 | -0.001341 |  0.000160 |
| klamath   | site_weather | adapted |  0.000261 | -0.001072 |  0.001745 |
| medford   | site_weather | adapted | -0.009556 | -0.016367 | -0.003824 |
| pendleton | site_weather | adapted | -0.000196 | -0.000622 |  0.000201 |
| roseburg  | site_weather | adapted |  0.000284 | -0.001415 |  0.001988 |

**Interpretation.** Pooled Brier falls from 0.06258 to 0.06161, AP rises from 0.3462 to 0.3646 and ECE worsens from 0.00384 to 0.00523. Compared with season alone the weather increment is −0.000761 [−0.001304, −0.000244] Brier. The pooled gain against the odds correction is concentrated in Medford, which accounts for 97.7% of the net difference because all sites have equal exposure. As a post hoc sensitivity, excluding Medford gives a mean difference of -0.0000253. On the original eight sites the Brier change is near zero with slightly weaker AP. Leave-one-site-out Brier of 0.07139 and AP of 0.20382 caution against transfer. The local model remains optional for these known circles only. Reporting, physical susceptibility and local observation effort can all produce apparent site effects.
