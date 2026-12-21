"""Build the checkpoint dossier from the immutable numerical outputs."""

from pathlib import Path
import re, base64, subprocess, json
import markdown
import pandas as pd, numpy as np
from scripts.p51_stats import OUT, METRICS, CONTROL


def read(p):
    return Path(p).read_text(encoding="utf8").strip()


def load(k):
    return pd.read_csv(OUT / (k + ".csv"))


def table(df, cols=None):
    t = df if cols is None else df[cols.split() if isinstance(cols, str) else cols]
    return t.to_markdown(index=False, floatfmt=".4f").replace(" nan ", " — ")


def save(name, s):
    (OUT / (name + ".md")).write_text(s.strip() + "\n", encoding="utf8")
    return s.strip()


def intervals(df, keys):
    d = df.copy()
    d["interval"] = [
        f"{r.delta:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] ({r.n})" if r.n else "—" for r in d.itertuples()
    ]
    return table(
        d.pivot(index=["study", "h", "ref", "model"], columns="metric", values="interval")[
            keys
        ].reset_index()
    )


def excerpt(path, a, b):
    text = read(path)
    return "```python\n" + text[text.index(a) : text.index(b, text.index(a))].strip() + "\n```"


cs = load("control_scores")
cp = load("control_pairs")
fs = load("forecast_scores")
fp = load("forecast_pairs")
ds = load("dispatch")
f = load("initial")
spec = json.loads(read(OUT / "model_selection.json"))
release = json.loads(read(OUT / "release.json"))
end = (
    subprocess.check_output(
        ["git", "log", "-1", "--format=%H", "--", "scripts/p51_report.py"], text=True
    ).strip()
    or "73746fa"
)
hist = subprocess.check_output(["git", "log", "--reverse", "--format=%H %s", "746c44a.." + end], text=True)
log = read(OUT / "regression.txt").splitlines()[-1].strip("= ")
assert "122 passed" in log
assert spec["locked_test_authorized"] is False
assert len(ds) == 2157
summary = """# FIRELINE • Phase 5.1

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

**Statistics.** Rows are averaged within incident, then across incidents equally. A paired contrast first intersects identical incident, tile and horizon rows with defined scores for both methods. CIs are 2.5th and 97.5th percentiles of 5,000 paired incident resamples with replacement, seed 2026 reset per metric. Positive differences favor the named method only for higher-is-better endpoints. Parentheses give matched incident counts. A dash indicates undefined support. No multiplicity correction. Nominal intervals describe this finite development sample, excluding model-fit and simulator uncertainty. Shared weather cycles also induce dependence. Oregon uses a separate month-block calculation."""
audit = save(
    "verification",
    f"""
## Independent Phase 5 verification

Before changing source, the clean Phase 5 head, all five commits below, full consolidated report, configurations and manifests were inspected. The baseline suite passed 94 tests in 14.72 s. A read-only audit checked ZIP bytes, extracted model and fold bytes, the nine pre-hazard selection objectives, scale choices, all 70 signed bootstrap comparisons and the original 93-run count. The selected expanded_fusion and separate hazard network ran from released weights on all 634 rows. Four ODF scorers were reapplied in both splits. One matched control case was rerun before changes. Subsequent independent dispatch execution matched 217 overlapping outcomes including all 93 at 24 h, excluding machine timing. No Phase 5 refitting was required.

```text
{read(OUT/'verification.txt')}
```

**Direction discrepancy resolved.** Direction needs both centroids to shift at least 50 m. Each method changes its own support. Comparing 119 expanded and 133 frozen anisotropic incidents gives 76.2785° − 78.7735° = −2.4950°. Pairing the 116 common incident averages as in Phase 5 still lets different horizons enter each mean and gives +0.1349° [−4.5462, +4.7925]. Strictly matching 233 rows across 109 incidents gives 77.4693° vs 74.3431°, or +3.1262° [−1.1905, +7.6991]. No defensible directional improvement. Availability also matters when interpreting the tables below.

The best train-only scale was 0.65 for anisotropic and 1 for iso and grouped. The Phase 5 anisotropic scale sacrificed about 0.033 growth IoU. Keep original physics. The spatial sweep maximized 0.65 growth IoU + 0.35 cumulative IoU − 0.06 false growth − 0.25 Brier. The selected v2 score used power 1.5 and cutoff 0.24. LightGBM minimized the ODF calibration log loss (0.220997). Selection by these criteria did not establish deployment superiority.

**Lock check.** Unchanged split SHA-256 is {spec['split_sha256']}. Aggregate counts and disjoint flags were read from the existing split manifest only. Phase 3 samples used by this study span 2019 and 2023. Development readers enforce year and identity checks. No locked incident inputs were opened, no holdout inference or statistics were generated, and no test reader was enabled. This is a scoped execution and artifact audit, with no claim about external processes.
""",
)

