"""Assemble a single-file research review from frozen inputs, including figures and logs."""

from pathlib import Path
import ast
import base64
import json
import hashlib
import subprocess
import zipfile
import markdown
import pandas as pd

R = Path("reports/phase_5_2")
TITLE = "PHASE_5_2_CONSOLIDATED_REPORT"
BASE = "19b70e12fd8c853cd9337f128cba38420a9f0313"
HISTORY = "scripts/p52_report.py"


def raw(file):
    return Path(file).read_text(encoding="utf-8-sig").strip()


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf8").strip()


def load(k):
    return json.loads(raw(R / (k + ".json")))


def csv(k):
    return pd.read_csv(R / (k + ".csv"))


def table(df, columns=None, precision=5):
    if columns:
        df = df[columns.split()]
    return df.to_markdown(index=False, floatfmt="." + str(precision) + "f", missingval="—").replace(
        " nan ", "   — "
    )


def block(s, kind="text"):
    return "```" + kind + "\n" + "\n".join(x.rstrip() for x in s.splitlines()) + "\n```"


def excerpt(path, names):
    s = raw(path)
    return block(
        "\n\n".join(
            ast.get_source_segment(s, n)
            for n in ast.walk(ast.parse(s))
            if isinstance(n, ast.FunctionDef) and n.name in names.split()
        ),
        "python",
    )


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def section(k, s):
    s = s.strip()
    (R / (k + ".md")).write_text(s + "\n", encoding="utf8")
    return s


def audit():
    past = pd.read_csv("reports/phase_3/scores.csv").query(
        "cohort=='wildfire_only' and not model.str.startswith('replay')", engine="python"
    )
    prior = pd.read_csv("reports/phase_5_1/forecast_scores.csv").query(
        "(study=='later' and h==0) or (study=='weather' and h==12)"
    )
    baseline = raw(R / "baseline.txt").split("122 passed in 15.31s")[-1].split("\n", 1)[-1]
    return section(
        "assessment",
        f"""
## Independent assessment of the checkpoint

The practical objective is to identify where a fire may grow, represent the uncertainty and compare autonomous actions under limited resources. The contest material available to the team does not supply a numerical utility function. The study therefore keeps distinct criteria for missed growth, false growth, exposure, resource use, runtime and area. The organizer's original public schedule and the user-supplied extension are distinguished in the references.

**Independent baseline work.** Starting point {BASE} had 122 passing tests, reproduced in 15.31 s. Checked earlier archives and extracted assets, calibration choices, 70 prior paired comparisons, Oregon estimates, the expanded and hazard heads, a dispatch case and the split digest. The following is the original verification output after the baseline tests.

{block(baseline)}

### What previous results tell us

Phases 1 and 1.1 established a usable common grid and split. Missing observations, mixed sensor support and a sample conditioned on detected fire remain fundamental constraints. A fire archive lacks the denominator for population ignition rates. Phase 2 and 2.1 corrected numerical propagation, travel through cells, barriers and time evolution. Numerical consistency alone cannot resolve latent moisture, spotting, response activity or perimeter observations between overpasses.

The Phase 3 values below use the same 178-incident wildfire registry. Future-weather replays are excluded. The reported Brier for a deterministic mask is a squared discrepancy, with no calibration interpretation. Gated denotes the stable guided forecast. Roth denotes the grouped surface-spread comparator.

{table(past,"model iou growth false_growth mae direction pixel_ap brier n_direction")}

Persistence can achieve cumulative IoU of 0.581 while capturing zero growth. Unrestricted neural and physical models nearly always predict spread. The original gated anisotropic alternative deserves attention because it improves area error and cumulative overlap. Its growth difference against the stable model was +0.00654 [−0.00799, +0.02031] while Brier worsened by 0.03832 and AP fell by 0.174. A single hard shape cannot supply the same graded forecast. Retain the stable probabilistic primary.

Phase 4 introduced routing, simulated services, active protections and withdrawals. Phases 5 and 5.1 exposed strong dependence on shortlist width, a difficult containment endpoint, and conflicting costs when changing the planner. The expansion by 71 usable fires from 2014 changed growth by −0.010 [−0.030, +0.010] against matched current-year BCE. That small extension cannot settle the value of diversity. Expanded anisotropic rate scaling at 0.65 cost about 0.033 growth IoU. Matching direction only where both methods have sufficient shift changes the apparent ranking. Strictly paired error increased by 3.13° [−1.19°, +7.70°] across 109 incidents. No directional win is established.

The previous second-issue and weather pilot results below concern different questions and denominators. History incorporates an observed later footprint. The 10-case GFS trial offers little support for a weather download here. Diagnostic forcing uses observation information unavailable at first issue. Dashes indicate undefined quantities.

{table(prior,"study h model n iou growth false_growth recall mae brier")}

**Diagnosis.** The bulk of cumulative overlap can be earned by retaining the known seed. The gate identifies the decision to grow, while the spatial head determines location and extent. A good pixel ordering can coexist with false expansions, excessive area or a closed gate. Uncertain front geometry, quantized 300 m target changes, coarse observation timing and unobserved interventions limit the usefulness of new losses alone. Prior postprocessing, extra training rows, rate scaling and passive follow-up all show diminishing returns. These comparisons motivate the next experiments without proving which unmeasured variable causes individual errors.

### Physics decision and mathematical checks

Use the 16-neighbor continuous travel-time solver and 10-minute updates, retaining partial edge progress through changing conditions. Direction combines downwind and upslope vectors. In the empirical anisotropic configuration let m be the magnitude of 0.08 times the wind velocity vector plus 2 tan²(slope) times the upslope unit vector, omitting undefined aspect. Before treatment and fuel masking, the head rate in m/s is min(3, 0.005 exp(−0.04 M₁ + min(m,4))) and eccentricity is 0.85 tanh(0.6 m). M₁ is one-hour dead fuel moisture in percentage points, including local water bonus when present. A line obstructs spread, retardant damps the rate, and active sources have a 120-minute lifetime. The optional random term is off.

The [Rothermel surface-fire model](https://research.fs.usda.gov/treesearch/32533) motivates a separate fuel and environment comparator. The empirical rule above is a calibrated simulation assumption. The grouped implementation uses a simplified surface-fuel treatment and canopy adjustment. Neither provides validated crown fire, ember transport, atmospheric feedback or field suppression efficacy. Keep isotropic rate 0.004, grouped scale 0.2, wind adjustment 0.7 and grass and woody multipliers 0.25 and 2. Wavefront tests cover slowness, crossed wind and slope, persistence of edges, lines, suppression decay and weather updates. Avoid adding free coefficients when a direction gain disappears on matched support.
""",
    )


