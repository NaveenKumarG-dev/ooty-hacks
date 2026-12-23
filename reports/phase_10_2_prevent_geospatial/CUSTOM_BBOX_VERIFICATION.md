# Phase 10.2 — Custom BBOX Verification Report (Ooty / Nilgiris Ridge)

Verified both via direct pipeline execution and in real Chrome ([`05_risk_custom_ooty_bbox.png`](screenshots/05_risk_custom_ooty_bbox.png)).

| Field | Default Mudumalai | Custom Ooty / Nilgiris (`[76.68, 11.38, 76.745, 11.44]`) |
|---|---|---|
| Projected Extent & Area | `6,426.1 × 6,406.5 m` (`41.17 km²`) | `7,133.1 × 6,679.1 m` (`47.64 km²`) |
| Actual Resolution | `100.41 × 100.10 m` | `111.45 × 104.36 m` |
| Elevation (DEM 30 m) | `793.7 – 1,250.6 m` | **`1,988.6 – 2,625.8 m`** |
| WorldCover Masked (Built-up / Water / Bare) | `4` cells | **`559` cells** (`535` built-up + `24` water!) |
| Valid Burnable Cells | `4,092` | `3,537` (`707/709/706/708/707` per band) |
| Open-Meteo Temp / RH / Wind | `27.47 °C` / `39.2%` / `3.05 m/s` (`72°`) | **`19.19 °C` / `50.4%` / `1.32 m/s` (`29°`)** |
| Simard EMC 1-h Dead FM proxy | `7.30%` | **`9.67%`** |
| Mean S2 NDVI (context) | `0.667` | **`0.671`** |
| Stale Overlay Cleared on Edit | — | **Yes (verified in browser)** |
| Cold Acquisition / PREVENT ms | `34.3 s` / `11.4 ms` | **`15.2 s` / `9.7 ms`** |

Confirms **zero synthetic fallback**, **zero stale-result reuse**, and real physical differentiation across elevation, urban/water masks, and meteorology.