panel = pd.concat([pd.read_csv(f"reports/phase_5/control{s}_cases.csv") for s in ("", "_extra")])
sub = ds.query("source=='held' and arm=='both' and h==12").merge(panel, left_on="case", right_on="tile")
strata = pd.concat(
    [
        sub.groupby(k)[["initial", "line_m", "avoided", "violations"]]
        .mean()
        .assign(n=sub.groupby(k).size())
        .rename_axis("level")
        .reset_index()
        .assign(group=k)
        for k in ["fuel", "windy", "large"]
    ]
)
ctrl = save(
    "containment",
    f"""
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

{table(pd.DataFrame(spec['simulation']['assumed_specs']).T.rename_axis('unit').reset_index())}

**Controlled variations.** All resource changes are relative to both. budget110 and budget440 vary reserved ticks alone. delayed holds orders for six ticks. distant selects farthest valid staging from the initial burn. no_refill removes depot stock. lines_only keeps crew and dozer. twin duplicates the fleet and loaded stock with shared reserves and tick budget. slow_build doubles construction duration. top64 widens the shortlist alone. No intervention was strengthened. The size control uses nested centered squares in a constant synthetic 21 m/s grass fixture with optional AI signals off. Weather/fuel groups below use original Phase 5 issue strata and confound incident attributes.

{table(strata,'group level n initial line_m avoided violations')}

{table(ds.query("source=='size' and arm in ['none','both','sequence'] and h==12"),'case arm initial contained burned_km2 avoided line_m travel_km violations')}

### Optimization

At each epoch maximize summed feasible option utility with binary assignment, at most one job per unit and cell and a total tick budget. Routes, terrain, inventory, cooldown, margins and predicted deadlines filter the options first. Existing rolling priority discounts cost and favors finishing near predicted arrival. Phase 4 rolling here equals Phase 5 both_u. Combined both removes only the entropy penalty. Static freezes initial rankings. Greedy and Hungarian reassign adaptively. Guarded is the previous single-plan preview. The solver has a 0.3 s limit with deterministic greedy fallback. No observed fallback on this historical panel.

Linked adds an orthogonal-front bonus and eight-neighbor adjacency to placed and assigned line before pruning. A second bonus favors closing gaps, divided by a travel and dose penalty. Sequence simulates two feasible policy sequences for up to 12 ticks with current weather held, including a second allocation and actual interventions on copies. Only the first allocation of the lower-loss sequence is executed. Costs are explicit heuristic weights in cell-equivalent units. Exposure is a projected arrival proxy. The asset column is the sum of synthetic priority weights times cell area, so it can exceed physical area.

{excerpt('fireline/selection/dispatch.py','def loss(', 'class Sequence')}

### Before and after • 31 starts per row

Columns are means. Violations count simulated contacts per trial. Escape and contained are fractions. Planner seconds include assignment, routing and movement logic. Resources and distance are per trial. The following table includes the two non-deployable controls sealed and gap.

{table(cs,['h','model',*CONTROL])}

The 64-target variant raises 12 h avoided area from 0.1013 to 0.1365 km², with 4 contacts vs 3 and 9.68 failed attempts vs 19.16. Sequence reaches 0.1058 km², averaging 1.354 planner seconds vs 0.231. Its increment of +0.0045 km² [0.0006, 0.0090] at 12 h becomes +0.0129 [−0.0348, 0.0545] at 48 h. Linked alone provides little advantage. More options matter more than this lookahead. Without a contact improvement or any confirmed historical containment we keep the previous default.

![Untreated and treated example beside paired intervals](containment.png)

AZ3150111115820230701 at 12 h. Navy denotes the seed, orange the additional simulated burn, teal open circles treatments and squares permanent line. The right panel uses all 31 starts.

**Separate small fixtures at 24 h.** Pocket shows that delaying the final arrival can increase time until strict confirmation. No intervention settles at 730 minutes, combined at 1,120. In the corridor, sequence settles at 400 minutes vs combined at 710. Do not extrapolate either fixture to historical fires.

{table(ds.query("source in ['train','synthetic'] and h==24").groupby(['source','arm'])[CONTROL].mean().reset_index())}
""",
)
cuts = [
    dict(head=k, h=(j + 1) * 12, pixel=pair[0], gate=pair[1])
    for k, v in spec["versions"]["phase51_v3"]["heads"].items()
    for j, pair in enumerate(v["cuts"])
]