def methods():
    d = csv("progression").query("model=='native_rank'")
    lead = (
        d.groupby("h")
        .agg(
            rows=("tile", "size"),
            incidents=("event_id", "nunique"),
            growing=("growth", "count"),
            stationary=("false_growth", "count"),
            positive=("positive", "sum"),
            free_pixels=("pixels", "sum"),
        )
        .reset_index()
    )
    return f"""
## Evaluation design and uncertainty

**Support.** Area-project predictions to fully covered native 300 m pixels valid at issue and target. Vote projected cumulative masks at 0.5 and restore the native seed. A free pixel lies outside that seed. Rows below are window-lead counts. Positive and free pixel totals can repeat spatial locations across horizons.

{table(lead)}

**Metrics.** IoU is intersection over union. Growth IoU considers only the free domain on observed growth rows. Recall records any predicted new cell on those rows. Hit requires intersecting actual growth. False growth records any proposed free pixel on rows with zero observed growth. Absolute area error in km² is 0.09 times the absolute total native cell-count error. Direction is unsigned centroid angle in degrees when both shifts reach 50 m. AP is average precision of free-pixel scores on growing rows. Brier is the mean squared probability error on free support. ECE sums the absolute bin-mean probability error weighted by bin fraction, using ten equal-width bins with 1 in the last bin. The growth gate affects masks only. Pooled reliability plots and incident-averaged ECE have different weights.

**Aggregation.** Match model rows on incident, tile and lead before taking differences. Average eligible rows within incident, then equally over incidents. Direction means may have unequal support. Use paired differences for comparisons. h = 0 denotes all available leads, with 178 incidents for total overlap and area, 145 for growth and AP, 64 for false growth, and 177 for Brier and ECE. With no free cells the historical definition counts no proposal on a nongrowing row. We show a free-support sensitivity separately. Fixed-horizon rows differ in composition because observations stop at missing leads.

**Intervals.** Unless otherwise labeled, tables show candidate minus reference and percentile 95% intervals from 5,000 paired resamples of eligible incidents, NumPy seed 2026. Spatial sensitivity samples connected groups with replacement and divides the sum of incident contrasts by their sampled count. There are 145 groups across the 2023 registry. Oregon uses 48 calendar months as blocks, retaining sites together and dividing by resampled days. Sparse groups, dependence across months, training-seed variability and multiple comparisons remain unresolved. Intervals describe this development registry conditional on fitted models. They have no correction for repeated selection. The 2023 cohort has already informed research decisions.
""".strip()


