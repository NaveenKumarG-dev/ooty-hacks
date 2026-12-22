# FIRELINE — Phase 8.3 Consolidated Scientific & Engineering Report

> **Uncertainty-Aware Heterogeneous Multi-Agent Wildfire Containment Using Simulation-Based Predictive Optimization**  
> **Branch:** `research/phase-8-3-predictive-contain` | **Date:** 22 December 2026  
> **Final Verdict:** **CONDITIONAL GO** (verified opt-in experimental predictive optimizer & logistics framework; **retain frozen `both` rolling MILP as production default**)  
> **Scope Boundary:** Offline research simulation prototype ONLY. Not validated real-world firefighting guidance. Locked `2024` holdout and Phase 8.1 `D20` untouched for tuning/evaluation.

---

## 1. Executive Summary

Phase 8.3 replaces the Phase 8.2 4-action RL planner-selection pilot (which collapsed to selecting `rolling` on `168/168 = 100%` of decisions) with a **training-free, simulation-based receding-horizon predictive optimization architecture** coupled to an explicit heterogeneous capability registry, validated 9-state resource lifecycle FSM, finite-inventory logistics (`water_tender` mobile support), conservative containment feasibility screening, and non-anticipative weather-ensemble evaluation.

Across **482 matched episodes** (`38` scenarios: `14` synthetic controls + `24` SHA-256-verified 2019/2023 historical wildfire starts; zero `2024` or `D20` overlap; identical legacy 5-unit fleet and unmodified Phase 2.1 anisotropic CA in Track A):

- **Synthetic controls (`n=14`):** `predictive_rollout_v1` cuts burned area by **`−0.0307 km²` vs `rolling`** (`95% CI [−0.0543, −0.0071]`, **9 wins / 2 losses / 3 ties**; **`+13.55 pp` mean scenario reduction**: `63.69%` vs `50.14%`), eliminates **all fire contacts (`0/14` vs `1/14`)**, and achieves **`3/14` strict confirmed containments** (**`4/14 = 28.6%` for `predictive_robust_v1`** vs **`0/14` for `rolling`, `physics_only`, and `none`**) in **`169 ms / replan`**.
- **Historical 2019/2023 wildfires (`n=24`):** `predictive_rollout_v1` achieves `2.5308 km²` mean burned area vs `rolling` `2.5358 km²` (**`−0.0050 km²`, CI `[−0.0317, +0.0179]`** — **below** our preregistered `−0.015 km²` promotion gate), cuts fire-contact violations **in half (`1/24` vs `2/24` rolling, `3/24` physics_only)**, achieves **`0/24` strict containments** (accurately flagged `24/24 resource_constrained` by `feasibility.py`), and outperforms `physics_only` by **`−0.0304 km²` (`CI [−0.0567, −0.0058]`)**.
- **REACT ablation inside predictive rollout (same 24 dev incidents):** `predictive_rollout_v1 − predictive_rollout_no_react` = **`−0.03125 km²` (`95% CI [−0.0483, −0.0154]`, 13 wins / 3 losses / 8 ties, +27.3% more avoided area)** — though caveat applies because 2019/2023 are `phase3_v1`'s train/val years.
- **Logistics & conservation (Track B, `122` episodes):** **`122 / 122 (100.0%)`** passed exact per-tick mass balance across `staging`, `water_source`, `helispot`, exclusive `airtanker_base`, and mobile `water_tender` transfers; `predictive_rollout_v1` remained consistently ahead of `rolling` under realistic logistics constraints (`L1: −0.0227 km²`, `L2: −0.0205 km²`, `L3: −0.0185 km²`).
- **True UCT MCTS subset (`n=18`):** `mcts − rolling` = **`−0.0306 km²` (`CI [−0.0578, −0.0078]`)**; `mcts − predictive_rollout_v1` = `−0.0044 km²` (`CI [−0.0133, +0.0039]`) at ~2× runtime (`368–573 ms/replan`).
- **Verification & Regression:** `p83_verify.py` passed all **7 independent check suites**; `p82_verify.py` passed; full repository pytest suite passed **`238 / 238` (`0` failed, `66 s`; `225` existing + `13` new)**.

**Why `CONDITIONAL GO` (NOT production default promotion):** The historical development difference vs `rolling` (`−0.0050 km²`) did not clear the preregistered `−0.015 km²` gate (fleet capacity dominates 2.68 km² historical fires), and 2019/2023 incidents are previously exposed dev cohorts rather than an independent holdout.

