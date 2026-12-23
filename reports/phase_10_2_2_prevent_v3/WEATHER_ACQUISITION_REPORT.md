# Phase 10.2.2 — Historical & Forecast Weather Acquisition Report

**Module:** [`fireline/prevent_geospatial/weather_v3.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/weather_v3.py)  
**Allowlisted hosts added in [`spec.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/spec.py):** `archive-api.open-meteo.com`, `previous-runs-api.open-meteo.com` (alongside existing `api.open-meteo.com`).

---

## 1. Three-Segment Temporal Architecture

| Segment | Endpoint | Role | Native Spatial Scale | Provenance Tag |
|---|---|---|---|---|
| **Historical spin-up** | `archive-api.open-meteo.com/v1/archive` | ERA5 reanalysis up to `min(target_date, UTC_today − 6 d)` | `~25 km` (0.25° ERA5) | `reanalysis_era5` |
| **Lag gap bridge** | `previous-runs-api.open-meteo.com/v1/forecast` | Covers ERA5 `~5–6 d` publication lag (operational mode only) | `~9–11 km` | `gap_bridge_previous_runs` |
| **Operational & forecast** | `api.open-meteo.com/v1/forecast` | Current + `+24 / +48 / +72 / +96 h` (`past_days=2, forecast_days=5`) | `~9–11 km` | `forecast_open_meteo` |

### Merge Precedence & Deduplication Verification (Measured Live, `2026-12-23`)
Across all three live Indian regions:
- `total_unique_hours`: **`3,048`** (`127 days × 24 h`, covering `120 d` spin-up + `2 d` trailing-precip cushion + `4 d` forecast + `1 d` current)
- `duplicate_timestamps_merged`: **`192`** overlapping hours cleanly deduplicated
- `values_upgraded_by_higher_priority_source`: **`960`** fields cleanly upgraded (`reanalysis_era5` priority `3` > `gap_bridge_previous_runs` `2` > `forecast_open_meteo` `1`)
- Daily composition (`125 days`): **`115` `reanalysis_era5` + `6` `gap_bridge_previous_runs` + `4` `forecast_open_meteo` = `0` missing days, `0` partial precip days!**
- Historical causal replay (`121 days`): **`121` `reanalysis_era5`, `0` missing, `0` future requests!**

---

## 2. Temporal Causality & Missing-Hour Protection

- **Strict historical causality:** When `analysis_date` is set (e.g., `2026-03-15`, `2026-06-03`, `2026-07-15`), `weather_v3.py` NEVER queries `forecast` or dates after `analysis_date`, and marks horizons `24/48/72/96 h` `available: false` with an explicit causal explanation.
- **Trailing 24-hour precipitation guard:** Sums the 24 hourly values ending at 12:00 LST inclusive (`[t_noon − 23h .. t_noon]`). Requires **`≥ 22 / 24`** valid finite hours; otherwise marks `precip_mm = None` (verified by unit test dropping 5 hours → `missing_days = 1`, never treated as `0 mm`).
- **Standard 12:00 LST vs Afternoon-Peak (`T_max`/`RH_min`) comparison:**

| Region / Date | Standard 12:00 LST FWI | Separate Afternoon-Peak FWI (`T_max / RH_min`) | Δ (Peak − 12:00 LST) | Origin |
|---|---:|---:|---:|---|
| Mudumalai live `2026-12-23` | `27.96` (High) | `45.78` (`30.3°C / 16%`) | **`+17.82`** | `gap_bridge_previous_runs` |
| Mudumalai live `+72 h` (`2026-12-26`) | `26.46` (High) | `29.31` | `+2.85` | `forecast_open_meteo` |
| Ooty live `2026-12-23` | `15.29` (Moderate) | `19.46` | `+4.17` | `gap_bridge_previous_runs` |
| Gadchiroli live `2026-12-23` | `29.57` (High) | `30.76` | `+1.19` | `gap_bridge_previous_runs` |
| Mudumalai hist `2026-03-15` | `58.63` (Extreme) | `60.46` (`30.9°C / 19%`) | `+1.83` | `reanalysis_era5` |
| Mudumalai hist `2026-06-03` | `0.04` (Low) | `0.14` (`24.4°C / 78%`) | `+0.10` | `reanalysis_era5` |

> [!IMPORTANT]
> Look at Mudumalai `2026-12-23`: naive substitution of `T_max / RH_min` would have inflated FWI by **`+17.82`** (jumping **High → Very High**!), confirming why separating standard 12:00 LST from afternoon-peak diagnostics is scientifically essential.

---

## 3. Native Open-Meteo Grid Snapping & Multi-Cell Coverage

| Region (`~6.4×6.4 km`) | Probe Points | Distinct Native Cells Returned | Snapped Coords & Model Elevations |
|---|---:|---:|---|
| **Mudumalai** | `5` | **`2`** | `(11.6344, 76.5684, 910 m)`, `(11.5641, 76.5804, 1083 m)` |
| **Ooty** | `5` | **`1`** | `(11.4236, 76.6845, 2220 m)` |
| **Gadchiroli** | `5` | **`4`** | `(20.0000, 80.2800, 299 m)`, `(19.9297, 80.1998, 247 m)`, `(19.9297, 80.2897, 289 m)`, `(20.0000, 80.1900, 282 m)` |

---

## 4. Provider Failure Resilience

- Observed transient AWS S3 COG truncation (`TIFFFillTile:Read error ... got 200202 bytes, expected 2521487`) during live testing on Copernicus DEM tile `N11_00_E076_00`.
- Hardened `_reproject_tiles_to_utm()` in `acquisition.py` with 3-attempt exponential-ish backoff (`1.0 s`, `2.0 s`), `GDAL_HTTP_TIMEOUT=30`, `GDAL_HTTP_MAX_RETRY=3`, `GDAL_HTTP_MULTIRANGE=NO`, and clean `DataAcquisitionError` wrapping (HTTP `502`, never an unhandled `500`).
- Open-Meteo requests enforce strict `ALLOWED_HOSTS` allowlist and raise `DataAcquisitionError("WEATHER_FETCH_FAILED", ..., 502)` with **zero synthetic weather fallbacks**.

**Verdict: `CONDITIONAL GO`** — Live acquisition, deduplication, causality, and missing-hour checks are rock-solid. Caveat: transient AWS S3 `/vsicurl/` read truncations can still fail a cold DEM download after 3 retries on congested connections (mitigated for demos by disk caching).