def forecast_table(tag):
    return table(
        fs[fs.study == tag],
        ["model", "h", "n", "n_growth", "n_false_growth", "n_direction", "n_brier", *METRICS],
    )


def no_space(tag):
    d = load(tag)
    return (
        d[d.pixels > 0]
        .groupby(["model", "event_id"])
        .false_growth.mean()
        .groupby("model")
        .mean()
        .rename("fpr_free_only")
        .reset_index()
    )


react = save(
    "react",
    f"""
## REACT • growth, ranking and calibration

**First-issue design.** Frozen two-level U-Nets use 23 direct inputs or 28 guided inputs, including three simulated footprints and two arrival channels. The guided v1 branch adds a physics prior in logit space. v2 learns the contribution of the physics channels. Soft gating multiplies cumulative scores by a growth probability raised to 1.5. We also measured powers 1 and 0 at the same 0.24 spatial threshold to isolate score suppression.

The 2019 development-training registry has 573 lead rows from 174 wildfire incidents. Phase 3 three-fold held-out network logits and logistic scores, grouped by incident, feed new logistic heads. Heads are small postprocessors. No neural backbone was refit. These are training-only scores for selection, without a further independent calibration fold. Conditional heads fit pixels only on rows with native growth. Joint estimates multiply these conditional probabilities by the corresponding fitted growth probability. Calibration is approximate after pooling and under shift. Fusion can ignore the guided net and the anisotropic and grouped footprint bits through fitted coefficients. No fixed residual is required of this head.

For each lead, fit regularized logistic regression with C=0.5 and an intercept. Use inverse within-incident row counts, divide pixel weights by eligible pixel count, sample every seventh valid pixel and normalize weights to mean one. The first-issue event head recalibrates the original OOF logistic margin. Direct_cal uses just the direct logit. Fusion, adaptive and joint use the direct and guided logits and two optional physics bits. Adaptive varies the decision gate. Fusion and adaptive share scores. The growth-aware objective selects each next lead in temporal order by 0.65 growth IoU + 0.35 cumulative IoU − 0.08 false growth. Brier is fixed over the decisions for a given score model. Try thresholds 0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32 and 0.40. Adaptive also tries gates 0, 0.45, 0.55, 0.65, 0.75 and 0.85. All six heads froze before their 2023 scoring run. No 2023 tuning loop.

{table(pd.DataFrame(cuts))}

{excerpt("fireline/selection/forecast.py","def head(","def raw_gate(")}

**Scoring.** Use 181 first-issue tiles, 634 rows and 178 incidents on 2023 wildfire development data. Project by cell overlap to fully covered native 300 m pixels. Vote at 0.5 after thresholding on the 100 m grid. Retain the observed seed. Growth IoU and average precision (pixel_ap) require positive growth. Recall asks whether any new cell is forecast when growth occurs. Hit additionally requires correct spatial overlap. False growth asks the same any-forecast question on no-growth rows. MAE covers total area in km². Angle uses a 50 m minimum displacement and is reported with eligibility counts. Brier and ten-bin expected calibration error (ECE) use valid initially free pixels within each row, followed by incident averaging. ECE is an average of local absolute errors. The reliability figure instead pools pixels and omits bins with fewer than 30 examples.

h=0 means the all-lead incident mean. n columns list eligible incidents for each relevant endpoint. Four first-issue rows and three second-issue rows have no free support. Phase 5 counted these as true negatives by construction, so we preserve that convention here and give the exclusion sensitivity below. Brier and ECE exclude such rows. The prospective locked protocol drops them from false growth.

{forecast_table('initial')}

### Why the trade-off remains

Only 3,676 of 65,310 free native pixel observations are positive at 12 h (5.63%). At 48 h the count is 7,104 of 50,666 (14.02%). Short leads are sparse. The v2 gate cuts false growth from 74.35% with power zero to 32.81% with power 1.5, while growth IoU drops from 0.2032 to 0.1485. Multiplying a tile's probabilities by a positive scalar preserves within-row ranking. AP stays 0.4776 at all three powers. Long leads accumulate both scores and earlier binary decisions, and their cohort is different. The v2 false-growth rate reaches 91.30% among 23 eligible 48 h incidents. Thresholds alone cannot repair poor ranking.

Compared with v1, adaptive gains +0.0265 cumulative IoU, +0.0353 AP, −0.0016 Brier and −0.1528 km² MAE. Growth IoU changes by −0.0114 [−0.0254, +0.0022]. Recall falls by 0.0904 [0.0521, 0.1302] in magnitude. Direct U-Net's 0.2220 growth IoU comes with 95.31% false growth. The calibrated direct model loses some overlap. The joint model is better on Brier than v1 yet still gives 77.47% false growth. No defensible across-the-board replacement emerged.

![Forecast metrics and calibrated reliability](tradeoffs.png)

**Failure inspection.** In NJ3999007442620230411 at 12 h, v1 forecasts 24 new native cells for 22 observed, growth IoU 0.533 and AP 0.670. v2 gives AP 0.672, peak projected score 0.0237 and zero new cells. Removing the gate raises the peak to 0.0960 while still proposing zero. Thus the original attribution to the gate alone is too strong. Adaptive has AP 0.732 and still misses growth. The image shows the native support, navy seed, orange growth and a v2 score scale up to its cutoff. Scores shown are projected after inference.

![Matched footprint example](prediction.png)

Among growing tile-leads, zero counts no overlap, ranked requires zero overlap and AP ≥0.5, and silent requires AP ≥0.5 with no proposed new cells.

{table(load('failures').query("model in ['v1','v2','v2_open','adaptive','direct_cal']"))}

**Excluding no-space rows** gives the following all-lead initial false-growth sensitivity.

{table(no_space("initial"))}

### Matched second-observation forecasts

At the second observed FEDS state, exactly 12 h after the first, issue new forecasts for +12, +24 and +36 h when labels exist. Each pair sees the same current weather, current FRP, static features and current footprint. Single uses a frozen direct score, distance, local density and downwind feature. History adds log(1 + newly observed cells / previous cells), exponential proximity to the recent front and directional alignment with the previous-to-recent centroid vector. No further fire or weather observation enters these features. Both use identical fitting procedures and independently trained cutoffs. The event estimates for these ungated heads use direct score maxima and means, area and FRP, plus the recent rate for history. Because the cutoffs were learned separately the contrast covers the entire procedure.

Use 396 train rows from 147 incidents with archived fold-specific weights. Development has 453 rows on 164 tiles, 161 incidents. Earlier observations are treated as available at their stated issue times. Actual product delivery delay was not measured. History reduces false growth by 13.33 points but decreases growth IoU by 0.0152 and recall by 0.0385. There is no AP gain. These are reissues with a later starting perimeter. They do not predict the first twelve hours of the incident.

{forecast_table('later')}

{table(no_space('later'))}
""",
)
weather = save(
    "weather",
    f"""
## Archived forecast pilot • 10 incidents, two cycles

[NOAA GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) offers global coverage. Its [1° pressure product](https://www.nco.ncep.noaa.gov/pmb/products/gfs/) is inexpensive to subset at three-hour leads. [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) offers 3 km hourly updates, preferable for a finer US study at greater storage and preprocessing cost. No HRRR files were downloaded. Both require matching the original cycle and release to the fire issue. Treating the analysis valid at a future time as a forecast would leak information.

Choose the two most frequent distinct 2023 development issue times, one tile per incident, five incidents each. The 31 March 12 UTC GFS cycle used f006–f018, latest archive timestamp 15:36:19 before the 19 UTC issue. The 16 August 00 UTC cycle used f009–f018, latest timestamp 03:38:12 before 09 UTC. Nine byte-range GRIB subsets totaled 2,785,414 B excluding indexes. Check cycle and validity in band tags. The later of object and index Last-Modified serves as a conservative availability proxy for these files. It is an archive observation, without an operational delivery guarantee.

Sample the nearest 1° point to each projected tile center, convert earth-relative U/V to speed and meteorological from-direction with grid rotation, and carry the last valid archived lead forward for less than three hours. Inference requires timezone-aware initialization ≤ availability ≤ issue and exact hourly validity covering each step. Forecast kind, shape, continuity, speed and direction are validated. The caller remains responsible for source provenance. Only the 10 m wind replaces persisted forcing in the simulated channels. The instantaneous network inputs stay fixed. Moistures remain at issue values. 2 m temperature, humidity and precipitation were extracted for feasibility. Accumulation periods vary and were retained as metadata. No unsupported moisture or wind-height conversion was fitted. Historical replay uses subsequent analysis wind and moisture as a diagnostic only.

{forecast_table('weather')}

Wind-speed MAE against the archived analysis fell from 2.8805 to 1.2590 m/s. The mean absolute change in v1 pixel scores was 0.00349. GFS growth IoU changed −0.00298 [−0.01228, +0.00254]. Replay also failed to improve growth. All ten events grew, so there is no false-alarm denominator. Nominal incident intervals cannot capture independent cycle variation with two cycles. This is a feasibility check. Keep issue persistence.
""",
)

