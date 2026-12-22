# Physical & Statistical Unit Verification (Gate 2)

## Dimensional Audit Across All Pipeline Quantities

| Quantity | Symbol | Units | Verified Handling |
|---|---|---|---|
| Rate of spread (velocity) | $v_{ij}$ | `m / min` (`m/s × 60`) | Physical regime speeds `1.0–15.0 m/min` (`0.017–0.25 m/s`) |
| Cell width / neighbor step | $d_{ij}$ | `m` | `100.0 m` cardinal, `141.42 m` diagonal (`100√2`) |
| Simulation interval | $\Delta t$ | `min` | `10.0 min` per tick (`h1 = 3` = `30 min`, `h2 = 6` = `60 min`) |
| Continuous-time event hazard | $h_{ij} = v_{ij} / d_{ij}$ | `min⁻¹` | Strictly nonnegative; halves when cell width doubles |
| Edge ignition probability | $p_{ij}(\Delta t) = 1 - e^{-h_{ij}\Delta t}$ | dimensionless `[0, 1]` | Exact semigroup: $1 - (1 - p(\Delta t))^2 = p(2\Delta t)$ |
| Wind vector components | $u, v$ | `m / s` | `km/h ÷ 3.6`; `u = -ws·sin(θ)`, `v = -ws·cos(θ)` |
| Physical cell area | $A$ | `km²` | `1 cell = 100 m × 100 m = 0.01 km²` |

## Distinguished Statistical Quantities
- **Conditional edge ignition probability** $p_{ij}(\Delta t)$: probability cell $i$ ignites from burning neighbor $j$ in one tick.
- **Sampled marginal transition frequency** (e.g., `0.875%` vs `19.69%`): dataset-level average over sampled `(fuel, moisture, wind, slope, d)` edges — NOT a physical spread velocity.
- **Cumulative affected probability** $P(A_t = 1)$: monotonic within any single trajectory, NOT directly comparable to `new_affected_h`.

## Independent Verification (`tests/test_phase9_1.py`)
`test_hazard_conversion_and_temporal_spatial_scaling` verified both the exact temporal semigroup identity ($1 - (1 - p(10))^2 = p(20)$ to `1e-12`) and spatial scaling ($1 - (1 - p_{200\text{m}})^2 = p_{100\text{m}}$ to `1e-12`).
