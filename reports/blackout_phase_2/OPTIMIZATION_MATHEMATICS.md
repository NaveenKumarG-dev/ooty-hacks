# Optimization Mathematics — `blackout_predictive_contain_v2`

## 1. Hard Operational Constraints (Official `U1`–`U6` Only)

Let $i \in \{\text{U1}, \dots, \text{U6}\}$ index the official firefighting units with persistent position $p_i$, speed $s_i$ (m/min), remaining capacity $Q_i \in \{0, \dots, Q_i^{\max}\}$ (cells), and cooldown $c_i = \lceil \text{cooldown\_min}_i / 10 \rceil$ (10-min ticks).

For unit $i$ transitioning from position $p$ (available at tick $\tau$) to burnable cell $j$:

$$T_{\text{travel}}(p, j, i) = \left\lceil \frac{100 \cdot (|r_j - r_p| + |c_j - c_p|)}{10 \cdot s_i} \right\rceil, \qquad T_{\text{comp}} = \tau + T_{\text{travel}} + 1$$

(Manhattan routing; conservative `1`-tick service duration per treated cell).

Hard constraints enforced inside MILP, candidate generation, and post-selection verification:
1. **Horizon feasibility:** $T_{\text{comp}} \le H$.
2. **Capacity conservation:** $\sum_{k} x_{i,k} \le Q_i$, with $Q_i^{\text{after}} = Q_i - \text{treated}_i \ge 0$.
3. **Burnability & non-overlap:** $j$ must be burnable and assigned to **at most one** unit across the episode window.
4. **Exact residual cooldown carryover:** Across $\Delta t = 12$ ticks between checkpoints (`18, 30, 42, 54, 66`):
   $$\tau^{\text{next}}_i = \max(0,\; T_{\text{comp, last}} + c_i - \Delta t)$$

## 2. Causal Temporal Feasibility Filtering

Using $K$ matched posterior fire-arrival trajectories $A^{(m)}_j \in \{0, 1, \dots, H, \infty\}$ simulated strictly with causal weather forecast $\hat{W}_{t+h}$ (never future weather packets or truth labels):

$$P_{\text{threat}}(j) = \frac{1}{K}\sum_{m=1}^K \mathbb{1}[1 \le A^{(m)}_j \le H], \qquad P_{\text{timely}}(i, j) = \frac{1}{K}\sum_{m=1}^K \mathbb{1}[A^{(m)}_j > T_{\text{comp}}(i, j) + \delta]$$

Only cells satisfying $T_{\text{comp}} \le H$, $P_{\text{threat}}(j) \ge 0.15$, and $P_{\text{timely}}(i, j) \ge 0.50$ enter the candidate set, ranked by downstream 5×5 threat leverage and natural rock-barrier anchoring ($1 + 0.35 \cdot |\mathcal{N}_4(j) \cap \text{Rock}|$) with `3×3`-sector spatial diversity.

## 3. Paired Counterfactual Marginal Value (Common Random Numbers)

All candidate plans $\pi$ share identical initial-state samples $S^{(m)}_0$ and exogenous uniform random tensors $U^{(m)}_{h}$:

$$\Delta A(\pi) = \frac{1}{K}\sum_{m=1}^K \big[A_m(\emptyset) - A_m(\pi)\big], \qquad \text{area (km}^2\text{)} = 0.01 \cdot \Delta A(\pi)$$

Fire advances strictly before barriers completed at step $h$ take effect on still-unaffected cells (`ages == 0`).

## 4. Risk-Sensitive Objective (Rockafellar & Uryasev, 2000)

For discrete empirical loss samples $L_m = A_m(\pi)$ (newly burned cells) at tail level $\alpha = 0.80$:

$$\text{CVaR}_{\alpha}(L) = \min_{\eta \in \mathbb{R}} \left[ \eta + \frac{1}{K(1-\alpha)}\sum_{m=1}^K \max(L_m - \eta, 0) \right]$$

To avoid double-weighting expected burned area, we penalize **excess tail risk** $(\text{CVaR}_{0.80} - \mathbb{E}[L])$:

$$J(\pi) = \mathbb{E}[A(\pi)] + \lambda \big(\text{CVaR}_{0.80}(A(\pi)) - \mathbb{E}[A(\pi)]\big) + \beta \frac{\text{Travel}_m(\pi)}{6 \times 3000} + \gamma \bar{R}_{\text{fail}}(\pi)$$

where $\bar{R}_{\text{fail}}(\pi)$ is the mean probability across assigned tasks that the target ignites before $T_{\text{comp}}$. Default weights: $\lambda = 0.25$, $\beta = 0.02$, $\gamma = 0.15$ (`λ = β = γ = 0` for the `v2_marginal_expected` ablation).