---

## 2. Research References and Evidence (R1–R14)

Full structured matrix: [LITERATURE_EVIDENCE.md](LITERATURE_EVIDENCE.md). All implementations are **literature-inspired adaptations** (zero external code imported):

- **R1 (Tapley et al. 2023, SimFire/SimHarness):** Decoupled simulator/wrapper; 1,024-step Phase 8.2 pilot is >8,000× below documented DQN scale; RL removed from critical path.
- **R2 (Petersen et al. 2023, *Combust. Sci. Technol.* / *IJWF*):** Primary inspiration for coupling CA directly to forward rollout (`predictive_rollout_v1`) and true UCT tree search (`predictive_mcts_v1`).
- **R3–R4 (Belval, Wei & Bevers 2015, 2016):** Arrival-time graph screening and shared first-stage **non-anticipativity** across weather scenarios (`predictive_robust_v1`).
- **R5 (Ntaimo, Hu & Sun 2008, DEVS-FIRE):** Separation of authoritative CA fire transition from discrete-event resource FSM (`LogisticsSimulation`).
- **R6 (Donovan & Rideout 2003):** Optimistic `T_service[i]` / `capacity_ratio` sufficiency screening (`feasibility.py`) without adopting perimeter-based containment.
- **R7 (Skorin-Kapov et al. 2023/2024, *Omega*):** Distinct fixed-wing `air_tanker` (`airtanker_base` exclusivity, turnaround, wind cutoff) vs `helicopter`.
- **R8 (Mendes & Alvelos 2022/2023, *EJOR*):** `ils_swap` 1-agent target-swap neighborhood candidate.
- **R9 (Boussioux et al. 2026, arXiv:2605.04510):** Endurance/rest recovery cycles and predictive→prescriptive coupling (no causal suppression claims without crew-assignment logs).
- **R10 (Gannon et al. 2020, *Fire* 3(3):43):** BurnMD 2019 retrospective held/breached/not-engaged/indeterminate fireline overlay (`91.2% / 94.9% / 97.8%` held-to-engaged at `50/100/200 m`).
- **R11–R12 (PyroStack; BurnMD):** Authorized historical inputs and retrospective geometry only.
- **R13 (NWCG PMS 200; USDA FS Airtanker Ops 2024):** Reference class labels only (PMS 200 HTTP 403 prevented table fetch; legacy `SPECS` payloads NOT inflated).
- **R14 (Rockafellar & Uryasev 2000):** Risk-sensitive intuition; 3-scenario ensemble reports **mean + worst-evaluated-loss** rather than claiming calibrated CVaR.

---

## 3. Existing Failure Diagnosis (Gate 1)

Full report: [BASELINE_FAILURE_ANALYSIS.md](BASELINE_FAILURE_ANALYSIS.md); figure: [fig01_baseline_failure_causes.png](figures/fig01_baseline_failure_causes.png).

1. **Phase 8.2 exact reproduction:** `scripts/p82_verify.py` passed (`98` episodes, `11,961` trace events, exact SHA-256 hashes and policy replay).
2. **RL mode collapse confirmed:** Both `no_react` and `with_react` Maskable PPO policies selected action `2` (`rolling`) on **`168 / 168 (100.0%)`** decisions.
3. **Phase 8.2 trace bug noted (unmodified):** `p82_rl_pilot.py` overwrote `policy="rolling_milp"` with `event["policy"]="rolling"` on `planning_cycle` rows.
4. **Root causes separating failure modes:** (a) narrow `top=18` shortlist starving large historical fires (`NM33610`: `111/220` budget used, `28` unreachable cycles); (b) static distance-biased `threat()` blind to downstream plume cutoff, anchor/barrier pinch points, and water (`90 min`) vs retardant (`240 min`) half-lives; (c) severe resource insufficiency on multi-km² historical fires; (d) additive uncalibrated REACT blending hurting `boundary` in Phase 8.2 (`0.09` vs `0.05`, +1 contact).

---

## 4. Dataset Definitions & Prior Exposure Audit

Manifest: [DATASET_AND_COHORT_MANIFEST.json](DATASET_AND_COHORT_MANIFEST.json).

