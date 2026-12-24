# PREVENT → REACT → CONTAIN Continuous Integration (Phase 10.8)

## 1. End-to-End Lifecycle Flow

```text
PREVENT (#risk)
  Kelly Fire BBOX [-123.884, 41.829, -123.807, 41.887] · Pre-fire 2023-08-14T20:00Z (ERA5)
  → FWI 57.82 (Extreme), Ignition prob.: Unavailable (null)
  → Click "Continue to satellite detection →"
      │
      ├─ Kelly Replay: Transfers BBOX + curated S2 observation 2023-08-15 (S2B_10TDM_20230815_0_L2A)
      │                Displays explicit lifecycle banner distinguishing assessment vs. observation dates
      │                (and stating PREVENT did NOT predict exact ignition timing).
      └─ Generic BBOX (e.g. Mudumalai): Transfers geographic BBOX ONLY (never infers future dates).
      ▼
REACT (#forecast → Satellite wildfire detection tab)
  Live SegFormerWildfire v1.1 inference over cached raw S2 COG
  → 34 px (1.36 ha), 100% observable, 0.0% local SCL cloud, 3 regions
  → Authentic RGB comparison (324×326 px, zero-dilation inner contour)
  → Env/Compat: validated_conus_fbfm40
  → Hybrid logistic+guided_net (+48h): 0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²
  → CONTAIN handover radio defaults strictly to "T0 observed (0.07 km²)" (even while inspecting +48h!)
      ▼
CONTAIN (#contain)
  Imports sho-* handover (future_gt_included = false, active_fire_lower_bound_proxy)
  → 12 h matched anisotropic simulation (standard rolling-horizon 5-type fleet)
  → Initial: 0.07 km² | Uncontrolled: 0.30 km² vs Controlled: 0.17 km²
  → Net avoided: +0.13 km² (56.5% new-growth reduction, 18/18 interventions, 0 violations)
  → Strict warning preserved: NOT declared contained (3-tick settled criterion).
```

## 2. Key Safety Guards Added in Phase 10.8
- **`receivedPreventHandoverRef` in `SatelliteReact.jsx`:** Prevents async `capabilities` responses from overwriting a transferred generic BBOX (e.g., Mudumalai) back to Kelly Fire.
- **`hoFrameMode` default `"t0"` in `SatelliteReact.jsx`:** Ensures early intervention from the observed `T0` active-fire proxy (`0.07 km²`) is always the default handover, even if the user is scrubbing `+48h` on the chart. Future simulated frames remain selectable explicitly via radio button.
- **No future date inference:** Generic region handovers display `"choose an acquisition date explicitly (no future date inferred)"`.

## 3. Baseline Fidelity Check (Zero Scientific Drift)
- **SegFormerWildfire v1.1:** **`34 px (1.36 ha)`**, `100.0%` observable, `0.0%` cloud (exact baseline match).
- **Hybrid `+48h` forecast:** **`0.07 → 2.24 → 2.86 → 3.60 → 4.62 km²`** (exact baseline match).
- **CONTAIN `12 h` `aniso` matched sim:** **`0.07 → 0.30 vs 0.17 km²`**, **`+0.13 km²`**, **`56.5%`**, **`18 / 18`**, **`0` violations** (exact baseline match).
