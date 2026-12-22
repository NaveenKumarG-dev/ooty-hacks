# FIRELINE Phase 6.1 Independent Verification

**Audit scope:** saved data and model artifacts, evaluation reproduction, crop geometry, release archive, CPU inference, and Phase 6 compatibility  
**Runtime:** Python 3.11.9 (`C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe`)  
**Verdict:** **CONDITIONAL GO for quarantined research use only; NO-GO for default replacement or a claim of Phase 6 API compatibility.**  
**Protected holdout:** no 2024 raster or evaluation data was opened.

## Executive findings

The saved-checkpoint 2023 and 2014 native-grid evaluations and the 2023 100 m evaluation reproduce exactly at the published metric precision (maximum absolute delta is 0 across the reported model/slice rows). Dataset shape/target checks pass on all 1,121 successful 2014/2019/2023 cube files, and the five 2019 spatial folds reproduce exactly with 80 incidents each and no cross-fold cube edge gap below 20 km.

These are reproducible predictive associations on outcome-selected, active-fire cubes; they do not establish unconditional landscape ignition risk or eliminate outcome-box leakage. The 2014 cohort is temporally distinct, but neither it nor its “untouched” subset is geographically independent of training. Explicit coordinate removal does not eliminate the ability of spatial models to exploit crop extent, boundary conditions, smooth feature gradients, missing-data patterns, or global spatial normalization.

The optional model archive loads and produces deterministic predictions. The learned-model example JSON does **not** satisfy the frozen Phase 6 `PreventResult` schema. The original default remains `within_grid_rank_v1`; keep it unchanged. The dilated CNN is a reasonable **experimental 100 m research candidate**, not a proven integration winner: its 100 m wildfire AUC leads narrowly, while another model leads on prescribed-fire 100 m and U-Nets lead on native 300 m. No model is uniformly best across cohorts, targets, resolutions, or transfer settings.

## 1. Dataset and split verification

| Year | Successful inventory entries | NPZs found | Missing / extra | Feature count | Shape/target invariant errors |
|---|---:|---:|---:|---:|---:|
| 2014 | 399 | 399 | 0 / 0 | 75 | 0 |
| 2019 | 400 | 400 | 0 / 0 | 75 | 0 |
| 2023 | 322 | 322 | 0 / 0 | 75 | 0 |

For each successful cube, the audit checked the feature tensor against the 75-feature metadata, matching label/mask dimensions, no post-issue burn overlapping the initial fire mask, no post-issue burn outside the final-valid mask, and agreement between the post-issue label count and inventory. The source PyroStack manifest SHA-256 is `f981915521cf9f6114248fff2f2a855d113bad9b9ea43a86e35e9570a3c2a5d8`. These are structural and target-consistency checks, not a byte-for-byte re-hash of every source raster.

The saved 2019 fold assignments match a deterministic recomputation: 80 incidents per fold, 400 total; minimum cross-fold edge-to-edge separation is 20,012.52 m, with zero cross-fold pairs below 20 km. This establishes fold assignment/separation, not independence from all forms of environmental or temporal autocorrelation.

### Prediction target and information boundary

The implemented label is post-issue observed burn among valid burnable cells in a fire-event cube, excluding the initial fire mask. It is conditional on an active fire and a cube selected/cropped using observed fire extent. It is not cell ignition probability on arbitrary landscapes and dates. The evaluation includes cells that may never have been exposed to fire during the observed event; duration, suppression, weather evolution, and the outcome-derived cube domain can all affect labels.

Weather features are selected at the first FEDS issue-time index; precipitation uses the preceding 24-hour window. The feature specification excludes explicit coordinates, `farea`, and `dist_to_t0` from model inputs. Distance to the initial fire is used in sample weighting/stratification, not as a prediction feature. The 2024 protected holdout was not evaluated or used for this audit.

## 2. Saved-checkpoint result reproduction

The frozen model checkpoints were used for 2023 and 2014; no retraining was needed for those evaluations. The clean 100 m evaluation entry point had two input-discovery defects: null `anchor` values were not consistently handled, and nested window directories were treated as flat files. The corrected entry point delegates to the dedicated 100 m evaluator, which resolves both paths. A regression test covers these cases.

All reported model/slice rows in the source evaluation summaries reproduce with maximum absolute metric delta **0.0**:

