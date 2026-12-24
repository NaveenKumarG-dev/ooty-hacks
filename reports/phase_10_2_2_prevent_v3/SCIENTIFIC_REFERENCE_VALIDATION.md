# Phase 10.2.2 — Scientific Reference Validation

**Objective:** Verify [`cffdrs.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cffdrs.py) numerically against authoritative **Van Wagner & Pickett (1985) FTR-33** sequential calculations and controlled meteorological scenarios.

**Reproducible commands:**
- `py -3.11 -m pytest -ra -q tests/test_prevent_v3_cffdrs.py`
- `py -3.11 C:\Users\navee\.gemini\antigravity\brain\7cf05521-af33-4b91-956d-f7626b59388c\scratch\save_v3_results_from_cache.py`

---

## 1. 48-Day Sequential Benchmark (`R cffdrs::test_fwi` / FTR-33 1985)

- **Input series:** Public `test_fwi.csv` (`1985-04-13` through `1985-05-30`, `48` sequential days, `lat = 40°N`, evaluated in standard `46°N` FTR-33 baseline mode with `init = 85 / 6 / 15`).
- **Reference comparator:** Independent unrounded FTR-33 FORTRAN equation evaluation.
- **Accepted tolerance:** `≤ 0.001` (due to 3-decimal output rounding in `run_fwi_timeseries()`).

| Index | Max Abs Error (all 48 days) | Day 1 Ours (`1985-04-13`) | Day 1 Ref | Day 48 Ours (`1985-05-30`) | Day 48 Ref | Status |
|---|---:|---:|---:|---:|---:|---|
| **FFMC** | **`0.000485`** | `87.693` | `87.6930` | `85.430` | `85.4302` | PASS |
| **DMC** | **`0.000496`** | `8.545` | `8.5451` | `13.161` | `13.1607` | PASS |
| **DC** | **`0.000480`** | `19.014` | `19.0140` | `111.401` | `111.4009` | PASS |
| **ISI** | **`0.000493`** | `10.854` | `10.8537` | `3.520` | `3.5196` | PASS |
| **BUI** | **`0.000495`** | `8.490` | `8.4904` | `20.320` | `20.3200` | PASS |
| **FWI** | **`0.000463`** | `10.096` | `10.0964` | `5.781` | `5.7814` | PASS |

All six indices agree to within **`< 0.0005`** across all 48 consecutive days (pure half-ULP 3-decimal rounding error).

### Selected Sequential Trajectory Points (`test_fwi.csv`)

| Date | FFMC | DMC | DC | ISI | BUI | FWI | DFMC (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1985-04-13` (d1) | `87.693` | `8.545` | `19.014` | `10.854` | `8.490` | `10.096` | `13.31` |
| `1985-04-14` (d2) | `86.248` | `10.411` | `23.568` | `8.838` | `10.364` | `9.284` | `14.90` |
| `1985-04-15` (d3) | `86.967` | `11.807` | `26.052` | `6.539` | `11.748` | `7.583` | `14.10` |
| `1985-04-23` (d11, rain) | `49.444` | `10.702` | `31.649` | `0.361` | `11.598` | `0.236` | `69.66` |
| `1985-05-03` (d21) | `89.386` | `34.534` | `74.339` | `5.875` | `34.450` | `12.262` | `11.48` |
| `1985-05-13` (d31) | `86.672` | `38.671` | `112.669` | `8.068` | `41.625` | `17.316` | `14.43` |
| `1985-05-30` (d48) | `85.430` | `13.161` | `111.401` | `3.520` | `20.320` | `5.781` | `15.81` |

---

## 2. Controlled Monsoon vs Heatwave Scenarios (Mudumalai `11.58°N`, `lat_adjust=True`)

| Scenario | Days | T (°C) | RH (%) | Wind (km/h) | Rain/day (mm) | FFMC | DMC | DC | ISI | BUI | FWI | EFFIS Class |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Heavy rainfall (monsoon)** | `30` | `20.0` | `95` | `8` | `40.0` | `9.48` | `0.20` | `4.8` | `0.00` | `0.37` | **`0.000`** | **Low** |
| **Cool & humid** | `30` | `18.0` | `82` | `6` | `2.0` | `54.12` | `0.53` | `148.3` | `0.35` | `1.05` | **`0.092`** | **Low** |
| **Normal conditions** | `30` | `25.0` | `55` | `12` | `0.0` | `88.66` | `58.72` | `186.1` | `6.48` | `65.66` | **`18.732`** | **Moderate** |
| **Extended drought** | `90` | `31.0` | `32` | `10` | `0.0` | `94.10` | `337.15` | `625.6` | `12.66` | `335.56` | **`46.415`** | **Very High** |
| **Severe heat & wind** | `90` | `39.0` | `18` | `30` | `0.0` | `98.24` | `538.48` | `755.2` | `60.62` | `532.07` | **`117.987`** | **Very Extreme** |

*Note on antecedent state:* Cool/humid `2.0 mm/day` exceeds DMC's `1.5 mm` rainfall threshold (keeping `DMC = 0.53`) but falls below DC's `2.8 mm` threshold (allowing `DC` to reach `148.3`), matching CFFDRS canopy-interception physics exactly!

---

## 3. Rainfall Threshold, Hemisphere & Missing-Data Unit Tests

All verified in `tests/test_prevent_v3_cffdrs.py`:
- Exact threshold step-invariance at `0.5 mm` (FFMC), `1.5 mm` (DMC), and `2.8 mm` (DC).
- Hemisphere day-length switching verified for `46°N`, `11.58°N`, `0°`, and `−35°S`.
- Strict missing-data propagation verified (`None` RH on day 2 invalidates day 2 and day 3 with `gap_affected=True`).

**Verdict: `GO`**