odf = save(
    "occurrence",
    f"""
## PREVENT • geographic calibration and reporting coverage

The extended registry matched every original column and row before joining causes. Among 13,528 usable starts there are 10,198 Human, 3,306 Lightning and 24 Under Invest. Exclusions involve dates, chronology and bounding coordinates. Of the retained starts 2,731 have identical ignition and discovery timestamps, a warning about imputed or coarse times. Coordinate digits do not establish accuracy. No validated horizontal error distribution is supplied. Among 5,699 circle memberships 4,363 occur June–September. A ±1 km annulus about each 40 km boundary contains 433 records across sites, including points just outside. This quantifies sensitivity to placement. It is not evidence of a 1 km error model.

{table(load("causes"))}

**Models.** LightGBM was fitted on eight sites in 2010–17 and calibrated in 2018–19. Medford and Pendleton were unseen by that model. The p rows give the original predictions. Local fits one odds intercept per site on 2018–19, shrinking the mean target toward the original mean with 365 pseudo-days. Solve mean(sigmoid(logit(p)+b)) = (observed count + 365 × mean(p))/(days + 365). The 365-day strength is a fixed modeling assumption. Geographic local uses previously unused site records and measures adaptation. Only the original p row is zero-shot. Both score 2020–23, with temporal reporting for the eight familiar sites. Retain the full natural calendar. The outside flag is the share of records with any predictor outside the original training range. It is a warning only. The separate geographic flag always marks the two transfer sites.

{table(load('transfer').fillna({'site':'All','season':'All'}),'split site season method n prevalence score brier ece ap auc outside')}

Medford prevalence is 23.20% vs Pendleton 1.57%. The original means were 8.99% and 5.01%. Adapted means become 18.57% and 3.11%. Location shifts explain part of the calibration gap. Applying an odds intercept preserves within-site ranking, so the pooled AP gain reflects cross-site ordering. The original model's temporal ECE of 0.0031 rises to 0.0074 despite better Brier. Even after adjustment Burns remains far above its observed frequency. A feature-range test misses much of this prevalence shift.

Paired local minus original Brier differences are −0.01554 [−0.02137, −0.01023] geographic and −0.00158 [−0.00229, −0.00095] temporal. Resample the 48 year-month blocks with replacement 5,000 times per split, retaining all sites and weighting by days. This preserves within-month dependence only. Two transfer sites cannot establish spatial generalization. The local mode stays optional. Human and lightning counts are descriptive. Daily district coverage, true absences, geolocation uncertainty, source-specific exposure and cause ascertainment remain unresolved.

![Study-site calibration](sites.png)

Keep relative vulnerability, recorded circle-day probability, applicability and uncertainty separate. A probability of at least one recorded event anywhere inside a circle cannot be divided by its area to estimate latent cell ignition. The cell field remains null.
""",
)
integrity = f"""
## Engineering checks, official scope and readiness

**Regression.** {log}. All 94 baseline tests are preserved. The 28 additional cases check confirmation, open gaps, resource changes, private rollouts, delay, vertex cuts, motion, temporal prefixes, probability bounds, guarded weather times, site adaptation cutoffs, archive extraction, checksum failure, schema compatibility and selected policy equivalence. The fresh offline extraction test loads all three versions. The shared scopes frontend/ and backend/ have no checkpoint diff.

| Measurement | Execution evidence |
|---|---|
| Hardware | NVIDIA GeForce RTX 4050 Laptop GPU, Python 3.11.9, torch 2.5.1+cu121. Three CPU workers for dispatch. No added runtime dependency. |
| Simulation | 2,157 case-policy-endpoint rows, 112.37 s wall time. Extra edge probe 5.15 s. Planner times appear per arm above. |
| REACT | Head fitting and input preparation 28.29 s, peak allocated CUDA tensors 116,745,728 bytes. Scoring 31.47 s, peak 350,776,832 bytes. GPU batches for frozen feature extraction. CPU per tile for exact Phase 3 comparison. |
| Precision check | Batched CUDA v1 changed mean MAE by 0.000253 km² relative to the archived CPU result. The final comparator uses the original CPU path and reproduces 2.976994 km². No model tuning followed this discrepancy. |
| Weather and ODF | Pilot extraction plus forecasting 3.65 s after download. Site audit and calibration about 0.64 s after input staging. |
| Wire examples | Single CPU examples on 2019 AR3584609352320190422. Stable 440 ms and adaptive 157 ms, including first-call overhead. These measurements are order-dependent. New-cell counts 0/315/407/516 vs 0/266/266/266. |

**Freeze.** The versioned release has {len(spec['files'])} verified inference files and an embedded selection manifest. Archive size {release['bytes']:,} bytes. Archive SHA-256 {release['sha256']}. Manifest SHA-256 {release['manifest_sha256']}. The local program checks all three model families, dispatch adapter and generated v1 examples. The previous release files, experimental results and calibration choices remain accessible. Use explicit model identifiers. Inference requires the installed project environment.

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
"""

