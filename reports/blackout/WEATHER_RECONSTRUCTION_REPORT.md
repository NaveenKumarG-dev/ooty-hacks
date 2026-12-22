# Causal Vector Weather Reconstruction Report

Module: [`fireline/blackout/weather.py`](../../fireline/blackout/weather.py). Figures: [`fig05_weather_vector_reconstruction.png`](figures/fig05_weather_vector_reconstruction.png), [`fig06_detected_wind_shifts.png`](figures/fig06_detected_wind_shifts.png).

## Methodology

- **No arithmetic angle averaging:** Meteorological wind-from direction $\theta$ is converted to physical components $u = -s \sin\theta$ (East, $+x$) and $v = -s \cos\theta$ (North, $+y$), aligned identically with `x_m = col × 100` and `y_m = row × 100` verified against `CAL01` plume drift.
- **Physical gating & MAD consensus:** Raw packets outside `speed ∈ [0, 35] m/s`, `dir ∈ [0, 360]°`, `temp ∈ [-30, 60]°C`, or `RH ∈ [0, 100]%` are flagged invalid in `quality_control.py` (never blindly clipped). Regional `(u, v)` estimation rejects outliers beyond `max(2.5, 3.5 × 1.4826 × MAD)` before recency-weighted spatial IDW interpolation.
- **Causal wind-shift detection & segmentation:** Rolling 3-step vector shifts with `Δangle >= 35°` or `Δvec >= 3.0 m/s` (supported by `>= 4` valid packets, minimum 6-step spacing) create regime boundaries so temporal smoothing does not smear pre-shift and post-shift winds together.
- **Strict forecast causality:** Future steps `cutoff + 1 .. cutoff + 6` never read future `weather_packets.csv` or `core_reference/weather.csv`. Persistence slightly outperformed bounded trend extrapolation on `CAL01` (`Brier 0.0512` vs `0.0513`, `AP 0.5227` vs `0.5206`), so persistence with linearly inflating uncertainty `sigma_uv + 0.35 h` was selected.

## Causally Detected Wind Shifts (As of Each Checkpoint)

| Scenario | Checkpoint | Wind @ Cutoff | Detected Shift Steps (as of cutoff) |
|---|---:|---:|---|
| `CAL01` | 18 | `7.3 m/s @ 69°` | none (`0`) |
| `CAL01` | 30 | `7.5 m/s @ 196°` | `23` (`113° → 151°`, `Δvec=5.1 m/s`) |
| `CAL01` | 54 / 66 | `8.0 / 7.1 m/s @ 30° / 28°` | `23`, `44` (`205° → 176°`, `Δvec=4.6 m/s`) |
| `BLIND01` | 18 | `7.3 m/s @ 81°` | none (`0`) |
| `BLIND01` | 30 | `8.6 m/s @ 241°` | `26` (`95° → 178°`, `Δvec=7.2 m/s`) |
| `BLIND01` | 54 / 66 | `8.3 / 7.1 m/s @ 153° / 156°` | `26`, `50` (`246° → 199°`, `Δvec=5.9 m/s`) |
| `BLIND02` | 18 | `7.4 m/s @ 80°` | none (`0`) |
| `BLIND02` | 30 | `9.2 m/s @ 322°` | `20` (`80° → 22°`, `Δvec=6.5 m/s`) |
| `BLIND02` | 54 / 66 | `7.8 / 7.3 m/s @ 180° / 173°` | `20`, `44` (`326° → 257°`, `Δvec=8.6 m/s`) |

## Ablation & Stress Validation

- Removing robust weather reconstruction (`Abl_no_robust_wx`) degraded **every** `CAL01` metric (`mean_brier`: `0.0512 → 0.0530`, `AP`: `0.5227 → 0.5051`, `AUC`: `0.9199 → 0.9127`).
- Injecting 15% corrupted `300 km/h / 720°` weather outliers shifted `CAL01` mean Brier by `-0.0002` (`0.0511 → 0.0509`).
- Dropping 80% of weather packets shifted `CAL01` mean Brier by `-0.0001` (`0.0511 → 0.0510`).
