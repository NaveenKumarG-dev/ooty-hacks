# Phase 8.3 Runtime & Compute Benchmarks

Measured on Windows 11 laptop CPU workers (Python 3.11.9, PyTorch 2.5.1+cu121 available on RTX 4050 6 GB VRAM; CA wavefront & HiGHS MILP execute CPU-side because `64×64` grids and discrete routing are memory-latency dominated). Full 482-episode suite completed in **226.4 s wall time** across 4 parallel worker processes (`1` Torch thread per worker).

## 1. Per-Episode & Per-Replanning Latency (Track A, 72 ticks / 12 replans)

| Policy | Synth Mean Episode (s) | Hist Mean Episode (s) | Synth Mean Replan (ms) | Hist Mean Replan (ms) | Meets ≤ 2.0 s Cap? |
|---|---:|---:|---:|---:|:---:|
| `none` | 0.030 | 0.037 | — | — | Yes |
| `physics_only` | 0.200 | 0.330 | — | — | Yes |
| `rolling` (legacy default) | 0.229 | 0.358 | ~19 | ~30 | Yes |
| `scheduler_v1` | 1.071 | 2.334 | 80.1 | 179.9 | **Yes** (11× below cap) |
| `predictive_rollout_no_react` | 1.806 | 3.029 | 148.5 | 237.9 | **Yes** (8× below cap) |
| **`predictive_rollout_v1`** | **2.034** | **3.422** | **169.4** | **270.2** | **Yes** (7× below cap) |
| `predictive_robust_v1` | 3.077 | 4.850 | 272.0 | 389.3 | **Yes** (5× below cap) |
| `predictive_mcts_v1` (subset `n=18`) | 4.212 | 7.056 | 368.1 | 573.5 | **Yes** (3× below cap) |

## 2. State Cloning Acceleration

`fast_clone_sim()` shares immutable static terrain/fuel rasters and copies only mutable dynamic CA & resource buffers:

| Fixture | `deepcopy` (ms) | `fast_clone_sim` (ms) | Speedup | Exact Equivalence |
|---|---:|---:|---:|:---:|
| `wind` | 0.93 | 0.32 | **2.9×** | Verified bit-for-bit |
| `veer` | 0.58 | 0.15 | **3.9×** | Verified bit-for-bit |
| `clusters` | 0.56 | 0.14 | **4.0×** | Verified bit-for-bit |
| `inaccessible` | 0.44 | 0.13 | **3.4×** | Verified bit-for-bit |
| `AZ3326110999720190625` | 0.55 | 0.14 | **4.1×** | Verified bit-for-bit |

Switching rollout continuation from `greedy` to `commit_only` additionally cut `predictive_rollout_v1` runtime by **~2.5–3×** (`~4.2–5.8 s → ~1.6–2.0 s` on synthetic fixtures) and `predictive_robust_v1` by **~3.5–4.4×** (`~8.2–10.2 s → ~1.9–2.7 s`).