history = f"""
## Exact Git lineage

Implementation and test history from Phase 4 checkpoint 746c44a through the report generator and final numerical verification. The documentation-only publication containing this report is identified externally by Git to avoid a self-referential commit hash.

```text
{hist.strip()}
```
"""

appendix = """## Statistical appendix • incident-paired 95% intervals

Each entry is model minus ref, followed by its percentile interval and eligible matched incident count. h=0 names the all-lead mean. Repeated zero differences in strict confirmation and observed time reflect the shared censoring limit. Resource units are meters, liters and kilometers as indicated. Timing is in seconds. The instantaneous sealed and gap controls are numerical probes and omit the counterfactual construction cost."""
for title, frame, cols in [("REACT and weather", fp, METRICS), ("Dispatch", cp, CONTROL)]:
    for i in range(0, len(cols), 4):
        names = cols[i : i + 4]
        appendix += "\n\n### " + title + " • " + ", ".join(names) + "\n\n" + intervals(frame, names)

appendix += "\n\n### Frozen weight and parameter files\n\n" + table(
    pd.DataFrame(list(spec["files"].items()), columns=["file", "SHA256"])
)
appendix += (
    "\n\n### Candidate coefficients and local odds offsets\n\nThe last coefficient is the intercept. First-issue feature ordering and gate inputs are given in the architecture section. Reissue pixel order is direct logit, distance, density, downwind, then rate, proximity and alignment for history. Reissue event ordering is maximum and mean logit, area, maximum FRP and optionally rate.\n\n```json\n"
    + json.dumps(spec["versions"]["phase51_v3"], indent=2)
    + "\n```"
)