| Evaluation | Compared rows | Key reproduced results |
|---|---:|---|
| 2023 native 300 m wildfire | 28 | 166 incidents; `within_grid_rank_v1` AUC 0.5347; `unet_ext_sp` 0.6350; `unet_core_sp` 0.6198; `dilated_net_core_sp` 0.5753 |
| 2014 native 300 m wildfire | 28 | 178 incidents; baseline AUC 0.5484; `unet_core_sp` 0.6418; `unet_ext_sp` 0.6278; `dilated_net_core_sp` 0.5858 |
| 2014 “untouched” wildfire subset | 28 | 116 incidents; baseline AUC 0.5521; `unet_core_sp` 0.6487; `unet_ext_sp` 0.6315; `dilated_net_core_sp` 0.5959 |
| 2023 canonical 64×64 at 100 m | 14 | wildfire n=167; prescribed n=81; all reported metrics and paired intervals reproduce exactly |

Paired 95% confidence intervals on 2023/2014 and 100 m evaluation rows match the saved evaluation summaries, including paired incident resampling. The point estimates remain conditional on the selected incident cohort and should not be read as population-level confidence intervals over geography, years, or all possible fires.

For canonical 100 m wildfire evaluation, AUCs are `0.5909` for `dilated_net_core_sp`, `0.5825` for `unet_core_sp`, `0.5814` for `lgbm_core_sp_wf`, and `0.5238` for `within_grid_rank_v1` (167 tiles). On the prescribed cohort (81 tiles), `unet_core_sp` leads at `0.5266`, followed by dilated CNN `0.5206`, LightGBM `0.5138`, and baseline `0.4624`. These separate cohorts are not interchangeable. The native-grid 2014/2023 values must not be directly ranked against canonical 100 m values as if they were the same evaluation task.

### 2014 subset eligibility and independence

The report’s “excluding 71 Phase 5 REACT IDs” description is incomplete. The 71 are unique IDs in `expanded.csv`; the build code also unions Phase 5 extracted cube directories, yielding 80 touched IDs intersecting the 2014 inventory. Of 204 successful 2014 wildfire inventory entries, 79 are marked touched. The eligible wildfire evaluation contains 178 incidents, of which 116 are untouched and 62 touched. Thus the evaluated untouched subset is legitimately identifiable from the stored touched flag, but it does not represent every successful 2014 inventory row.

“Untouched” only describes that REACT-use filter; it does not establish geographic independence. Among the 116 eligible untouched incidents, 16 have direct footprint overlap with a successful 2019 training cube and 49 have a training-cube edge gap under 20 km. Across the 178 eligible 2014 incidents, 24 directly overlap training footprints and 78 are within 20 km. The 2023 evaluation has 23 direct overlaps among 166 eligible wildfire incidents, and 73 are within 20 km. “Fresh temporal cohort” is appropriate; “independent geography” is not.

## 3. 2019 spatial-CV results and calibration

The saved artifacts contain fold assignments and aggregate CV results, but no fold checkpoints or out-of-fold logits. Therefore, the original 2019 CV metrics cannot be re-evaluated from saved predictions alone; reproducing them requires retraining each fold. A selected-model CV reproduction script was run from source cubes. LightGBM and all five dilated-CNN folds completed, but U-Net retraining was not completed: an initial attempt reached fold 3 of 5 before interruption, and a second attempt was stopped during fold 2 to avoid an extended retraining run. The script writes its result CSV only after all configured models finish, so no final 2019 reproduction CSV or new OOF metrics were emitted. Consequently, the reported 2019 CV values below are **not independently reproduced** in this audit:

| Model | Reported within-incident wildfire AUC | Reported paired Δ vs baseline (95% CI) |
|---|---:|---:|
| `within_grid_rank_v1` | 0.5252 | — |
| `lgbm_core_sp_wf` | 0.5580 | +0.0328 [0.0038, 0.0614] |
| `dilated_net_core_sp` | 0.5918 | +0.0666 [0.0294, 0.1042] |
| `unet_core_sp` | 0.6144 | +0.0892 [0.0551, 0.1225] |
| `unet_ext_sp` | 0.6397 | +0.1145 [0.0820, 0.1467] |

The source report says `B=5,000`, while the original 2019 training code used `B=3,000` for its paired bootstrap intervals. The reproduction script is configured to emit both 3,000- and 5,000-draw intervals, but did not complete to produce those outputs. More importantly, the original code fits a global Platt calibrator using all OOF labels and reports Brier/ECE on those same labels. Those CV calibration values are therefore in-sample calibration diagnostics, not unbiased held-out calibration estimates. Monotone calibration does not change AUC, but it does affect probability metrics.

## 4. Scientific validity, leakage, and crop invariance

### Incident-center triangulation

