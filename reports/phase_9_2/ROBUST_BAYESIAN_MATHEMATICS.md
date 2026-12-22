# Robust Bayesian Evidence Fusion & Controlled Switching Mathematics — Phase 9.2

## 1. Overflow/Underflow-Safe Log-Sum-Exp Normalization
For unnormalized log-weights $\ell_1, \dots, \ell_M$ across regimes $m \in \{1,\dots,M\}$:
\[
\operatorname{logsumexp}(\ell) = \ell^* + \log \sum_{m=1}^{M} \exp(\ell_m - \ell^*), \quad \ell^* = \max_m \ell_m
\]
\[
w_{m,t} = \exp\big(\ell_m - \operatorname{logsumexp}(\ell)\big)
\]
This guarantees $0 \le w_{m,t} \le 1$, $\sum_m w_{m,t} = 1$, and zero IEEE-754 overflow/underflow.

## 2. Exact Incremental Predictive Filtering vs Double-Counting Prevention
Let $H_{t-1}$ be all previously assimilated packets and $z_{i,t}$ newly eligible packets at step $t$.
For each regime $m$, the **predictive** marginal observation likelihood is evaluated against the *propagated prior* $B_{m,t|t-1}$ **before** incorporating $z_{i,t}$ into the cell posterior:
\[
p(z_{i,t} \mid m, H_{t-1}) = \sum_{s \in \{\text{unaff},\text{burn},\text{cool}\}} B_{m,t|t-1}(s) \, L_s(z_{i,t})
\]
Each `RegimeCheckpoint` tracks `assimilated_packet_ids` (and, when semantic deduplication is enabled, `(source_id, event_step, row, col)` keys), ensuring previously assimilated packets are never counted twice across resumed checkpoints.

## 3. Correlation-Aware Per-Cell Grouping
- **`raw_sum` (legacy Phase 9.1):** sums all packets per `(row, col)` unconditionally.
- **`semantic_dedup_sum`:** keeps the highest-quality observation per `(source_id, row, col, event_step)` (deterministic tie-break by `packet_id`), then sums across distinct sources.
- **`reliability_grouped`:** after semantic deduplication, forms a reliability-weighted consensus log-likelihood per cell:
  \[
  \bar{\ell}_{r,c} = \frac{\sum_s r_s \ell_s}{\sum_s r_s}
  \]
  preventing $K$ overlapping sensors on the same cell-step from multiplying evidence $K\times$.
- **`kish_effective_grouped`:** scales $\bar{\ell}_{r,c}$ by $\sqrt{\min(n_{\text{cap}}, n_{\text{eff}})}$, where $n_{\text{eff}} = (\sum_s r_s)^2 / \sum_s r_s^2$ (Kish effective sample size, Kish 1965), capping per-cell multi-source gain at $\sqrt{2}$.

## 4. Six Evidence-Weighting Modes (Exact Bayes vs Tempered Scoring)
With shifted per-step marginal log-likelihood $\Delta_m = \log p(Z_t \mid m, H_{t-1}) - \max_j \log p(Z_t \mid j, H_{t-1})$:
- **A (`A_incremental_raw`):** $\tilde{\Delta}_m = \Delta_m$ — exact incremental predictive Bayes on deduplicated evidence.
- **B (`B_tempered_sqrt_n`):** $\tilde{\Delta}_m = (\tau_0 / \sqrt{N_{\text{cells}}}) \Delta_m$ — sublinear power-posterior tempering (**not** exact Bayes; see Bissiri, Holmes & Walker 2016; Miller & Dunson 2019).
- **C (`C_mean_ll_over_n`):** $\tilde{\Delta}_m = (\tau_0 / N_{\text{cells}}) \Delta_m$ — density-invariant mean log-likelihood scoring (**not** exact Bayes).
- **D (`D_reliability_grouped`):** $\tilde{\Delta}_m = \tau_0 \Delta_m$ on reliability-grouped cell evidence.
- **E (`E_effective_n_weighted`):** $\tilde{\Delta}_m = \tau_0 \min\!\big(1, \sqrt{N_{\text{ref}} / N_{\text{cells}}}\big) \Delta_m$ with Kish-grouped cells ($N_{\text{ref}} = 25$, a generic 5×5 patch scale; **not** exact Bayes).
- **F (`F_bounded_huber_ll`):** $\tilde{\Delta}_m = C \tanh(\tau_0 \Delta_m / C)$ — smooth saturating robust log-likelihood ratio bound (**not** exact Bayes; caps any single dense/corrupted batch to $\le C$ nats while preserving regime ordering and small-$\Delta$ linearity).

## 5. Controlled Markov Regime Transitions
Following Hamilton (1989) switching state-space models, the predicted regime prior is $w^-_t = w_{t-1} T$ with row-stochastic transition matrix $T_{jm} = P(m_t = m \mid m_{t-1} = j)$:
- **`mix_floor`:** $T = (1 - \alpha) I + (\alpha / M) \mathbf{1}\mathbf{1}^\top$ (permits immediate jumps to distant regimes).
- **`fixed_identity`:** $T = I$ (static unknown regime).
- **`tridiagonal_markov`:** $T_{ii} = p_{\text{stay}}$, remaining $1 - p_{\text{stay}}$ split equally over adjacent ordered regimes $i \pm 1$ (prevents 1-step teleporting from slow to rapid regimes while tracking genuine shifts smoothly).
- **`persistent_diag_markov`:** $T_{ii} = p_{\text{stay}}$, off-diagonal $(1 - p_{\text{stay}}) / (M - 1)$ (permits abrupt jumps under sustained evidence).

## 6. Verifiable References
1. **Hamilton, J. D. (1989).** *A new approach to the economic analysis of nonstationary time series and the business cycle.* Econometrica, 57(2), 357–384. https://doi.org/10.2307/1912559
2. **Rothermel, R. C. (1972).** *A mathematical model for predicting fire spread in wildland fuels.* USDA Forest Service Research Paper INT-115. https://www.fs.usda.gov/research/treesearch/32533
3. **Kish, L. (1965).** *Survey Sampling.* John Wiley & Sons (effective sample size $n_{\text{eff}} = (\sum w_i)^2 / \sum w_i^2$).
4. **Bissiri, P. G., Holmes, C. C., & Walker, S. G. (2016).** *A general framework for updating belief distributions.* JRSS Series B, 78(5), 1103–1130. https://doi.org/10.1111/rssb.12158
5. **Miller, J. W., & Dunson, D. B. (2019).** *Robust Bayesian inference via coarsening.* JASA, 114(527), 1113–1125. https://doi.org/10.1080/01621459.2018.1469995
6. **Blom, H. A. P., & Bar-Shalom, Y. (1988).** *The interacting multiple model algorithm for systems with Markovian switching coefficients.* IEEE Trans. Automatic Control, 33(8), 780–783. https://doi.org/10.1109/9.1299
