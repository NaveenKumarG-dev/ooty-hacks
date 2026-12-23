# Phase 10.2.2 — Separate Local Landscape Layer Report

**Module:** [`fireline/prevent_geospatial/landscape.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/landscape.py)  
**Optical acquisition:** `fetch_sentinel2_veg_indices_optional()` in [`acquisition.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/acquisition.py)

---

## 1. Scientific Design Principles

- **Strictly separate from fire weather:** FWI, NDMI, slope, and land cover are **never** multiplied or summed into an unvalidated composite score.
- **No unvalidated US FBFM40 mapping:** The primary v3 landscape layer reports **native ESA WorldCover 10 m v200 (2021)** classes directly. The provisional FBFM40 crosswalk is retained strictly inside the optional legacy `within_grid_rank_v1` layer.
- **Careful land-cover masking:**
  - `80` Water, `70` Snow/ice, `95` Mangroves/tidal → **`non_burnable` (masked from FWI danger counts & overlay)**.
  - `50` Built-up → **`builtup_wui` ("Built-up / mixed WUI caution")** rather than assuming 100 m display cells are pure non-burnable concrete.
  - `60` Bare / sparse vegetation → **`sparse_bare` ("Sparse / bare — low fuel continuity")**.
  - `10, 20, 30, 40, 90, 100` → **`burnable`** stratified strictly by physical terrain slope (`<15°`, `15–25°`, `25–35°`, `≥35°`).
- **Sentinel-2 L2A optical canopy indices (SCL cloud-masked):**
  - `NDVI = (B08 − B04) / (B08 + B04)` (`10 m` native) — greenness context only.
  - `NDMI = (B08 − B11) / (B08 + B11)` (`20 m` native via `swir16`) — canopy water context only; **explicitly NOT dead 1-h fine fuel moisture**!
  - Masks SCL classes `0, 1, 3, 8, 9, 10, 11` (nodata, defective, cloud shadow, cloud, cirrus, snow).

---

## 2. Live Measured Landscape & Canopy Summaries (3 Distinct Indian Regions)

| Metric | **Mudumalai** (`41.17 km²`) | **Ooty** (`47.64 km²`) | **Gadchiroli** (`45.56 km²`) |
|---|---:|---:|---:|
| **Burnable cells (%)** | `4,092` (`99.9%`) | `3,537` (`86.4%`) | `4,094` (`100.0%`) |
| **Non-burnable masked (water)** | `0` (`0.0%`) | **`24`** (`0.6%`, `0.28 km²`) | `0` (`0.0%`) |
| **Built-up / mixed WUI caution** | `1` (`0.0%`) | **`535`** (`13.1%`, `6.22 km²`) | `1` (`0.0%`) |
| **Sparse / bare** | `3` (`0.1%`) | `0` (`0.0%`) | `1` (`0.0%`) |
| **Dominant WorldCover classes** | Tree `89.2%`, Grass `10.6%` | Tree `55.0%`, Grass `22.0%`, Built-up `13.1%`, Crop `9.4%` | Tree `96.8%`, Grass `2.2%`, Crop `0.8%` |
| **Slope mean / p90 / max** | `6.4° / 14.5° / 30.7°` | **`12.8° / 22.1° / 39.4°`** | `2.4° / 4.8° / 14.3°` |
| **Steep burnable (≥25°)** | `32` (`0.8%`) | **`218`** (`6.2%`) | `0` (`0.0%`) |
| **Sentinel-2 scene ID** | `S2A_43PFN_20261215_0_L2A` | `S2A_43PFN_20261215_0_L2A` | `S2A_44QMH_20261215_1_L2A` |
| **Scene age / cloud / SCL clear** | `8.1 d` / `24.3%` / `100%` | `8.1 d` / `24.3%` / `100%` | `8.1 d` / `0.0%` / `100%` |
| **NDMI mean `[min, max]`** | **`0.070`** `[−0.191, 0.286]` | **`0.195`** `[−0.186, 0.620]` | **`0.240`** `[−0.121, 0.330]` |
| **NDVI mean `[min, max]`** | `0.667` `[0.358, 0.801]` | `0.671` `[0.121, 0.963]` | `0.646` `[0.309, 0.726]` |

*Physical sanity check:* Dry-season-entering Mudumalai scrub/deciduous (`NDMI = 0.070`, `67%` low-moisture pixels) registers noticeably drier canopy water than higher-elevation montane Ooty (`NDMI = 0.195`) and Central Indian Gadchiroli (`NDMI = 0.240`)! Meanwhile Ooty's `24` permanent water cells (Ooty Lake / reservoirs) are cleanly masked out of FWI danger (`4,072` land cells rated `Moderate`, `24` masked) and `535` urban-interface cells carry explicit WUI caution.

---

## 3. Limitations

- Copernicus DEM GLO-30 is a **Digital Surface Model (DSM)** incorporating canopy height offsets (`~5–20 m` over dense forest).
- ESA WorldCover v200 is a **`2021` baseline**; subsequent plantations, clearings, or urbanization are not reflected.
- Sentinel-2 NDMI reflects **scene-date live canopy water**, not real-time dead surface litter moisture, and may be unavailable under persistent monsoon cloud cover (honestly hidden/disabled when absent).

**Verdict: `GO`**
