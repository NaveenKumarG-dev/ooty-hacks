# REACT ↔ CONTAIN Model Compatibility Audit (Phase 10.8.1)

## 1. Why REACT and CONTAIN Use Different Propagation Engines

| Module | Primary Engine | Output Type | Why Used Here |
|---|---|---|---|
| **REACT (`phase3_v1`)** | `logistic` (`24` params) + `guided_net` (`69,613` params residual U-Net) | Cumulative 12-hourly `64×64` burn probabilities (`+12/+24/+36/+48 h`) | Trained on PyroStack 2019 `300 m` FEDS perimeters to optimize probabilistic spread ranking & suppress false-growth alarms. **Cannot** simulate firefighting interventions (`control_line`, `water`, `retardant`) on a 10-minute tactical clock. |
| **CONTAIN (`WildfireSimEnv`)** | `aniso` (16-neighbor anisotropic CA) or `grouped` (Rothermel travel-time) | Exact discrete 10-minute arrival/state transitions with `InterventionBuffer` | Deterministic physical propagation engines supporting barrier obstruction (`control_line`), thermal damping (`water`), and rate damping (`retardant`). |

## 2. Does Interactive CONTAIN Consume REACT Probability Fields?

**NO — verified directly from `fireline/contain_interactive/service.py`:**
```python
sim_ctrl = Simulation(
    env_ctrl, sc.terrain, agents, depot, effective_policy, cfg, None, None, record=True
)
```
Although `fireline/contain/planning.py` supports optional `(prevent, react)` ranking objects, **`InteractiveContainService` passes `None, None`**. Interactive CONTAIN consumes **only**:
- Selected initial fire mask (`state_mask_100m`: `7` cells at `T0`, `224` cells at `+12h`).
- Static `elevation_m`, `slope_deg`, `aspect_deg`, `fuel_code_40`, `canopy_cover_pct`, `valid_mask_100m`.
- Constant `t0` issue-time weather persistence (`weather_issue`).

We therefore **must not** describe interactive CONTAIN as "REACT-probability-guided optimization."

## 3. Exact Physics-Only Equivalence Verification (Kelly Fire `T0`)

Comparing REACT physics-only rollouts directly against CONTAIN uncontrolled baselines on the **exact same Kelly Fire Day 0 inputs**:

| Engine | Horizon | REACT Physics-Only | CONTAIN Uncontrolled | Difference |
|---|---:|---:|---:|---:|
| **`anisotropic_ca` / `aniso`** | `+12h` | **`0.30 km²`** (`30` cells) | **`0.30 km²`** (`30` cells) | **`0.00 km²` (EXACT)** |
| **`anisotropic_ca` / `aniso`** | `+24h` | **`0.95 km²`** (`95` cells) | **`0.95 km²`** (`95` cells) | **`0.00 km²` (EXACT)** |
| **`rothermel_travel_time` / `grouped`** | `+12h` | **`0.22 km²`** (`22` cells) | **`0.22 km²`** (`22` cells) | **`0.00 km²` (EXACT)** |
| **`rothermel_travel_time` / `grouped`** | `+24h` | **`0.56 km²`** (`56` cells) | **`0.56 km²`** (`56` cells) | **`0.00 km²` (EXACT)** |

## 4. Explaining the Large `+12h` Model Gap (`2.24 km²` vs `0.30 km²`)

| Horizon | Hybrid `logistic+guided_net` | Physics `anisotropic_ca` | Physics `rothermel_travel_time` | Physics `isotropic_ca` |
|---|---:|---:|---:|---:|
| `T0` | `0.07 km²` (`7` cells) | `0.07 km²` (`7` cells) | `0.07 km²` (`7` cells) | `0.07 km²` (`7` cells) |
| **`+12h`** | **`2.24 km²` (`224` cells)** | `0.30 km²` (`30` cells) | `0.22 km²` (`22` cells) | `0.23 km²` (`23` cells) |
| `+24h` | `2.86 km²` (`286` cells) | `0.95 km²` (`95` cells) | `0.56 km²` (`56` cells) | `0.63 km²` (`63` cells) |
| `+36h` | `3.60 km²` (`360` cells) | — | — | — |
| `+48h` | `4.62 km²` (`462` cells) | — | — | — |

The `+12h` hybrid mask is **7.5× larger** than `anisotropic_ca` at `+12h` because `guided_net` was calibrated with threshold `p >= 0.20` on `300 m` FEDS growth probabilities where rapid early fire-area expansion is possible. We do **not** force agreement between these fundamentally different models.
