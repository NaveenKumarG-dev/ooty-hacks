# Early (`T0`) vs. Delayed (`+12h`) Intervention — Kelly Fire Matrix (Phase 10.8.1)

**Full machine-readable matrix (32 scenarios):** [`CONTAIN_VERIFICATION_MATRIX.csv`](CONTAIN_VERIFICATION_MATRIX.csv)  
**Conditions:** Identical Kelly Fire static inputs (`EPSG:5070`, `FBFM40`, `t0` weather persistence), `seed=2026`, `rolling` policy (or `none`). Zero modified weights, thresholds, or intervention physics.

---

## 1. Headline Comparison (`aniso`, `12 h`, `standard` fleet)

| Metric | Early Intervention (`T0` observed) | Delayed Intervention (`+12h` simulated) | Phase 10.4 Reference (`T0`) |
|---|---:|---:|---:|
| **Initial Affected Area / Cells** | **`0.07 km²` (`7` cells)** | **`2.24 km²` (`224` cells)** | `0.07 km²` (`7` cells) |
| **Effective Start Time (UTC)** | `2023-08-15 19:13:02Z` | `2023-08-16 07:13:02Z` | `2023-08-15 19:13:02Z` |
| **Uncontrolled Final Area** | **`0.30 km²`** | **`3.56 km²`** | `0.30 km²` |
| **Controlled Final Area** | **`0.17 km²`** | **`3.52 km²`** | `0.17 km²` |
| **Net Simulated Avoided Area** | **`+0.13 km²` (`13.0 ha`)** | **`+0.04 km²` (`4.0 ha`)** | `+0.13 km²` |
| **New-Growth Reduction** | **`56.52%`** | **`3.03%`** | `56.5%` |
| **Executed Interventions** | **`18 / 18`** | **`11 / 11`** | `18` |
| **Fire-Contact Violations** | **`0`** | **`1`** | `0` |
| **Units Exhausted / OOS** | `1` | `2` | — |
| **Travel Distance** | `21.2 km` | `31.0 km` | — |
| **Feasibility / Capacity Ratio** | `candidate_plan_feasible...` (`1.60`) | **`resource_constrained` (`0.43`)** | — |
| **Strict 3-Tick Containment** | **`False` (NOT declared)** | **`False` (NOT declared)** | `False` |

**Exact baseline reproduction:** Every metric of the Phase 10.4 Kelly `T0` standard `12 h` `aniso` baseline reproduced **verbatim** (`0.07 → 0.30 vs 0.17 km²`, `+0.13 km²`, `56.52%`, `18/18`, `0` violations).

---

## 2. Full 32-Scenario Summary

### A. Early Intervention — `T0` Observed Proxy (`0.07 km²`, `7` cells)
| Engine | Horizon | Preset | Unc (km²) | Ctrl (km²) | Avoided (km² / ha) | New-Growth Red. | Intv. | Viol. | Travel (km) | Cap. Ratio | Runtime (ms) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `aniso` | `12h` | `no_intervention` | `0.30` | `0.30` | `+0.00 / 0` | `0.0%` | `0/0` | `0` | `0.0` | `0.00` | `59` |
| `aniso` | `12h` | `limited` | `0.30` | `0.22` | `+0.08 / 8` | `34.78%` | `8/8` | `0` | `3.0` | `1.00` | `167` |
| **`aniso`** | **`12h`** | **`standard`** | **`0.30`** | **`0.17`** | **`+0.13 / 13`** | **`56.52%`** | **`18/18`** | **`0`** | **`21.2`** | **`1.60`** | **`196`** |
| `aniso` | `12h` | `expanded` | `0.30` | `0.15` | `+0.15 / 15` | `65.22%` | `32/32` | `0` | `33.9` | `3.20` | `222` |
| `aniso` | `24h` | `limited` | `0.95` | `0.70` | `+0.25 / 25` | `28.41%` | `14/14` | `0` | `7.1` | `1.00` | `319` |
| `aniso` | `24h` | `standard` | `0.95` | `0.55` | `+0.40 / 40` | `45.45%` | `28/28` | `0` | `37.5` | `1.80` | `418` |
| `aniso` | `24h` | `expanded` | `0.95` | `0.53` | `+0.42 / 42` | `47.73%` | `32/32` | `0` | `38.8` | `5.60` | `558` |
| `grouped` | `12h` | `limited` | `0.22` | `0.12` | `+0.10 / 10` | `66.67%` | `7/7` | `0` | `2.8` | `1.00` | `142` |
| `grouped` | `12h` | `standard` | `0.22` | `0.09` | `+0.13 / 13` | `86.67%` | `18/18` | `0` | `19.0` | `1.60` | `529` |
| `grouped` | `12h` | `expanded` | `0.22` | `0.09` | `+0.13 / 13` | `86.67%` | `32/32` | `0` | `34.3` | `3.20` | `563` |
| `grouped` | `24h` | `limited` | `0.56` | `0.26` | `+0.30 / 30` | `61.22%` | `13/13` | `0` | `7.7` | `1.00` | `683` |
| `grouped` | `24h` | `standard` | `0.56` | `0.17` | `+0.39 / 39` | **`79.59%`** | `28/28` | `0` | `29.6` | `1.80` | `1245` |
| `grouped` | `24h` | `expanded` | `0.56` | `0.19` | `+0.37 / 37` | `75.51%` *(lower than std!)* | `32/32` | `0` | `36.4` | `5.60` | `1241` |

