# Phase 10.2.1 — Proposed Scientifically Defensible PREVENT Architecture

**Status:** **PROPOSAL ONLY** — Do NOT implement or replace production `within_grid_rank_v1` until this audit is reviewed and hackathon rules on pre-existing `D:\Pyro Gaurd` assets are confirmed.

---

## 1. Design Philosophy: Separate Absolute Condition, Local Modifier & Calibrated Ignition

Every defect found in Phase 10.2.1 stems from collapsing **unrelated physical concepts** into **one within-grid percentile**:
- `within_grid_rank_v1` conflates coarse ~10 km weather, local 30 m slope, unvalidated fuel codes, and crop geometry into `[20/20/20/20/20]` quintiles.
- Meanwhile, **CFFDRS/FWI** provides **exact, absolute, crop-invariant fire-weather danger** globally (verified `AUC = 0.8272` even on fresh Nilgiris!).
- And **PREVENT v2.2** provides **calibrated pan-India `~1 km` probability models** — *provided* schema, rules, cross-version serialization, and Nilgiris Stage 1B calibration gaps are addressed cleanly.

---

## 2. Recommended Target Architecture: **`PREVENT v3 — Modular Hybrid Multi-Scale Engine`**

```mermaid
flowchart TD
    BBOX["User WGS84 BBOX (64x64 @ ~100 m UTM)"] --> STATIC["10–30 m Static & Optical Layers<br/>Copernicus DEM GLO-30 + ESA WorldCover 10 m<br/>+ Sentinel-2 L2A (NDVI, NDMI, age mask)"]
    BBOX --> WX["~9–25 km Fire-Weather History & Forecast<br/>Open-Meteo ERA5 (120d) + prev-runs gap (5d)<br/>+ 96h single-cycle GFS (Tmax, RHmin, ws, rain)"]
    BBOX --> HIST["Optional Causal Ignition Pressure Layers<br/>FIRMS (>=14d lag) + Kontur Pop / HOTOSM Roads<br/>(gated by rules & completeness)"]

    WX --> CFFDRS["Tier 1: Absolute Fire-Weather Danger<br/>Van Wagner (1987) CFFDRS: FFMC, DMC, DC, ISI, BUI, FWI<br/>+ Tetens VPD + optional KBDI (zero training, zero pickle!)<br/>Fixed EFFIS / GWIS Thresholds (crop-invariant!)"]
    STATIC --> MOD["Tier 2: Physical 100 m Landscape Modifier<br/>Non-burnable masks (urban/water/bare/snow)<br/>+ Terrain Slope Factor + S2 NDMI/NDVI Dryness<br/>+ Provisional Fuel Group (clearly labeled)"]
    CFFDRS & MOD --> COND["Absolute Environmental Condition Map<br/>LOW / MODERATE / HIGH / VERY HIGH / EXTREME<br/>(0% Extreme on soaked monsoon!)"]

    HIST & WX & STATIC --> S1B["Tier 3 (Optional / Gated): Calibrated Ignition Head<br/>P(I_det, 24–96h | X) at ~1–5 km native scale<br/>Road/Pop/FWI + Causal FIRMS (retrained or v2.2 native-export)<br/>UNKNOWN / unavailable if uncalibrated for region (e.g. Nilgiris)"]

    COND & S1B --> COMB["Tier 4: Honest Combined Assessment<br/>If S1B valid: Chain Rule P(S, I_det | X) + 2x2 Regime<br/>If S1B unavailable: Condition-Only Mode + ignition=null<br/>+ Explicit Data Quality / Resolution / Provenance Badges"]
```

### Three Clean Implementation Options Compared

| Option | Core Approach | Solves 20% Quintiles? | Restores Ignition Prob? | Rules Risk (`Pyro Gaurd`) | Effort | Scientific Defensibility |
|---|---|---|---|---|---|---|
| **Option A — Minimal Physics Upgrade** *(Fastest, Zero Pre-Existing Weights!)* | Replace `within_grid_rank_v1` display bands with **120-day spun-up CFFDRS (`FWI/FFMC/DMC/DC/ISI/BUI`)** + `VPD` + **EFFIS fixed thresholds** + **100 m non-burnable/slope/S2-NDMI physical modifier**. Keep `ignition_probability = null` until Tier 3 is trained/cleared. | **YES (100% crop-invariant!)** | **No** *(remains honestly `null`)* | **ZERO** *(Van Wagner 1987 is public literature; live Open-Meteo API)* | **Low (1–2 days)** | **VERY HIGH** *(zero leakage, zero overfitting, FSI-aligned, works globally!)* |
| **Option B — Option A + Direct Reuse of Frozen v2.2 Bundles** *(Conditional)* | Add `Option A` Tier 1–2 + integrate `D:\Pyro Gaurd` Stage 1A/1B v2.2 re-exported as native `.txt`/`.ubj` + JSON calibrators + bundled FIRMS archive (`170 MB`) + WorldCover→IGBP bridge. | **YES** | **Partial** *(strong nationally, **FAILS Nilgiris `BSS=−0.305`!**)* | **HIGH — requires organizer permission** | **Medium (3–5 days)** | **MEDIUM** *(Nilgiris default demo fails; IGBP schema mismatch)* |
| **Option C — Option A + Freshly Trained WorldCover-Native Stage 1B v3** *(Strongest Long-Term!)* | Keep `Option A` Tier 1–2 + train a **clean, native WorldCover + Kontur/HOTOSM roads/pop + CFFDRS/FWI + Sentinel-2 NDMI** ignition model (in `py3.11`, zero pickle skew, fixing Nilgiris!) using public NASA FIRMS + Open-Meteo + Track A/B matched CV. | **YES** | **YES** *(calibrated `~1–5 km`, `24–96 h`, validated on Nilgiris!)* | **ZERO** *(freshly trained during hackathon on public data if needed)* | **High (5–10 days)** | **HIGHEST** *(resolves Nilgiris blind spot, schema mismatch, & rules risk)* |

