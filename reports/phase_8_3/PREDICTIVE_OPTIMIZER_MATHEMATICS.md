# Phase 8.3 Predictive Optimizer Mathematics

## 1. Authoritative State Transition & Non-Anticipativity

At simulation tick $t$, the authoritative fire-and-resource state evolves as:

$$s_{t+1} = F(s_t, a_t, w_t; \theta)$$

where $F$ is the unmodified Phase 2.1 anisotropic cellular automata engine coupled with discrete resource execution, $a_t$ is a validated joint action satisfying compatibility, routing, inventory, endurance, queue, and budget constraints, $w_t$ is the exogenous weather observed at tick $t$, and $\theta$ holds frozen physical and intervention parameters.

**Non-anticipativity:** At planning issue time $t$, candidate evaluation accesses **only** $s_t$, issue-time weather $w_t$ (held persistent or perturbed locally around $w_t$), and frozen issue-time REACT/PREVENT summaries. Future realized weather $\{w_\tau : \tau > t\}$ and future observed fire masks are never exposed. In `predictive_robust_v1`, a single first-stage schedule $\pi$ is shared across all weather scenarios $\omega \in \Omega$ before uncertainty reveals.

## 2. Resource Conservation & Lifecycle Equations

For each resource $i$ and facility $d$ at tick $t$:

$$Q_{i,t+1} = Q_{i,t} - c_{i,t} + r_{i,t}, \qquad 0 \le Q_{i,t} \le Q_i^{\max}$$

$$E_{i,t+1} = E_{i,t} - e_{i,t} + g_{i,t}, \qquad 0 \le E_{i,t} \le E_i^{\max}$$

$$\text{stock}_{d,t+1,m} = \text{stock}_{d,t,m} - s_{d,t,m} + u_{d,t,m}, \qquad \text{stock}_{d,t,m} \ge 0$$

where authorized external supply $u_{d,t,m} = 0$ by default. Every material pool $m \in \{\text{control\_line}, \text{water}, \text{retardant}\}$ satisfies the exact integer mass-balance invariant checked at every tick in `LogisticsSimulation.step()`:

$$\sum_d \text{stock}_{d,t,m} + \sum_{i \in \mathcal{I}_m} \left(Q_{i,t} + \text{consumed}_{i,t} + \text{reserved}_{i,t}\right) = \text{Initial}_m + \sum_d \text{AuthorizedIn}_{d,t,m}$$

For `water_tender` mobile transfers (`transfer_water`), reserved water is deducted from `tender.stock` at dispatch, tracked in `reserved_{tender,t}`, transferred to `engine.stock` only upon co-located/adjacent completion, and returned exactly once on abort.

## 3. Expanded Constrained Scheduling (`scheduler_v1`)

Over an expanded eligible target shortlist (default $K = 48$ cells vs legacy $18$), each feasible agent–target–action option $o = (i, j, a)$ carries travel time $T$, service duration $D$, cooldown $C$, tick charge $B_o = T + D + C$, dose $q_o$, and timing-aligned utility incorporating:

1. **Action half-life alignment:** permanent `control_line` stays effective far ahead of the front; transient `retardant` decays with $t_{1/2} = 24$ ticks (240 min); transient `water` decays with $t_{1/2} = 9$ ticks (90 min).
2. **Downstream-cone growth proxy:** counts unburned future-arriving cells in a $5\times 5$ neighborhood with $\eta(v) > \eta(u)$.
3. **Anchor/pinch bonus:** rewards `control_line` cells adjacent to existing barriers, water, non-burnable boundaries, or roads.
4. **Asset multiplier:** $1 + 2 \max_{v \in \mathcal{N}_3(u)} \text{asset}(v)$.

The linear assignment MILP (SciPy HiGHS) solves:

$$\max_{x} \sum_{o} u_o x_o \quad \text{s.t.} \quad \sum_{o \in \mathcal{O}_i} x_o \le 1\;\forall i, \quad \sum_{o \in \mathcal{O}_j^{\text{excl}}} x_o \le 1\;\forall j, \quad \sum_{o \in \mathcal{O}_{d,m}^{\text{refill}}} q_o x_o \le \text{stock}_{d,m}, \quad \sum_o B_o x_o \le B_{\text{left}}$$

with $x_o \in \{0,1\}$ and deterministic greedy fallback on solver failure or timeout. Note that the linear surrogate utility $u_o$ does **not** equal nonlinear fire-area reduction — which is why simulation-based rollout evaluation is required.

## 4. Receding-Horizon Simulation-Based Optimization (`predictive_rollout_v1`)