*(Negative/non-monotonic result preserved honestly: on `T0 | grouped | 24h`, `expanded` slightly underperformed `standard` by `−0.02 km²` due to greedy rolling-horizon assignment ordering.)*

### B. Delayed Intervention — `+12h` Simulated Forecast State (`2.24 km²`, `224` cells)
| Engine | Horizon | Preset | Unc (km²) | Ctrl (km²) | Avoided (km² / ha) | New-Growth Red. | Intv. | Viol. | Travel (km) | Cap. Ratio | Runtime (ms) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `aniso` | `12h` | `limited` | `3.56` | `3.52` | `+0.04 / 4` | `3.03%` | `3/3` | `0` | `0.8` | `0.15` | `214` |
| **`aniso`** | **`12h`** | **`standard`** | **`3.56`** | **`3.52`** | **`+0.04 / 4`** | **`3.03%`** | **`11/11`** | **`1`** | **`31.0`** | **`0.43`** | **`351`** |
| `aniso` | `12h` | `expanded` | `3.56` | `3.47` | `+0.09 / 9` | `6.82%` | `19/19` | `1` | `48.2` | `0.86` | `553` |
| `aniso` | `24h` | `standard` | `5.49` | `5.45` | `+0.04 / 4` | `1.23%` | `11/11` | `1` | `31.0` | `0.43` | `538` |
| `aniso` | `24h` | `expanded` | `5.49` | `5.41` | `+0.08 / 8` | `2.46%` | `21/21` | `1` | `53.1` | `0.86` | `968` |
| `grouped` | `12h` | `standard` | `3.14` | `3.03` | `+0.11 / 11` | `12.22%` | `16/16` | `0` | `40.9` | `0.43` | `709` |
| `grouped` | `12h` | `expanded` | `3.14` | `2.99` | `+0.15 / 15` | `16.67%` | `23/23` | `1` | `57.0` | `0.86` | `865` |
| `grouped` | `24h` | `standard` | `4.38` | `4.14` | `+0.24 / 24` | `11.21%` | `19/19` | `0` | `44.8` | `0.43` | `1313` |
| `grouped` | `24h` | `expanded` | `4.38` | `4.01` | `+0.37 / 37` | `17.29%` | `25/25` | `1` | `58.9` | `0.86` | `1467` |

**Zero boundary escapes** (`unc_boundary_crossed = False`, `ctrl_boundary_crossed = False`) and **`conservation_ok = True`** across all `32/32` runs. **Zero strict containment declarations** (`strict_contained = False`) across all `32/32` runs.

---

## 3. Factor-by-Factor Diagnosis of Low Delayed Effectiveness (`3.03%`)
1. **Delayed initialization (PRIMARY):** Starting at `2.24 km²` (`224` cells) instead of `0.07 km²` (`7` cells) cuts `standard` new-growth reduction from **`56.52% → 3.03%`**.
2. **Resource scarcity (PRIMARY):** `capacity_ratio` collapses from **`1.60 → 0.43`** (even `expanded` only reaches `0.86 < 1.0`), with `1` unit lost to fire contact and `2` exhausted/OOS.
3. **Model mismatch (CONTRIBUTING):** REACT's `+12h` hybrid forecast (`2.24 km²`) is **7.5× larger** than `aniso`'s own `+12h` physics growth (`0.30 km²`).
4. **Insufficient duration? (NOT the cause):** Extending `+12h` delayed `aniso` from `12h → 24h` actually **lowers** new-growth reduction (`3.03% → 1.23%`) because resources are already spent/lost.
5. **Stale state / backend caching? (RULED OUT):** Zero simulation-result cache exists; fresh deterministic executions match bit-for-bit.