def react():
    cfg = load("training")
    o = csv("oof")
    opt = o.query("gate==0.65 and (rule=='rank' or threshold==0.12)")
    scores = csv("scores")
    all0 = scores.query("panel=='all' and h==0")
    sel = scores.query("model in ['v1','native_rank','context_rank','v2','adaptive']")
    pairs = csv("paired").query("panel=='all' and ref=='v1'")
    modes = ["native_rank", "context_rank", "augment_rank"]
    geo = (
        csv("regions")
        .query("model in ['native_rank','v1','context_rank']")
        .pivot(index=["region", "n"], columns="model", values="growth")
        .reset_index()
    )
    fail = csv("failures")
    bins = (
        csv("reliability")
        .query("model in ['native_rank','context_rank']")
        .groupby(["model", "bin"])[["n", "obs", "prob"]]
        .sum()
        .reset_index()
    )
    bins["observed"] = bins.obs / bins.n
    bins["predicted"] = bins.prob / bins.n
    return section(
        "spread",
        f"""
## REACT experiments

### Observation model and training

The 23 direct fields are seed, distance, local density, slope, two upslope components, elevation, canopy, grass, shrub, timber, burnability, wind east and north, downwind alignment, dead fuel moisture at 1, 10 and 100 h, herbaceous and woody moisture, lead, initial area and issue fire radiative power. New networks exclude simulated arrival channels. The three backbone variants use the same two-level U-Net with widths 12, 24 and 48, paired 3 × 3 convolutions, four-group normalization, SiLU, max pooling, nearest upsampling, skip connections and a one-channel logit. Context changes the first convolution to admit six extra fields.

- **Augment** fits binary cross-entropy on valid resampled cells outside the initial footprint. Each mini-batch samples a right-angle rotation and optional left-right reflection. Wind and upslope components transform in Cartesian coordinates. Invert the spatial transform before applying loss. All three variants average logits over four rotations at inference.
- **Native** changes the loss to the observed support. For logit grid Z, seed S and overlap weights W, use Q = Wᵧ [sigmoid(Z) ⊙ (1 − S)] Wₓᵀ. Compute binary cross-entropy on valid free native pixels, clipping Q to [0.000001, 0.999999]. Padding contributes zero. The averaged score is a coverage approximation to binary raster occupancy. It does not identify within-pixel fire geometry.
- **Context** adds first-issue detection, line, exp(−distance to detection / 6 cells), VPD/3, six-hour VPD change/3 and a 06–18 local phase flag using UTC hour plus longitude/15. The flag approximates time of day without a solar elevation calculation. VPD in kPa is max(0, e(T) − e(Td)) with e(T) = 0.6108 exp(17.27 T / (T + 237.3)) for Celsius inputs. The six additions form one intervention. Their separate causal contributions remain unknown.

Seed 52026 for NumPy and torch. Use deterministic algorithms, CUDA mixed precision and gradient scaling, AdamW learning rate 0.002 and weight decay 0.001, batch 16, 12 epochs. Loss is a mean over valid pixels per row times normalized inverse incident row count. Three spatial group folds hold 57, 59 and 58 incidents. For each backbone fit three folds and one final model on all 2019 rows. No validation-based stopping.

Fit positive-slope Platt calibration before temporal accumulation using projected out-of-fold likelihood and L-BFGS-B, slope limits [0.01,5] and intercept [−6,6]. A weighted standardized logistic growth model with C = 0.1 uses lead, area, FRP, local physical summaries, the 99th percentile of free logits and log(1 + expected count). Context adds two detection ratios and three atmospheric or clock values. Store raw-scale coefficients. Calibration and decision selection share training predictions. These out-of-fold figures remain selection statistics, with no independent estimate of calibration error.

### Gate and decision ablations

Use running maxima for event and spatial probabilities and union accepted masks over time. Search pixel cutoffs 0.12, 0.16, 0.20, 0.24, 0.28, 0.32, 0.40 or a ranked rule, with gate 0, 0.40, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75 or 0.80. All 216 rows are in oof.csv. Optimize the earlier training utility 0.65 growth IoU + 0.35 IoU − 0.06 false growth − 0.25 Brier, subject to recall at least {cfg['recall_floor']:.6f}, the frozen Phase 3 out-of-fold logistic gate recall. This floor uses the legacy folds and therefore sets an operating preference only.

First choose an eligible fixed decision per backbone. Compare its rank alternative at the same gate. For descending scores let Tₖ be the sum of the first k and S the total. Select the complete tied prefix maximizing Tₖ / (k + S − Tₖ). This ratio of expectations approximates IoU. It can overpredict area under dependence and has no guarantee for projected, accumulated masks. Open removes only the event gate at the selected fixed cutoff.

{table(opt)}

The training choice, native_rank, was frozen before validation. Fixed thresholds and gates converged to 0.12 and 0.65 on all three networks. The improvement in training utility over augment_rank is small. No thresholds were changed after development scoring.

### Matched before and after

{table(all0,"model iou growth false_growth recall hit mae direction n_direction pixel_ap brier ece")}

**Decision.** Keep v1. Native rank reduces false growth by 9.90 percentage points but loses 7.57 points of recall, adds 0.607 km² of area error and fails to improve growth IoU. At 12 h its growth difference is +0.00255 [−0.02215, +0.02648] with recall −0.12609 [−0.19130, −0.06522]. Ranked decisions reduce native area error compared with the fixed decision. The open versions inflate recall and fail on nearly every nongrowing case. The context model improves AP by 0.07891 but its mask has poorer overlap and larger area error. Neither study justifies switching the integrated forecast.

{table(pairs.query("h==0 and model in @modes"),"model metric n delta lo hi",6)}

### Lead dependence and geography

![Growth overlap, recall and false growth by lead](leads.png)

{table(sel.query("panel=='all' and h>0"),"h model n_iou n_growth n_false_growth iou growth recall false_growth mae brier")}

The high late false-growth fractions have limited denominators. A growing footprint, persistent proposals and changing cohort composition all affect these curves. The following panel excludes either close neighbors or cases with no free support. Native rank still trails stable growth after the 10 km exclusion.

{table(sel.query("panel!='all' and h==0"),"panel model n_iou n_growth n_false_growth iou growth false_growth recall mae pixel_ap brier")}

**Cluster resampling against v1.** Groups are counted only where the endpoint is defined.

{table(csv('spatial_pairs').query("model in ['native_rank','context_rank'] and metric in ['growth','recall','false_growth','pixel_ap','mae']"),precision=6)}

**Regional growth IoU.** n counts all regional incidents. Small groups such as Great Basin are particularly uncertain. The new native model loses ground in California and the southern plains while showing higher sample means in the Southwest and Pacific Northwest. No geographic routing rule was fitted.

{table(geo)}

### Diagnostic failure and reliability

![New Jersey native-grid predictions](forecast.png)

New Jersey incident NJ3999007442620230411, +12 h. A 20 × 20 native grid at 300 m spacing. The previous report's example is also the largest paired growth loss here. The stable mask recovers part of the 22 new observed pixels. Native rank proposes none. Context rank proposes 41, with substantial excess to the north. This illustrates failure mechanics and intentionally emphasizes an extreme case. Aggregate tables establish frequency.

**Largest losses and gains in incident growth IoU**

{table(pd.concat([fail.head(4),fail.tail(4)]))}

**Pooled probability reliability.** The final native bin has very little support. Apparent high-score overconfidence should be interpreted with these counts.

{table(bins,"model bin n observed predicted")}
""",
    )


