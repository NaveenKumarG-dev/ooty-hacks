# Independent Verification Report — Mission 01: THE BLACKOUT

Executed via [`scripts/blackout_verify.py`](../../scripts/blackout_verify.py). Full machine-readable output: [`independent_verification.json`](independent_verification.json).

## Verification Matrix (`11 / 11 PASS`)

| Check | Result | Evidence |
|---|---|---|
| `raw_sha256_integrity` | **PASS** | All 10 official CSVs match `DATASET_MANIFEST.json` SHA-256 verbatim |
| `frozen_releases_present` | **PASS** | `phase52_v4.zip` (`5AC62CA1...`, 4,127,873 B), `fireline_phase6_integration.zip` (`50D53F0F...`, 6,142,704 B), `phase3_v1.zip` (`5EF7EB4B...`, 2,239,595 B) intact |
| `terrain_integrity` | **PASS** | `4,096` unique cells, `90` exact dups removed (`0` conflicts), `206` rock cells match `CAL01` `burnable == 0` identically, `x=col*100, y=row*100` verified |
| `unit_conversion_and_dedup` | **PASS** | `ft→m`, `pct→frac`, `km/h→m/s` exact; `1,354` thermal dups & `171` weather dups removed; zero duplicate `packet_id` |
| `cutoff_and_scenario_isolation` | **PASS** | Zero violations across all 15 checkpoints |
| `future_packet_mutation_invariance_15_ckpts` | **PASS** | Bit-identical outputs under both corrupt AND drop perturbations of all unavailable packets on all `15/15` checkpoints |
| `probability_invariants_15_ckpts` | **PASS** | Finite, `[0,1]`, `burning <= affected`, `new3 <= new6`, `new6 + affected <= 1`, rock == `0.0` on all `15/15` checkpoints |
| `deterministic_reproducibility` | **PASS** | Bit-identical replay under `seed=2026` |
| `official_6_unit_constraints` | **PASS** | Verbatim `U1`–`U6` specs, `0` violations, exact capacity conservation, non-negative cooldowns |
| `blind_submission_integrity` | **PASS** | Re-read from disk: `40,960` rows (`20,480 + 20,480`), unique keys, exact columns, zero NaN/inf, all invariants passed, SHA-256 `A47446A485C13558...` |
| `api_serialization` | **PASS** | FastAPI `TestClient` verified HTTP `200` on all 6 endpoints (`404` on invalid scenario, `0` containment violations) |
