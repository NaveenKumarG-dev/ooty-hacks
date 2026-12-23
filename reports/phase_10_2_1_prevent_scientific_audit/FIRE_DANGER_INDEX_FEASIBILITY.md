# Phase 10.2.1 — Established Fire Danger Index Feasibility Assessment

**Objective:** Evaluate standard, physically grounded, **non-percentile** fire danger rating indices computable over India using genuinely available zero-auth environmental data.

---

## 1. Comprehensive Index Matrix for India

| System / Index | Time Lag / Memory | Exact Required Inputs | Available Zero-Auth for India? | Spin-Up Requirement | Absolute Non-Percentile Scale? | Feasibility Verdict |
|---|---|---|---|---|---|---|
| **Simard (1968) EMC / 1-h DFM** | `~1 h` (equilibrium) | `T`, `RH` | **YES (already live)** | None (`0 d`) | Yes (`%` dry weight) | **FEASIBLE NOW** *(weak alone — ignores rain/drought)* |
| **VPD (Tetens, kPa)** | Instantaneous | `T`, `RH` | **YES (already live)** | None (`0 d`) | Yes (`kPa`) | **FEASIBLE NOW** *(strong atmospheric demand metric)* |
| **CFFDRS — `FFMC`** (Van Wagner 1987) | **`1–2 days`** | Daily noon/`T_max`, `RH`/`RH_min`, `wind`, `rain` | **YES** (Open-Meteo `archive-api` + `previous-runs` + `forecast`) | **`≥ 15 days`** (converges rapidly) | **Yes (`0–101`)** | **HIGH — RECOMMENDED** |
| **CFFDRS — `ISI`** | `1–2 days` + wind | `FFMC`, `wind_10m` (km/h) | **YES** | **`≥ 15 days`** | **Yes (`0–∞`)** | **HIGH — RECOMMENDED** |
| **CFFDRS — `DMC`** | **`~12 days`** | Daily `T_max`, `RH`, `rain`, `month`, `lat` | **YES** | **`≥ 45–60 days`** | **Yes (`0–∞`)** | **HIGH — RECOMMENDED** |
| **CFFDRS — `DC`** | **`~52 days`** | Daily `T_max`, `rain`, `month`, `lat` | **YES** | **`≥ 90–180 days`** *(monsoon reset!)* | **Yes (`0–∞`)** | **MEDIUM-HIGH** *(needs ≥120d history)* |
| **CFFDRS — `BUI`** | `12–52 days` | `DMC`, `DC` | **YES** | **`≥ 90–120 days`** | **Yes (`0–∞`)** | **HIGH — RECOMMENDED** |
| **CFFDRS — `FWI`** | Composite (`1–52 d`) | `ISI`, `BUI` | **YES** *(exact code already verified in `Pyro Gaurd`!)* | **`≥ 60–120 days`** | **Yes (`0–∞`, EFFIS/FSI classes)** | **HIGH — PRIMARY RECOMMENDED** |
| **Keetch-Byram Drought Index (`KBDI`)** | Seasonal (`months`) | Daily `T_max`, daily `rain`, **Mean Annual Precipitation (`MAP`)** | **YES** (`MAP` computable from 5–10 yr Open-Meteo ERA5 archive or WorldClim/CHIRPS!) | **`≥ 180–365 days`** (reset after saturated soil `>=150–200 mm` rain) | **Yes (`0–800` / `0–203 mm`)** | **MEDIUM** *(great drought complement; needs `MAP` lookup)* |
| **Canadian FBP System** (ROS, Intensity) | Instantaneous + FWI | `FFMC`, `BUI`, `ISI`, slope, wind, **16 Canadian boreal fuel types** | Partial (no calibrated Indian boreal fuel crosswalk) | `≥ 60 d` | Yes (kW/m, m/min) | **LOW-MEDIUM** *(boreal fuel mismatch)* |
| **US NFDRS v4 (BI, ERC, IC)** | `1–1000 h` | Hourly T/RH/rain/solar, duration, fuel model, herbaceous greenness | Partial (no Indian NFDRS fuel models/live woody curves) | `≥ 60 d` | Yes | **LOW** *(uncalibrated outside US)* |
| **McArthur FFDI / GFDI** (Australia) | Daily + Drought Factor | `T`, `RH`, `wind`, `KBDI`/SMD, **curing %** (GFDI) | **YES** (`GFDI` needs Sentinel-2 curing proxy) | `≥ 180 d` | Yes (`0–100+`) | **MEDIUM** *(interesting secondary check for Nilgiris grassland)* |

---

## 2. Spin-Up Convergence & Daylength Considerations for Tropical India (`[VERIFIED]`)

Direct execution of `validate_fwi_reference()` in `D:\Pyro Gaurd` on synthetic tropical dry Nilgiris conditions (`11.45°N`, `T=31°C`, `RH=38%`, `wind=3.5 m/s`, `rain=0 mm`):

| Spin-Up Length | `FFMC_96h` | `DMC_96h` | `DC_96h` | `FWI_96h` | Convergence Note |
|---:|---:|---:|---:|---:|---|
| **`15 days`** | `92.86` | `67.82` | `144.62` | `31.47` | `FFMC` converged; `DMC/DC/FWI` **severely underestimated** |
| **`30 days`** | `92.90` | `115.31` | `246.38` | `40.53` | `FWI` still `−17%` low |
| **`60 days`** | `93.14` | `210.30` | `449.90` | `48.09` | `FWI` within `1.9%` of 90 d; `DC` still climbing |
| **`90 days`** | `93.14` | `305.29` | `653.42` | `49.01` | `DMC/DC` reflect sustained tropical dry season |

