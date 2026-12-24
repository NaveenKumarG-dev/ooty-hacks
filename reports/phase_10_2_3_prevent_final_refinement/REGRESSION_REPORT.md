# Phase 10.2.3 — Regression Report

- **Full Regression Suite (`py -3.11 -m pytest -ra -q`):** **`298 / 298 PASSED`** (exit code `0`, **`1m46s`**).

- **Frozen Artifacts Verification:**
  - `outputs/blackout/blackout_submission.csv`: **SHA-256 `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` (EXACT MATCH)**
  - Phase 1 hashes: **`6 / 6` exact match**
  - Preserved releases & Phase 9–9.2 artifacts: **`9 / 9` exact match**
- **Strict Scope Preserved:** Zero edits to `REACT`, `CONTAIN`, `BLACKOUT`, `cffdrs.py` equations, frozen model weights, or locked `2024` holdout.