base = "PHASE_5_1_CONSOLIDATED_REPORT"
full = "\n\n".join(
    x.strip()
    for x in [
        summary,
        audit,
        ctrl,
        react,
        weather,
        odf,
        read("docs/dataset_card_phase51.md"),
        read("docs/model_card_phase51.md"),
        integrity,
        read(OUT / "locked_protocol.md"),
        read("docs/release_phase51.md"),
        history,
        appendix,
    ]
)
save(base, full)
md = markdown.Markdown(
    extensions=["tables", "fenced_code", "toc"], extension_configs={"toc": {"toc_depth": "2-2"}}
)
body = md.convert(full)
for name in ("containment", "prediction", "tradeoffs", "sites"):
    code = base64.b64encode((OUT / (name + ".png")).read_bytes()).decode()
    body = body.replace(f'src="{name}.png"', f'src="data:image/png;base64,{code}"')
body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
css = """body{font:16px/1.6 system-ui,sans-serif;color:#12324a;margin:auto;max-width:1180px;padding:2vw 4vw 6vw}h1{font-size:2.7rem;letter-spacing:-.04em}h2{margin-top:2.6rem;padding-top:1rem;border-top:2px solid #0b7668;line-height:1.25}h3{margin-top:2rem;color:#0b6257}a{color:#04685c}img{width:100%}pre,.scroll{overflow:auto;max-height:75vh;background:#f2f6f7;border-radius:6px;padding:.6rem;margin:1rem 0}pre{font-size:.81rem}table{border-collapse:collapse;width:100%;font-size:.82rem;font-variant-numeric:tabular-nums}td,th{padding:.4rem .58rem;vertical-align:top;border-bottom:1px solid #d7e2e6}th{position:sticky;top:-.6rem;background:#12324a;color:white}tr:nth-child(even){background:white}td[style*='right']{white-space:nowrap}.toc{font-size:.91rem;background:#f2f6f7;padding:1rem}.toc ul{margin:0;columns:2}.toc li{break-inside:avoid}p{overflow-wrap:anywhere}code{overflow-wrap:anywhere}@media(max-width:700px){.toc ul{columns:1}h1{font-size:2rem}}@media print{.scroll,pre{overflow:visible;max-height:none}table{font-size:7pt}h2{break-before:page}}"""
html = (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>FIRELINE | Phase 5.1</title><style>'
    + css
    + "</style><body>"
    + body.replace("</h1>", "</h1>" + md.toc, 1)
    + "</body></html>"
)
assert html.count('src="data:image/png;base64,') == 4 and html.count("<table>") >= 24
(OUT / (base + ".html")).write_text(html, encoding="utf8")
print(len(full), len(html), html.count("<table>"))
