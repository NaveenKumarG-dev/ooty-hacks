# Phase 10.2.1 — Calibrated Ignition Probability Feasibility Assessment

**Status:** Scientific feasibility evaluation (zero fabrication, zero unvalidated probabilities emitted).

---

## 1. Fundamental Scientific Distinction: What Can vs. Cannot Be Predicted

| Target Quantity | Exact Definition | Available Ground Truth in India? | Supported Spatial & Temporal Resolution | Scientifically Valid? |
|---|---|---|---|---|
| **True Unconditional Cell Ignition Probability** $P(I_{\text{all}}=1 \mid X)$ | Probability *any* fire starts (even tiny/early-suppressed/cloud-masked) inside a 100 m cell in 24 h | **NO** (satellite sensors miss small/short/cloud-masked fires; India has no open nationwide 100 m fire-start registry with complete no-fire logs) | None (unsupported) | **NO — DO NOT CLAIM** |
| **Satellite-Observed Fire Initiation Proxy** $P(I_{\text{det},H}=1 \mid X)$ *(Pyro Guard Stage 1B v2.2 target)* | Probability a VIIRS 375 m / MODIS 1 km active-fire cluster initiates within `[t0, t0+H]` (`H ∈ {24,48,72,96} h`) under clear-sky/observable conditions | **YES** (NASA FIRMS VIIRS S-NPP C2 + MODIS C6.1 archive 2021–2026 in `D:\Pyro Gaurd`, `396,864` clusters) | **`~1 km`–`~5 km` grid** over **`24–96 h`** window *(NOT `100 m` / `10 min`!)* | **YES — nationally** *(with explicit observation & prevalence caveats)* |
| **100 m Cell-Level Ignition Probability** | Probability ignition starts inside a specific `100 × 100 m` pixel | **NO** (VIIRS native footprint is `375 m`; weather is `~9–11 km`; human ignition pressure requires sub-100 m road/trail/village layers) | Unsupported | **NO — DO NOT DISAGGREGATE** |
| **Condition-Based Fire Danger Index** (`FWI`, `FFMC`, `ISI`, `DMC`, `DC`, `BUI`) | Physical potential for ignition receptivity & spread given ignition (NOT a probability!) | Computed directly from Open-Meteo `archive-api` + `previous-runs` + `forecast` | **`~9–11 km` daily peak** *(or terrain-adjusted)* | **YES — globally & India** |
| **Post-Issue Conditional Burn Probability** *(Phase 6.1 CONUS)* | $P(\text{cell burns} \mid \text{active fire cube exists})$ | CONUS PyroStack 300 m only (outcome-cropped!) | `300 m` active-fire event cubes | **NO for PREVENT India** *(conflates spread with ignition)* |

---

## 2. Why Current `d:\ooty-hacks` Reports `ignition_probability = null`
- In Phase 3 (`d:\ooty-hacks`), Alberta's wildfire registry returned HTTP `403`, and PyroStack/BurnMD contain discovery-biased active-fire cubes without background non-fire weather days. Keeping `ignition_probability = null` in `within_grid_rank_v1` was **scientifically right** given only `d:\ooty-hacks`'s CONUS datasets.

---

## 3. Can Genuine Calibrated Ignition Probability Be Restored?

**YES — at the `~1 km`–`~5 km` / `24–96 h` *satellite-observed initiation proxy* level (NOT at `100 m` true ignition level!)**, subject to **four mandatory prerequisites**:

