# Phase 10.2.2 — Spatial Resolution Integrity Report

**Problem solved:** In legacy `within_grid_rank_v1`, tiny IDW² interpolated ripples (`0.033%` FM1 spread in Ooty; `0.44 m/s` wind spread in Mudumalai) were stretched across `[0, 100]` percentile ranks, creating visually convincing yet scientifically fabricated 100 m weather gradients.

---

## 1. Native Source Resolution vs Visualization Grid

| Data Layer | True Native Resolution | Resampling / Assignment in v3 | Reported Separately in `resolution_metadata`? |
|---|---|---|---|
| **Historical Weather (ERA5)** | `~25 km` (0.25°) | Snapped native Open-Meteo grid cell | Yes (`weather_resolution`) |
| **Operational / Forecast Weather** | `~9–11 km` | Uniform if `1` cell or `ΔFWI < 0.5`; nearest native cell otherwise | Yes (`weather_spatial_mode`, `distinct_native_weather_cells`) |
| **Elevation / Slope / Aspect** | `30 m` (Copernicus DEM GLO-30) | Bilinear elevation → metric UTM central-difference slope | Yes (`terrain_resolution_m: 30`) |
| **Land Cover** | `10 m` (ESA WorldCover v200) | Nearest-neighbour categorical | Yes (`landcover_resolution_m: 10`) |
| **Sentinel-2 NDVI** | `10 m` (B04 / B08) | Bilinear COG window + SCL mask | Yes (`vegetation_resolution_m.ndvi: 10`) |
| **Sentinel-2 NDMI** | `20 m` (B08 / B11) | Bilinear COG window + SCL mask | Yes (`vegetation_resolution_m.ndmi: 20`) |
| **Visualization Output Grid** | `~100–111 m` (`64×64` display mesh) | Exact projected UTM WGS84 bounds | Yes (`output_visualization_resolution_m`) |

---

## 2. Measured Weather-Cell Assignment Behavior

| Region | Display Grid Cell (`m`) | Distinct Native Weather Cells | `ΔFWI` Across Cells | Spatial Mode Emitted |
|---|---:|---:|---:|---|
| **Mudumalai** (live `2026-12-23`) | `100.41 × 100.10` | `2` (`34.98`, `27.96`) | `7.02` | `nearest_native_weather_cell` (both `High`) |
| **Mudumalai** (`2026-06-03` monsoon) | `100.41 × 100.10` | `2` | **`0.08 < 0.5`** | **`uniform_subthreshold_spread`** (uniform `Low`!) |
| **Ooty** (live `2026-12-23`) | `111.45 × 104.36` | **`1`** | `0.00` | **`uniform_single_native_weather_cell`** (uniform `Moderate`!) |
| **Gadchiroli** (live `2026-12-23`) | `106.72 × 104.22` | `4` | `3.22` | `nearest_native_weather_cell` (all `High`) |

No IDW micro-ripple amplification, no synthetic spatial noise, and no implied 100 m meteorological independence anywhere in `cffdrs_fwi_v3`. Both the **UI badge bar**, **map caption**, **provenance panel**, and **cell inspection modal** visibly separate `Fire weather (~9–25 km native)` from `Local landscape (10–30 m native)`.

**Verdict: `GO`**