- **Synthetic controls (`n=14`):** All Phase 4/8.2 fixtures (`slow`, `wind`, `veer`, `clusters`, `limited`, `exhaustion`, `inaccessible`, `breach`, `assets`, `boundary`, `outage`, `infeasible`, `pocket`, `corridor`).
- **Historical-input dev cohort (`n=24`):** 4 Phase 4 named 2019 `train` + 10 random (seed `2026`) 2019 `train` + 10 random (seed `2026`) 2023 `val` `wildfire_only` incidents from `reports/phase_2_1/inputs.csv`, **24/24 SHA-256 verified**.
- **Strict exclusions:** `locked_2024_overlap_count = 0` (`locked_2024_accessed = false`); `phase_8_1_d20_overlap_count = 0` (`used_for_tuning_or_selection = false`).
- **Prior exposure honestly disclosed:** All 24 historical incidents come from previously exposed `2019 train` / `2023 val` splits. Results are **development benchmarks**, NOT independent holdout estimates.
- **BurnMD 2019 retrospective (`n=10` fires):** `923.7 km` total line geometries (`397.5 km` indeterminate due to missing/post-perimeter dates). At `100 m` tolerance: `493.6 km` held, `26.3 km` breached, `6.4 km` not engaged (`Held/Engaged = 94.9%`). Zero causal area-saved claim; zero planner exposure.

---

## 5. Resource Configuration & Provenance

Full table: [RESOURCE_CAPABILITY_AND_PROVENANCE.md](RESOURCE_CAPABILITY_AND_PROVENANCE.md).

- Legacy `SPECS` preserved **verbatim** (zero capacity/speed/strength inflation).
- Extended 6-category registry in `fireline/contain/capabilities.py`: `hand_crew`, `dozer`, `engine`, **`water_tender` (new support nurse unit, `can_directly_suppress = False`)**, `helicopter`, `air_tanker` (exclusive `airtanker_base-1`).
- Reconnaissance drones explicitly **omitted** (no partial-observability sensor uncertainty model).
- All facilities marked `is_synthetic = True` with finite stock and FIFO parallel service bays.

---

## 6. Complete Mathematical Formulation

Full derivation: [PREDICTIVE_OPTIMIZER_MATHEMATICS.md](PREDICTIVE_OPTIMIZER_MATHEMATICS.md) and [INTERVENTION_MODEL_ASSUMPTIONS.md](INTERVENTION_MODEL_ASSUMPTIONS.md).

- Authoritative CA: $s_{t+1} = F(s_t, a_t, w_t; \theta)$ (unmodified Phase 2.1 anisotropic CA, 16-neighbor supercover, `64×64` at `100 m / 10 min`).
- Mass-balance conservation across $Q_{i,t}$, $E_{i,t}$, $\text{stock}_{d,t,m}$, and in-flight refill/transfer reservations verified at every step.
- Normalized rollout loss with **preregistered locked weights** $(w_b, w_a, w_c, w_r) = (0.79, 0.20, 0.005, 0.005)$ scaled by issue-time uncontrolled reference $(\Delta A_{\text{ref}}, A_{\text{active,ref}})$ plus hard safety penalties (`5.0` per fire contact, `0.5` boundary escape).
- Robust ensemble objective: $J(\pi) = \mathbb{E}_\Omega[L(\pi,\omega)] + 0.25 \max_\Omega L(\pi,\omega)$ across 3 non-anticipative issue-time scenarios.
- UCT MCTS rule: $\mathrm{UCT}(s,a) = \bar{U}(s,a) + 0.7 \sqrt{\ln N(s)/N(s,a)}$.

---

## 7. Implementation Architecture & 8. Optimization Algorithms

Full notes: [PLANNER_IMPLEMENTATION_REPORT.md](PLANNER_IMPLEMENTATION_REPORT.md).

- `fireline/contain/capabilities.py` — profiles, 9-state FSM, `Facility`, `audit_conservation()`.
- `fireline/contain/logistics.py` — `LogisticsSimulation(Simulation)`, `SupportAgent`.
- `fireline/contain/feasibility.py` — `assess_feasibility()` (8 `FeasibilityStatus` states, BFS enclosure).
- `fireline/contain/predictive.py` — `fast_clone_sim()`, `scheduler_v1`, `predictive_rollout_no_react`, `predictive_rollout_v1`, `predictive_robust_v1`, `predictive_mcts_v1`.
- Pure `commit_only` rollout evaluation evaluates the marginal causal consequence of committed decisions (eliminating `greedy` rescue confounding and cutting latency ~3–4×).
- **Candidate selection diversity:** `predictive_rollout_v1` actively chose among **11 distinct candidate families** across the 38-case suite (`rolling_baseline`, `head_intercept`, `hold_idle`, `scheduler_balanced`, `compact_cost`, `ils_swap`, `anchor_closure`, `react_disagreement`, `downstream_cutoff`, `asset_protect`, `react_growth`) — eliminating Phase 8.2 mode collapse.

