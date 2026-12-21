## Surface physics audit

**High severity, verified.** The previous heat source introduced an extra category area fraction. It multiplied the already weighted dead and live terms by their shares of total surface area. It also used individual surface shares where Albini calls for weights summed within a size subclass. Both errors attenuate mixed beds. Merging cured herb into 1-hour wood before calculating characteristic SAV, fine moisture and heat sink changed nonlinear terms. The correction keeps a sixth particle class. It particularly matters in SH9, whose 1-hour and cured fractions fall in different size bins. Read the [Rothermel foundation](https://research.fs.usda.gov/treesearch/32533), [Albini modifications](https://research.fs.usda.gov/treesearch/29574) and [Andrews 2018, tables 6a–6c and 13a–b](https://nrfirescience.org/sites/default/files/2023-07/rmrs_gtr371.pdf) together.

**Rejected.** Comparison with [Scott and Burgan, table 7, PDF page 24](https://www.fs.usda.gov/rm/pubs/rmrs_gtr153.pdf) found agreement for the nonzero loads, associated SAVs, dynamic flags, depths, extinction moistures and heat values of all 40 burnable rows. Unused SAV entries are zero here. GR6 uses 9,000 Btu/lb and the other rows use 8,000. The five NB codes remain inert. Unsupported codes previously inherited GS2. They now prevent spread. The table check was manual. The separate scalar test shares the parameter table and independently checks arithmetic.

### Equations and units

Let j denote particle class within category i (dead or live). Load w is oven-dry, converted from short tons/acre by 2,000/43,560. Depth is in feet, particle density is 32 lb/ft³ and SAV s is ft⁻¹. The coarser dead SAVs are 109 and 30. Moisture M is a dry-weight fraction. Dynamic fuels transfer clip((1.20 − Mherb)/0.90, 0, 1) of live herb load to dead herb without changing total mass. Cured particles retain herb SAV and take 1-hour moisture. Static models have zero transfer.

- Aij = wij sij / 32. Write fij = Aij/Ai and fi = Ai/ΣAi. Then σ = Σ fi Σ fij sij, ρb = Σw/depth, β = ρb/32 and βop = 3.348 σ⁻⁰·⁸¹⁸⁹. Empty classes contribute zero.
- With q = β/βop, Γmax = σ^1.5/(495 + 0.0594 σ^1.5), A = 133 σ^(−0.7913) and Γ = Γmax exp[A(log q + 1 − q)]. The original exponents and coefficients were correct.
- Fine dead and live loads use weights w exp(−138/s) and w exp(−500/s) respectively. With D and L their sums and Md the fine-dead weighted moisture, Mx,live = max(Mx,dead, 2.9 D/L (1 − Md/Mx,dead) − 0.226) when live load exists.
- ηM = 1 − 2.59r + 5.11r² − 3.52r³, r = Σ fij Mij / Mx,i. Set ηM to zero at or above extinction, including roundoff within 10⁻¹². ηS = min(1, 0.174 × 0.01^(−0.19)) ≈ 0.417. Total mineral fraction is 0.0555. Previous damping polynomials were correct. The old comment claiming ηS near one was incorrect.
- gij sums fij over members of the same SAV band, with lower edges 16, 48, 96, 192, 1,200. The production simplification is specific to FBFM40. For its coexisting live classes the g weight is one. For dead loads 109 and 30 occupy distinct bins. Net Wi = Σ gij wij (1 − 0.0555). IR = Γ Σ Wi hi ηM,i ηS in Btu/ft²/min.
- ξ = exp[(0.792 + 0.681√σ)(β + 0.1)]/(192 + 0.2595σ). R0 = IR ξ / [ρb Σ fi Σ fij exp(−138/sij)(250 + 1116 Mij)] in ft/min.
- φw = C U^B q^(−E), C = 7.47 exp(−0.133 σ^0.55), B = 0.02526 σ^0.54, E = 0.715 exp(−0.000359 σ). U is midflame ft/min. φs = 5.275 β^(−0.3) tan²(slope). Combine vectors before taking the norm Φ. Head speed = 0.00508 R0 (1 + Φ) in m/s before calibration. The 3 m/s cap and 75° slope clip are engineering choices. These equations describe steady surface spread. The raster applies speed to horizontal map distances without a separate slope-distance correction.

Selected production lines from `fireline/react/rothermel.py` follow.

```python
gamma = gamma_max * np.exp(a_exp * (np.log(beta_ratio) + 1.0 - beta_ratio))
wn_dead = (1 - S_T) * (fine_weighted + a10 * w10 + a100 * w100) / a_dead
wn_live = (1 - S_T) * (wlh_live + wlw)
i_r = gamma * hc * ETA_S_CONST * (wn_dead * eta_md + wn_live * eta_ml)
```

### Wind, grid and ellipse

**High severity, verified.** With canopy enabled and cover below 20%, the old WAF branch multiplied the WAF scale twice. At scale 0.70, GR received 0.196 instead of 0.280. The revised branch scales exactly once, including zero. Assumed 20-foot reference values for GR/GS/SH/TU/TL/SB are 0.40/0.35/0.30/0.20/0.15/0.25. The canopy experiment replaces the base at cover fraction c ≥ 0.2 with clip(0.35(1 − 0.65c), 0.10, 0.40). This empirical proxy can increase WAF in timber and is discontinuous at the threshold. It lacks a stand-height and crown-fill model. Its benefit is uncertain.

**Medium severity, verified.** The legacy optional 0.9 IR wind limit operated before vector addition. It now caps equivalent wind after combining slope and wind, preserving direction. The default omits this legacy limit following [Andrews 2018 §5.4.4](https://research.fs.usda.gov/treesearch/55928). The sanity ceiling on final spread still applies.

**Grid convention.** The local PyroStack data dictionary specifies 20-foot wind in mph, converted by 0.44704 to m/s. Apply WAF and divide by 0.00508 for ft/min. Assume [meteorological FROM bearings](https://marine.weather.gov/glossary.php?word=wind+direction) relative to true north. Project a small true-north displacement at tile center back to EPSG:5070, add atan2(Δx, Δy) to the bearing, and wrap at 360°. Offsets ranged from −13.05° to +17.09° in wildfire validation. The test checks the independent Albers relation −0.60290277(longitude + 96°) at three longitudes. Aspect is assumed grid-relative downslope. Missing or negative aspect contributes zero. Both directions use (−sin θ, −cos θ) in (east,north), with raster forward vector (dc,−dr)/distance. Opposing vectors can cancel physically. The upstream angle processing remains uncertain. The unrotated control measures sensitivity.

**Rejected.** [Finney’s FARSITE model, equations 3–4](https://www.frames.gov/documents/catalog/spa/finney_1998_2004.pdf) uses effective midflame m/s. Invert φw at Φ to get Ueff = 0.00508 [Φ/(C q^(−E))]^(1/B). LB = 0.936 exp(0.2566 Ueff) + 0.461 exp(−0.1548 Ueff) − 0.397, clipped to [1,8]. Eccentricity e = √(1 − LB⁻²). The focus-based radial velocity R(α) = Rhead(1 − e)/(1 − e cos α) gives head, lateral ray and backing speeds in the ratio 1 : (1 − e) : (1 − e)/(1 + e). The lateral ray differs from the maximum half-width growth of a translating ellipse. At zero forcing LB = 1.

**Independent checks.** GR1 at 8% dead, 100% herb, flat ground and 9 mph midflame gives 8.165906 ft/min without the limit, 0.700955 with it, a threshold of 1.62705 mph and LB 2.47838. Andrews figure 46 gives 8.2, 0.7 and 1.6 to published precision. A scalar Python calculation looping over size classes checked IR and base ROS in 120 cases (40 models × 30/75/120% herb moisture, dead 6/8/10%, live woody 80%) at 2×10⁻⁶ relative tolerance. This verifies the tested equations, without implying field-scale accuracy or full BehavePlus equivalence.
