# Model Card — PREVENT Susceptibility & Fire-Day Proxy (`phase3_v1`)

## Critical Scientific Disclosure

> **IGNITION PROBABILITY BLOCKER:** True calibrated ignition probability modeling is **UNAVAILABLE** in Phase 3. The authoritative Alberta wildfire registry (which distinguishes estimated start dates from discovery dates) returned **HTTP 403**, and US/UCI datasets do not establish true new ignitions with complete no-fire weather records.
>
> **Do not represent either component below as a calibrated ignition probability.**

---

## Component 1: `environmental_vulnerability()` (`within_grid_rank_v1`)

- **Implementation:** `fireline/predictive/prevent.py`
- **Method:** Deterministic, unsupervised **within-grid midrank percentile composite** over valid, mapped burnable cells (`fuel_model_40` valid via `build_fuel_arrays`, finite fields, `0 <= slope < 90`, non-negative moisture/wind/precipitation).
- **Six equal-weight ranked factors:**
  1. `heat`: `+temperature_c`
  2. `dry_day`: `-precipitation_24h_mm`
  3. `wind`: `+wind_speed_ms * waf_default`
  4. `slope`: `+slope_deg`
  5. `dryness`: `-dead_fm_1h_pct / max(mx_dead_pct, 1)`
  6. `fine_load`: `load_1h_tac + load_lh_tac + load_lw_tac`
- **Outputs (`Vulnerability` dataclass):**
  - `relative_percentile`: `[0, 100]` midrank percentile of the summed factor percentiles (**relative within a single grid only** — non-comparable across grids or dates).
  - `valid`: boolean mask of burnable, valid cells (requires ≥ 2 valid cells).
  - `factor_percentiles`: per-factor percentile maps.
  - `sensitivity_points`: leave-one-factor-out maximum absolute percentile shift.
  - `ignition_probability`: **always `None`**.
- **Strengths:** Requires zero incident history, zero external network access, handles ties deterministically, and strictly masks non-burnable / invalid cells.
- **Limitations:** Purely relative ordering within a single snapshot; does not encode human ignition pressure, lightning climatology, or absolute fire probability.

---

## Component 2: `FireDayProxy` (UCI #547 Lagged Fire-Day Experiment)

- **Implementation:** `fireline/predictive/prevent.py`, `scripts/train_prevent.py`
- **Target:** `uci547_next_day_fire_label` — binary indicator of whether day `D+1` is labeled `fire` in the Algerian Forest Fires dataset using strictly completed day-`D` features (`temp_c`, `rh_pct`, `wind_kmh`, `rain_mm`, `ffmc`, `dmc`; `logistic_weather` uses the first 4 only).
- **Training / Calibration / Test splits:** Bejaia `train = 49 (20 pos)`, `calibrate = 30 (22 pos, 73.3%)`, `temporal = 40 (15 pos, 37.5%)`; Sidi Bel Abbes `transfer = 40 (25 pos, 62.5%)`.
- **Fit runtime:** `0.97 s` total across all 4 models.

### Raw vs. Platt-Calibrated Results (`reports/phase_3/prevent_scores.csv`)

| Split | Model | `n` (pos) | AP (raw) | AP (cal) | AUC (raw) | AUC (cal) | Brier (raw) | Brier (cal) | ECE5 | Platt `[a, b]` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `temporal` | `logistic` | 40 (15) | 0.755 | 0.755 | 0.888 | 0.888 | **0.149** | 0.219 | 0.229 | `[+0.635, +0.862]` |
| `temporal` | `lightgbm` | 40 (15) | 0.740 | 0.740 | **0.892** | **0.892** | 0.139 | 0.301 | 0.311 | `[+0.190, +0.948]` |
| `temporal` | `xgboost` | 40 (15) | 0.719 | **0.261** | 0.887 | **0.113** | **0.136** | **0.449** | 0.417 | **`[-0.331, +1.124]`** |
| `temporal` | `logistic_weather` | 40 (15) | 0.643 | 0.643 | 0.800 | 0.800 | 0.178 | 0.292 | 0.299 | `[+0.336, +0.966]` |
| `temporal` | `climatology` | 40 (15) | 0.375 | 0.375 | 0.500 | 0.500 | 0.363 | 0.363 | 0.358 | — |
| `transfer` | `logistic` | 40 (25) | 0.853 | 0.853 | **0.760** | **0.760** | **0.192** | 0.198 | 0.144 | `[+0.635, +0.862]` |
| `transfer` | `lightgbm` | 40 (25) | 0.726 | 0.726 | 0.659 | 0.659 | 0.224 | 0.231 | **0.089** | `[+0.190, +0.948]` |
| `transfer` | `xgboost` | 40 (25) | 0.700 | **0.541** | 0.668 | **0.332** | 0.228 | 0.271 | 0.136 | **`[-0.331, +1.124]`** |
| `transfer` | `logistic_weather` | 40 (25) | **0.862** | **0.862** | 0.755 | 0.755 | 0.204 | 0.224 | 0.127 | `[+0.336, +0.966]` |
| `transfer` | `climatology` | 40 (25) | 0.625 | 0.625 | 0.500 | 0.500 | 0.246 | 0.246 | 0.108 | — |

### Calibration Failure Diagnosis

1. **Base-rate shift:** Positive fire-day frequency dropped from **22/30 (73.3%)** in the calibration window to **15/40 (37.5%)** in the Bejaia temporal test window, causing Platt intercepts (`+0.86` to `+1.12`) to systematically over-predict probability and **worsen Brier score on every model**.
2. **Sign-flip reversal in XGBoost:** Unconstrained logistic Platt scaling on 30 rows learned a **negative slope (`a = -0.3315`)** for `prevent_xgboost`, inverting its ranking on both `temporal` (`AUC 0.887 → 0.113`, `AP 0.719 → 0.261`) and `transfer` (`AUC 0.668 → 0.332`, `AP 0.700 → 0.541`).
3. **Consequence:** Retain `FireDayProxy` strictly as a **negative/diagnostic scientific finding** demonstrating the hazard of unregularized Platt calibration on small, non-stationary fire-day series. Use `calibrated=False` for raw ranking diagnostics only; do not deploy `prevent_xgboost` with Platt calibration enabled.
