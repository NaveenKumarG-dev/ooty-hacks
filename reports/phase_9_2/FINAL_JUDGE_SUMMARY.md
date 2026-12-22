# FIRELINE — Final Judge Summary (Phase 9.2 Freeze)

**Verdict:** **`CONDITIONAL GO`** | **Tests:** **`280 / 280 PASS`** | **Causality:** **`15 / 15` mutation checks PASS** | **Branch:** `research/phase-9-2-bayesian-stability`

## End-to-End Platform Achievements
- **Root-cause Bayesian diagnosis (Gate 1):** Ruled out packet-ID double-counting (`dbl_cnt = 0`) and float overflow. Proved Phase 9.1's `ck=66` jump came from `O(N_cells)` batch log-likelihood (`28.6–460.4 nats`) overpowering the `4.55-nat` prior memory cap, compounded by semantic pseudo-replication (`1,008.7 nats` at `5×` clone rate) and uniform flat regime mixing.
- **Hardened multi-regime engine (`fireline/observability/regime_adaptive.py`):** Overflow-safe `logsumexp`, checkpointed exact-once assimilation (`RegimeCheckpoint`), semantic deduplication, Kish effective-source grouping, tempered scaling (`E_effective_n_weighted`), and ordered `tridiagonal_markov` switching.
- **Independent untouched validation (`5` new scenarios, zero mission data):** Cut Brier **`0.0410 → 0.0351` (`-14.4%`)**, Log Loss **`0.2481 → 0.1431` (`-42.3%`)**, and raised AUC **`0.9317 → 0.9455`**.
- **Exact metric reconciliation:** Explained PyroStack `2023` IoU `0.950837` vs `0.943656` to six decimals (`known_reliability={}` fallback + `n_ensemble`), while transparently reiterating `t0_persistence = 0.9437`.
- **Generalized CONTAIN verified:** Zero simulated contacts across all three generalized modes on both `synthetic_14` and `pyrostack_2023_val`; official `6`-unit BLACKOUT fleet (`U1–U6`) untouched.

## Which Blind File to Submit (All 4 Preserved Intact, `40,960` Rows Each)
| File | Data Basis | `CAL01` Brier / LL / AUC | Use When |
|---|---|---:|---|
| `outputs/blackout/blackout_submission.csv` (`A47446A4...`) | `CAL01`-calibrated (Phase 1) | **`0.0512 / 0.2017 / 0.9199`** | `CAL01` calibration allowed |
| `outputs/blackout_phase_9_2/blackout_submission.csv` (`B6E56D88...`) | Zero BLACKOUT fitting (Phase 9.2) | **`0.0907 / 0.7889 / 0.6869`** | Strictly zero-BLACKOUT-training required |

*(Phase 9 `5BEA649E...` and Phase 9.1 `51B04E10...` remain archived intact; no `BLIND01`/`BLIND02` accuracy is claimed without official labels.)* Full report: [`PHASE_9_2_FINAL_REPORT.md`](PHASE_9_2_FINAL_REPORT.md).