def contain():
    ctrl = csv("control_scores")
    p = csv("control_pairs")
    cs = csv("constrained_scores")
    cp = csv("constrained_pairs").query("model=='constrained'")
    d = csv("constrained")
    extra = (
        d.query("h==12 and panel!='update'")
        .groupby("model")[
            ["tasks", "refills", "aborts", "completion", "unreachable", "utilisation", "fallbacks"]
        ]
        .mean()
        .reset_index()
    )
    return section(
        "containment",
        f"""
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

{table(ctrl.query("panel=='combined' and h==12"),"model avoided burned_km2 violations asset_km2 line_m water_l retardant_l travel_km withdrawal_used budget_used planner_s",4)}

**Paired differences from both**

{table(p.query("panel=='combined' and h==12 and model in ['sequence','wide','timed','line','portfolio'] and metric in ['avoided','violations','withdrawal_used','travel_km']"),"model metric n delta lo hi",6)}

{table(p.query("model=='portfolio' and metric=='avoided' and panel!='fixture'"),"panel h n delta lo hi",6)}

Timed improves mean area most but increases travel, contacts and withdrawal use. Line uses no liquids but increases emergency spending and depends on permanent lines. Wide increases line, water and travel. Portfolio improves mean area by 0.02727 km² at 12 h, while drawing 2.38 more withdrawal ticks [1.05, 3.69]. Lower material use alone would conceal this trade. After the update its extra area benefit averages 0.02208 km² but at least one case loses ground. Keep all four research-only. No strict containment was observed on the first 55 historical starts in either window.

**Separate synthetic checks at 12 h** — pocket, breach, veer and corridor. The small fixture set has illustrative value only.

{table(ctrl.query("panel=='fixture' and h==12"),"model n_avoided avoided contained violations line_m water_l retardant_l travel_km")}

### Budget follow-up

{table(cs.query("panel in ['constant','confirmation','update'] and h==12"),"panel model n_avoided avoided burned_km2 contained asset_km2 escape violations planner_s")}

{table(cp.query("metric=='avoided'"),"panel h n delta lo hi",6)}

**All constant starts.** The next table shows paired differences at 12 h. Budget spending is in ticks and planning time in seconds.

{table(cp.query("panel=='constant' and h==12"),"metric n delta lo hi",6)}

{table(cs.query("panel=='constant' and h==12"),"model line_m water_l retardant_l travel_km withdrawal_used budget_used")}

**Additional service diagnostics**

{table(extra)}

The constrained controller retained both on 59 of 79 starts and chose wide on 10, timed on five and line on five. It improved 13 fires by 12 h, tied the others and avoided an additional 0.32 km² in total. At 24 h 15 improved and the total difference was 0.72 km². Mean additional avoided area is **0.405 ha** at 12 h [0.190, 0.658] and **0.911 ha** at 24 h [0.418, 1.481]. The 78-group interval at 12 h is [0.192, 0.654] ha. The 24 additional starts alone show +0.708 ha [0.250, 1.250] at 12 h. An average improvement below one 100 m cell reflects many tied cases.

All screened costs were equal or lower per case at both endpoints under fixed forcing. Contacts fell from nine to eight. The change is too sparse to establish safer operation. Completion fell, failed assignments increased and aborts rose from two to three. The unreachable field counts planning failures including lack of eligible options and rejected dispatches. The screen does not constrain all service outcomes. Planning rose from 0.272 to 1.869 seconds per 12 h episode. No mixed-integer fallback occurred in this comparison.

Only TX3527110039220230331_0 met the strict endpoint under constrained, at 330 minutes, versus no baseline completion. The difference of 1/79 has a bootstrap interval including zero. Censored time changes mainly reflect this one case. **There is insufficient evidence of an improved containment rate.**

![Historical starting state simulation and policy contrasts](dispatch.png)

Left and center are cropped 100 m cells from AZ3150111115820230701_0 at 12 h. The first selector kept both, which reduced simulated area by 0.03 km² against no action. Crosses indicate recorded placements. Right shows the stricter selector against both. Shift reuses the reserve 24 and is excluded from the 79 constant-weather observations.

**After an unannounced hour-six change**

{table(cp.query("panel=='update' and h==12"),"metric n delta lo hi",6)}

With revised weather, one case used more line and one spent more withdrawal ticks. Average line and withdrawal use increased. Replanning compares alternatives from the new state, so it cannot undo earlier commitments. The 12 h area interval reaches zero. Constant-weather previews use the same simulator as evaluation, making the projected constraint advantage partly mechanical. Prefer constrained only for offline comparisons with known fixed forcing. Keep both as the integration default.
""",
    )


