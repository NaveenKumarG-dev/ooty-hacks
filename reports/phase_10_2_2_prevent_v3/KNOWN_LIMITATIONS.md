# Phase 10.2.2 — Known Limitations & Open Blockers

---

## 1. Scientific Limitations

1. **EFFIS/GWIS thresholds are NOT locally calibrated for India:** The `effis_gwis_harmonized_2021_6class` breakpoints (`11.2 / 21.3 / 38.0 / 50.0 / 70.0`) are European/global standards. Indian deciduous/montane/grassland fire-danger thresholds require empirical calibration against Indian fire detections.
2. **Ignition probability remains `null`:** No calibrated regional ignition model is deployed (`"Calibrated ignition probability is not available for this region."`). FWI is fire-weather severity, NOT ignition probability.
3. **Coarse native weather resolution (`~9–25 km`):** Open-Meteo ERA5 (`~25 km`) and operational NWP (`~9–11 km`) do not resolve local valley/ridge wind channeling, katabatic flows, or convective rain cells. No topographic lapse-rate correction is applied in v3 (avoiding unvalidated year-round `−6.5 °C/km` assumptions).
4. **Drought Code (`DC`) spin-up bias at `120 d`:** In dry tropical Mudumalai (`2026-03-15`), `120 d` `FWI` is within `−1.2%` of `365 d`, but deep `DC` is still `−176.9` (`−20.5%`) low (`686.8` vs `863.7`). Full `DC` convergence requires `180–240 d` (configurable via `spinup_days`).
5. **Canopy optical moisture (`NDMI`) ≠ dead fine fuel moisture:** Sentinel-2 `NDMI` (`20 m`, scene-date only) tracks live canopy water content; cloud-covered monsoon scenes yield unavailable `NDMI`.
6. **DSM & 2021 land-cover lag:** Copernicus DEM GLO-30 includes canopy height (`~5–20 m`); ESA WorldCover v200 dates from `2021`.
7. **Mixed urban / WUI cells:** WorldCover `Built-up (50)` cells at `~100 m` display scale can contain structures mixed with vegetation; flagged as `Built-up / mixed WUI caution` rather than purely burnable or non-burnable.
8. **Legacy relative layer retained with caveat:** `within_grid_rank_v1` remains available strictly as an optional 7th comparison layer with its unvalidated `WorldCover → FBFM40` crosswalk and forced `~20%` bands.
9. **Default Mudumalai BBOX is NOT an official protected-area boundary.**

## 2. Technical Blockers / Operational Caveats

1. **Transient AWS S3 `/vsicurl/` COG truncations:** Under congested connections, `Copernicus_DSM_COG_10_*.tif` occasionally returned truncated tile reads (`TIFFFillTile`). Mitigated with 3-attempt backoff and clean `DataAcquisitionError` (`HTTP 502`); disk caching makes offline demos immune (`42–390 ms`).
2. **Pre-existing servers on ports `5173` / `8000`:** During browser verification, older processes held ports `5173`/`8000`; fresh v3 instances were verified on `127.0.0.1:8005` and `127.0.0.1:5175`.
3. **Cache freshness:** Operational cached weather bundles older than `6 h` are explicitly flagged `is_stale_forecast = true` and must never be presented as live current forecasts.

## 3. Governance & Licensing Blockers

1. **Pre-existing `D:\Pyro Gaurd` reuse unresolved:** No main-hackathon rules PDF is present in `hackathon_details/` confirming whether pre-existing datasets (`wildfire_events.parquet`), models, or code from `D:\Pyro Gaurd` may be used. Option A completely avoids this blocker (`0` files imported).
2. **Labeled Indian fire occurrence data (`ROC-AUC`/`PR-AUC`):** Requires authorized NASA FIRMS `MAP_KEY` (or organizer-approved dataset) before local threshold calibration or Option C ignition training can begin.
3. **Open-Meteo commercial terms:** Open-Meteo's free tier is CC BY 4.0 / non-commercial; commercial deployment would require a paid API key or direct Copernicus CDS / IMD feed.
