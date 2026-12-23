# Phase 10.2 — India Domain Compatibility Assessment

- **Compatibility Verdict:** **`CONDITIONAL GO` (Experimental / Geographically Unvalidated)**

## Findings
1. **`within_grid_rank_v1` executes cleanly** on real Indian inputs (`EPSG:32643`, Mudumalai & Nilgiris), with zero model modifications and zero NaN/crash failures.
2. **Terrain (`slope_deg`)** from Copernicus DEM GLO-30 is physically compatible worldwide.
3. **Weather** from Open-Meteo is globally available at ~9–11 km native resolution (coarse relative to 100 m cells; explicitly disclosed).
4. **Key scientific gaps (disclosed prominently in UI & API):**
   - **No validated Indian FBFM40 fuel map** is publicly available; Phase 10.2 uses a transparent, conservative **provisional ESA WorldCover 10 m → Scott & Burgan (2005) FBFM40 crosswalk** (`10→161 TU1`, `20→142 SH2`, `30→102 GR2`, `40→101 GR1`, `50→91 NB1`, `60→99 NB9`, `80→98 NB8`, `90→103 GR3`).
   - **No observed Indian `dead_fm_1h_pct` product**; Phase 10.2 computes the **Simard (1968) / USDA NFDRS EMC proxy** from Open-Meteo `T` and `RH` (never substituting NDVI or soil moisture).
   - **Phase 6.1 learned models (`unet_core_sp`, etc.)** remain intentionally **disabled** for India because they were trained solely on 2019 CONUS PyroStack cubes and require 48 HRRR/LANDFIRE features.
   - **Absolute ignition probability remains `null` (`unavailable`).**
5. **UI Safeguard:** Amber badge **`Experimental · Unvalidated for India`** is always displayed alongside **`Model: within_grid_rank_v1`** and **`Ignition prob: Unavailable (null)`**.
