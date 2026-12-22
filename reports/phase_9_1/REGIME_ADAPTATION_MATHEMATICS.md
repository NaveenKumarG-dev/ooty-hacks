# Multi-Regime Bayesian Filtering Mathematics (`fireline/observability/regime_adaptive.py`)

## 1. Continuous-Time Hazard Model per Regime $m \in \{1,\dots,M\}$
For physical regime $m$ with base spread velocity $v_{0,m}$ (`m/min`):

$$v_{ij,m}(t) = \text{clip}\!\Big(v_{0,m} \cdot f_i \cdot e^{-c_{m,m} m_i} \cdot e^{c_s \tan s_{ij} + c_{w,m} w_{ij}(t)},\; 0,\; v_{\max}\Big)$$

$$h_{ij,m}(t) = \frac{v_{ij,m}(t)}{d_{ij}}\; [\text{min}^{-1}], \qquad p_{ij,m}(\Delta t) = 1 - \exp\!\big(-h_{ij,m}(t)\,\Delta t\big)$$

## 2. Causal Latent-Regime Weight Update (Hamilton / IMM Mixing)
Starting from uniform prior $w_{m,0} = 1/M$ (all regime parameters **frozen**; strictly latent-state Bayesian inference, zero online gradient fitting):

1. Compute each regime's predictive marginal log-likelihood of valid causal observations $z_\tau$ at event step $\tau$:
   $$\ell_{m,\tau} = \sum_{(r,c)\in z_\tau} \ln \!\left(\sum_{x \in \{0,1,2\}} p_{\text{rob}}(z_{r,c} \mid x, s)\, B^{(m),-}_\tau(x, r, c)\right)$$
2. Apply forgetting/mixing floor $\epsilon_{\text{mix}}$ so weights can track abrupt regime shifts without irreversible collapse:
   $$\tilde{w}_{m,\tau} = (1 - \epsilon_{\text{mix}})\, w_{m,\tau-1} + \frac{\epsilon_{\text{mix}}}{M}$$
   $$\ln w_{m,\tau} = \ln \tilde{w}_{m,\tau} + \eta_w (\ell_{m,\tau} - \max_k \ell_{k,\tau}), \qquad w_{\cdot,\tau} = \text{softmax}(\ln w_{\cdot,\tau})$$

## 3. Mixture State & Paired Trajectory Forecast
$B^{\text{mix}}_t = \sum_m w_{m,t} B^{(m)}_t$. Forecasts allocate integer trajectory counts $n_m \propto w_{m,t}$ summing exactly to $M$ and propagate each batch under its own regime hazard $h_{ij,m}$, guaranteeing exact joint-event probability coherence without post-hoc clamping.
