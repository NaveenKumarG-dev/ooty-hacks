# Phase 10.2.1 — Diagnosis of ~20% Percentile Banding & Score Pathologies

**Status:** `[VERIFIED]` quantitatively across all **5** real cached BBOXes in `artifacts/prevent_geospatial_cache/`, synthetic weather extremes, and sub-crop experiments on Mudumalai.

---

## 1. Why Every Selected BBOX Contains ~20% Low, Moderate, High, Very High & Extreme Cells

It is a **mathematical tautology** of the two lines executed at [`prevent.py:78`](file:///d:/ooty-hacks/fireline/predictive/prevent.py#L78) and [`pipeline.py:210`](file:///d:/ooty-hacks/fireline/prevent_geospatial/pipeline.py#L210):

```python
score[ok] = 100 * (rankdata(total[ok]) - 0.5) / ok.sum()
bands = np.where(vuln.valid, np.digitize(q, [20, 40, 60, 80]) + 1, 0)
```

For **any** valid set $\Omega$ of size $N = |\Omega|$ with largely distinct values of $T(i) = \sum_{k=1}^6 r_k(i)$, the midrank percentiles $S(i) = 100(j - 0.5)/N$ ($j = 1,\dots,N$) are **uniformly spaced on $(0, 100)$**. Cutting a uniform distribution at `[20, 40, 60, 80]` **guarantees** $\lfloor 0.2N \rfloor$ or $\lceil 0.2N \rceil$ cells in each of the 5 bands — regardless of whether the region is a flooded rainforest, a damp city park, or a drought-stricken tinderbox!

### Verified Evidence Across All 5 Real Cached Indian Regions (`2026-12-23`)

| Cache File / Approx. Region | Area (km²) | Mean T (°C) | Mean RH (%) | Mean Wind (m/s) | 24 h Rain (mm) | Mean EMC FM1 (%) | Valid / Masked | Band % `[L, M, H, VH, E]` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `env_eb746d84…` **Mudumalai** | `41.17` | `27.57` | `38.4` | `3.08` | `0.0` | `7.16` | `4,092 / 4` | `[19.99, 20.02, 19.99, 20.02, 19.99]` |
| `env_36444cef…` **Ooty / Nilgiris** | `47.64` | **`19.16`** | **`50.4`** | **`1.32`** | `0.0` | **`9.67`** | `3,537 / 559` | `[19.99, 20.05, 19.96, 20.02, 19.99]` |
| `env_a192148c…` **Nilambur / W. Ghats** | `149.30` | `26.07` | **`57.5`** | `1.89` | `0.0` | **`10.20`** | `4,094 / 2` | `[20.01, 20.01, 19.98, 20.01, 20.01]` |
| `env_03a4939a…` **Kodagu (crop 1)** | `13.63` | `29.19` | `45.4` | `1.72` | `0.0` | `8.25` | `4,096 / 0` | `[20.00, 20.00, 20.02, 20.00, 20.00]` |
| `env_f73d8c42…` **Kodagu (crop 2)** | `16.06` | `28.86` | `46.4` | `1.62` | `0.0` | `8.41` | `4,096 / 0` | `[20.00, 20.02, 20.00, 20.00, 20.00]` |

*Even when Ooty is **8.4 °C cooler**, **+12% more humid**, and **2.3× calmer** than Mudumalai, both regions classify **19.99%** of valid cells as `Extreme`!*

---

## 2. Controlled Extreme-Weather Invariance Stress Test (Mudumalai Terrain & Fuel)

Holding Mudumalai's real DEM slope and provisional FBFM40 grid fixed while replacing meteorology globally:

| Synthetic Scenario | `T` (°C) | `FM1` (%) | `Rain 24 h` (mm) | `Wind` (m/s) | Band Counts `[L, M, H, VH, E]` | `% Extreme` | Unique Scores |
|---|---:|---:|---:|---:|---|---:|---:|
| **Soaked Monsoon Storm** | `5.0` | `35.0` | `40.0` | `0.5` | `[818, 819, 818, 819, 818]` | **`19.99%`** | `4,092` |
| **Mild Humid Day** | `20.0` | `18.0` | `5.0` | `1.5` | `[818, 819, 818, 819, 818]` | **`19.99%`** | `4,092` |
| **Extreme Heatwave** | `44.0` | `2.0` | `0.0` | `15.0` | `[818, 819, 818, 819, 818]` | **`19.99%`** | `4,092` |
| *Degenerate Uniform Flat* | `44.0` | `2.0` | `0.0` | `15.0` *(slope=0)* | `[437, 0, 3655, 0, 0]` | `0.00%` | `3` |

**Result:** A **soaked monsoon storm (`5 °C, 35% FM1, 40 mm rain`)** produces the **EXACT SAME percentile map (`min=0.01, max=99.99`)** as a **`44 °C, 2% FM1, 15 m/s` extreme heatwave**! Only when slope AND weather are simultaneously constant across every cell do ties prevent 20% Extreme.

---

## 3. Hidden Severity Discovery: Coarse-Weather Micro-Noise Amplification & Slope Inversion (`[VERIFIED]`)

A deeper quantitative finding uncovered in this audit is **even more concerning than uniform banding alone**. Because `rankdata()` has **zero variance threshold**, it stretches **tiny ~10 km IDW² interpolation ripples** into full uniform `[0.01, 99.99]` variables (`std = 28.87`), giving them **equal weight to a 30–44° mountain slope**!

### Mudumalai (`env_eb746d84a8af4bf3625a.json`) Factor Dominance Breakdown

| Factor | Real Physical Range Across Grid | Std Dev (raw) | Unique Values | Rank Std Dev | **Spearman ρ with Total Score** | Audit Verdict |
|---|---|---:|---:|---:|---:|---|
| `dryness` (`-FM1/mx`) | `FM1: 6.93–8.10%` (`Δ = 1.16%`) | `0.315%` | `4,074` | **`28.87`** | **`+0.8737`** | **IDW micro-gradient dominates map** |
| `heat` (`+T`) | `26.40–28.00 °C` (`Δ = 1.60 °C`) | `0.391 °C` | `4,049` | **`28.87`** | **`+0.7300`** | **IDW micro-gradient dominates map** |
| `wind` (`ws * waf`) | `ws: 2.73–3.17 m/s` (`Δ = 0.44 m/s`) | `0.120 m/s` | `4,071` | **`28.87`** | **`+0.5558`** | **Sub-0.5 m/s ripple inflated to full weight** |
| `fine_load` | `{0.4, 1.1, 1.3}` t/ac | `0.063` | `3` | `15.44` | `+0.2878` | Collapsed categorical tie |
| `dry_day` (`-rain`) | `0.00–0.00 mm` | `0.000` | `1` | `0.00` | `0.0000` | Constant tie (`50.0`) |
| **`slope`** | **`0.14°–30.70°`** (real 30 m DEM!) | **`5.110°`** | `4,092` | **`28.87`** | **`-0.1302`** | **INVERTED BY WEATHER RIPPLE!** |

### Ooty (`env_36444cef…`) & Kodagu (`env_03a4939a…`) Confirmation
- **Ooty:** `dead_fm_1h_pct` spans only **`0.033%`** (`9.655–9.688%`, `std = 0.0091%` — pure floating-point IDW ripple!), yet gets `rank std = 28.87` (`ρ = +0.5381`)! Meanwhile uniform wind (`1.32 m/s`) causes `wind * waf` to penalize sheltered tree cover (`TU1 = 31.85`) vs open grass (`GR1/GR2 = 81.85`), yielding **`ρ = -0.5893`** (opposite sign to `fine_load` `+0.6199`)!
- **Kodagu (`env_03a4939a…`):** `heat` (`std = 0.78 °C`, `ρ = +0.9135`), `wind` (`std = 0.28 m/s`, `ρ = +0.8817`), and `dryness` (`FM1 std = 0.15%`, `ρ = +0.7700`) completely overwhelm a **43.1° mountain slope** (`ρ = +0.2514`).
- **Mudumalai `sensitivity_points`:** `mean = 15.01`, `p90 = 24.23`, `max = 39.32` percentile points (Ooty: `mean = 29.28`, **`max = 57.90`** percentile points!) — confirming extreme instability upon dropping a single factor!

---

## 4. Real-World BBOX Crop-Relativity Experiment (Mudumalai `64 × 64`)

Sub-cropping the real cached Mudumalai raster and re-running `environmental_vulnerability()`:

| Sub-Crop | Valid Cells | Mean Slope (°) | Full-Grid Mean Pct | Sub-Crop Mean Pct | MAE \|Δpct\| | Max \|Δpct\| | **Cells Changing Band** | Extreme Count (Full → Crop) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `SE_32x32` *(steepest hills!)* | `1,021` | **`11.49°`** | **`17.78`** | `50.00` | **`32.62`** | **`77.49`** | **`74.44%`** | **`20 → 204` (10.2×)** |
| `TopLeft_16x16` | `256` | `4.13°` | `71.31` | `50.00` | `23.98` | `51.04` | `67.58%` | `68 → 52` |
| `NW_32x32` | `1,024` | `3.97°` | `63.70` | `50.00` | `16.21` | `40.28` | `61.52%` | `202 → 205` |
| `SW_32x32` | `1,024` | `5.73°` | `63.14` | `50.00` | `13.14` | `27.70` | `57.91%` | `349 → 205` |
| `NE_32x32` | `1,023` | `4.36°` | `55.30` | `50.00` | `6.30` | `23.96` | `30.21%` | `247 → 205` |
| `Center_32x32` | `1,020` | `4.97°` | `50.91` | `50.00` | `3.75` | `14.13` | `18.04%` | `182 → 204` |

*(The steepest hills of Mudumalai in `SE_32x32` were ranked **lowest** in the full grid solely because their ~10 km Open-Meteo cell was slightly cooler/moister — and cropping to SE multiplied their "Extreme" count **10.2×**!)*

---

## 5. Can Absolute Environmental Condition Severity Be Recovered from Existing Raw Scores?

**Answer: NO — mathematically impossible.** `[VERIFIED]`

1. Both `relative_percentile` $S(i)$ and the intermediate `total` $T(i) = \sum_{k=1}^6 r_k(i)$ are **strictly rank-order statistics** invariant under any strictly increasing transformation of each input field (`T + 20 °C`, `FM1 × 5`, `rain + 50 mm`, `wind × 10` all produce identical $r_k(i)$, $T(i)$, and $S(i)$!).
2. Information destroyed by `rankdata()` includes location (mean temperature/moisture/wind), scale (dynamic range vs noise), units, and physical extinction boundaries (`FM1 > mx_dead_pct`, heavy rainfall).
3. **What CAN be recovered:** Absolute severity must be computed from the **underlying raw physical environmental arrays** (`arrays["temperature_c"]`, `relative_humidity_pct`, `wind_speed_ms`, `precipitation_24h_mm`, `slope_deg`, `worldcover_class`, plus newly acquired **60–180 day antecedent weather** for CFFDRS/FWI/KBDI) — **NOT** from `relative_percentile` or `total`.
