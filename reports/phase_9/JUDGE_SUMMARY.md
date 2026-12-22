# Judge Summary — FIRELINE Phase 9

- **Goal:** Build a generalized, BLACKOUT-independent partial-observability & predictive containment engine (`fireline/observability/` + `fireline/contain/generalized.py`) and evaluate it **evaluation-only** on THE BLACKOUT.
- **Strict isolation verified:** Trained exclusively on `10` PyroStack `2019` `wildfire_only` fires and validated on `10` spatially disjoint PyroStack `2023` fires (`id_overlap=0`, `spatial_bbox_overlaps=0`, zero `2024`, zero `D20`, zero `BLACKOUT`).
- **Key Wins:**
  - **Independent Reconstruction (`PyroStack 2023`):** `generalized_hybrid` hit **`Brier=0.0019`, `affected_now IoU=0.9508`** vs `latest_obs` (`0.0407 / 0.3773`) and `spatial_interp` (`0.0242 / 0.6586`), holding `IoU 0.9427–0.9508` across all 7 corruption profiles.
  - **Large-Fire CONTAIN (`PyroStack 2023`):** `generalized_fast` beat `rolling` (`−0.0250 km²`) and Phase 8.3 `predictive_rollout_v1` (`−0.0680 km²`) with **`0` violations** in **`21.0 ms`**.
  - **Regression & Integrity:** **`273/273` pytest PASSED**; all 3 frozen zips and Phase 1 `outputs/blackout/blackout_submission.csv` (`A47446A4...`) byte-for-byte intact.
- **Honest Negative Findings (Zero Cheating / Zero Silent Tuning):**
  - **Zero-shot BLACKOUT domain gap:** PyroStack `2019` (`base_ros_ms=0.005`, `0.875%` positive transitions) is **22× slower** than THE BLACKOUT (`19.7%`), collapsing unadapted `outputs/blackout_generalized/blackout_submission.csv` (`40,960` valid mutation-invariant rows) to `E[aff]=1.0` (`CAL01 AUC=0.5001`). Phase 1's `CAL01`-calibrated submission (`Brier=0.0512, AUC=0.9199`) remains the accurate mission forecast if mission calibration is permitted.
  - **Compact synthetic CONTAIN & rollout safety:** Phase 8.3 `predictive_rollout_v1` remains strongest on `synthetic_14` (`4/14` strict containments); `generalized_marginal`/`strategic` incurred `4` contact violations on `2023` val and are **not** promoted.
- **Verdict:** **`CONDITIONAL GO`** — reusable generalized architecture verified cleanly; production defaults remain untouched.
