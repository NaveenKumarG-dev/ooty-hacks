# Phase 10.2 — Environmental Data Source Report

All selected sources are **publicly accessible, zero-auth, zero-cost, and verified live (`200 OK`)** over India (Mudumalai & Nilgiris):

| Layer | Provider | Native Resolution | Auth | License | Live Verification |
|---|---|---|---|---|---|
| **Elevation / Slope / Aspect** | Copernicus DEM GLO-30 (AWS Open Data COG) | `30 m` | None | Free public access w/ attribution | `200 OK` (`3.3 s` window read; Mudumalai `793.7–1,250.6 m`) |
| **Land Cover** | ESA WorldCover 10 m v200 (2021, AWS Open Data COG) | `10 m` | None | CC BY 4.0 | `200 OK` (`2.1 s` window read; Mudumalai `88.9%` tree cover) |
| **Weather** | Open-Meteo Forecast/Nowcast API (5 BBOX pts + trailing 24 h) | `~9–11 km` | None | Open-Meteo non-commercial / CC BY 4.0 | `200 OK` (`1.6 s`; `T`, `RH`, `Td`, `P`, `ws10`, `wd10`, `precip24h`) |
| **Vegetation Context (optional)** | Sentinel-2 L2A (Element84 Earth Search STAC, B04/B08) | `10 m` | None | Open Copernicus | `200 OK` (Scene `S2A_43PFN_20261215_0_L2A`, cloud `24.3%`, NDVI `0.667`) |
| **Basemap Tiles** | Esri World Imagery / OpenTopoMap / OpenStreetMap / Offline Grid | Tile pyramid | None | Provider attribution displayed | All `200 OK` (`1.1–1.7 s`); Offline Grid = zero network |

No API keys are required or stored in frontend or backend source code.
