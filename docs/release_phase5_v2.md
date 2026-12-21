# Release & Offline Inference Guide — `phase5_v2`

- **Archive path:** `releases/phase5_v2.zip`
- **Size:** `2,654,941` bytes (`2.53 MB`)
- **Archive SHA-256:** `031a19294d27e0e76c1c5841c8dacd3d7087f2143ef141502510d52d076a13b8`
- **Manifest:** `reports/phase_5/release.json` (`15` files; `0` mismatches against archive and `spatial_freeze.json`)
- **Separate from `phase3_v1.zip`:** Both bundles coexist cleanly; omitting `--version` keeps `phase3_v1` as default.

## Verify & Extract (PowerShell)

```powershell
$actual = (Get-FileHash -Algorithm SHA256 releases\phase5_v2.zip).Hash.ToLower()
$expected = (Get-Content reports\phase_5\release.json | ConvertFrom-Json).sha256
if ($actual -ne $expected) { throw "SHA-256 mismatch: $actual != $expected" }
Expand-Archive -Path releases\phase5_v2.zip -DestinationPath artifacts\models -Force
```

## Offline Inference CLI (Standard & Compact Canonical NPZs)

Phase 5 resolved the Phase 3 compact NPZ incompatibility in `scripts/predict_phase3.py:load_input()`, which now decodes both `compact_v1` (`hr_weather_data`/`lr_weather_data`) and standard canonical NPZ archives identically:

```powershell
$PY = "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe"

# Default (phase3_v1)
& $PY -m scripts.predict_phase3 `
  artifacts\processed\compact_conus\historical\pyrostack_AR3584609352320190422_g64x64_100m.npz `
  out_v1.npz --issue 2019-04-22T19:00:00Z --hours 24

# Opt-in Phase 5 candidate (phase5_v2 = expanded_fusion)
& $PY -m scripts.predict_phase3 `
  artifacts\processed\compact_conus\historical\pyrostack_AR3584609352320190422_g64x64_100m.npz `
  out_v2.npz --issue 2019-04-22T19:00:00Z --hours 24 --version phase5_v2
```

## Python API

```python
from pathlib import Path
from scripts.predict_phase3 import load_input
from fireline.refinement.spatial import predictor, Refined
from fireline.refinement.ignition import recorded_start

sample = load_input(Path("artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz"))
pred_v2 = predictor("phase5_v2").predict_canonical(sample, sample.metadata.fire_timestamps_utc[0], hours=24)
hazard_study = Refined(variant="hazard")
```

For Oregon recorded-start circle-day estimation, call `recorded_start(site, day, weather)` with 30 consecutive local dates ending `D-2`. Output keeps `ignition_probability = None` and reports `recorded_start_probability` separately.

## Integration Examples

- [`integration/docs/PHASE5.md`](../integration/docs/PHASE5.md)
- [`integration/mocks/phase5/react.json`](../integration/mocks/phase5/react.json) (validated against `tests/contracts/react_v1.json`)
- [`integration/mocks/phase5/odf.json`](../integration/mocks/phase5/odf.json) (`roseburg`, `2023-07-15`, `recorded_start_probability = 0.359053`, `ignition_probability = null`)