At each replanning interval (every 6 ticks or wind shift), generate up to $M = 7$ deduplicated feasible joint schedules $\Pi_t = \{\pi_0, \dots, \pi_{M-1}\}$:

- `rolling_baseline`: exact legacy `rolling` MILP choice (ensures baseline coverage).
- `scheduler_balanced`: half-life + downstream + anchor + optional REACT weighting.
- `head_intercept`: earliest-arriving high-urgency corridor interception.
- `anchor_closure`: biases permanent `control_line` units toward barrier-adjacent pinch points.
- `downstream_cutoff`: maximizes local future-arrival cutoff proxy.
- `compact_cost`: high value per committed tick (low travel / rapid turnaround).
- `asset_protect` (when asset weights vary), `react_growth` / `react_disagreement` (when frozen REACT active), `ils_swap` (1-agent target swap neighbor inspired by R8 Mendes & Alvelos 2022), and `hold_idle` (safe empty fallback).

For each unique candidate $\pi \in \Pi_t$ and scenario $\omega \in \Omega$, clone dynamic state via `fast_clone_sim()`, commit $\pi$ on tick $t$, simulate forward $H_r = 18$ ticks (3 h) under `commit_only` continuation (letting committed tasks complete without confounding from arbitrary `t+6` follow-on heuristics), and evaluate the normalized loss:

$$L(\pi, \omega) = w_b \frac{\Delta A_{\text{new}}(\pi,\omega)}{\max(1, \Delta A_{\text{ref}})} + w_a \frac{A_{\text{active}}(\pi,\omega)}{\max(1, A_{\text{active,ref}})} + w_c \min\!\left(1, \frac{B_{\text{used}}}{\min(B_{\text{left}}, |\mathcal{I}| H_r)}\right) + w_r \frac{\tilde{d} + \tilde{q}}{2} + 5.0\, V_{\text{contact}} + 0.5\, \mathbb{1}_{\text{escape}}$$

with locked weights $(w_b, w_a, w_c, w_r) = (0.79, 0.20, 0.005, 0.005)$. Issue-time uncontrolled reference counts $(\Delta A_{\text{ref}}, A_{\text{active,ref}})$ are extracted directly from the already-computed `eta` field (zero extra CA calls) and shared across all scenarios $\omega$ so harder weather genuinely yields higher loss rather than normalizing severity away.

## 5. Risk-Aware Ensemble Objective (`predictive_robust_v1`)

Using a 3-scenario issue-time local perturbation ensemble $\Omega = \{\text{nominal } (0.50),\; \text{severe\_wind\_dry } (0.25: 1.25\times\text{ws},\, -1.5\%\, m_1),\; \text{wind\_veer\_cw } (0.25: 1.05\times\text{ws},\, +25^\circ)\}$:

$$J(\pi) = \sum_{\omega \in \Omega} p_\omega L(\pi, \omega) + 0.25 \max_{\omega \in \Omega} L(\pi, \omega)$$

Because $|\Omega| = 3$ is a small hand-designed envelope rather than a calibrated NWP ensemble, we explicitly report **mean + worst-evaluated-loss** rather than claiming calibrated Rockafellar–Uryasev $\mathrm{CVaR}_\alpha$.

## 6. True UCT Monte Carlo Tree Search (`predictive_mcts_v1`)

Implements full 4-phase tree search (selection, expansion, simulation, backpropagation) with root branching over deduplicated candidate schedules $\Pi_t$ and depth-2 branching over continuation policies (`greedy`, `rolling`, `physics_only`). Selection uses:

$$\mathrm{UCT}(s, a) = \bar{U}(s, a) + c \sqrt{\frac{\ln N(s)}{N(s, a)}}$$

with unvisited actions expanded first, $c = 0.7$, $\bar{U} = -\bar{L}$, iteration cap `12`, and wall-clock time cap `0.75 s`.

## 7. Feasibility Screening (`feasibility.py`)

For each operational direct-suppression unit $i$:

$$T_{\text{service}, i} = \max\!\left(0,\; H_{\text{rem}} - \text{mob}_i - \min_{j \in \mathcal{R}} \text{travel}_{i,j} - \text{wait}_i\right)$$

capped by remaining endurance and dispatch budget. Screening compares optimistic permanent line capacity $L_{\text{cap}}$ against estimated preview perimeter $L_{\text{req}}$ (`capacity_ratio = L_cap / L_req` with zero-denominator guard) and runs 4-connected BFS enclosure reachability. `capacity_ratio >= 1` **never** asserts strict containment, and heuristic search failure **never** sets `is_certified_infeasible = True`.
