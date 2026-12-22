# Historical PyroStack Metric Reconciliation (`0.9508` vs `0.9437`) — Phase 9.2 (Gate 6C)

Quantitative side-by-side reproduction via [`scripts/p92_stress_and_validation.py`](../../scripts/p92_stress_and_validation.py) (`validation_raw.json -> pyrostack_iou_reconciliation`). Same `10` incident- and bbox-disjoint PyroStack `2023` `wildfire_only` fires (`118,620` burnable cell-checkpoints, `pos = 6,666`, `ck ∈ {12, 24, 30}`, `rate_scale = 0.45`, `burn_duration = 6`, synthetic Phase 2.1 CA supervision).

## Exact Six-Decimal Reconciliation

| Configuration | `known_reliability` | `n_ensemble` | `aff_now` IoU | `aff_now` Brier | `aff_now` F1 | Source Report |
|---|---|---:|---:|---:|---:|---|
| `p9_exact_known_rel_ens48` | `SRC_ALPHA=0.82, BETA=0.68, GAMMA=0.76` | 48 | **`0.950837`** | **`0.002277`** | **`0.974799`** | Matches Phase 9 (`0.9508`) exactly |
| `p91_audit_empty_rel_ens32` | **`{}`** *(all sensors fell back to `r_unknown=0.60`)* | 32 | **`0.943656`** | **`0.002586`** | **`0.971011`** | Matches Phase 9.1 (`0.9437`) exactly |
| `p9_known_rel_ens32` | `SRC_ALPHA=0.82, BETA=0.68, GAMMA=0.76` | 32 | **`0.951435`** | **`0.002303`** | **`0.975113`** | Isolates `n_ensemble` effect (`+0.0006`) |

## Root Cause of the `0.0072` IoU Discrepancy
- **Sensor-reliability config difference (`-0.0078` IoU):** Phase 9.1's audit script [`scripts/p91_gate1_2_6_audit.py`](../../scripts/p91_gate1_2_6_audit.py) passed `known_reliability={}` (treating synthetic `SRC_ALPHA/BETA/GAMMA` as unknown sensors with `r_unknown = 0.60`), whereas Phase 9 passed the development reliability dictionary (`0.82 / 0.68 / 0.76`).
- **Ensemble Monte Carlo variance (`+0.0006` IoU):** Reducing `n_ensemble` from `48` to `32` changed IoU by only `+0.0006`.
- **No dataset drift, leakage, or evaluation-mask defect exists.**
- **Critical reporting reminder (unchanged from Phase 9.1):** Both `0.9508` and `0.9437` measure cumulative `affected_now` on slow synthetic Phase 2.1 CA supervision where `t0_persistence` alone achieves **`0.9437`**. Never report cumulative affected-area IoU as future fire-spread prediction IoU (`NEW_ONLY` hybrid `IoU = 0.0575`, `AP = 0.2672`).