### Key Implementation Safeguards Required for India
1. **Noon LST / Daily Peak (`T_max`, `RH_min`):** Standard CFFDRS requires **12:00 local solar time** (or conservative `T_max` / `RH_min` afternoon peak, ~13:30–14:30 IST). Using Open-Meteo `current` at random query hours (e.g., midnight IST) breaks comparability!
2. **ERA5 5.25-day Publication Lag Gap Bridge:** Use `archive-api` (ERA5) up to `D0 - 6d`, bridged seamlessly by `previous-runs-api` (`D0 - 5d` to `D0 - 1d`), plus `forecast` API for `D0`–`D0 + 3d`. *(Already live-verified in `D:\Pyro Gaurd`'s `operational_demo_v22_report.json`!)*
3. **120-day spin-up (or post-monsoon reset):** For Indian fire seasons (Jan–May), spinning up from `120 days` prior (or `Oct 1` post-monsoon wet reset) ensures `DMC`, `DC`, `BUI`, and `FWI` are physically realistic without starting mid-drought at `(85, 6, 15)`.
4. **Tropical daylength check:** `Van Wagner (1987)` tables handle `10–30°N` (`Le = 7.8–10.2` for DMC) and `-20°..+20°` (`Lf = 1.4` constant for DC). Note: tropical litter/duff differs from Canadian boreal duff — **fixed thresholds below classify fire-weather danger consistently across India, NOT validated absolute flame length!**
5. **Sub-grid topographic lapse correction:** Open-Meteo resolves `~9–11 km` elevation. Over steep Western Ghats / Nilgiris (`800 m` → `2,600 m` inside one tile!), optionally apply **season-aware** temperature/RH elevation correction (explicitly noting the empirical lapse slopes found in `Pyro Gaurd`: `-6.2°C/km` dry Himalaya vs `-2.6°C/km` coastal-coupled Western Ghats — **do NOT blindly apply `-6.5°C/km` year-round!**).

---

## 3. Consistent Non-Percentile Classification Thresholds (EFFIS / GWIS Harmonized CFFDRS)

Unlike `within_grid_rank_v1`, **fixed physical thresholds guarantee that a soaked monsoon day is `Low` everywhere and a hot/dry windy day is `High/Very High/Extreme` everywhere**, even if 100% of cells in a BBOX share the same class!

| Danger Class | `FWI` | `FFMC` | `DMC` | `DC` | `ISI` | `BUI` |
|---|---|---|---|---|---|---|
| **Very Low / Low** | `< 11.2` *(V. Low `< 5.2`)* | `< 82.7` | `< 15.7` | `< 256.1` | `< 3.2` | `< 24.2` |
| **Moderate** | `11.2 – 21.3` | `82.7 – 86.1` | `15.7 – 27.9` | `256.1 – 334.1` | `3.2 – 5.0` | `24.2 – 40.7` |
| **High** | `21.3 – 38.0` | `86.1 – 89.2` | `27.9 – 53.1` | `334.1 – 450.6` | `5.0 – 7.5` | `40.7 – 73.3` |
| **Very High** | `38.0 – 50.0` | `89.2 – 93.0` | `53.1 – 83.6` | `450.6 – 600.0` | `7.5 – 13.4` | `73.3 – 133.1` |
| **Extreme** | `50.0 – 70.0` | `93.0 – 96.0` | `83.6 – 160.7` | `600.0 – 749.4` | `13.4 – 26.8` | `133.1 – 193.1` |
| **Very Extreme** *(optional 6th)* | `> 70.0` | `> 96.0` | `> 160.7` | `> 749.4` | `> 26.8` | `> 193.1` |

*Source:* European Forest Fire Information System (EFFIS) / Global Wildfire Information System (GWIS) harmonized CFFDRS classes (note: Forest Survey of India's national FDRS likewise adopts CFFDRS/FWI on a `5 × 5 km` grid with five operational classes *Low / Moderate / High / Very High / Extreme*, though FSI's exact internal national breakpoints are not published in open code here; therefore EFFIS/GWIS breakpoints should be cited transparently and calibrated regionally against historical Indian FIRMS events during a later authorized validation phase).

### Why FWI Must Be Paired with **Local Terrain & Fuel Modifiers** (Not Shown Raw Alone)
- `FWI` varies smoothly at `~9–11 km` resolution (so inside a `6.4 km` BBOX, FWI gives the **correct absolute regional danger level** — e.g., `Low` in monsoon, `High` in dry Feb — rather than fake 20% rainbows!).
- To reflect genuine **100 m physical hazard heterogeneity** *without* fake percentiles, overlay **non-burnable masks** (`WorldCover 50/70/80/95` → `Non-Burnable`), **physical fuel-group combustibility**, **absolute terrain slope factor** (e.g., `cos` / Rothermel slope multiplier $\phi_S = 5.275\,\beta^{-0.3}(\tan\theta)^2$ capped cleanly), and **Sentinel-2 `NDMI`/`NDVI` dryness anomalies** as an explicitly separated **Landscape Susceptibility / Condition Modifier** layer!

---

## 4. Honest Verdict on Spatial Resolution & Compute Cost
- **Can `FWI/FFMC/DMC/DC/ISI/BUI` be computed today with zero API keys?** **YES.**
- **HTTP cost:** `3` Open-Meteo calls per sample point (or `1` batched multi-point call per API endpoint — `archive-api`, `previous-runs-api`, `forecast`!), `~3–8 s` cold per BBOX, cached daily per `~10 km` weather tile (vastly faster than re-fetching per 100 m cell!).
- **Strict honesty rule:** Display `FWI/FFMC/DMC/DC/ISI/BUI` explicitly tagged as **`~9–11 km Fire-Weather Scale (CFFDRS / EFFIS Thresholds)`** — NEVER claim independent 100 m rainfall or drought measurements.
