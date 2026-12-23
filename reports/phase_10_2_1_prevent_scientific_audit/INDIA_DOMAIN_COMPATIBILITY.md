# Phase 10.2.1 — India Domain Compatibility Audit

**Target Focus:** Mudumalai (`11.58°N, 76.57°E`), Ooty / Nilgiris (`11.41°N, 76.71°E`), Western Ghats, and pan-India applicability (`6°–37.5°N, 68°–97.5°E`).

---

## 1. Compatibility Matrix Across Models & Data Sources

| Component | Training / Calibration Domain | Validated for India? | Validated for Nilgiris / Mudumalai? | Key Domain Incompatibilities | Verdict |
|---|---|---|---|---|---|
| **`within_grid_rank_v1`** *(current prod)* | None (heuristic) | **NO** (0 Indian events) | **NO** | Equal-weight rank heuristic + US FBFM40 lookup + IDW ripple amplification + forced 20% quintiles | **`NO-GO` for absolute risk** |
| **Phase 6.1 Learned (`unet_core_sp`, `dilated_net_core_sp`, etc.)** | 2019 CONUS PyroStack (48–75 HRRR/LANDFIRE feats) | **NO** | **NO** | Missing LANDFIRE canopy/sub-grid/HRRR; US vegetation regimes; outcome-box bias | **`NO-GO` for India** |
| **`FireDayProxy` (UCI #547)** | Bejaia & Sidi Bel Abbes, Algeria (2012, `n=121/region`) | **NO** | **NO** | Tiny Mediterranean cohort; Platt slope reversal | **`NO-GO`** |
| **PREVENT Stage 1A v2.2** (`D:\Pyro Gaurd`) | **India** FIRMS 2021–2023 (6 macro-regions + Nilgiris dev) | **YES** (`test_temporal` `0.890`, `test_geo` `0.880`, `locked` `0.853`) | **PARTIAL** (`nilgiris_fresh` `AUC 0.6594`, `ECE 0.0920`, raw `0.7227`) | MODIS IGBP vs WorldCover schema; fixed `-6.5°C/km` lapse; national seasonal harmonic hurts Nilgiris dry-grassland Jan–Mar peak | **`CONDITIONAL GO`** *(after schema alignment & rules check)* |
| **PREVENT Stage 1B v2.2** (`D:\Pyro Gaurd`) | **India** FIRMS 2021–2023 + 2025 HT cal | **YES nationally** (`CC26` `AUC 0.8737`, `BSS +0.120`; `U26` `BSS +0.0054`) | **NO / WEAK** (`nilgiris_fresh` **`BSS −0.3047`**, `AUC 0.6701` vs FWI `0.8272`) | Missing roads/settlements/lightning; relies heavily on 90d fire persistence (fails in sudden-dryness Nilgiris fires!) | **`CONDITIONAL GO` nationally / `NO-GO` uncalibrated on Nilgiris** |
| **CFFDRS (`FWI/FFMC/DMC/DC/ISI/BUI`)** | Physical moisture physics (global; adopted by FSI India) | **YES** as weather danger rating (EFFIS classes; FSI operational framework) | **YES** (`FWI-72h` alone hit **`AUC 0.8272`** on `nilgiris_fresh_locked_v22`!) | Boreal duff lag ≠ tropical dry deciduous litter; no fuel loading/human ignition; needs `≥60–120 d` spin-up | **`GO`** *(primary danger baseline!)* |
| **WorldCover 10 m → FBFM40 crosswalk** | Global land cover → US Scott & Burgan (2005) | **NO** | **NO** | Collapses deciduous teak/sal, evergreen shola, bamboo, lantana, pine all into `TU1` | **`PROVISIONAL ONLY`** |
| **Copernicus DEM GLO-30** | Global satellite DSM (30 m) | **YES** | **YES** | DSM includes ~5–20 m canopy offset over dense forests | **`GO`** |
| **Open-Meteo (ERA5 + GFS)** | Global reanalysis/NWP (`~9–25 km`) | **YES** | **YES** *(with elevation caveat)* | Coarse grid smooths steep Nilgiris/Ghats microclimates (`800–2,600 m`) | **`GO` (with resolution disclosure)** |
| **Sentinel-2 L2A (NDVI/NDMI)** | Global optical (10–20 m) | **YES** | **YES** | Monsoon cloud cover (Jun–Sep) causes multi-week gaps; requires explicit staleness flag | **`GO` (with cloud/age mask)** |

---

## 2. Empirical Proof of Indian Microclimate & Lapse-Rate Issues (`[VERIFIED]`)

From `D:\Pyro Gaurd\reports\prevent_v2_2\phase05_regional_and_seasonal_report.json` (`lapse_rate_audit`, real Indian data):

| Macro-Region | `n` | Winter JF (`°C/km`) | Pre-Monsoon MAM (`°C/km`) | Monsoon JJAS (`°C/km`) | Post-Monsoon OND (`°C/km`) | Deviation vs `−6.5 °C/km` |
|---|---:|---:|---:|---:|---:|---|
| Himalayan Foothills & Mtns | `4,184` | `−6.18` | `−6.34` | `−4.51` | `−5.26` | Matches in dry; **+2.0 error** in JJAS |
| Northeastern India | `3,151` | `−5.14` | `−4.92` | `−3.80` | `−4.21` | **+1.4 to +2.7 error** |
| **Western Ghats** *(incl. Mudumalai/Ooty)* | `2,186` | **`−3.18`** | **`−2.38`** | **`−1.90`** | **`−3.01`** | **+3.3 to +4.6 error!** |
| Eastern Ghats & Deccan | `3,433` | `−3.38` | `−2.36` | `−2.86` | `−3.31` | **+3.1 to +4.1 error** |
| Central Indian Forests | `2,679` | `−2.96` | `−3.70` | `−2.99` | `−3.00` | **+2.8 to +3.5 error** |
| Southern India Other | `650` | `−4.50` | `−5.81` | `−5.20` | `−5.88` | Moderate deviation |

*Key insight:* Applying a fixed `−6.5 °C/km` lapse adjustment in Western Ghats/Nilgiris creates large temperature/RH errors (which is why Stage 1A v2.1's 5-feature lapse-adjusted Nilgiris adapter collapsed out-of-sample on fresh 2025–2026 fires!). Note also that observed spatial `dT/dz` in coastal-coupled Western Ghats reflects **coastal maritime humidity vs inland plateau continentality**, not purely free-air adiabatic lapse.

---

## 3. Indian Fire Seasonality & Regional Ecology Misalignments

1. **Nilgiris / Mudumalai peak vs All-India peak:** Mudumalai dry deciduous forests and Nilgiris frost-cured montane grasslands peak in **January–April** (northeast-monsoon recession + ground frost curing of tussock grass + dry leaf-litter accumulation), **earlier** than Central/North India (March–May). This explains why Stage 1A v2.2's national harmonic seasonal calibrator slightly reduced fresh Nilgiris AUC (`0.7227 → 0.6594`) even while dramatically improving national Monsoon JJAS ECE (`0.1585 → 0.1046`).
2. **Forest Survey of India (FSI) operational alignment:** FSI's national Forest Fire Danger Rating System (FDRS) utilizes CFFDRS/FWI on a `5 × 5 km` grid with five danger tiers (*Low / Moderate / High / Very High / Extreme*), alongside FAST satellite alerts (MODIS/VIIRS). Moving `d:\ooty-hacks` from arbitrary quintiles to **CFFDRS/FWI** brings the system directly into alignment with India's actual national operational agency paradigm.
3. **Anthropogenic vs lightning ignitions in India:** Over `90–95%` of Indian forest fires are widely documented as **anthropogenic** (grazing/fodder grass burning, NTFP collection such as *mahua* flowers, agricultural stubble escapes, roadside/footpath carelessness). Therefore, **any Indian ignition model omitting road/footpath proximity, village/settlement density, and agricultural interface has a fundamental predictive ceiling** (directly visible in Stage 1B v2.2's `nilgiris_fresh` collapse!).
4. **Land-cover schema bridge requirement:** `D:\Pyro Gaurd` trained on **MODIS MCD12Q1 IGBP (`500 m`)**, whereas Phase 10.2 fetches **ESA WorldCover v200 (`10 m`, 2021)**. Direct class remapping (`WorldCover → IGBP`) introduces errors (e.g., WorldCover `10` cannot separate IGBP `1` evergreen needleleaf pine, `2` evergreen broadleaf shola, `4` deciduous broadleaf teak, and `5` mixed forest!). Either fetch MODIS MCD12Q1 / Copernicus CGLS or retrain on native WorldCover + Sentinel-2 multi-spectral features.

---

## 4. What Remains Scientifically Defensible for India Today
1. **CFFDRS (`FFMC, DMC, DC, ISI, BUI, FWI`)** + `VPD` + `KBDI` (with 120-day spin-up) as **absolute, cross-region comparable fire-weather danger indices**.
2. **Copernicus DEM GLO-30** terrain slope/aspect/TPI + **ESA WorldCover** non-burnable masks (`urban, water, bare, snow`).
3. **Sentinel-2 L2A `NDVI` + `NDMI`** (when cloud-free & recent `< 14 days`) as genuine **10–20 m vegetation dryness context**.
4. **Stage 1 v2.2** (*conditional on rules clearance & schema alignment*) as an **experimental pan-India ~1 km benchmark** — with explicit Nilgiris Stage 1B calibration warning (`BSS = −0.305` on fresh Nilgiris!).
