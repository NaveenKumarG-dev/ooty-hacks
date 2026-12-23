# BLACKOUT Official Mission Compliance & Artifact Integrity

**Phase 10.5 · Milestone 6**

## 1. Mission Constraints Check

| Constraint | Status | Evidence |
|---|---|---|
| `64×64` grid, `100 m` native cells, `10-min` ticks | **PASS** | `fireline/blackout/config.py`, `GET /api/v1/blackout/terrain` |
| `row 0 = SOUTH` orientation preserved | **PASS** | `C0000=(0,0)`, `C2015=(31,31)`, `C4095=(63,63)` tested |
| Fixed `U1–U6` fleet & capacities, `0` replenishment | **PASS** | Verified in `test_blackout_phase10_5.py` & UI table |
| Causal sensor packet ingestion only | **PASS** | Perturbation test `atol=1e-12` (`drop_all=True/False`) |
| Official `+30 min` (`new_affected_3`) & `+60 min` (`new_affected_6`) | **PASS** | Verified schema & probability ordering |
| `CAL01` dev-only; `BLIND01`/`BLIND02` hidden-label isolation | **PASS** | No `CAL01` metrics on blind views; zero blind ground truth accessed |
| `outputs/blackout/blackout_submission.csv` (`40,960` rows) | **PASS** | Verified read-only, exact row count, columns, bounds, monotonic checks |
| Locked `2024` holdout untouched | **PASS** | Never referenced or accessed |

## 2. Reconciled Protected Artifact SHA-256 Manifest (`8 / 8 MATCH`)

Verified by [p10_5_verify_blackout.py](file:///D:/ooty-hacks/scripts/p10_5_verify_blackout.py):

| Artifact | SHA-256 | Match |
|---|---|---|
| `outputs/blackout/blackout_submission.csv` | `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A` | **TRUE** |
| `releases/phase52_v4.zip` | `5AC62CA1887BB03B753107E2E9577B1E42888D00A325C5F639A6D3B170A09346` | **TRUE** |
| `reports/phase_3/training.json` | `B2F00B6A60A02743D6508035F9BB1C28FACB3CE0F080993BCB57C08D9544C9CC` | **TRUE** |
| `artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt` | `4C295BAE16A3E97DCB6794572EE6FAF5CA6DAF52F804ED7DE9CFDC73D8EE7483` | **TRUE** |
| `artifacts/models/detection/pyro_guard_react_stage1_v1_1/norm_stats.json` | `A7092FA4971483CFAB331B2CAEB62CE6A31CD3C85B2ACC5B1764BD488986D659` | **TRUE** |
| `outputs/blackout_generalized/blackout_submission.csv` | `5BEA649E3597E5086AA349E5225B5324B4328B21F529C122F8230C7FD2A302BE` | **TRUE** |
| `outputs/blackout_phase_9_1/blackout_submission.csv` | `51B04E10AF2E8D12F222E06F777010A26ABBABBFCB8675554394663DEE76282E` | **TRUE** |
| `outputs/blackout_phase_9_2/blackout_submission.csv` | `B6E56D884441E600978AF77119D9EFCC6C31DCB00AEBD07AC47DD6B733C90235` | **TRUE** |
