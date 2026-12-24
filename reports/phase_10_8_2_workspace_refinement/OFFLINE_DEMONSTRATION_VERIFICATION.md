# Offline Demonstration Verification — Phase 10.8.2

## 1. Test Methodology

Executed end-to-end inside `frontend/test/e2e_phase10_8_2_workspace.mjs` (Case 9, `1440×900` viewport) using Playwright request interception (`page.route("**/*")`) that **aborts every non-localhost request** (all external map tiles, STAC endpoints, external weather APIs, and CDNs).

Only `http://127.0.0.1`, `http://localhost`, `data:`, and `blob:` were permitted.

## 2. Verified Offline Flow

1. Opened `http://127.0.0.1:5173/` → **`Mission Control`** loaded with green `API connected` and `Offline source ready` badge.
2. Clicked **`Launch Kelly Fire replay`** → opened PREVENT `Historical replay` (`2023-08-14`).
3. Selected built-in **`Grid`** basemap and clicked **`Run risk analysis`** → executed genuine CFFDRS/FWI v3 calculation from cached ERA5 raw inputs (`FWI 57.82 Extreme`).
4. Clicked **`Continue to satellite detection`** → switched to REACT Satellite with Kelly BBOX and `2023-08-15` scene.
5. Selected **`Grid`** basemap and clicked **`Run detection`** → executed live CPU **SegFormerWildfire v1.1** inference on cached raw Sentinel-2 L2A bands (`34 px`, `1.36 ha`).
6. Opened **`Env/Compat`**, selected **`+48h`**, ran **`logistic+guided_net`** spread forecast (`4.62 km²`).
7. Kept **`T0 observed (0.07 km²)`** selected, clicked **`Open in CONTAIN`**, switched to **`Grid`** basemap, ran `12 h` matched `aniso` simulation → **`0.30 vs 0.17 km²`, `+0.13 km²`, `56.5%`, `18/18`, `Violations 0`**.

## 3. Results & Honest Distinction

- **External requests blocked:** **`42`**
- **Page errors:** **`0`**
- **Console errors (excluding expected aborted external tiles):** **`0`**
- **Failed local API requests:** **`0`**
- **Evidence screenshot:** `screenshots/after_08_offline_contain_grid_1440x900.png`
- **Cached source vs live computation:** Only raw environmental/satellite source inputs are cached; PREVENT FWI, SegFormer segmentation, REACT spread forecast, and CONTAIN matched optimization all execute live on CPU during the rehearsal.
- **Current-day limitation:** Current-day Mudumalai analysis requires internet access when local weather cache is absent or stale.
