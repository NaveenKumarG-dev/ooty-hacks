# Planner Architecture — `blackout_predictive_contain_v2`

Implemented as an isolated, opt-in module in [`fireline/blackout/containment_v2.py`](../../fireline/blackout/containment_v2.py). Phase 1's [`containment_adapter.py`](../../fireline/blackout/containment_adapter.py) remains completely intact for exact baseline reproduction.

## Pipeline

```text
CausalPacketStore(s, t)
        │
        ▼
Bayesian age-structured assimilation + causal weather forecast
        │
        ▼
MatchedEnsemble (K_screen = 16, shared CRN tensors & arrival times)
        │
        ▼
generate_feasible_candidates()
  • Hard reachability (T_comp <= H)
  • P_threat >= 0.15 & P_timely >= 0.50
  • Downstream 5×5 threat + rock-anchor bonus + 3×3 sector diversity
        │
        ▼
Two-Stage Bounded Search (time cap = 1.8 s, fallback = hold_idle)
  • Stage 1: Solo counterfactual ΔA(u, j) per unit candidate
  • Portfolio: hold_idle, milp_solo_marginal, milp_risk_adjusted,
               coordinated_wall_greedy (adjacent closure!), optional multiperiod_wall_schedule
  • Stage 2: Top-4 shortlist re-evaluated on larger CRN ensemble (K_verify = 32)
        │
        ▼
Hard-constraint verification + exact residual cooldown carryover
```

## Research References (Verified Sources vs Engineering Assumptions)

- **Rockafellar & Uryasev (2000)**, *Optimization of Conditional Value-at-Risk*, Journal of Risk 2(3):21–41, https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf — discrete CVaR formulation used in Section 4.
- **Belval, Wei & Bevers (2015)**, *A mixed integer program to model spatial wildfire behavior and suppression placement decisions*, Can. J. For. Res., https://doi.org/10.1139/cjfr-2014-0252 — arrival-time feasibility & spatial suppression placement inspiration.
- **Belval, Wei & Bevers (2016)**, *A stochastic mixed integer program to model spatial wildfire behavior and suppression placement decisions with uncertain weather*, Can. J. For. Res., https://doi.org/10.1139/cjfr-2015-0289 — stochastic ensemble evaluation & nonanticipativity.
- **Donovan & Rideout (2003)**, *An Integer Programming Model to Optimize Resource Allocation for Wildfire Containment*, USDA Forest Service, https://research.fs.usda.gov/treesearch/23594 — time-dependent arrival, cooldown/availability & capacity conservation inspiration (not perimeter containment shortcut).
- **Petersen et al. (2023)**, *Modelling and optimisation of extinction actions for wildfire suppression*, Combust. Sci. Technol., https://doi.org/10.1080/00102202.2023.2246195 — simulation-based counterfactual rollout evaluation.

*Engineering assumptions (not empirically calibrated firefighting models):* Manhattan travel routing, `1`-tick conservative service duration per treated cell, `0.35` rock-adjacency bonus, `5×5` downstream kernel, `α = 0.80` CVaR weights `(λ=0.25, β=0.02, γ=0.15)`.
