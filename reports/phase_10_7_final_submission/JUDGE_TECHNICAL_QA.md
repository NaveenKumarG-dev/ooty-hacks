# FIRELINE — Judge Technical Q&A & Defense Guide

Concise, evidence-backed answers grounded strictly in implemented code and verified reports. Weaknesses are answered directly rather than concealed.

---

### 1. Why is FIRELINE needed?
Wildfire management is fragmented across separate risk maps, satellite viewers, spread simulators, and ad-hoc dispatch spreadsheets. FIRELINE integrates all four stages — environmental risk (`PREVENT`), satellite detection & spread forecasting (`REACT`), counterfactual multi-agent response (`CONTAIN`), and degraded-sensor reasoning (`BLACKOUT`) — under strict causal guards and explicit uncertainty reporting.

### 2. Why was Sentinel-2 selected instead of MODIS/VIIRS?
Sentinel-2 provides `20 m` SWIR (`B11`, `B12`) and `10 m` RGB imagery (`400 m²` per 20 m pixel), resolving small emerging fire fronts far better than `375 m` VIIRS or `1 km` MODIS active-fire pixels. **Trade-off:** Sentinel-2's ~5-day revisit makes it unsuitable for continuous real-time alerting.

### 3. Why SegFormer (`nvidia/mit-b0`) instead of a heavy ViT or CNN?
It balances multi-scale spectral context with a tiny footprint (`3,721,782` parameters, `14.98 MB` checkpoint) enabling sub-second CPU inference (`~72–389 ms`) with no GPU required during demos. Our `highres_skip_v2` branch adds pointwise `1×1` SWIR-difference features (`B12−B11`, `B12−B8A`, local contrast) specifically to reduce blurring on small fires.

### 4. What are all model sizes and computational requirements?
- `SegFormerWildfire` v1.1: `14.98 MB`, `3,721,782` params (`~108 ms` CPU on Kelly Fire).
- `guided_net` (`phase3_v1`): `288.6 KB`, `69,613` params (`~229 ms` median full 48 h suite incl. all 3 physics engines on CPU).
- `logistic` gate (`phase3_v1`): `521 bytes`, `24` params (`<1 ms`).
- `F_full_uncertainty` (`BLACKOUT`): lightweight statistical/Bayesian estimator (`~0.9–1.4 s` per checkpoint, `M=256`).
No GPU is required for inference or live demonstration.

### 5. How do you handle Sentinel-2 revisit limitations?
We do **not** claim continuous monitoring. Satellite detection provides snapshot active-fire seeds whenever clear imagery arrives (`acq_date <= target_date`), and REACT bridges forward using causal weather persistence and spread modeling. In continuous-monitoring deployments, Sentinel-2 would need pairing with higher-cadence geostationary/VIIRS/aerial sensors.

### 6. How are clouds and smoke handled?
Using Sentinel-2's native `SCL` (Scene Classification Layer) mask to exclude clouds, cloud shadows, snow, and NoData. If observable coverage falls below threshold, detection returns **`insufficient_usable_imagery`** with zero markings — e.g., Kelly Fire **`2023-08-18`** (`100%` local SCL cloud, `0%` observable) is cleanly rejected. **Limit:** thin smoke can still obscure active flames, and `no_fire_detected` is never proof that no wildfire exists.

### 7. Why distinguish active-fire detection from cumulative burned area?
SWIR active-fire segmentation captures **currently hot/flaming pixels**, not cooled interior burn scars. We label every satellite handover `active_fire_lower_bound_proxy`. On Day 0 Kelly Fire (`2023-08-15`), active fire (`34 px / 1.36 ha`) closely matches early cumulative spread; by Day 15 (`2023-08-30`), large cooled scars are invisible to active-fire detectors.

### 8. Physics-based vs. machine-learning forecasting — why a hybrid?
Pure physics (`aniso`, `roth`) enforces physical directionality and works without training data, but predicts growth on nearly every stationary incident (`93.8%` false-growth rate on 2023 WF). Pure ML can overfit terrain biases or lose physical plausibility. Our **`logistic + guided_net`** hybrid uses a 24-param growth gate to suppress false alarms (`-39.3 pp` vs `aniso`) and learns a residual U-Net correction on top of an explicit physics `prior_logit`, retaining physical priors while improving probabilistic ranking (2014 `D20` AP `0.494` vs `0.328`).

