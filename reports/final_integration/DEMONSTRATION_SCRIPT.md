# FIRELINE — Hackathon Demonstration Script (5–7 min)

> **Prerequisite before running live:** Complete React frontend integration and capture offline verification (see [`FINAL_READINESS_CHECKLIST.md`](FINAL_READINESS_CHECKLIST.md)). Backend endpoints and timings below are already verified live.

## Act 1 — System Architecture & Profile Separation (45 s)
1. Open the app landing view showing `GET /api/v1/health` (`is_mock: false`, `models_loaded: true`) and `GET /api/v1/blackout/release-profiles`.
2. Highlight strict separation between:
   - `production_core_fireline` (PREVENT / REACT / CONTAIN defaults)
   - `mission_calibrated_blackout` (selected official BLACKOUT submission, `phase1_F_full_uncertainty`)
   - `generalized_observability` (Phase 9.2 zero-BLACKOUT-fitting research engine — never mixed)

## Act 2 — PREVENT (45 s)
1. Select `model_ar35846_2019` and run `POST /api/v1/prevent/analyze` (`~83 ms`).
2. Point out relative susceptibility ranking (`within_grid_rank_v1`), factor percentiles, and **honest `null` handling** for `ignition_probability` (displayed as *Unavailable*, never `0%`).

## Act 3 — REACT & CONTAIN (90 s)
1. Run `POST /api/v1/react/forecast` (`~650 ms`, `logistic+guided_net`, 12/24/36/48 h progression).
2. Create simulation session on `firefighting_intervention`, call `/start`, step forward, show playback pause/resume, resource states (`5` heterogeneous agents), and counterfactual `compare` panel (treated vs matched no-action baseline).

## Act 4 — THE BLACKOUT Under Partial Observability (2 min)
1. Load `BLIND01` at checkpoint `42` (`420 min`). Emphasize the `mission_calibrated_blackout` + `phase1_F_full_uncertainty` badges and North-up orientation (`row 0 = SOUTH` flipped cleanly).
2. Toggle layers one at a time so judges see the visual separation:
   - Observed coverage (`2,660` cells observed) & staleness (`time_since_last_obs_steps`, max `43`)
   - Conflicting sensor measurements (`57` conflict cells, `124` total conflicts)
   - Detected wind shifts (`step 26`: `87.4°`, `7.56 m/s` vector shift; at `ck54/66`, second shift at `step 50`)
   - Reconstructed hidden state (`E[burning]=262.9`, `E[affected]=963.3`) vs forecast `new_affected_3` (30 m: `158.9`) & `new_affected_6` (60 m: `289.0`) + uncertainty/entropy.
3. Explicitly note: all probabilities are inferred under partial observability, **not** ground-truth observed masks; zero blind labels were used.

## Act 5 — Fixed-6 Containment & Strategic Planning (60 s)
1. Run fast containment (`v2_candidate_gen_only`, `horizon_ticks=6`, `allow_multiperiod=false`, `~51–55 ms` solver, `0` violations, exact `U1..U6` with zero replenishment).
2. Optionally trigger strategic multi-period planning (`v2_marginal_expected`, `horizon_ticks=12`, `allow_multiperiod=true`, `~3.8–8.7 s`) — clearly label it as a **120-min planning experiment**, distinct from the official **30-min / 60-min** forecast targets.
3. Show the compatibility guard rejecting an incompatible cross-profile policy (`generalized_fast` → `422`).

## Act 6 — Submission Integrity & Offline Proof (30 s)
1. Display frozen submission hash: `outputs/blackout/blackout_submission.csv` (`40,960` rows, `A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`).
2. Mention synthetic research disclaimer and offline execution.
