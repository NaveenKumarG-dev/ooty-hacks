# Phase 10.2.2 — CFFDRS/FWI Implementation Report

**Module:** [`fireline/prevent_geospatial/cffdrs.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cffdrs.py)  
**Model identifier:** `cffdrs_fwi_v3` (`model_version: "cffdrs_van_wagner_1987"`)  
**Legacy preserved:** `within_grid_rank_v1` in untouched [`fireline/predictive/prevent.py`](file:///d:/ooty-hacks/fireline/predictive/prevent.py)  
**Governance status:** 100% independently implemented from authoritative public literature. Zero code, model weights, Git history, or prepared datasets imported from `D:\Pyro Gaurd`.

---

## 1. Authoritative Scientific References

1. **Van Wagner, C.E. (1987).** *Development and structure of the Canadian Forest Fire Weather Index System.* Forestry Technical Report 35, Canadian Forestry Service, Ottawa.
2. **Van Wagner, C.E., & Pickett, T.L. (1985).** *Equations and FORTRAN program for the Canadian Forest Fire Weather Index System.* Forestry Technical Report 33, Canadian Forestry Service.
3. **Lawson, B.D., & Armitage, O.B. (2008).** *Weather Guide for the Canadian Forest Fire Danger Rating System.* Appendix 3 (day-length adjustment factors by latitude). Natural Resources Canada, Edmonton.
4. **EFFIS / GWIS Harmonized FWI System Fire Danger Classes (2021).** Copernicus Emergency Management Service (6-class harmonized specification across all six CFFDRS components).

---

## 2. Implemented Components & Units

| Component | Function | Inputs & Required Units | Physical Memory / Lag | Default Startup |
|---|---|---|---|---:|
| **FFMC** (Eq. 1–10) | `step_ffmc()` | `ffmc_prev`, `T` (°C), `RH` (%), `wind_10m` (km/h), `precip_24h` (mm) | `~1–2 days` | `85.0` |
| **DMC** (Eq. 11–16) | `step_dmc()` | `dmc_prev`, `T` (°C), `RH` (%), `precip_24h` (mm), `month`, `lat_deg` | `~12 days` | `6.0` |
| **DC** (Eq. 17–22) | `step_dc()` | `dc_prev`, `T` (°C), `precip_24h` (mm), `month`, `lat_deg` | `~52 days` | `15.0` |
| **ISI** (Eq. 24–26) | `compute_isi()` | `FFMC`, `wind_10m` (km/h) | Instantaneous + FFMC | — |
| **BUI** (Eq. 27a–27b) | `compute_bui()` | `DMC`, `DC` | `12–52 days` | — |
| **FWI** (Eq. 28–30) | `compute_fwi()` | `ISI`, `BUI` | Composite (`1–52 d`) | — |
| **DSR** (supplement) | `compute_dsr()` | `FWI` (`0.0272 × FWI^1.77`) | Daily severity metric | — |
| **DFMC %** (supplement) | `ffmc_to_dfmc_pct()` | `FFMC` (`147.2 × (101 − FFMC) / (59.5 + FFMC)`) | Fine dead fuel moisture | — |
| **VPD** (supplement) | `compute_vpd_kpa()` | `T` (°C), `RH` (%) via Tetens saturation vapor pressure | Instantaneous (kPa) | — |

---

## 3. Latitude & Seasonal Day-Length Adjustments (`Lawson & Armitage 2008`)

- **DMC `Le` (`dmc_day_length_factor`):**
  - `lat > 30°`: `(6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0)`
  - `10° < lat ≤ 30°` *(includes Mudumalai `11.58°N`, Ooty `11.41°N`, Gadchiroli `19.98°N`)*: `(7.9, 8.4, 8.9, 9.5, 9.9, 10.2, 10.1, 9.7, 9.1, 8.6, 8.1, 7.8)`
  - `−10° ≤ lat ≤ 10°`: constant `9.0`
  - `−30° ≤ lat < −10°`: `(10.1, 9.6, 9.1, 8.5, 8.1, 7.8, 7.9, 8.3, 8.9, 9.4, 9.9, 10.2)`
  - `lat < −30°`: `(11.5, 10.5, 9.2, 7.9, 6.8, 6.2, 6.5, 7.4, 8.7, 10.0, 11.2, 11.8)`
- **DC `Lf` (`dc_day_length_factor`):**
  - `lat > 20°`: `(−1.6, −1.6, −1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, −1.6, −1.6)`
  - `−20° ≤ lat ≤ 20°` *(includes all three tested Indian forest BBOXes)*: constant `1.4`
  - `lat < −20°`: `(6.4, 5.0, 2.4, 0.4, −1.6, −1.6, −1.6, −1.6, −1.6, 0.9, 3.8, 5.8)`

---

## 4. Observation-Time Integrity & Numerical Safeguards

- **Standard observation time:** Strictly **12:00 Local Solar Time (LST)** rounded to nearest UTC hour (`round(12 − lon / 15) % 24`), using instantaneous `T`, `RH`, `wind_10m` (km/h) plus **trailing 24-hour precipitation ending at 12:00 LST**. For Mudumalai (`76.57°E`), exact LST offset is `+5.105 h` → `07:00 UTC` (`12:30 IST`).
- **Separate afternoon-peak diagnostic:** Daily `T_max` / `RH_min` is computed **independently** as `diag_afternoon_peak_fwi` and explicitly labeled as non-standard; it is **never** substituted into the primary 12:00 LST indices.
- **Rainfall thresholds:** Exact Van Wagner (1987) interception cutoffs — `0.5 mm` (FFMC), `1.5 mm` (DMC), `2.8 mm` (DC).
- **Numerical safeguards:** `RH` clipped to `[0, 100]`, `FFMC` clipped to `[0, 101]`, `mo` clipped to `[0, 250]`, `DMC` temperature floored at `−1.1 °C`, `DC` temperature floored at `−2.8 °C`, `wind_kmh ≥ 0`, `precip_mm ≥ 0`, denominators guarded with `max(1e-6, ...)` / `max(1e-12, ...)`, `DMC = DC = 0 → BUI = 0`.
- **Strict missing-data propagation:** `run_fwi_timeseries(..., strict_missing=True)` never substitutes `0.0 mm` rain or carries stale moisture across a gap. Any missing required input invalidates that day and propagates `gap_affected = True` (`None` outputs) downstream.

---

## 5. Component Verdict

**Verdict: `GO`** — Exact equation fidelity, latitude/hemisphere support, strict missing-data handling, and clean observation-time provenance verified via automated tests and 48-day sequential benchmark.
