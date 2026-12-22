# Independent Verification of PyroStack `2023` Reconstruction Metrics (Gate 6)

Recomputed directly from disjoint PyroStack `2023` validation episodes (`10` fires, `ck ∈ {12, 24, 30, 36}` — exact same `corrupt_trajectory` seed & Phase 9 frozen model) via [`scripts/p91_gate1_2_6_audit.py`](../../scripts/p91_gate1_2_6_audit.py) ([`BASELINE_REPRODUCTION.json`](BASELINE_REPRODUCTION.json)).

## Exact Decomposition: All-Cell Persistence vs Genuine New Spread

| Method | `aff_all` IoU (Brier) | **`NEW_ONLY` (unaff @ `t=0`) IoU / AP** | **`FRONT_BAND_2` IoU** | `new_6` AP |
|---|---:|---:|---:|---:|
| **`t0_persistence`** | **0.9437** (0.0032) | **0.0000** / 0.0033 | **0.0000** | 0.0023 |
| `cum_obs_union` | 0.4041 (0.0817) | 0.0281 / 0.0220 | 0.4929 | 0.0023 |
| `latest_obs` | 0.4041 (0.0816) | 0.0281 / **0.5296** | **0.4929** | 0.0023 |
| `physics_only` | 0.9396 (0.0028) | 0.0264 / 0.1984 | 0.0265 | **0.0026** |
| **`generalized_hybrid`** | **0.9437** (**0.0026**) | **0.0575** / 0.2672 | 0.0576 | 0.0025 |

## Critical Scientific Finding
1. **No temporal leakage / no target peeking** — inputs and targets are cleanly separated, and `t0_persistence` never reads future states.
2. **However, Phase 9's headline `affected_now IoU = 0.9508` / `Brier = 0.0019` was overwhelmingly dominated by `t=0` already-affected persistence!** Plain `t0_persistence` (predicting zero growth forever!) already scored **`aff_all IoU = 0.9437` and `Brier = 0.0032`**!
3. **Genuine new-spread reconstruction (`NEW_ONLY`, excluding `t=0` fire footprint):** `generalized_hybrid` doubled `physics_only` IoU (`0.0575` vs `0.0264`, AP `0.2672` vs `0.1984`), while `latest_obs` led `FRONT_BAND_2` IoU (`0.4929`) and `NEW_ONLY` AP (`0.5296`) because noisy direct thermal hits flag active expansions immediately while the broken `0.0019 m/min` Phase 9 transition model under-predicted new cells.
4. **Reporting rule enforced going forward:** Never present cumulative `affected_now` reconstruction IoU (`0.94–0.95`) as future fire-spread prediction IoU (`0.0575`).
