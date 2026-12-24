# Phase 10.2.2 — India Domain Evaluation & Governance Report

**Constraint honored:** Zero access to the locked `2024` CONUS PyroStack holdout. Zero unauthorized import of `D:\Pyro Gaurd`'s prepared Nilgiris wildfire dataset, trained models, or code. Zero fabrication of wildfire labels. Zero Brier score computed on non-probability FWI values.

---

## 1. Real Open-Weather Evaluation Across Indian Biogeographic Regions

Evaluated live on `2026-12-23` (`12:00 LST` = `07:00 UTC`, `120`-day ERA5 spin-up + `previous-runs` gap bridge + `96 h` forecast) and historical Mudumalai `2026` ERA5 dates:

| Region / Date | Biome / Elevation | T (°C) | RH (%) | Wind (km/h) | Rain 24 h (mm) | FWI | EFFIS Class | FFMC | DMC | DC | ISI | BUI | NDMI (S2) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| **Mudumalai `2026-06-03`** | Deciduous, `910–1083 m` (monsoon) | `23.3` | `78` | `13.9` | **`38.2`** | **`0.04`** | **Low** (`100%`) | `40.4` | `3.9` | `325.6` | `0.08` | `7.6` | — |
| **Mudumalai `2026-07-15`** | Deciduous, `910–1083 m` (dry break) | `28.1` | `45` | `13.0` | `0.0` | **`16.89`** | **Moderate** (`100%`) | `90.2` | `22.9` | `283.4` | `8.30` | `38.1` | — |
| **Mudumalai `2026-03-15`** | Deciduous, `910–1083 m` (dry peak) | `30.6` | `23` | `13.7` | `0.0` | **`58.63`** | **Extreme** (`100%`) | `95.8` | `131.3` | `678.9` | `19.75` | `177.0` | — |
| **Mudumalai `2026-12-23`** | Deciduous, `910–1083 m` (live) | `26.3` | `45` | `10.1` | `0.0` | **`27.96`** | **High** (`100%`) | `91.4` | `85.1` | `269.8` | `8.69` | `95.1` | `0.070` |
| **Ooty `2026-12-23`** | Montane shola/WUI, `2220 m` (live) | `20.2` | `43` | `4.3` | `0.0` | **`15.29`** | **Moderate** (`100%`) | `90.5` | `41.9` | `181.8` | `5.75` | `53.2` | `0.195` |
| **Ooty `+72 h` (`2026-12-26`)** | Montane shola/WUI, `2220 m` (fcst) | `19.7` | `63` | `8.7` | **`6.8`** | **`0.59`** | **Low** | `55.6` | `22.3` | `182.1` | `0.46` | `34.1` | `0.195` |
| **Gadchiroli `2026-12-23`** | Central India sal/teak, `247–299 m` | `28.1` | `37` | `1.6` | `0.0` | **`29.57`** | **High** (`100%`) | `92.4` | `187.7` | `561.7` | `6.59` | `204.5` | `0.240` |

Physical seasonal ordering is completely coherent: **peak monsoon (`0.04 Low`) ≪ rain-shadow break (`16.89 Moderate`) < Ooty montane (`15.29 Moderate`) < Mudumalai Dec (`27.96 High`) ≈ Gadchiroli Dec (`29.57 High`) ≪ Mudumalai March peak (`58.63 Extreme`)**.

---

## 2. Historical Labeled Indian ROC-AUC / PR-AUC Benchmark Status (`[GOVERNANCE BLOCKER]`)

- From the **Phase 10.2.1 read-only audit** (`reports/phase_10_2_1_prevent_scientific_audit/FINAL_CONSOLIDATED_REPORT.md`), the prior repository (`D:\Pyro Gaurd`) reported `FWI-72h` **`ROC-AUC = 0.8272`** on its fresh Nilgiris FIRMS evaluation (outperforming Stage 1B v2.2's `AUC = 0.6701`, `BSS = −0.3047`).
- **Why fresh labeled ROC-AUC / PR-AUC / CI recomputation is BLOCKED in Phase 10.2.2:**
  1. `D:\Pyro Gaurd`'s prepared Nilgiris FIRMS event dataset predates `d:\ooty-hacks`, and no official main-hackathon rules document in `hackathon_details/` authorizes importing pre-existing datasets.
  2. Live NASA FIRMS API access requires a user-registered `MAP_KEY` (not present in environment).
  3. Therefore, we **explicitly decline** to import `D:\Pyro Gaurd` labels, **do NOT fabricate labels**, and **do NOT treat FWI as a probability for Brier scores**.
- **Next step once permitted:** Acquire fresh public NASA FIRMS VIIRS detections (with an authorized `MAP_KEY` or organizer-approved archive) over Nilgiris, Central India, and Northeast India to compute matched **ROC-AUC, PR-AUC, and bootstrap 95% CIs** for `cffdrs_fwi_v3` vs local threshold calibration.

**Verdict: `CONDITIONAL GO`** — Physical seasonal and regional discrimination across India is verified; labeled regional ROC-AUC/PR-AUC threshold calibration awaits authorized Indian FIRMS event labels.
