# Release & Offline Inference Guide — `phase3_v1`

## Bundle Verification

- **Archive path:** `releases/phase3_v1.zip`
- **Size:** `2,239,595` bytes (`2.24 MB`)
- **Archive SHA-256:** `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf`
- **Manifest:** `reports/phase_3/release.json` (`17` files; all 8 REACT checkpoint/config hashes cross-verified against `reports/phase_3/react_freeze.json`).
- **Contains no raw datasets or source observations.**

### Bundle Contents (`phase3_v1/`)

| File | Role |
| :--- | :--- |
| `config.json` | Schema version, 28 channels, 23 summary features, frozen thresholds, calibration params, 2019 `full_train` physics params |
| `logistic.json`, `lightgbm.txt`, `xgboost.ubj` | Growth-gate classifiers (`logistic` selected) |
| `guided_net.pt`, `direct_net.pt` | Full-train spatial U-Net checkpoints (`guided_net` selected; 69,613 params) |
| `guided_tree.txt`, `direct_tree.txt` | Full-train LightGBM spatial alternatives |
| `prevent.json`, `prevent_lightgbm.txt`, `prevent_xgboost.ubj` | Lagged UCI #547 `FireDayProxy` checkpoints (diagnostic only; not ignition probability) |
| `folds/{direct,guided}_net_fold{0,1,2}.pt` | Cross-fitted fold checkpoints for reproducibility |

### Verify Integrity (PowerShell)

```powershell
$actual = (Get-FileHash -Algorithm SHA256 releases\phase3_v1.zip).Hash.ToLower()
$expected = (Get-Content reports\phase_3\release.json | ConvertFrom-Json).sha256
if ($actual -ne $expected) { throw "SHA-256 mismatch: $actual != $expected" }
```

### Extract for Offline Deployment

```powershell
Expand-Archive -Path releases\phase3_v1.zip -DestinationPath artifacts\models -Force
```

This creates `artifacts\models\phase3_v1\...` with no network access required.

---

## Offline Inference CLI (Standard Canonical Samples)

> **Important compatibility note:** `scripts/predict_phase3.py` expects a **standard** canonical NPZ + JSON sidecar containing `weather_data` and `weather_valid_mask` (e.g., `artifacts/processed/historical/*.npz`). **Compact** canonical NPZs (`artifacts/processed/compact_conus/historical/*.npz`) store native-resolution weather under `hr_weather_data`/`lr_weather_data` plus `operational_domain_mask`/`eval_fire_valid_mask` and will raise `TypeError: CanonicalSample.__init__() got an unexpected keyword argument 'operational_domain_mask'` if passed directly to `scripts/predict_phase3.py`. Use the Python API below (`_load_incident_for_sim` + `Predictor.predict()`) for compact archives.

```powershell
$env:PYTHONPATH = "."
$PY = "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe"

& $PY scripts\predict_phase3.py `
  artifacts\processed\historical\pyrostack_AR3584609352320190422_g64x64_100m.npz `
  out_forecast.npz `
  --issue 2019-04-22T19:00:00+00:00 `
  --hours 48 `
  --models artifacts\models\phase3_v1
```

Outputs saved to `out_forecast.npz`: `hours`, `growth_probability`, `new_burn_probability`, `new_burn_mask`, `cumulative_mask`, `uncertainty` (Shannon entropy bits), `model`, `weather_mode` (`"issue_persistence"`), `issue`, `valid_terrain`, `transform`, `crs`.

---

## Python API

```python
from fireline.predictive import Predictor, environmental_vulnerability

# 1. REACT issue-time forecast (standard 64x64 @ 100m SimulationScenario + WeatherState)
predictor = Predictor("artifacts/models/phase3_v1")
pred = predictor.predict(scenario, weather_state, frp=frp_array, hours=48)

# 2. PREVENT relative environmental susceptibility (ignition_probability is always None)
vuln = environmental_vulnerability(
    fuel_model_40=fuel_40,
    slope_deg=slope_deg,
    dead_fm_1h_pct=m1_pct,
    wind_speed_ms=ws_ms,
    temperature_c=temp_c,
    precipitation_24h_mm=rain_24h_mm,
)
```

## Verified Smoke Check (2026-12-21)

- Archive extracted to a temporary directory; all **17/17** internal member hashes matched `release.json`, all **8/8** REACT hashes matched `react_freeze.json`, and all **11/11** disk checkpoint hashes matched `release.json`.
- On `pyrostack_AR3584609352320190422_g64x64_100m.npz` (`--issue 2019-04-22T19:00:00+00:00`):
  - Archive-extracted CLI matched disk CLI **bit-for-bit (`atol = 0`)**.
  - `growth_probability` (12/24/36/48 h): `[0.666937, 0.714720, 0.756619, 0.794268]`.
  - `new_burn_mask` pixel counts: `[0, 315, 407, 516]` (12 h gated off because `0.666937 < 0.67`).
  - Prefix consistency: `max |p48[:1] − p12| = 1.19e-7`, `max |p48[:2] − p24| = 0.0`.
- End-to-end CPU `Predictor.predict()` latency across 20 measured 2019 calls (after 1 warmup call at `428.09 ms`): **median `229.28 ms`**, **p95 `285.37 ms`**.