### 9. Why did you gate models by geography (`validated_conus_fbfm40`)?
`logistic+guided_net` was trained on US PyroStack scenes with LANDFIRE `FBFM40` fuels. Running it silently over provisional `ESA WorldCover 10 m → FBFM40` crosswalks in India would produce unvalidated outputs disguised as ML confidence. Our compatibility gate **blocks** the hybrid model outside CONUS and allows only explicitly acknowledged physics engines.

### 10. How was training and validation separation enforced?
- `SegFormerWildfire` v1.1: 16 train / 5 val / 5 locked-test Aug 2020 global scenes with zero scene/event/MD5 overlap.
- `phase3_v1`: 3-fold spatially grouped CV on **2019** (`174` WF incidents) for selection/calibration; **2023** (`178` WF) as dev validation; **2014 `D20`** (`53` WF, `≥ 20.49 km` verified edge-to-edge gap) as strict independent evaluation; **2024** holdout strictly locked and untouched.
- `BLACKOUT`: `CAL01` uses leave-one-checkpoint-out (`LOCO`); `BLIND01`/`BLIND02` labels remain completely hidden.

### 11. How do you prevent future-data leakage?
STAC queries enforce `acquisition_date <= target_date`. Spread forecasts default to `issue_persistence` (`t0` weather only). `ho-*`/`sho-*` handovers strip future ground truth (`future_gt_included = false`). BLACKOUT enforces `available_step <= cutoff_step` (verified via perturbation tests at `atol = 1e-12`).

### 12. *[Challenging]* Why does `PREVENT` return `ignition_probability = null`?
Because fire archives (`PyroStack`, `BurnMD`) only record detected fires — they lack the true non-fire denominator. Worse, PyroStack's outcome-derived cropping causes a trivial geometric negative control (`ctrl_dist_to_center`) to score **`0.926` AUC**, far higher than `within_grid_rank_v1` (`0.544–0.569`). Reporting a "calibrated ignition probability" would be scientifically dishonest.

### 13. *[Challenging]* Why didn't your Phase 5.2 deep-learning models replace `phase3_v1`?
Because on matched 2023 dev validation, none met our pre-registered acceptance rule (`native_rank` dropped Growth IoU `0.17995 → 0.17035`; `context_rank` overestimated area). Scientific discipline means retaining the simpler, better-behaved frozen model (`phase3_v1`) rather than promoting newer complexity without a clear win.

### 14. *[Challenging]* Is Kelly Fire an unbiased validation test?
**No.** We disclose openly that while the detection model (Aug 2020) never saw Kelly Fire, the spread model (`phase3_v1`) classifies Kelly Fire inside its `val_2023_wildfire` development validation split, and we chose Day 0 (`2023-08-15`) after screening 6 dates for cloud-free imagery (`2023-08-18` was `100%` clouded). It is a **curated demonstration replay**, whereas **2014 `D20`** is our strict independent spread benchmark.

### 15. How is forecast uncertainty quantified?
- **REACT:** Per-cell binary Shannon entropy (bits, `[0, 1]`) capturing conditional pixel ambiguity (explicitly excludes parameter, forcing, and detection uncertainty).
- **BLACKOUT:** `M=256` paired stochastic trajectory ensemble producing both ensemble standard deviation (`uncertainty_new6_std`) and Shannon entropy (`entropy_new6`), plus explicit `Unobserved / stale` masks.

### 16. How do autonomous agents behave and optimize?
Five canonical types (`hand_crew`, `dozer`, `engine`, `helicopter`, `air_tanker`) follow a strict lifecycle FSM (`IDLE → DISPATCHED → EN_ROUTE → WORKING → RETURNING → REFILLING → COOLDOWN`). Ground units use slope-penalized off-road navigation respecting slope limits (`42° / 25° / 20°`); aerial units fly directly. Rolling-horizon optimization assigns agents to highest-threat active front targets respecting capacities, doses, and cooldowns.

### 17. *[Challenging]* Does CONTAIN prove real-world firefighting effectiveness?
**No.** CONTAIN is a matched **counterfactual research simulation** using synthetic unit parameters, constant `t0` weather persistence, and no real-world road vector layer. In Phase 8.1 (`n=24` 2014 `D20` starts, 12 h), strict confirmed containment was **`0 / 24`**, and AI dispatch (`both`) was statistically indistinguishable from `physics_only` (`Δ = −0.009 km² [-0.024, +0.004]`). On Kelly Fire `t0`, `+0.13 km²` (`56.5%`) is explicitly flagged **`NOT declared contained`**.

