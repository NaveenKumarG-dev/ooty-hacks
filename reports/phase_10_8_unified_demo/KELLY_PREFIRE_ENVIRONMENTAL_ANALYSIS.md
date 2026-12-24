# Kelly Fire — Historical Pre-Fire Environmental Analysis (PREVENT v3)

**Incident:** Kelly Fire (Smith River Complex, Del Norte County, California, USA; PyroStack `CA4185912384020230815`)  
**Shared WGS84 BBOX:** `[-123.8840, 41.8290, -123.8070, 41.8870]` (`64×64` display grid, `EPSG:32610`, `100.85 × 101.60 m`, `41.9713 km²`)  
**Recorded Satellite Observation:** `2023-08-15T19:13:02.783Z` (`S2B_10TDM_20230815_0_L2A`)  
**Engine:** Production `cffdrs_fwi_v3` (Van Wagner 1987 CFFDRS equations + fixed EFFIS/GWIS 2021 6-class thresholds; **zero modified equations, zero threshold tuning, `ignition_probability: null`**)

---

## 1. Comparison Table — All Evaluated Dates (`spinup_days = 120`, 12:00 LST)

| Date | Valid Time (UTC) | Δ vs. S2 Overpass | Temp (°C) | RH (%) | Wind (km/h / dir) | 24h Rain (mm) | VPD (kPa) | FFMC | DMC | DC | ISI | BUI | **FWI** | DFMC est. (%) | **EFFIS Class** | Area in Class | Diag. Peak FWI | Causal S2 Veg Scene |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| `2023-08-12` *(T−3d)* | `2023-08-12T20:00:00Z` | **−71.2 h** | `33.3` | `21.0` | `11.4` / `349°` | `0.0` | `4.041` | `95.14` | `311.34` | `743.19` | `15.68` | `311.11` | **`53.03`** | `5.58` | **Extreme** (`50–70`) | `41.97 km²` (`4,096/4,096`) | `53.12` | `S2A_10TDM_20230810_0_L2A` |
| `2023-08-13` *(T−2d)* | `2023-08-13T20:00:00Z` | **−47.2 h** | `33.9` | `22.0` | `11.2` / `268°` | `0.0` | `4.126` | `95.20` | `316.97` | `752.30` | `15.65` | `316.72` | **`52.98`** | `5.52` | **Extreme** (`50–70`) | `41.97 km²` (`4,096/4,096`) | `59.37` | `S2A_10TDM_20230813_0_L2A` |
| **`2023-08-14` *(T−1d, SELECTED)*** | **`2023-08-14T20:00:00Z`** | **−23.2 h** | **`35.8`** | **`21.0`** | **`12.6` / `272°`** | **`0.0`** | **`4.642`** | **`95.72`** | **`322.99`** | **`761.74`** | **`18.02`** | **`322.70`** | **`57.82`** | **`5.01`** | **Extreme** (`50–70`) | **`41.97 km²` (`4,096/4,096`)** | **`62.25`** | **`S2A_10TDM_20230813_0_L2A`** |
| `2023-08-15` *(context only)* | `2023-08-15T20:00:00Z` | **+0.78 h (+47 min AFTER overpass!)** | `35.4` | `17.0` | `13.7` / `288°` | `0.0` | `4.771` | `96.52` | `329.24` | `771.12` | `21.23` | `328.90` | `63.92` | `4.22` | Extreme (`50–70`) | `41.97 km²` (`4,096/4,096`) | `65.28` | `S2B_10TDM_20230815_0_L2A` |

> **Full raw machine-readable output:** [`kelly_prefire_raw_results.json`](kelly_prefire_raw_results.json) (includes exact per-date VPD, DFMC, DSR, 14-day trailing history, and spin-up convergence).

