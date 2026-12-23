# Phase 10.2.2 — Regression & Artifact Integrity Report

---

## 1. Automated Test Suite Results

| Command | Result | Duration |
|---|---|---:|
| `py -3.11 -m pytest -ra -q` *(full suite: REACT, CONTAIN, BLACKOUT, Phase 6, Phase 10.2, Phase 10.2.2)* | **`298 / 298 passed (100%)`**, `0` failed, `0` skipped | `3m 34s` |
| `py -3.11 -m pytest -ra -q tests/test_prevent_geospatial.py tests/test_prevent_v3_cffdrs.py` *(re-run after real Mudumalai v3 cache creation)* | **`15 / 15 passed (100%)`** | `24 s` |
| `npm run build --prefix frontend` | **`✓ built`** (`0` errors) | `7.35 s` |

---

## 2. Frozen Release Archives & Official `BLACKOUT` SHA-256 Verification

Computed cleanly post-implementation:

| Artifact Path | SHA-256 | Status |
|---|---|---|
| `outputs/blackout/blackout_submission.csv` | `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a` | Preserved untouched |
| `releases/fireline_integration_kit_v1.0.0.zip` | `e8bc68d074bb137d7cb51d84902f8abeac8cb903d3d11b9648f7f164b5933c49` | Preserved untouched |
| `releases/fireline_phase6_integration.zip` | `50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8` | Preserved untouched |
| `releases/phase3_v1.zip` | `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf` | Preserved untouched |
| `releases/phase5_v2.zip` | `031a19294d27e0e76c1c5841c8dacd3d7087f2143ef141502510d52d076a13b8` | Preserved untouched |
| `releases/phase51_v3.zip` | `a3cd51df0bb249f09b41cfbd704add20911078d90c9b4de44b02315441ceea88` | Preserved untouched |
| `releases/phase52_v4.zip` | `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` | Preserved untouched |
| `releases/phase61_prevent_v1.zip` | `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d` | Preserved untouched |

---

## 3. Scope & Repository Hygiene Checks

- **`D:\Pyro Gaurd`:** `git -C "D:\Pyro Gaurd" status --short` → **empty (strictly read-only, untouched)**.
- **Untouched modules:** `fireline/predictive/prevent.py`, `fireline/react/`, `fireline/contain/`, `fireline/blackout/`, `backend/app.py`, `reports/phase_10_2_1_prevent_scientific_audit/`.
- **Locked `2024` CONUS holdout:** Zero access.
- **Pre-existing dirty v1 cache files (`env_*`):** Left untouched, not staged into v3 commits.

**Verdict: `GO`**