---

## 3. Recommended Staged Path Forward

1. **Immediate Next Phase (Phase 10.2.2 — `Option A`, 1–2 days):**
   - Implement clean, public-literature **Van Wagner (1987) CFFDRS** (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`) + **Tetens VPD** + **120-day Open-Meteo ERA5 + `previous-runs` + 96 h GFS** daily peak pipeline (batched HTTP + daily weather-tile caching, **NO** `Pyro Gaurd` pre-trained weights copied!).
   - Replace percentile quintiles in the **primary** classification with **fixed, crop-invariant EFFIS/GWIS FWI danger classes** + **100 m non-burnable mask & explicit absolute terrain/NDMI modifier**. (Keep `within_grid_rank_v1` accessible as a secondary *"Legacy Relative Rank"* toggle for backward compatibility and regression!)
   - Add **explicit Weather-Noise Gate** (never amplify `<0.5 °C` / `<0.5 m/s` IDW gradients) and **optional KBDI** once 5-year MAP climatology is cached.
   - Verify **Monsoon = 0% Extreme**, **Mudumalai ≠ Ooty**, and **crop-shift `Δ = 0.0`**.
2. **Parallel Governance Gate:** Confirm official **Ooty Hacks 2026 rules** on pre-existing code, models (`D:\Pyro Gaurd`), and datasets before considering `Option B` or reusing `wildfire_events.parquet` / `exposure_v2_1/`.
3. **Subsequent Phase (Phase 10.3 — `Option C` or cleared `Option B`):**
   - Restore calibrated **satellite-detected fire initiation probability** (`~1–5 km`, `24–96 h`) incorporating **FWI + road/settlement/WUI density + S2 NDMI + causal FIRMS history**, explicitly calibrated and stress-tested on **both** Pan-India (`CC26`, `U26`, `test_spatiotemporal_locked`) **and** **Nilgiris / Mudumalai** (`BSS > 0` required before enabling on Nilgiris!).
   - Enforce exact 4-term Murphy decomposition (`BS = REL − RES + UNC + WBV`), native `.txt`/`.ubj` + JSON persistence, and honest `UNKNOWN` abstention.

---

## 4. Effort Estimate Summary

| Milestone | Scope | Estimated Effort | Training Required? |
|---|---|---:|---|
| **M1: Option A (`CFFDRS/FWI` + fixed bands + UI badges)** | Weather history/forecast adapter, CFFDRS math + Van Wagner 1985 tests, 100 m non-burnable/slope/NDMI modifier, offline cache update | **1–2 days** | **No** (physics-only) |
| **M2: Option B (reuse v2.2 artifacts, if cleared)** | Native booster export (`.txt`/`.ubj`), WorldCover↔IGBP adapter, FIRMS archive wiring, `UNKNOWN` gates, regression harness | **3–5 days** | No (reuse + optional Nilgiris cal) |
| **M3: Option C (WorldCover-native Stage 1B w/ roads/pop)** | Feature build (Kontur/HOTOSM + WorldCover + FWI + S2 NDMI + FIRMS), blocked CV, calibration, Track A+B validation | **5–10 days** | **Yes** (justifies fixing Nilgiris `BSS = −0.305` & IGBP shift) |

### Explicit Answer: Is Additional Training Genuinely Necessary?
- **For restoring absolute, crop-invariant Environmental Condition Severity:** **NO** — physics-based `CFFDRS/FWI` (+ `KBDI`, `VPD`, slope, non-burnable masks, `NDMI`) requires **zero training**.
- **For restoring reliable Pan-India + Nilgiris Calibrated Ignition Probability:** **YES** — because existing Stage 1B v2.2 **fails on Nilgiris (`BSS = −0.305`, losing to `FWI-72h` by `0.157` AUC)**, omits roads/settlements/lightning, and expects MODIS IGBP + `170 MB` whole-archive-classified FIRMS history.