### 18. How are BLACKOUT sensor reliability and Bayesian assimilation handled?
`F_full_uncertainty` applies QC unit checks, duplicate/conflict detection, delayed-packet replay once `available_step <= cutoff_step`, and `CAL01` LOCO empirical confusion weights per source (`DRONE_A`, `DRONE_B`, `SAT_A`, `GROUND_A`) inside an age-structured Bayesian filter (`burn_duration=5`, `rate_scale=0.50`, `obs_weight=1.80`, `max_step_llr=4.0`). Every ablation strictly worsened all 4 metrics on `CAL01`.

### 19. *[Challenging]* What happens when BLACKOUT was tested without `CAL01` calibration?
In Phase 9.2 we built `regime_adaptive` with **zero BLACKOUT fitting** (`B6E56D88...`). It excelled on 5 untouched synthetic validation scenarios (`AUC 0.9317 → 0.9455`, `Brier -14.4%`, `LL -42.3%`), yet scored lower on `CAL01` (`AUC 0.6869`, `Brier 0.0907`) than `CAL01`-calibrated `F_full_uncertainty` (`AUC 0.9199`, `Brier 0.0512`). Both artifacts are preserved separately under strict release-profile isolation so judges can inspect the exact trade-off.

### 20. Can you claim accuracy on `BLIND01` or `BLIND02`?
**No.** Official ground-truth labels for `BLIND01` and `BLIND02` are hidden. The UI intentionally suppresses `CAL01` metrics on blind views.

### 21. *[Challenging]* Was `SegFormerWildfire` v1.1 trained before the hackathon?
**Yes — transparently disclosed.** The project author (`NaveenKumarG-dev`) trained `SegFormerWildfire` v1.1 on `2026-12-18` in a separate repository (`D:\Pyro Gaurd`) on August 2020 global Sentinel-2 scenes, prior to this repository's `2026-12-21` initial commit. Weights were extracted unmodified with exact SHA-256 pinning and full commit history cited. No timestamps or Git history were altered. Please refer to [`SUBMISSION_COMPLIANCE_CHECKLIST.md`](SUBMISSION_COMPLIANCE_CHECKLIST.md) for rule review.

### 22. How does offline operation work and what breaks without Wi-Fi?
All inference (SegFormer, `phase3_v1`, physics engines, CONTAIN, BLACKOUT) runs locally on CPU over cached raw inputs (`OFFLINE_REHEARSAL_OK`, `114` blocked external requests, `0` page errors). **What needs internet:** external Esri/OSM map tiles (mitigated by our built-in **`Grid`** basemap) and fetching **new uncached** Sentinel-2 scenes or Open-Meteo regions.

### 23. How scalable is FIRELINE and what are key real-world deployment gaps?
Current single-tile interactive inference runs in `<0.4–1.4 s` on CPU, making it fast for localized `6.4×6.4 km` incidents. Scaling to continental operations would require: (a) distributed worker queues + persistent database storage (replacing in-memory handover stores), (b) dynamic forecast wind updates rather than `t0` persistence, (c) real road vectors & suppression-efficacy calibration, (d) L1C/L2A harmonized active-fire retraining plus local regional (e.g., Indian) pixel-level ground truth, and (e) high-cadence geostationary/drone fusion between Sentinel-2 overpasses.

### 24. *[Challenging]* Why does `SegFormerWildfire` struggle on L2A scenes and 1-px fires?
The source repo trained on mixed un-tagged L1C/L2A global scenes, creating bright-surface false-positive sensitivity (`test L2A-like IoU = 0.2605`, `precision = 0.2900`), and single-pixel (`400 m²`) active fires have `18.6%` validation recall. We surface this honestly via watchlist bands `[0.30, 0.60)`, zero-dilation masks, and explicit model cards.

### 25. *[Challenging]* Why are `CAL01` and `BLIND01` forecast errors highest after step 42 / step 26?
Abrupt **unobserved wind shifts** (`CAL01` step 23: `40.2°`; `BLIND01` step 26: `87.4°`). Because causal persistence cannot foresee a wind shift before weather packets report it, longer-horizon predictions (`+60 min`) naturally exhibit higher log loss during rapid regime shifts.

### 26. What are the highest-value future research directions?
1. Harmonized multi-sensor active-fire fusion (Sentinel-2 + VIIRS + GOES/INSAT + UAV).
2. Dynamic NWP wind forcing inside interactive REACT and CONTAIN.
3. Real road-network routing & agency-calibrated suppression effectiveness.
4. Indian/regional ground-truth collection for both CFFDRS thresholds and active-fire segmentation.
5. Persistent database storage (PostGIS) and distributed task queuing.
