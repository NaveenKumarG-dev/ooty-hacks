# Phase 8.3 Intervention Model Assumptions

## 1. Preserved Authoritative Physics Engine

All counterfactual evaluations preserve the unmodified **Phase 2.1 anisotropic cellular automata** engine (`AnisotropicCAModel`, frozen parameters `rate=0.005`, `wind=0.08`, `burn_duration_min=120`, 16-neighbor supercover travel-time wavefront solver on `64 × 64` at `100 m` / `10 min`). No-intervention trajectories are bit-for-bit identical to Phases 4, 8.1, and 8.2.

## 2. Intervention Mechanisms and Decay

| Action Type | Simulator State Variable | Physical Abstraction | Half-Life | Persistence | Restrictions |
|---|---|---|---:|---|---|
| `control_line` | `InterventionBuffer.firebreak_mask` | Permanent unburnable barrier cell (`100 m` cell-equivalent) | ∞ | Permanent | Only unburned burnable cells; 4-connected supercover blocks diagonal/knight jumps |
| `water` | `InterventionBuffer.water_moisture_bonus_pct` | Additive dead-fuel surface moisture (%), capped at `150%` | `90 min` (9 ticks) | Temporary exponential decay | Does **not** remove fuel; cleared below `0.01%` |
| `retardant` | `InterventionBuffer.retardant_damping` | Multiplicative ROS damping `R_effective = R_base * m`, `m = 1 - s ∈ [0, 1]` | `240 min` (24 ticks) | Temporary exponential decay | Takes minimum (`strongest`) local multiplier; cleared above `0.9999` |
| `burnout` | Not implemented | Raises `NotImplementedError` | — | — | Explicitly disabled |
| `transfer_water` | Agent `stock` pool transfer (`water_tender → engine`) | Conserved logistical transfer (zero direct fire effect) | — | — | Adjacent or co-located, reserved at dispatch, returned on abort |

## 3. Timing & Causal Enforcement

1. **No retroactive effect:** An intervention executed during tick `[t, t+10 min)` is applied **only after** `env.step(wx)` completes at the end of tick `t`. Therefore it cannot alter fire spread during `[t, t+10 min)`.
2. **Completion required:** Agents receive zero intervention benefit while `DISPATCHED`, `TRAVELLING`, or mid-`INTERVENING`. Only completing all `service_ticks` while occupying an eligible unburned cell deducts payload and writes to `InterventionBuffer`.
3. **Multiplicative damping caveat:** The bounded modifier `R_effective = R_base * m` (`0 <= m <= 1`) is a **simplified simulation parameterization**, NOT a universal physical law or empirically calibrated firefighting drop model. Vehicle tank volume (litres) is **never** equated to a guaranteed extinguished area.
4. **Sensitivity analysis:** Because true operational suppression effectiveness depends on flame length, spotting, line width, canopy interception, drop accuracy, and holding crews, Track D varies `water` and `retardant` strength across `[0.6×, 1.0×, 1.3×]` and `control_line` work duration by `±1 tick` without retuning planners.
5. **100 m vs 300 m distinction:** All CONTAIN simulation dynamics run on the `100 m` grid with `10 min` steps; these are **not** 10-minute observed ground-truth perimeters. Native satellite/FEDS observations remain `300 m` / `12 h`.
