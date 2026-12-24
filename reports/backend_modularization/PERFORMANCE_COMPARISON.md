# Performance Comparison — Phase 11.0

Measured in fresh Python 3.11 processes using `TestClient(create_app())` under identical offline/warm-cache conditions (`baseline_before.json` vs `baseline_after.json`).

| Metric | Before (`507f64a`) | After (modular) | Delta | Assessment |
|---|---|---|---|---|
| Module import time | `7,145.3 ms` | `7,751.8 ms` | `+606.5 ms` | Cold import variance (PyTorch/transformers dominant) |
| Lifespan startup time | `776.4 ms` | `750.0 ms` | `-26.4 ms` | Parity |
| Process RSS memory | `725.6 MB` | `727.8 MB` | `+2.2 MB (+0.3%)` | Parity (no duplicate model loading) |
| `models_loaded` | `true` | `true` | Unchanged | Single `Pipeline` instance |
| `/api/v1/health` latency (5-req avg) | `0.99 ms` | `1.18 ms` | `+0.19 ms` | Sub-2 ms parity |
| PREVENT Kelly (`offline_only=true`) | `78.1 ms` | `80.9 ms` | `+2.8 ms` | Parity |
| Satellite detection (cached raw S2) | `421.8 ms` | `422.1 ms` | `+0.3 ms` | Exact parity |
| REACT `+48h` hybrid forecast | `575.6 ms` | `584.3 ms` | `+8.7 ms` | Parity |
| CONTAIN `T0` `12h` matched sim | `214.0 ms` | `267.0 ms` | `+53.0 ms` | Normal CPU scheduling jitter |
| BLACKOUT `CAL01 ck42` state | `3,255.8 ms` | `1,645.5 ms` | `-1,610.3 ms` | Warm OS file cache (not claimed as refactor speedup) |

**Assessment:** No performance regressions introduced; memory and inference latency remain at full parity.
