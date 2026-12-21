# FIRELINE AI Team Integration Guide (`v1.0.0`)

## 1. Required Adapter Interfaces

The backend wraps existing `fireline` entry points without modifying physics or model thresholds:

| Module | Existing Entry Point | Notes |
| :--- | :--- | :--- |
| Standard canonical loading | `fireline.data.preprocess.load_canonical_sample_npz` + `from_canonical` | Works on `artifacts/processed/historical/*.npz` |
| Compact canonical loading | `fireline.react.benchmark._load_incident_for_sim` | **Workaround required:** `predict_phase3.py` currently raises `TypeError` on compact archives storing `hr_weather_data`/`lr_weather_data` |
| REACT inference | `fireline.predictive.forecast.Predictor.predict(sc, wx, frp, hours)` | Returns immutable `Prediction` dataclass (~229 ms median CPU) |
| PREVENT susceptibility | `fireline.predictive.prevent.environmental_vulnerability(...)` | Returns `Vulnerability` dataclass (`ignition_probability=None`) |
| PREVENT proxy (diagnostic) | `fireline.predictive.prevent.FireDayProxy.score(..., calibrated=False)` | Raw scores recommended; XGBoost Platt slope is `-0.3315` |
| Physics simulation | `fireline.react.environment.WildfireSimEnv` | `reset()`, `step(weather)`, `apply_intervention(...)`, `serialize()`, `deserialize()` |

## 2. Output Serialization Responsibilities

- Convert `np.nan` and `np.inf` (e.g., unreached `arrival_time_min`) to JSON `null` using `integration/schemas/python/geo.py:array_to_json_grid`.
- Keep row-major `64 × 64` orientation (`row 0` = north/top).
- Convert `EPSG:5070` geometries to WGS84 `EPSG:4326` `[lon, lat]` via `pyproj.Transformer(..., always_xy=True)`.
- Always propagate `grid_north_offset_deg` wind rotation when ingesting true-north meteorological winds onto projected grids (`fireline/react/benchmark.py:grid_north_offset`).

## 3. Model Versioning & Backward Compatibility

- Freeze model identifiers under `model_version: "phase3_v1"` with SHA-256 checksums pinned in `reports/phase_3/react_freeze.json` and `reports/phase_3/release.json`.
- Any threshold change, model swap (e.g., switching `guided_net` → `direct_net`), or retraining requires a new version tag (e.g., `phase3_v2`), **never** overwriting `phase3_v1`.
- Preserve `ignition_probability = None` until an authoritative discovery-independent ignition dataset with negative weather days is available.

## 4. Pending Phase 4 `CONTAIN` Decisions (AI Team Action Items)

1. Confirm canonical **agent movement & travel-speed units** (cells per 10-min step vs m/s on terrain/roads).
2. Define exact **dose-to-suppression curves** for `water` and `retardant` (currently assumed half-lives of `90 min` and `240 min`).
3. Decide whether `burnout` will be implemented with explicit ignition/fuel consumption or remain excluded from Phase 4.
4. Define **containment progress metric** formula (e.g., % of active perimeter adjacent to burned-out/firebreak/non-burnable cells).
5. Agree on **uncertainty-aware dispatch policy** input (`gated` vs `direct_net` probabilities + binary entropy).
6. Finalize authorization & protocol before opening the **locked 2024 holdout** (104 wildfire incidents).