def occurrence():
    d = csv("occurrence")
    p = csv("occurrence_pairs")
    sites = p.query(
        "model=='site_weather' and ref=='adapted' and group not in ['all','geographic','temporal']"
    )
    rem = sites[sites.group != "medford"].delta.mean()
    share = sites[sites.group == "medford"].delta.sum() / sites.delta.sum()
    return section(
        "occurrence_study",
        f"""
## PREVENT and recorded starts

The primary map remains a relative vulnerability percentile within the current grid. On valid burnable cells, rank heat, negative precipitation, fuel-adjusted wind, slope, negative one-hour moisture relative to extinction moisture, and combined fine fuel load. Assign each percentile as 100 × (mean rank − 0.5) / count and rank the sum again. Maximum absolute change when omitting one factor measures sensitivity. Because the reference distribution changes with the window, two equal percentiles can represent very different absolute conditions. The earlier UCI fire-day proxy has a different target and population and cannot serve as a matched benchmark. The Oregon experiment asks about an agency record by day inside a fixed circle. No transfer to a 100 m ignition probability is supported.

**Fit.** For day-of-year phase θ = 2π day / 365.25, include sin θ, cos θ, sin 2θ, cos 2θ and a weekend flag. The known-site design adds a site intercept and interactions with sin θ and cos θ for each of ten sites. Weather adds maximum temperature, relative humidity, wind speed and log(1 + precipitation) at D−2, seven-day mean heat and humidity, and log(1 + rain sum) over seven and thirty days. Center features, scale the global terms to unit variance and keep the site block at its natural scale. Fit logistic regression with L2 penalty, C = 1, tolerance 1e−8 and up to 1,000 iterations. Convert coefficients to raw units for deployment. No threshold is fitted. Report calibrated scores as probabilities of a recorded start with coverage caveats.

**Comparators.** Original is the Phase 5 LightGBM. Adapted is the Phase 5.1 correction using site history. Season omits weather. Site_weather adds the lagged fields. Eight_only removes local terms and excludes Medford and Pendleton in fitting. Leave_one fits separate weather and seasonal models excluding the scored site, with no local terms. Geographic labels identify the original pair of withheld locations. Adapted and site_weather have prior local information, so their scores there represent known-site evaluation. Eight_only and original give the matched geographic comparison on that pair.

{table(d.query("group in ['all','temporal','geographic']"))}

**Brier differences with paired month intervals**

{table(p.query("group in ['all','temporal','geographic']"),precision=6)}

![Pixel calibration and Oregon circle-level Brier differences](calibration.png)

The left chart pools spread pixels. The right chart compares the daily site and weather model with the odds correction. Intervals are unadjusted for multiple comparisons.

{table(sites,precision=6)}

**Interpretation.** Pooled Brier falls from 0.06258 to 0.06161, AP rises from 0.3462 to 0.3646 and ECE worsens from 0.00384 to 0.00523. Compared with season alone the weather increment is −0.000761 [−0.001304, −0.000244] Brier. The pooled gain against the odds correction is concentrated in Medford, which accounts for {share:.1%} of the net difference because all sites have equal exposure. As a post hoc sensitivity, excluding Medford gives a mean difference of {rem:.7f}. On the original eight sites the Brier change is near zero with slightly weaker AP. Leave-one-site-out Brier of 0.07139 and AP of 0.20382 caution against transfer. The local model remains optional for these known circles only. Reporting, physical susceptibility and local observation effort can all produce apparent site effects.
""",
    )


