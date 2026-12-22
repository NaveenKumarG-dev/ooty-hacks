# Literature Evidence — Phase 9.1 Regime Adaptation

- **Rothermel (1972)**, *A mathematical model for predicting fire spread in wildland fuels*, USDA FS Res. Paper INT-115, https://www.fs.usda.gov/research/treesearch/32533 — broad physical surface spread velocity scales & wind/slope/moisture damping structure.
- **Scott & Burgan (2005)**, *Standard Fire Behavior Fuel Models*, USDA FS Gen. Tech. Rep. RMRS-GTR-153, https://doi.org/10.2737/RMRS-GTR-153 — fuel-class spread ranges motivating the `1.0–15.0 m/min` regime ladder.
- **Hamilton (1989)**, *A new approach to the economic analysis of nonstationary time series*, Econometrica 57(2):357–384, https://doi.org/10.2307/1912559 — Markov regime-switching filter mixing floor (`mix_floor`) preventing permanent collapse on abrupt regime shifts.
- **Blom & Bar-Shalom (1988)**, *The interacting multiple model algorithm for systems with Markovian switching coefficients*, IEEE Trans. Autom. Control 33(8):780–783, https://doi.org/10.1109/9.1299 — inspiration for parallel regime-conditioned Bayesian filters averaged causally by predictive marginal likelihoods.
- **Arulampalam et al. (2002)**, *A tutorial on particle filters*, IEEE Trans. Signal Process. 50(2):174–188, https://doi.org/10.1109/78.978374 — exact predict/update recursion & numerical log-space weight normalization.
- **Rochoux et al. (2014)**, *Towards predictive data-driven simulations of wildfire spread*, Nat. Hazards Earth Syst. Sci., https://doi.org/10.5194/nhess-14-2951-2014 — causal state assimilation under sparse wildfire-front observations.

*Boundary:* Methods are literature-inspired adaptations; citations do not establish empirical field validity of synthetic regimes.
