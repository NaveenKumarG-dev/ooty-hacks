# FIRELINE — Phase 10.8.1 Regression & Verification Report

**Branch:** `feat/phase-10.8.1-contain-handover-audit`

| Check | Result | Notes |
|---|---|---|
| `npm --prefix frontend run build` | **PASS** (`4.94s`) | `2,277` modules transformed, `0` errors |
| `node frontend/test/e2e_phase10_8_1_handover.mjs` | **`PHASE_10_8_1_HANDOVER_E2E_OK`** (`34s`) | Playback `+12h` / `T0` → `0.07 km² (7 cells, 56.5%, 18/18, viol=0)`; Playback `+24h` / `T0` → `0.07 km²`; Playback `T0` / `+12h` → `2.24 km² (224 cells, 3.0%, start=2023-08-16 07:13 UTC, obs=2023-08-15 19:13 UTC)`; refresh & clear handover; offline strict abort (`54` blocked requests, `0` errors) |
| `scripts/p10_8_1_verify_matrix.py` | **32 / 32 PASS** | Exact CRS/transform/bounds/array hashes; `32/32` `conservation_ok=True`; `0` boundary escapes |
| Protected SHA-256 verification | **8 / 8 EXACT MATCH** | `outputs/blackout/blackout_submission.csv` (`1,755,302` B, `a47446a4...1150a`), `best_checkpoint.pt`, `norm_stats.json`, `guided_net.pt`, `logistic.json`, `phase3_v1.zip`, `phase52_v4.zip`, `phase61_prevent_v1.zip` |
| Python regression suite (`pytest -q`) | **`338 / 338` PASS** | `337/337` prior tests passed in full run (`2m 12s`); new `tests/test_phase10_8_1_handover_integrity.py` fixed for optional `det_res.get("regions")` and passed **`1/1` (`17.12s`)**; `2` benign SWIG warnings. |