### Why `2023-08-14` Was Selected (Scientific Justification)
1. **Strict temporal ordering:** At longitude `-123.8455°`, Van Wagner (1987) `12:00 LST` rounds to `20:00 UTC`. Therefore `2023-08-15T20:00:00Z` falls **47 minutes *after*** the Sentinel-2 active-fire overpass (`2023-08-15T19:13:02Z`) and is **excluded** as the primary pre-fire demo date. `2023-08-14T20:00:00Z` sits strictly **23.22 hours before** the satellite observation.
2. **Escalating extreme fire weather:** Genuine ERA5 reanalysis shows `0.0 mm` trailing rainfall, hot/dry air (`35.8 °C`, `21% RH`), extreme fine fuel dryness (`FFMC 95.72`, `DFMC est. 5.0%`), severe deep drought (`DC 761.74`, `BUI 322.70`), and rising spread index (`ISI 18.02`) yielding **`FWI = 57.82 (Extreme)`**.
3. **Zero post-fire satellite context leakage:** Causal STAC filtering selects `S2A_10TDM_20230813_0_L2A` (`2023-08-13T19:22:58Z`), **24.6 h prior** to the `2023-08-14` assessment and **47.8 h prior** to the Kelly Fire detection.

---

## 2. Moisture-Code Initialization & Spin-Up Convergence Audit

Because Drought Code (`DC`) carries a ~52-day time lag, we evaluated `spinup_days ∈ {120, 180, 240, 365}` on both `2023-08-14` and `2023-08-13` (defaults: `FFMC=85.0`, `DMC=6.0`, `DC=15.0`):

| Target Date | Spin-Up | Start Date | Missing Days | FFMC | DMC | DC | ISI | BUI | FWI |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `2023-08-14` | `120 d` | `2023-04-16` | `0` | `95.718` | `322.989` | `761.743` | `18.016` | `322.695` | `57.818` |
| `2023-08-14` | `180 d` | `2023-02-15` | `0` | `95.718` | `322.989` | `761.743` | `18.016` | `322.695` | `57.818` |
| `2023-08-14` | `240 d` | `2022-12-17` | `0` | `95.718` | `322.989` | `761.743` | `18.016` | `322.695` | `57.818` |
| `2023-08-14` | `365 d` | `2022-08-14` | `0` | `95.718` | `322.989` | `761.743` | `18.016` | `322.695` | `57.818` |
| `2023-08-13` | `120–365 d` | `2023-04-15` .. `2022-08-13` | `0` | `95.201` | `316.971` | `752.295` | `15.647` | `316.716` | `52.984` |

**Result:** Exact convergence to **`0.000`** across every spin-up length (`120` to `365` days) with **`0`** missing meteorological days — Northern California spring precipitation naturally resets the moisture codes before summer drying begins.

---

## 3. Spatial Distribution, Native Resolution & Landscape Context

- **Weather native resolution:** **`1` distinct Open-Meteo ERA5 historical reanalysis cell (`~25 km`)** covers the `6.48 × 6.52 km` BBOX, so `fwi_mean = fwi_min = fwi_max = 57.82` is **intentionally uniform** (`uniform_single_native_weather_cell` — zero artificial sub-grid smoothing or noise).
- **Local landscape (kept separate from FWI):**
  - `4,087 / 4,096` burnable cells (`99.8%`): `4,081` tree cover (`41.82 km²`), `6` grassland (`0.06 km²`), `5` sparse/bare (`0.05 km²`), `4` built-up WUI caution (`0.04 km²`).
  - Copernicus DEM GLO-30 (`30 m`): mean slope **`19.8°`**, p90 **`29.6°`**, max **`41.7°`**, **`25.0%`** steep burnable terrain (`>25°`).
  - Causal pre-date Sentinel-2 (`S2A_10TDM_20230813_0_L2A`): mean `NDVI = 0.815`, `NDMI = 0.409` *(note: `2023-08-12` used `S2A_10TDM_20230810_0_L2A` with `0.809 / 0.379`; live optical canopy water ≠ dead surface fuel moisture)*.
- **Ignition probability:** Intentionally **`null`**. Extreme FWI reflects weather conditions favorable to fire ignition/spread — **not** a calibrated ignition probability or guarantee that ignition will occur.
- **Retrospective disclaimer:** ERA5 reanalysis is a **retrospective reconstruction**, NOT an archived operational weather forecast issued in August 2023. The incident itself is retrospectively curated.