The original report documents a real failure mode: feature centering can turn spatially constant float32 residuals and smooth RTMA gradients into a proxy for the outcome-derived cube center. Rejecting the explicit `incident_center=True` tree variants was appropriate. It does **not** demonstrate that center leakage is eliminated from the remaining spatial models. CNNs can use smooth feature gradients, feature/missingness boundaries, padding transitions, receptive fields, crop dimensions, and spatial GroupNorm statistics to infer context or geometry. Removing coordinate channels only removes direct coordinate inputs.

The implementation’s “shift invariant”/“padding-safe” wording was overstated. Replicate padding avoids an artificial zero border, but does not make predictions crop invariant. Both architectures use GroupNorm over spatial positions; the U-Net also uses pooling and interpolation. The dilated CNN is therefore not strictly translation- or crop-invariant. Its source documentation was corrected to describe the actual behavior; model behavior and weights were not changed.

### Same-cell crop and padding experiment

Thirty 2023 cubes were sampled; 25 contributed eligible cases to within-incident geometric-control scoring. For crop perturbations, the values for each geographic cell were held fixed while crop side, position, and padding changed. Feature neighborhoods were **not** recomputed, which isolates model response to changing available context/boundaries but cannot separate every legitimate contextual effect from artificial crop geometry. Crop-size/offset and padding results are in `crop_sensitivity.csv`; the figure is `crop_geometry_audit.png`.

| Model | Mean probability MAE vs full, 20-cell crop + edge pad | Reflect pad | Constant-zero pad |
|---|---:|---:|---:|
| `dilated_net_core_sp` | 0.0160 | 0.0184 | 0.0494 |
| `unet_core_sp` | 0.0199 | 0.0208 | 0.0245 |
| `unet_ext_sp` | 0.0180 | 0.0206 | 0.0255 |

For 16-cell crops and ±2-cell offsets, mean probability MAE ranged approximately 0.020–0.029 for the core U-Net and 0.020–0.025 for the dilated CNN; the U-Net core’s per-cube correlation varied as low as 0.517 for one offset. Larger crops generally reduced changes, but did not prove invariance. The very high overall crop/full correlations in the original report mostly reflect broad cross-cell ranking and are not an invariance test; the same-cell perturbation confirms measurable sensitivity.

The geometry-only negative controls were highly predictive inside the sampled incidents: bbox-center distance AUC 0.9150 and edge-distance AUC 0.9157. Full-cube model AUCs on this smaller audit sample were 0.529 (dilated core), 0.578 (core U-Net), and 0.539 (extended U-Net); constant-input controls were 0.500, 0.475, and 0.510. A within-cube spatial feature-permutation control retained AUC 0.547, 0.614, and 0.533, respectively. These are diagnostics on 25 eligible cases, not cohort-wide estimates; they show geometry is a dominant baseline and that the U-Net can retain nontrivial rank signal after feature spatial arrangement is disrupted. They do not prove that the entire learned signal is leakage.

### Other validity limits

- **Negative sampling/exposure:** unburned cells are not necessarily exposed to the fire. The full-grid task conflates susceptibility with spread opportunity, duration, suppression, and censoring. Exposure-restricted rings are useful sensitivity analyses, not a causal correction.
- **Outcome-derived crop selection:** all event cubes are selected around observed final fire extents; crop geometry and the target domain are outcome-conditioned.
- **Temporal/generalization claims:** 2014 and 2023 are different years, but footprint overlap shows geography is not independent. The unexposed / never-burned landscape distribution is absent.
- **Normalization:** saved model inference uses training-saved fill medians, means, standard deviations, and clipping thresholds. In fold CV, the reproduction code fits normalization statistics on training folds. Spatial GroupNorm then computes statistics over the input crop at inference, which itself can change with crop extent.
- **Calibration:** OOD fractions compare finite inputs to training `[p01,p99]` ranges; they are indicators, not calibrated uncertainty. Probability calibration depends on the fitting/evaluation split and is not validated for arbitrary regions or operational base rates.
- **Cross-resolution:** the 100 m task uses separate 100 m windows and target masks; native 300 m model results are a separate cohort/representation. Metric comparisons are within each task only.

## 5. Model recommendation

