# Phase 10.2.3 — Known Limitations

1. **Upstream NWP Issuance Time:** Open-Meteo `/v1/forecast` does not expose upstream model-run issuance timestamps; `forecast_issue_time_utc` is explicitly `null` (`Not supplied`), and `data_retrieved_utc` records retrieval time separately.
2. **External Threshold Calibration:** EFFIS/GWIS 2021 FWI thresholds are externally established and not locally calibrated for Indian ecosystems.
3. **Coarse Weather Resolution:** Native weather grids span `~9–25 km` (ERA5/NWP); the `64×64` display grid masks to land without creating independent 100 m weather measurements.
4. **Fine Fuel Moisture Estimate:** `DFMC` is estimated from `FFMC` (Van Wagner & Pickett 1985), not directly measured in the field.
5. **Ignition Probability Unavailable:** Remains `null` (`Unavailable`).
6. **External Tiles Offline:** Satellite/Topo/Street tiles require internet; honest provider-error banner offers one-click `Switch to Grid`.
7. **Proposed Default Boundary:** Mudumalai BBOX disclaimer applies only to the default BBOX (not custom BBOXes).