def engineering():
    spec = load("model_selection")
    info = load("release")
    assert digest("releases/phase52_v4.zip") == info["sha256"]
    with zipfile.ZipFile("releases/phase52_v4.zip") as archive:
        manifest = archive.read("model_selection.json")
        assert hashlib.sha256(manifest).hexdigest() == info["manifest_sha256"]
        assert json.loads(manifest) == spec
        for name, sha in spec["files"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha
    assert digest("reports/phase_1_1/split_manifest_v2.json") == spec["split_sha256"]
    assert spec["locked_test_authorized"] is False
    files = pd.DataFrame(spec["files"].items(), columns=["file", "SHA-256"])
    old = json.loads(raw("reports/phase_5_1/model_selection.json"))
    assert old["files"].items() <= spec["files"].items()
    assert old["defaults"] == spec["defaults"]
    assert digest("releases/phase51_v3.zip") == spec["parent_sha256"]
    runs = pd.DataFrame(load("training")["runs"])
    runs["first_loss"] = runs.loss.str[0]
    runs["final_loss"] = runs.loss.str[-1]
    return section(
        "verification",
        f"""
## Runtime, integrity and release audit

The RTX 4050 Laptop GPU has approximately 6 GB of dedicated memory. The experiment used existing development data with about 34 GB free at planning time. Avoided bulk acquisitions. Benchmarks are observed wall times from one Windows laptop and include local I/O. Torch peak allocation excludes other processes and CUDA driver reservation. Some stages ran concurrently. These are neither production throughput estimates nor peak system RAM measurements.

| Stage | Wall seconds | Compute |
|---|---:|---|
| Spread training and calibration | 53.44 | CUDA, 519,448,064 B peak allocated |
| Frozen spread comparison | 59.32 | CUDA, 366,505,984 B peak allocated |
| Initial intervention panel | 129.28 | Three CPU workers |
| Weather stress | 36.68 | Three CPU workers |
| Budget follow-up | 97.29 | Three CPU workers |
| Oregon refit and evaluation | {float(raw(R/'calendar.txt').splitlines()[-1]):.2f} | CPU |

**Training diagnostics.** Elapsed is cumulative seconds from start. Fold −1 denotes the full fit. Losses across target definitions have different support.

{table(runs,"name fold n first_loss final_loss elapsed")}

### Compatibility and checksums

No prior tracked file was modified. Production frontend and backend remain untouched. No change was made to the original dataset construction, model paths, schemas or holdout protocol. The earlier primary is unchanged and release authorization remains false. The frozen split digest covers the inventory, not the content of locked observations. The absence of test reads is supported by the development-only reader and logged cohorts. A digest alone cannot establish access history.

| Artifact | SHA-256 |
|---|---|
| Phase 5.1 archive | {spec['parent_sha256']} |
| Split inventory | {spec['split_sha256']} |
| Frozen protocol | {digest("reports/phase_5_1/locked_protocol.md")} |
| Phase 5.2 archive, {info['bytes']:,} bytes | {info['sha256']} |
| Bundled selection manifest | {info['manifest_sha256']} |

{table(files)}

The initial package check failed closed because the calendar metadata named the source digest as the model digest. Separating the two fields and refitting reproduced the same model bytes. The final ZIP uses sorted paths and fixed timestamps. Its 28 inherited inference files match the prior manifest. Training caches and raw data remain outside the ZIP. The manifest embedded in the archive is the hash authority for each file. Prefer the archive copy if a text checkout rewrites line endings.

**Extracted-release examples.** Arkansas 2019 input, synthetic assets and Roseburg 15 July 2023. Lines show forecast tag, measured milliseconds excluding load and cumulative added 100 m cells at each horizon. One case is insufficient for latency comparison. The context network requires extra observed fields. Its absence triggers the documented native fallback in the research adapter.

{block(raw(R/'release.txt'))}

**Independent replay.** Checked both ranked alternatives from raw development issues on CPU against saved GPU results, including native proposed counts and IoU. Also verified the calendar source and reconstructed the daily example from raw weather. The largest Brier drift was approximately 0.0000011. Repeated 24 further starts, comparing 14 outcomes across both endpoints and all three arms. Recomputed 180 progression contrasts and 160 budget comparisons from saved paired rows. Execution times were excluded from deterministic simulation equality checks.

{block(raw(R/'verify.txt'))}
""",
    )


def appendix():
    end = git("log", "-1", "--format=%H", "--", HISTORY) or git("rev-parse", "HEAD")
    history = git("log", "--reverse", "--format=%H %s", end)
    assert BASE in history
    assert not git("diff", "--name-only", "--diff-filter=MD", BASE, end)
    regression = raw(R / "regression.txt")
    assert "153 passed" in regression and regression.count(" PASSED") == 153
    return f"""
## Important implementation excerpts

These functions show the loss projection, geometric handling, ranked threshold, gate, resource screen and site design exactly as executed. The input ordering and coefficients below are part of the release definition.

### Spread projection and decision

{excerpt('scripts/p52_fit.py','projected')}

{excerpt('fireline/research/spread.py','transform rank_cut decode descriptors')}

### Multi-agent selection

{excerpt('fireline/research/portfolio.py','dominates_or_equal choose preview')}

### Recorded-start design

{excerpt('fireline/research/calendar.py','design probability')}

## Exact frozen settings

The following JSON reproduces the complete selection manifest except for the file digests already tabulated. It includes prior heads, coefficients, calibration parameters, thresholds, agent inventory, intervention assumptions and all newly released heads. Rank thresholds are computed at inference. No automatic model promotion is enabled.

{block(json.dumps({k:v for k,v in load("model_selection").items() if k!="files"},indent=2),"json")}

## Full automated regression results

All 122 original tests and 31 additional cases passed. Additions cover Cartesian rotations and reflections, differentiable native projection, ranking, geographic splits, forbidden dates, missing observations, paired estimates, private previews, stock and withdrawal limits, re-planning, offline extraction, corruption, schema checks, prefix invariance and calendar cutoffs.

{block(regression)}

## Exact Git history

The list includes the entire local history through the report generator, in chronological commit order. Phase 5.2 begins immediately after {BASE}. The final report-only commit necessarily follows generation. Its identifier is available with git log -1 --format=%H -- reports/phase_5_2/{TITLE}.md. This avoids a self-referential commit digest.

{block(history)}
""".strip()


SUMMARY = """# FIRELINE • Phase 5.2 consolidated scientific report

**22 December 2026 · Offline research checkpoint · Development evidence only**

## Decision brief

**Retain Phase 5.1 for integration.** The new release preserves the stable models and adds reproducible research choices. The strongest gain is modest resource savings under fixed simulated conditions. A blind generalization result and real-world containment effectiveness remain unknown.

| Question | Matched evidence | Decision |
|---|---|---|
| Does the first-issue forecast improve? | Growth IoU 0.17995 → 0.17035. Fewer false alarms but 7.57 percentage points less recall. Context improves spatial ranking while overestimating area. | Keep the logistic gate and guided network. |
| Can simulation avoid more burned area without spending more? | On 79 fixed-weather starts, avoided area rises from 0.10608 to 0.11013 km² by 12 h. Mean water use falls 770 L and retardant 709 L. One strict containment versus zero. | Offer constrained for offline scenario comparisons. Keep the faster rolling default. |
| Does the site model travel? | Known-site Brier improves 0.06258 → 0.06161. Medford supplies nearly all of the net gain. Held-site modeling is weaker. | Keep relative vulnerability. Offer a separate Oregon study score only. |
| Is the checkpoint reproducible? | 153 tests passed. All 33 inference files verified. Two ranked models replayed on CPU and all 24 additional dispatch starts rerun. | Ready for controlled integration work after this checkpoint. No production changes. |

This document incorporates the assessment, literature, plan, dataset and model cards, analyses, figures, exact settings, verification, commands and regression log. The numerical tables allow review even where a Markdown reader disables embedded images. The accompanying standalone HTML renders the same evidence offline.
"""

VERDICT = """## Integration readiness and remaining work

**Ready for controlled software integration using the existing defaults.** Use the verified model bundle with matching repository code and the v1 examples. Keep the new modes explicit. Require input timestamps, units, north-up registration, applicability warnings, model identity and labels distinguishing forecasts from simulated actions. Display null ignition probability for the grid. Check planning latency before any interactive use. The research checkpoint stops here with no production integration or holdout execution.

**Scientific limits.** Repeated inspection of 2023, heterogeneous label quality, detection-conditioned sampling, missing atmospheric and suppression information, residual spatial dependence, a single training seed and simplified routing limit inference. The 2023 evidence does not validate a new deployment geography. No benchmark establishes the benefit of an actual firefighting intervention.

**Research after integration, in priority order**

1. Obtain independently dated, geographically separated perimeter histories with issue-time release records and response metadata. Quantify label disagreement by sensor and observation gap before changing capacity. Repeat training across seeds and reserve distinct calibration and evaluation years.
2. Separate conditional spatial ranking, event probability and expected area. Target the short-lead missed-growth cases and examine reliability by lead, initial size and observable front support. Test a forecast-only weather ensemble with documented delivery latency and compare against persistence.
3. Validate intervention dynamics against independent simulator families, changing weather, uncertain treatment survival, realistic road networks, operational constraints and qualified domain review. Test faster bounded previews, remaining-budget guarantees and exposure under distribution shift.
4. For ignition work, collect coverage-aware denominators, reporting histories and local covariates. Hold out entire regions and years. The existing locked 2024 protocol remains a separate decision under explicit authorization.
"""


def render():
    def passed(k):
        return {s.split(" PASSED")[0] for s in raw(R / (k + ".txt")).splitlines() if " PASSED" in s}

    before, after = passed("baseline"), passed("regression")
    assert len(before) == 122 and len(after) == 153 and before < after
    assert all(name.startswith("tests/test_phase52.py::") for name in after - before)
    panel = csv("constrained").query("panel!='update' and h==12")
    outcomes = panel.pivot(index="tile", columns="model", values="avoided")
    assert len(outcomes) == 79 and (outcomes.constrained - outcomes.both > 1e-7).sum() == 13
    assert csv("scores").query("panel=='all' and h==0").n_iou.eq(178).all()
    assert csv("progression").groupby("model").size().eq(634).all()
    sections = [
        SUMMARY,
        raw("docs/model_card_phase52.md"),
        audit(),
        raw(R / "literature.md"),
        raw(R / "plan.md"),
        raw("docs/dataset_card_phase52.md"),
        methods(),
        react(),
        contain(),
        occurrence(),
        engineering(),
        raw("docs/release_phase52.md"),
        VERDICT,
        appendix(),
    ]
    s = "\n\n".join(section.strip() for section in sections)
    refs = []
    for key in ["forecast", "leads", "dispatch", "calibration"]:
        uri = base64.b64encode((R / (key + ".png")).read_bytes()).decode("ascii")
        assert s.count("](" + key + ".png)") == 1
        s = s.replace("](" + key + ".png)", "][" + key + "]")
        refs.append("[" + key + "]: data:image/png;base64," + uri)
    s += "\n\n" + "\n".join(refs) + "\n"
    parser = markdown.Markdown(
        extensions=["tables", "toc", "fenced_code"], extension_configs={"toc": {"toc_depth": "2-2"}}
    )
    body = parser.convert(s)
    assert body.count('src="data:image/png;base64,') == 4
    page = (
        """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FIRELINE | Phase 5.2 research review</title><style>
*{box-sizing:border-box}body{background:#f4f7f7;color:#173148;margin:auto;max-width:1470px;font:16px/1.6 system-ui,sans-serif}
main{background:white;padding:2.5rem 4%;min-width:0}h1{font-size:2.4rem;line-height:1.18;letter-spacing:-.035em}
h2{margin:3.2rem 0 1rem;padding-top:.7em;border-top:2px solid #007c76;color:#13585a;line-height:1.3}
h3{margin:2.5rem 0 .5rem}p,li{max-width:88ch}li{margin-bottom:.6rem}a{color:#006b68}
nav{padding:1.5rem .7rem 2rem 1.3rem;font-size:.82rem}nav ul{list-style:none;padding:0}nav a{text-decoration:none}
nav a:hover{text-decoration:underline}nav strong{letter-spacing:.13em}img{display:block;width:100%;max-width:1050px;margin:1.5rem auto}
table{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.82rem;white-space:nowrap}
th{background:#173148;color:white;text-align:left}td,th{padding:6px 10px;border-bottom:1px solid #deeaeb}
td{white-space:normal;min-width:65px}tr:nth-child(even){background:#f2f7f7}.scroll,pre{overflow:auto;border-radius:6px;margin:1.4rem 0}
pre{font-size:12.5px;background:#112c3f;color:#e9f3f4;padding:1rem;max-height:33rem}code{overflow-wrap:anywhere}
@media(min-width:1020px){body{display:grid;grid-template-columns:236px minmax(0,1fr)}nav{position:sticky;top:0;height:100vh;overflow:auto}}
@media print{nav{display:none}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:none}table{font-size:7pt}td,th{min-width:0;padding:2px}h2,h3{break-after:avoid}tr,img{break-inside:avoid}}
</style></head><body><nav><strong>FIRELINE / 5.2</strong>"""
        + parser.toc
        + "</nav><main>"
        + body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
        + "</main></body></html>"
    )
    for ext, document in [(".md", s), (".html", page)]:
        (R / (TITLE + ext)).write_text(document, encoding="utf8", newline="\n")
        print(ext, len(document), digest(R / (TITLE + ext)))


if __name__ == "__main__":
    render()