| Intended use | Recommendation | Qualification |
|---|---|---|
| Native 300 m research evaluation | `unet_core_sp` (core tier) | Highest reported 2023/2014 wildfire AUC among the requested core candidates; `unet_ext_sp` leads some cohorts, but requires sub-grid features not present in the 100 m input path. Neither is leakage-cleared. |
| Canonical 100 m wildfire research ranking | `dilated_net_core_sp`, provisionally | Best AUC among the listed learned models on 2023 wildfire windows (0.5909); modest advantage over LightGBM/U-Net, not a universal win. Crop/padding sensitivity remains measurable. |
| Prescribed-fire 100 m transfer | `unet_core_sp`, provisionally | Highest AUC in the separate 81-tile prescribed cohort (0.5266); weak discrimination and confidence intervals overlap other models. |
| Interpretable / simpler comparator | `lgbm_core_sp_wf` | Tabular, auditable, but no better than the dilated CNN for 100 m wildfire AUC. |
| Geographic transfer | No validated winner | LMRO and temporal summaries vary by region; small region-level sample sizes and remaining spatial overlap preclude a robust winner claim. |
| Calibration | None approved for operational probabilities | Treat output as conditional scores/ranks; `ignition_probability` is null. |
| CPU-only offline inference | `dilated_net_core_sp` among CNNs | It is compact and deterministic, but the measured CPU speed advantage over U-Net was modest and hardware/runtime dependent. The legacy deterministic baseline is faster. |

The 2023 100 m model AUC ordering alone is insufficient to recommend replacing the default. The release’s original latency comparison used one baseline call versus 10-call model medians, so it was not methodologically apples-to-apples. A common-input, warmed, ten-run reproduction on the current Intel CPU measured: baseline 8.36 ms median, LightGBM 43.50 ms, dilated CNN 34.64 ms, core U-Net 44.51 ms. These measurements differ from the original release report and should be treated as local diagnostics, not portable service-level performance.

## 6. Archive, inference, and Phase 6 compatibility

- Experimental archive: `releases/phase61_prevent_v1.zip`; SHA-256 `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d`. Embedded file checksums matched after extraction; all five model folders loaded.
- Archive-inference example: predictions matched the saved 64×64 example within `5.0e-5`; this small difference is consistent with serialized/rounded JSON output.
- Determinism: exact repeated CPU predictions confirmed for the extracted core U-Net, dilated CNN, LightGBM, and logistic model.
- Missing data: setting required input bands missing invalidated affected rows rather than returning success-shaped predictions; valid cells decreased from 227 to 114 in a synthetic extracted-archive check.
- OOD: extreme synthetic inputs increased mean OOD fraction from 0.072 to 0.198 and triggered 226 flags at the configured threshold. This confirms signal plumbing, not that the threshold is statistically calibrated.
- Extended model: `unet_ext_sp` explicitly refuses the 100 m path when required sub-grid features are unavailable.
- Phase 6 JSON compatibility: invalid against `integration/phase6/contracts/PreventResult.json` with five schema errors: model ID const mismatch, three required legacy properties absent, and learned-only properties rejected. The opt-in learned JSON format is not backward-compatible with the frozen contract without an explicitly versioned schema/consumer.
- The Phase 6 default remains `within_grid_rank_v1`; frozen Phase 6 and Phase 5.2 release hashes match the existing verification record. No frontend or backend files were modified.

The regression suite passes **205 tests** under the specified Python 3.11 environment (204 existing tests plus the new path-resolution regression). The existing Phase 6 baseline test continues to assert default selection and legacy output semantics.

## 7. Corrections and deliverables

Verified correction: the clean evaluator’s 100 m path now uses the dedicated evaluator’s null-anchor and nested-window resolution. The new focused regression test covers both. The spatial-network module documentation no longer implies padding guarantees crop invariance or strict translation equivariance. The package benchmark now warms and measures the frozen baseline over the same ten-run methodology as learned models; the existing frozen release archive itself was not rebuilt or changed.

Reproduction artifacts, crop outputs, geometry controls, archive checks, and latency measurements are saved beside this report. Source research artifacts and frozen releases were preserved. The 2024 holdout was not opened.

## Final verdict

**CONDITIONAL GO — research-only, opt-in and explicitly versioned experimentation.** Keep all learned PREVENT variants quarantined from default/operational selection. The outcome-conditioned sample design, severe geometry-only association, residual crop sensitivity, in-sample OOF calibration metrics, incomplete 2019 CV retraining, and Phase 6 contract mismatch prevent an unconditional scientific or integration GO. `dilated_net_core_sp` is a provisional canonical 100 m wildfire research candidate, not an authorized or scientifically cleared replacement.

Before any operational integration: (1) establish a prediction cohort and negative-control design that does not select domains from final outcomes; (2) evaluate on geographically blocked, untouched data with preregistered model selection and strict spatially independent calibration; (3) quantify crop/context sensitivity with recomputed feature neighborhoods and controlled geometries; (4) finish and archive reproducible 2019 OOF artifacts; and (5) introduce and test a versioned API contract and consumer path. The protected 2024 holdout remains reserved for its separately authorized evaluation.
