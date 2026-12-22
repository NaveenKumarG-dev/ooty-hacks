# Robustness & Stress-Test Report — `CAL01`

Controlled input perturbations evaluated strictly on `CAL01` (`M=64`, frozen `burn_duration=5, rate_scale=0.50, obs_weight=1.80`, zero blind tuning). Raw JSON: [`stress_test_results.json`](stress_test_results.json). Figure: [`figures/fig13_stress_tests.png`](figures/fig13_stress_tests.png).

| Stress Scenario | Mean Brier | Burn Brier | Aff Brier | New3 Brier | New6 Brier | Aff AUC | Mean Entropy (`affected`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nominal_clean` | 0.0511 | 0.0508 | 0.0546 | 0.0382 | 0.0607 | 0.9792 | 0.1432 |
| `duplicates_50pct_deduped` | **0.0511** | 0.0508 | 0.0546 | 0.0382 | 0.0607 | 0.9792 | 0.1432 |
| `weather_15pct_outliers` | **0.0509** | 0.0506 | 0.0545 | 0.0380 | 0.0605 | 0.9793 | 0.1434 |
| `weather_80pct_missing` | 0.0510 | 0.0505 | 0.0547 | 0.0381 | 0.0607 | 0.9797 | 0.1425 |
| `outage_drop_sat_droneB` | 0.0512 | 0.0512 | 0.0555 | 0.0379 | 0.0601 | 0.9791 | 0.1452 |
| `thermal_15pct_sentinels` | 0.0517 | 0.0514 | 0.0562 | 0.0382 | 0.0612 | 0.9778 | 0.1440 |
| `extra_delay_6steps_50pct` | 0.0522 | 0.0523 | 0.0563 | 0.0386 | 0.0618 | 0.9772 | 0.1451 |
| `sparsity_75pct_drop` | 0.0536 | 0.0544 | 0.0591 | 0.0385 | 0.0626 | 0.9747 | 0.1461 |
| `total_thermal_blackout` | 0.0549 | 0.0559 | 0.0609 | 0.0391 | 0.0638 | 0.9733 | 0.1456 |
| `contradictory_20pct_flip` | **0.0661** | 0.0652 | 0.0812 | 0.0436 | 0.0744 | 0.9523 | **0.1622** |

## Findings

- **Exact duplicate invariance:** Injecting 50% duplicate thermal packets yielded bit-identical metrics (`0.0511`, entropy `0.1432`) after QC deduplication.
- **Weather corruption immunity:** 15% corrupted `300 km/h / 720°` weather outliers and 80% missing weather caused `<0.0002` Brier drift thanks to physical range gating + MAD vector rejection + temporal persistence fallback.
- **Graceful degradation under sensor loss:** Dropping `SAT_A + DRONE_B`, dropping 75% of all packets, adding `+6`-step latency to 50% of packets, or a **total thermal blackout** increased Brier smoothly from `0.0511` to `0.0549` (still maintaining `affected_now` AUC `0.9733`) while raising mean entropy (`0.1432 → 0.1461`).
- **Documented failure case (`contradictory_20pct_flip`):** Flipping 20% of valid thermal readings to `0.02 ↔ 0.98` degraded mean Brier by `+0.0150` (`0.0511 → 0.0661`, `new_affected_3` AUC `0.876 → 0.784`). Importantly, uncertainty responded appropriately (`entropy: 0.1432 → 0.1622`, `+13.3%`), flagging degraded reliability rather than presenting false certainty.