---

## 9. Experimental Configurations

Protocol: [EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md). **482 total episodes** (`266` Track A + `18` MCTS subset + `122` Track B + `40` Track C + `36` Track D), executed in **226.4 s** across 4 isolated worker processes (`seed = 2026`, `horizon = 72` ticks = `12 h`, `interval = 6`, `rollout_horizon = 18`).

---

## 10. Actual Numerical Results & 11. Matched Baseline Comparisons

Source data: [BENCHMARK_RESULTS.csv](BENCHMARK_RESULTS.csv), [PAIRED_COMPARISONS.json](PAIRED_COMPARISONS.json). Figures: [fig02](figures/fig02_matched_policy_outcomes.png), [fig03](figures/fig03_paired_delta_vs_rolling.png), [fig04](figures/fig04_burned_area_trajectories.png).

### Track A — Synthetic Controls (`n=14`, matched legacy 5-unit fleet)

| Policy | Burned km² | Avoided km² | Agg. Red % | Mean Sc. Red % | Strict Contained | Contacts | Escape | Mean Replan (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `none` | 0.4321 | 0.0000 | 0.00% | 0.00% | 0/14 | 0.000 | 1/14 | — |
| `physics_only` | 0.2571 | 0.1750 | 40.50% | 47.44% | 0/14 | 0.071 | 1/14 | — |
| `rolling` (default) | 0.2357 | 0.1964 | 45.45% | 50.14% | 0/14 | 0.071 | 1/14 | ~19 |
| `scheduler_v1` | 0.2257 | 0.2064 | 47.77% | 60.60% | **2/14** | **0.000** | 1/14 | 80.1 |
| `predictive_rollout_no_react` | 0.2079 | 0.2243 | 51.90% | 62.55% | **3/14** | **0.000** | 1/14 | 148.5 |
| **`predictive_rollout_v1`** | **0.2050** | **0.2271** | **52.56%** | **63.69%** | **3/14** | **0.000** | 1/14 | **169.4** |
| `predictive_robust_v1` | 0.2200 | 0.2121 | 49.09% | 60.65% | **4/14** | **0.000** | 1/14 | 272.0 |

### Track A — Historical 2019/2023 Dev Cohort (`n=24`, matched legacy 5-unit fleet)

| Policy | Burned km² | Avoided km² | Agg. Red % | Mean Sc. Red % | Strict Contained | Contacts | Escape | Mean Replan (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `none` | 2.6767 | 0.0000 | 0.00% | 0.00% | 0/24 | 0.000 | 0/24 | — |
| `physics_only` | 2.5612 | 0.1154 | 4.31% | 9.02% | 0/24 | 0.125 | 0/24 | — |
| `rolling` (default) | 2.5358 | 0.1408 | 5.26% | 10.97% | 0/24 | 0.083 | 0/24 | ~30 |
| `scheduler_v1` | 2.5317 | 0.1450 | 5.42% | **11.44%** | 0/24 | 0.083 | 0/24 | 179.9 |
| `predictive_rollout_no_react` | 2.5621 | 0.1146 | 4.28% | 8.41% | 0/24 | **0.042** | 0/24 | 237.9 |
| **`predictive_rollout_v1`** | **2.5308** | **0.1458** | **5.45%** | 10.78% | 0/24 | **0.042** | 0/24 | **270.2** |
| `predictive_robust_v1` | 2.5479 | 0.1288 | 4.81% | 9.77% | 0/24 | **0.042** | 0/24 | 389.3 |

*(Prior Phase 8.1 independent 2014 D20 reference — NOT used for tuning, different incidents: default `both` saved `0.093 km²` / `4.79%` mean / `1.8%` aggregate, `0/24` contained.)*

---

## 12. Statistical Uncertainty (`B = 5,000` paired bootstrap, `seed = 2026`, Δ = first − second, negative favors first)

| Cohort | Comparison | `n` | Mean Δ (km²) | 95% Boot CI | Wins / Losses / Ties | Excludes 0? |
|---|---|---:|---:|---|---|---|
| Synthetic | `predictive_rollout_v1 − rolling` | 14 | **−0.0307** | **`[−0.0543, −0.0071]`** | 9 / 2 / 3 | **Yes** |
| Synthetic | `predictive_rollout_v1 − scheduler_v1` | 14 | **−0.0207** | **`[−0.0436, −0.0014]`** | 7 / 1 / 6 | **Yes** |
| Synthetic | `predictive_rollout_v1 − physics_only` | 14 | **−0.0521** | **`[−0.0807, −0.0236]`** | 10 / 2 / 2 | **Yes** |
| Synthetic | `predictive_rollout_v1 − no_react` | 14 | −0.0029 | `[−0.0100, +0.0036]` | 4 / 3 / 7 | No |
| MCTS subset | `mcts − rolling` | 18 | **−0.0306** | **`[−0.0578, −0.0078]`** | 11 / 4 / 3 | **Yes** |
| MCTS subset | `mcts − predictive_rollout_v1` | 18 | −0.0044 | `[−0.0133, +0.0039]` | 5 / 3 / 10 | No |
| Historical 19/23 | `predictive_rollout_v1 − rolling` | 24 | −0.0050 | `[−0.0317, +0.0179]` | 11 / 12 / 1 | No |
| Historical 19/23 | `predictive_rollout_v1 − physics_only` | 24 | **−0.0304** | **`[−0.0567, −0.0058]`** | 15 / 8 / 1 | **Yes** |
| Historical 19/23 | **`predictive_rollout_v1 − no_react`** | **24** | **−0.0313** | **`[−0.0483, −0.0154]`** | **13 / 3 / 8** | **Yes** |
| Historical 19/23 | `predictive_robust_v1 − predictive_rollout_v1` | 24 | +0.0171 | `[+0.0025, +0.0354]` | 3 / 9 / 12 | Yes (worse) |

---

## 13. REACT Contribution & 14. Resource Composition Contribution

- **REACT ablation** ([REACT_ABLATION_REPORT.md](REACT_ABLATION_REPORT.md), [fig05](figures/fig05_candidate_selection_and_react_ablation.png)): Statistically significant **`−0.03125 km²`** improvement on the 24 historical 2019/2023 dev fires inside forward simulation gating (non-significant `−0.0029 km²` on homogeneous synthetic grids). Must be confirmed on an independent holdout before generalizing.
- **Resource & logistics separation** ([RESOURCE_LOGISTICS_VERIFICATION.md](RESOURCE_LOGISTICS_VERIFICATION.md), [fig06](figures/fig06_logistics_and_fleet_ablation.png)): `predictive_rollout_v1` beat `rolling` under ALL three logistics configs (`L1: −0.0227 km²`, `L2 budget-neutral tender: −0.0205 km²`, `L3 +12kL reserve: −0.0185 km²`), isolating algorithmic gains from stock increases. Adding realistic constraints (`L1`) slightly reduced historical avoided area vs unconstrained legacy (`0.1400` vs `0.1458 km²`).

---

## 15. Failure Cases & Robustness

Full details: [ROBUSTNESS_REPORT.md](ROBUSTNESS_REPORT.md), [fig07](figures/fig07_robustness_and_sensitivity.png), [fig09](figures/fig09_burnmd_fireline_effectiveness.png).
- **`predictive_robust_v1` over-conservatism:** Trailed nominal `predictive_rollout_v1` by `+0.017 km²` (historical), `+0.015 km²` (synthetic), and `+0.029 km²` (Track C unannounced gust/veer stress test), despite delivering `4/14` synthetic strict containments and `0` contacts.
- **`low_0.6x` intervention effectiveness:** Optimization advantage vanished (`0.2550` vs `0.2567 km²`).
- **Historical `resource_constrained` ceiling:** `24/24` historical fires lacked sufficient 5-unit capacity for strict containment; `feasibility.py` flagged `24/24` correctly.
- **Notable historical win:** On Gate-1 starvation case `NM3361010740620190713`, `predictive_rollout_v1` avoided **`0.26 km²`** (3.25× legacy `rolling`'s `0.08 km²`).

---

## 16. Runtime, 17. Verification & 18. Regression Tests

- **Runtime** ([RUNTIME_BENCHMARKS.md](RUNTIME_BENCHMARKS.md), [fig08](figures/fig08_runtime_and_feasibility.png)): `predictive_rollout_v1` = **`169 ms / replan`** (synth) and **`270 ms / replan`** (hist) — **7–11× below** the 2.0 s budget; `fast_clone_sim` is **2.9–4.1× faster** than `deepcopy` with bit-for-bit parity.
- **Independent verification** ([INDEPENDENT_VERIFICATION.md](INDEPENDENT_VERIFICATION.md)): **ALL checks PASSED** (`p83_verify.py` + `p82_verify.py` + `122/122` conservation).
- **Regression tests** ([TEST_RESULTS.md](TEST_RESULTS.md)): **`238 / 238 passed, 0 failed` (`66 s`)**. The initial full run returned `236/238`, catching an unapproved `feasibility` field inside strict Phase 6 `Compare.json` (`additionalProperties: false`); removing it from `compare()` and keeping it exclusively on `GET /api/v1/contain/diagnostics/{scenario_id}` restored 100% schema compatibility.

---

## 19. Integration Status, 20. Git Commits & 21. Artifact Locations

- **Backend/API:** Frozen defaults (`both`), `contain_v1_1`, and `Compare` schemas strictly preserved. Opt-in experimental `Policy` modes + `GET /api/v1/contain/diagnostics/{scenario_id}` verified with live FastAPI & WebSocket (`tests/test_phase83_api.py`). Handover: [FRONTEND_HANDOVER.md](FRONTEND_HANDOVER.md).
- **Git branch:** `research/phase-8-3-predictive-contain` (commits recorded in `git log`; frozen zips untouched; no merge/push performed).
- **Artifacts:** All CSVs, JSONs, 9 PNG figures + `figure_data/`, and markdown reports reside in `reports/phase_8_3/` (indexed with SHA-256 in `ARTIFACT_MANIFEST.json`).

---

## 22. Scientific Limitations & Task Classification

Full list: [LIMITATIONS.md](LIMITATIONS.md).

| Requested Component | Status | Notes |
|---|---|---|
| Literature evidence matrix (R1–R14) | **COMPLETED** | Verified metadata; PMS 200 HTTP 403 noted |
| Gate 1 baseline failure diagnosis & P8.2 repro | **COMPLETED** | 100% RL mode collapse & trace bug documented |
| Heterogeneous 6-type capability registry & provenance | **COMPLETED** | Drones omitted with explicit justification |
| 9-state FSM, logistics, queues, `water_tender`, conservation | **COMPLETED** | `122/122` Track B episodes conserved |
| Containment feasibility intelligence | **COMPLETED** | 8 states, BFS closure, never claims strict containment |
| Constrained scheduler (`scheduler_v1`) | **COMPLETED** | Expanded `top=48`, half-life, anchor, inventory MILP |
| Predictive rollout optimizer (`predictive_rollout_v1`) | **COMPLETED** | Beat `rolling` significantly on synth & `physics_only` on hist |
| Weather-ensemble robust mode (`predictive_robust_v1`) | **COMPLETED** | Honest negative vs nominal mean; `4/14` synth contain |
| True UCT MCTS (`predictive_mcts_v1`) | **COMPLETED** | Subset `n=18`; matched rollout at ~2× runtime |
| BurnMD 2019 R10 fireline effectiveness | **COMPLETED** | 10 fires, 50/100/200 m tolerances, 0 causal claim |
| Opt-in FastAPI / WS integration & handover | **COMPLETED** | Default `both` & v1.1/Compare schemas preserved |
| Independent verification & full regression suite | **COMPLETED** | `p83_verify.py` + `p82_verify.py` + full pytest |
| Extended multi-seed RL (50k–100k steps × 3 seeds) | **DEFERRED** | Optional per §§4, 19, 27; competition deadline priority |
| Independent 2024 holdout evaluation | **NOT APPLICABLE** | Strictly locked; unauthorized |

---

## 23. Final Verdict

**CONDITIONAL GO** — Ship Phase 8.3's heterogeneous capability registry, conservation-verified `LogisticsSimulation`, `assess_feasibility()`, `scheduler_v1`, `predictive_rollout_v1`, `predictive_robust_v1`, `predictive_mcts_v1`, and `/api/v1/contain/diagnostics/{scenario_id}` as **verified opt-in research capabilities** while **keeping frozen `both` rolling MILP as the production default** until an authorized independent holdout evaluation clears the promotion threshold.
