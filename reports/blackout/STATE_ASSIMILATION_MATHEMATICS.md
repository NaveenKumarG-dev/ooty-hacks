# State Assimilation & Paired Forecasting Mathematics

## 1. State Space

For each burnable cell $i \in \{0, \dots, 4095\}$ at 10-minute step $t$, we track $D + 2$ mutually exclusive discrete states, where $D$ is the CAL01-selected active burning duration (in 10-minute steps):

- $z_{i,t} = 0$: unaffected (burnable, never ignited by $t$).
- $z_{i,t} \in \{1, \dots, D\}$: actively burning with ignition age $a = z_{i,t} - 1$.
- $z_{i,t} = D + 1$: previously affected and cooled (inactive).

For non-burnable rock cells ($206$ cells where `land_cover == "rock"`, matching `CAL01` `burnable == 0` exactly), $P(z_{i,t} = 0) \equiv 1$ at all times.

## 2. Prior Propagation Step (8-Neighbor Noisy-OR)

Using physical wind vector components $(u_t, v_t)$ from causal weather reconstruction (`weather.py`) and the grouped-CV selected logistic transition model (`transition_model.py`), each directed edge $j \to i$ across the 8-neighbor stencil ($d \in \{100.0, 141.42\}\text{ m}$) yields edge probability:

$$p_{j \to i}(t) = \text{clip}\big(\alpha_{\text{rate}} \cdot \sigma(\beta_0 + \beta_1 f_i + \beta_2 m_i + \beta_3 \mathbb{1}_{\text{miss}}(m_i) + \beta_4 s_{j \to i} + \beta_5 w_{j \to i}(t) + \beta_6 d_{j \to i}),\, 0,\, 1 - 10^{-6}\big)$$

where $\alpha_{\text{rate}}$ is calibrated strictly on `CAL01` to compensate for mean-field / noisy-OR over-ignition across simultaneous correlated neighbors.

The cell-level marginal ignition probability at step $t$ is:

$$p_{\text{ign}}(i, t) = 1 - \prod_{j \in \mathcal{N}_8(i)} \big(1 - p_{j \to i}(t) \cdot P(1 \le z_{j,t-1} \le D)\big)$$

The exact Markov age-shift prior update is:

- $B^{-}_t(0) = B_{t-1}(0)\,(1 - p_{\text{ign}}(i, t))$
- $B^{-}_t(1) = B_{t-1}(0)\,p_{\text{ign}}(i, t)$
- $B^{-}_t(k) = B_{t-1}(k - 1)$ for $k = 2, \dots, D$
- $B^{-}_t(D + 1) = B_{t-1}(D + 1) + B_{t-1}(D)$

Notice irreversibility of cumulative affected state ($1 - B(0)$) is structural within every trajectory.

## 3. Multi-Source Robust Observation Update

Only thermal packets satisfying `scenario_id == s AND event_step <= cutoff AND available_step <= cutoff` are replayed from $t = 0$ (`C2015` active at age $0$) up to `cutoff_step`, naturally assimilating delayed packets at their true `event_step`.

For valid thermal packet $y \in [0, 1]$ from source $s$ with cleaned quality hint $q \in [0, 1]$ and cross-source conflict flag $c \in \{0, 1\}$, we evaluate a 10-bin Laplace-smoothed histogram density $L_{\text{hist}}(y \mid \text{class}, s)$ over $\{\text{unaffected}, \text{burning}, \text{cooled}\}$ mixed with a Uniform(0,1) outlier component:

$$L_{\text{rob}}(y \mid \text{class}, s) = r_{\text{eff}}(s, q, c) \cdot L_{\text{hist}}(y \mid \text{class}, s) + (1 - r_{\text{eff}}(s, q, c)) \cdot 1.0$$

with $r_{\text{eff}} = \text{clip}(r_s \cdot (0.45 + 0.55 q), 0.15, 0.95) \times (0.65 \text{ if } c = 1 \text{ else } 1)$.

Weighted log-likelihood increments $\omega_{\text{obs}} \ln L_{\text{rob}}$ are summed per cell-step and clipped in spread to $[-L_{\max}, 0]$ (`max_step_llr = 4.0`) to prevent correlated duplicate/multi-source packets from causing overconfident posterior collapse. Notably, low thermal values are allowed to support **both** unaffected and cooled states according to the empirical sensor histograms — never blindly forcing cooled cells back to unaffected.

## 4. Paired Stochastic Ensemble for 30/60-min New-Spread Forecasts

To ensure exact probabilistic coherence across `burning_now`, `affected_now`, `new_affected_3`, and `new_affected_6`, we sample $M$ paired age grids $A^{(m)}_t \sim \text{Cat}(B_t)$ at `cutoff_step` and propagate each trajectory $m \in \{1, \dots, M\}$ forward $h = 1, \dots, 6$ steps under stratified wind vector perturbations $(u_{t+h} + \epsilon_u \sigma_{uv}, v_{t+h} + \epsilon_v \sigma_{uv})$ and multiplicative transition-rate uncertainty $\mathcal{N}(1, 0.12^2)$ clipped to $[0.70, 1.35]$:

$$\hat{p}_{\text{burn}} = \frac{1}{M}\sum_m \mathbb{1}[1 \le A^{(m)}_t \le D], \qquad \hat{p}_{\text{aff}} = \frac{1}{M}\sum_m \mathbb{1}[A^{(m)}_t \ge 1]$$

$$\hat{p}_{\text{new}, h} = \frac{1}{M}\sum_m \mathbb{1}[A^{(m)}_t = 0 \land A^{(m)}_{t+h} \ge 1], \qquad h \in \{3, 6\}$$

This paired estimator structurally satisfies:

$$0 \le \hat{p}_{\text{burn}} \le \hat{p}_{\text{aff}} \le 1, \qquad 0 \le \hat{p}_{\text{new},3} \le \hat{p}_{\text{new},6} \le 1, \qquad \hat{p}_{\text{new},6} + \hat{p}_{\text{aff}} \le 1$$

with all four probabilities identically `0.0` on non-burnable rock cells.

## 5. Fixed 6-Unit Containment Objective

For candidate schedule $\pi$ respecting official unit positions, speeds, capacities, and cooldowns (`U1`–`U6`), evaluated over $K$ posterior hidden-state worlds:

$$J(\pi) = \mathbb{E}[\Delta A_{\text{new}}(\pi)] + \lambda_{\text{risk}} \cdot \text{Std}[\Delta A_{\text{new}}(\pi)] + \lambda_{\text{cost}} \cdot \frac{\text{Travel}_m(\pi)}{6 \times 3000}$$

with $\lambda_{\text{risk}} = 0.25$ (`0.0` for single-state baseline) and $\lambda_{\text{cost}} = 0.02$. Hard constraints are enforced inside the MILP and independently verified post-selection; penalties never substitute for feasibility.
