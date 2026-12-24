# Cache, State Persistence & Temporal Consistency Verification (Phase 10.8.1)

## 1. Layer-by-Layer Cache & State Audit

| Layer / Store | File | Purpose | Stores Predictions? | Key / Isolation |
|---|---|---|---|---|
| **REACT Satellite Source Cache** | `artifacts/react_satellite_cache/` | Raw Sentinel-2 L2A COGs (`rad=zbo1`), natural RGB PNGs, raw Open-Meteo JSON | **NO** (`prediction_is_cached: false`) | SHA-256 of BBOX, scene ID, date, `rad=zbo1` |
| **REACT Handover Store** | `fireline/react_satellite/service.py` (`self._handovers`) | In-memory `OrderedDict` of `SatelliteContainHandoverContext` | Initial state mask only (`frame_index`) | Unique UUID `sho-<16 hex>` + owner |
| **CONTAIN Scenario Store** | `fireline/contain_interactive/service.py` (`self._scenarios`) | In-memory `OrderedDict` of `InteractiveScenario` | **NO** (initial arrays only) | Unique UUID `cs-<16 hex>` + owner |
| **CONTAIN Simulation Results** | `fireline/contain_interactive/service.py` (`self._run_results`) | In-memory `OrderedDict` of executed run outputs | Results keyed **only** by fresh `run_id` | **ZERO result reuse across runs** — every run invokes `WildfireSimEnv` fresh |
| **CONTAIN Overlay PNG Cache** | `res["_png_cache"]` | LRU (`≤400`) of rendered frame PNGs **scoped strictly inside one `run_id`** | Rendered images for that single run only | `(step_index, kind)` inside that `run_id` |
| **Frontend `sessionStorage`** | `fireline_react_handover` (`main.jsx`) | Preserves active handover across page refresh | Stores metadata JSON (`handover_id`, timestamps) | Cleared cleanly by `Clear handover` or loading another scenario |

> **Result:** Repeated identical outcomes (`0.07 → 0.30 vs 0.17 km²`, `+0.13 km²`, `56.52%`, `18/18`, `0` violations; and `2.24 → 3.56 vs 3.52 km²`, `+0.04 km²`, `3.03%`, `11/11`, `1` violation) arise strictly from **deterministic execution on identical inputs and `seed=2026`**, NOT stale result caching.

---

## 2. Temporal & Geographical Handover Consistency (`T0` vs `+12h` vs `+24h`)

Measured directly by [`scripts/p10_8_1_verify_matrix.py`](../../scripts/p10_8_1_verify_matrix.py):

| Property | `T0` (`frame_index=0`) | `+12h` (`frame_index=1`) | `+24h` (`frame_index=2`) | Match? |
|---|---|---|---|---|
| **CRS** | `EPSG:5070` | `EPSG:5070` | `EPSG:5070` | **EXACT** |
| **Affine Transform** | Identical | Identical | Identical | **EXACT** |
| **Computation Bounds (WGS84)** | Identical | Identical | Identical | **EXACT** |
| **`valid_mask_100m` SHA-256** | `3431383721510cf1` | `3431383721510cf1` | `3431383721510cf1` | **EXACT** |
| **`fuel_code_40` SHA-256** | `1a5647247aefd542` | `1a5647247aefd542` | `1a5647247aefd542` | **EXACT** |
| **`elevation_m` SHA-256** | `9444a8e13aee65c8` | `9444a8e13aee65c8` | `9444a8e13aee65c8` | **EXACT** |
| **`state_mask_100m` SHA-256** | `7f20f2f69d56c77c` | `69f0d696ff132a12` | `c98f17a69a498ddf` | **DISTINCT (Expected)** |
| **Initial Cells / Area** | **`7` / `0.07 km²`** | **`224` / `2.24 km²`** | **`286` / `2.86 km²`** | **DISTINCT (Expected)** |
| **Observation Timestamp (`obs:`)** | `2023-08-15T19:13:02.783000Z` | `2023-08-15T19:13:02.783000Z` | `2023-08-15T19:13:02.783000Z` | **EXACT** |
| **Effective Start Timestamp** | **`2023-08-15T19:13:02.783000Z`** | **`2023-08-16T07:13:02.783000Z`** | **`2023-08-16T19:13:02.783000Z`** | **EXACT** |
| **End of 12h CONTAIN Run** | `2023-08-16T07:13:02.783000Z` | `2023-08-16T19:13:02.783000Z` | — | **EXACT** |
| **`future_ground_truth_included`** | `false` | `false` | `false` | **SAFE** |
