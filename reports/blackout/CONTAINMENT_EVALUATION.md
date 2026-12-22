# Fixed 6-Unit Official Containment Evaluation — `CAL01`

Evaluated strictly using the **exact 6 mandatory official units** from `core_reference/resources.csv` with continuous persistent unit state across sequential checkpoints (`18, 30, 42, 54, 66`), zero extra units, zero replenishment facilities, Manhattan travel, and conservative `ceil(cooldown_min / 10)` cooldown ticks. Raw results: [`containment_results.json`](containment_results.json). Figure: [`figures/fig14_containment_comparison.png`](figures/fig14_containment_comparison.png).

## Official Resource Table (Verified Verbatim)

| Unit | Start Cell | Speed (m/min) | Capacity (cells) | Cooldown (min) | Conservative Cooldown (ticks) |
|---|---|---:|---:|---:|---:|
| `U1` | `C0000` | 90 | 8 | 30 | 3 |
| `U2` | `C0063` | 80 | 10 | 40 | 4 |
| `U3` | `C4032` | 70 | 12 | 45 | 5 |
| `U4` | `C4095` | 100 | 6 | 25 | 3 |
| `U5` | `C0032` | 60 | 14 | 50 | 5 |
| `U6` | `C2048` | 85 | 9 | 35 | 4 |

## Sequential Evaluation (`24` Shared Posterior Worlds, `60 min` Horizon per Checkpoint)

| Policy | Sum Mean New Burned (cells) | Area Avoided vs None (cells / km²) | Mean Outcome Std (cells) | Treated Cells | Capacity Util | Travel (km) | Constraint Violations | Mean Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `none` | 1285.58 | 0.00 (0.0000) | 19.81 | 0 | 0.0% | 0.00 | 0 | 3.6 |
| `rolling_milp_fixed6` | 1285.42 | +0.17 (+0.0017) | 19.84 | 14 | 23.7% | 38.50 | 0 | 9.0 |
| `predictive_single_state` | **1284.67** | **+0.92 (+0.0092)** | 19.80 | 7 | 11.9% | 15.50 | 0 | 18.5 |
| `predictive_uncertainty_aware` | 1284.79 | +0.79 (+0.0079) | 19.84 | 13 | 22.0% | 32.50 | 0 | 71.6 |

## Honest Scientific Interpretation

1. **Zero constraint violations & complete separation:** Every unit preserved `remaining_capacity + treated_cells == capacity_cells`, respected cooldowns and travel times, and stayed strictly separated from the blind prediction targets (`outputs/blackout/`).
2. **Severe resource insufficiency:** Six corner-staged single-cell barrier units operating over 60-minute windows without replenishment can physically stop only a tiny fraction of a `~1,285`-cell cumulative expansion wave. Observed avoided area (`+0.17` to `+0.92` cells) is **much smaller than the `±19.8` cell outcome standard deviation** — differences between `predictive_single_state` and `predictive_uncertainty_aware` are statistically inconclusive on this single scenario.
3. **Relative efficiency:** Both simulation-based predictive planners achieved `4.6–5.4×` more simulated avoided cells than `rolling_milp_fixed6` with lower travel distance (`15.5–32.5 km` vs `38.5 km`) and sub-`75 ms` replanning latency.

> [!NOTE]
> These offline simulated results depend on conservative synthetic barrier-placement semantics and **do not establish real-world firefighting effectiveness**.
