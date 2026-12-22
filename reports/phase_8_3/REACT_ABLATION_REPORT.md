# Phase 8.3 REACT Ablation Report

**Design:** Frozen `phase3_v1` (`logistic+guided_net`, no retraining) compared strictly inside the identical `predictive_rollout` architecture (`predictive_rollout_v1` vs `predictive_rollout_no_react`). Only issue-time REACT/PREVENT candidate generation (`react_growth`, `react_disagreement`, and REACT term in `scheduler_balanced`) changes. Fire physics, fleet, depot, weather, rollout horizon (`18` ticks), continuation (`commit_only`), and objective weights are **100% identical**.

## 1. Matched Results (`B = 5,000` paired bootstrap, `seed = 2026`)

| Cohort | `n` | No REACT Burned (km²) | With REACT Burned (km²) | Δ (`With − No`, km²) | 95% Bootstrap CI | Wins / Losses / Ties | Fire Contacts (No → With) |
|---|---:|---:|---:|---:|---|---|---|
| **Historical 2019/2023 Dev** | **24** | 2.5621 | **2.5308** | **`−0.03125`** | **`[−0.0483, −0.0154]`** | **13 / 3 / 8** | 1/24 → 1/24 |
| Synthetic Controls | 14 | 0.2079 | **0.2050** | `−0.00286` | `[−0.0100, +0.0036]` | 4 / 3 / 7 | 0/14 → 0/14 |

## 2. Scientific Interpretation

1. **Positive signal inside predictive rollout:** Unlike Phase 8.1 (where linear additive blending inside `threat()` yielded an inconclusive `−0.009 km² [−0.024, +0.004]` vs `physics_only`), evaluating REACT-proposed schedules (`react_growth` + `react_disagreement` + `scheduler_balanced`) through the **authoritative nonlinear CA simulator** produced a statistically significant **`−0.03125 km²`** reduction on the 24-incident historical development cohort (**`+27.3%` more avoided area**: `0.1458` vs `0.1146 km²`), with **13 wins vs 3 losses** and zero safety penalty!
2. **Why simulation-gated REACT works better:** On fires where REACT's uncontrolled probability map is misaligned with post-intervention reality, the forward CA rollout simply **rejects** the REACT candidate in favor of `rolling_baseline` or `head_intercept`. On fires where REACT highlights a genuine growth corridor missed by the local `eta` heuristic (e.g., `NM3361010740620190713`, `clusters`), `react_growth` / `react_disagreement` wins the rollout check and cuts burned area!
3. **Important caveat:** These 24 incidents are from the **2019/2023 development cohort** (`phase3_v1` was trained on 2019 and validated on 2023!). Therefore, this strong positive REACT gain **must be re-tested on a strictly independent holdout** (after competition authorization) before claiming out-of-sample REACT superiority.
