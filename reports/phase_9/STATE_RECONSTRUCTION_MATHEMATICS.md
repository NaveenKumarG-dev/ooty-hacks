# Generalized Bayesian State Reconstruction Mathematics

Module: [`fireline/observability/reconstruction.py`](../../fireline/observability/reconstruction.py).

## 1. Discrete Age-Structured State Space
Per burnable cell $i$ on an $H \times W$ grid (`y_m = row × 100`, `x_m = col × 100`), $z_{i,t} \in \{0, 1, \dots, D+1\}$ denotes unaffected ($0$), actively burning age $0\dots D-1$ ($1\dots D$), and cooled/previously affected ($D+1$). Non-burnable cells satisfy $P(z_{i,t} = 0) \equiv 1$.

## 2. Prediction Step (Independent 8-Neighbor Noisy-OR)
Using physical wind components $(u_t, v_t)$ from [`weather_recon.py`](../../fireline/observability/weather_recon.py) and an **independently trained** PyroStack `2019` logistic transition model (`GenericTransitionModel`):

$$p_{\text{ign}}(i, t) = 1 - \prod_{j \in \mathcal{N}_8(i)} \big(1 - \text{clip}(\alpha_{\text{rate}} p_{j \to i}(t), 0, 1-10^{-6}) \cdot P(1 \le z_{j,t-1} \le D)\big)$$

Assumption: conditional independence across neighboring burning cells. Scalar $\alpha_{\text{rate}}$ is calibrated **exclusively on PyroStack `2019` train** and frozen before `2023` val or `BLACKOUT` evaluation.

## 3. Robust Multi-Source Update With Unknown-Sensor Prior
For valid observation $y \in [0, 1]$ from source $s$ (known or unseen), quality hint $q$, and conflict flag $c$:

$$p(y \mid x, s) = r_{\text{eff}}(s, q, c) \cdot \mathcal{N}(y;\mu_x, \sigma_x) + (1 - r_{\text{eff}}(s, q, c)) \cdot 1.0$$

Unknown sensors automatically receive the conservative prior $r_{\text{unknown}} = 0.60$, modulated by $0.45 + 0.55 q$ and penalized by `0.65` on flagged cross-source conflicts. Per-cell-step log-likelihood spread is capped at `max_step_llr = 4.0` to dampen correlated bursts.

## 4. Delayed Replay & Paired Forecasting
`GenericCausalPacketStore.get_available(scenario_id, cutoff, replay_window=...)` enforces `event_step <= cutoff AND available_step <= cutoff`. Paired trajectories $(A^{(m)}_t, A^{(m)}_{t+h_1}, A^{(m)}_{t+h_2})$ guarantee structurally: $0 \le p_{\text{burn}} \le p_{\text{aff}} \le 1$, $0 \le p_{\text{new},h_1} \le p_{\text{new},h_2} \le 1 - p_{\text{aff}}$.