1. **Hackathon Rules Verification (BLOCKER):** Confirm whether reusing `D:\Pyro Gaurd`'s pre-existing `2021–2026` FIRMS-derived dataset / Stage 1B v2.2 model (`2026-12-14–18`) is permitted under official Ooty Hacks 2026 rules, **or** rebuild freshly from public NASA FIRMS + Open-Meteo archives during the hackathon.
2. **Causal FIRMS History Pipeline (`21` of `58` Stage 1B v2.2 features):** Stage 1B v2.2 cannot run faithfully without point-in-time `≥14 d` lagged `ag/ind/pwf` counts/distances within 25 km (`wildfire_events.parquet` + `classified_observations.parquet`, `~170 MB`), **plus** note the whole-archive classifier timestamp caveat.
3. **Fixing the Nilgiris / Southern India Ignition Blind Spot:**
   - Verified in `ORIGINAL_MODEL_REPRODUCIBILITY.md`: on `nilgiris_fresh_locked_v22` (`280` rows, `120` fires), **Stage 1B v2.2 scored `BSS = −0.3047` and `AUC = 0.6701` — decisively *worse* than `FWI-72h` alone (`AUC = 0.8272`)!**
   - Root cause: Stage 1B v2.2 lacks **roads/footpaths**, **settlement/population density** (e.g., Kontur 2026 H3 / HOTOSM already cached in `D:\Pyro Gaurd\dataset\cache\exposure_v2_1\`!), **WUI interface**, and **lightning climatology**. Thus deploying Stage 1B v2.2 *as-is* on Mudumalai/Ooty would restore an ignition number that is **poorly calibrated precisely on the default demo region!**
4. **Honest Resolution & Observation Disclosure:**
   - Display probability explicitly as **`P(satellite-detected fire initiation, 24–96 h, ~1 km scale)`** — never claim `100 m` true ignition probability.
   - Propagate `UNKNOWN / abstain=True` whenever cloud/smoke obscures observability, core weather is missing, or the `365 d` fire-history window is incomplete.
   - **Never silently disaggregate** a `~1 km`–`~10 km` probability into fake crisp `100 m` hotspots without real `100 m` ignition covariates!

---

## 4. Scientific Approach for Combining Condition Severity & Ignition Likelihood

**DO NOT add arbitrary percentiles** and **DO NOT multiply a `0–100` hazard score by an uncalibrated probability without recalibration.** Use **strict, double-counting-free decomposition**:

1. **Exact Probabilistic Chain Rule (when calibrated Stage 1A + Stage 1B are both valid):**
   $$P(\text{sustained fire}, I_{\text{det},H}=1 \mid X) = \underbrace{P_{\text{1B}}(I_{\text{det},H}=1 \mid X)}_{\text{marginal initiation prob (24–96 h)}} \times \underbrace{P_{\text{1A}}(S=1 \mid I_{\text{det}}=1, X)}_{\text{conditional sustainment prob (ungated!)}}$$
   - Keep **physical extinction gate** (`comb · sigmoid(dfmc/mx) · exp(-rain)`) strictly on the `0–100` **display susceptibility score** (or apply post-multiplication logistic recalibration checked on held-out Case-Cohort/Uniform splits!).
   - Keep **separate non-weather `ignition_pressure_subscore`** (0–100) so weather dryness is **never double-counted** in the **2×2 diagnostic regime matrix**:
     - `HIGH_CONDITION / LOW_IGNITION` → *Elevated Readiness / Awareness* (NOT an emergency alarm!)
     - `LOW_CONDITION / HIGH_IGNITION` → *Transient / Agricultural Monitoring* (likely self-extinguishing)
     - `HIGH_CONDITION / HIGH_IGNITION` → *Operational Alert / Priority Watch*
     - `LOW_CONDITION / LOW_IGNITION` → *Baseline Monitoring*
     - `UNKNOWN` → *Insufficient Data / Abstain* (never mapped to `LOW`!)
2. **When Ignition Model Is Unavailable or Uncalibrated for a Region (e.g., `null` or Nilgiris today):**
   - Report **Condition Severity** (absolute `CFFDRS/FWI` EFFIS tier + local fuel/slope/NDMI modifier) **standalone**, with `ignition_probability: null` and `combined_risk: "condition_only"` — **never fabricate or substitute `0.5` or FWI/100 as a probability!**
