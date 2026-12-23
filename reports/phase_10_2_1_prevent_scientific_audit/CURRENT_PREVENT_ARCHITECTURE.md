# Phase 10.2.1 — Current PREVENT Production Architecture Audit

**Status:** `[VERIFIED]` via direct inspection of executable code in `d:\ooty-hacks`  
**Audited Model ID:** `within_grid_rank_v1` (reported as `model_version: "phase3_v1"`)  
**Scope:** Production PREVENT geospatial pipeline (`fireline/prevent_geospatial/`) and core scorer (`fireline/predictive/prevent.py`). No production code or frontend files were modified.

---

## 1. Classification: Trained Model, Deterministic Scorer, or Hybrid?

`within_grid_rank_v1` is a **100% deterministic, unsupervised, parameter-free, non-parametric within-grid ranking heuristic**. `[VERIFIED]`

- **Zero learned weights**, zero training set, zero model checkpoint file, zero probability calibration, zero temporal memory, and zero incident history.
- **No ignition probability head:** `Vulnerability.ignition_probability` is hardcoded to `None` (`null` in JSON API responses; `POST /api/v1/prevent/ignition-probability` returns HTTP `501 UNAVAILABLE`).
- Other PREVENT-family modules exist in the repository but are **NOT** wired into the Phase 10.2 geographical BBOX endpoint:
  1. `FireDayProxy` ([prevent.py](file:///d:/ooty-hacks/fireline/predictive/prevent.py#L84-L122)) — lagged 1-day UCI #547 Algerian Forest Fires proxy (`logistic`, `lightgbm`, `xgboost`, `logistic_weather`); diagnostic only.
  2. Phase 6.1 learned susceptibility archive (`releases/phase61_prevent_v1.zip`, `unet_core_sp`, `unet_ext_sp`, `dilated_net_core_sp`, `lgbm_core_sp_wf`, `logistic_core_sp`) — quarantined research-only CONUS PyroStack models; explicitly disabled for India BBOXes and schema-incompatible with the frozen Phase 6 `PreventResult` contract.

---

## 2. End-to-End Inference Pipeline

```mermaid
flowchart LR
    BBOX["WGS84 BBOX + grid_size (default 64x64)"] --> GEOM["compute_grid_geometry()<br/>EPSG:326xx/327xx UTM"]
    GEOM --> ACQ["Live / Cached Acquisition<br/>COP DEM 30m + WC 10m + Open-Meteo (+S2 NDVI opt.)"]
    ACQ --> XWALK["Provisional WorldCover -> FBFM40<br/>+ Simard (1968) EMC proxy"]
    XWALK --> VULN["environmental_vulnerability()<br/>6-factor within-grid midrank"]
    VULN --> BANDS["np.digitize(q, [20, 40, 60, 80]) + 1<br/>Low / Mod / High / Very High / Extreme"]
    BANDS --> PNG["RGBA PNG data URL + JSON grids"]
```

### Entrypoints Audited
- **Core scorer:** [`environmental_vulnerability()`](file:///d:/ooty-hacks/fireline/predictive/prevent.py#L24-L81)
- **Fuel parameter lookup:** [`build_fuel_arrays()`](file:///d:/ooty-hacks/fireline/react/fuel_models.py#L110-L147) (`FBFM40_TABLE`, Scott & Burgan 2005)
- **Geospatial orchestrator:** [`run_region_analysis()`](file:///d:/ooty-hacks/fireline/prevent_geospatial/pipeline.py#L101-L361)
- **Acquisition & EMC proxy:** [`acquisition.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/acquisition.py#L1-L444)
- **Grid/BBOX & crosswalk spec:** [`spec.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/spec.py#L1-L349)
- **Disk cache:** [`cache.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/cache.py#L1-L143)
- **FastAPI router:** [`api.py`](file:///d:/ooty-hacks/fireline/prevent_geospatial/api.py#L1-L217) (`/api/v1/prevent/region/*`)

---

## 3. Exact Mathematical Formulation

### 3.1 Valid-Cell Masking
Given six matching 2D `float` arrays `(fuel_model_40, slope_deg, dead_fm_1h_pct, wind_speed_ms, temperature_c, precipitation_24h_mm)` and optional boolean `valid_mask` (`terrain_valid & landcover_valid` in Phase 10.2):

$$\Omega_0 = \text{finite}(\text{all 6}) \land (0 \le \text{slope} < 90) \land (\text{fm}_1 \ge 0) \land (w \ge 0) \land (P_{24} \ge 0) \land \text{valid\_mask}$$

`build_fuel_arrays(fuel, Ω_0)` then restricts $\Omega \subseteq \Omega_0$ to integer codes present in `FBFM40_TABLE` with `is_burnable == True` (excluding non-burnable `91, 92, 93, 98, 99` and any unmapped code). Requires $|\Omega| \ge 2$ or raises `ValueError`.

### 3.2 Six Equal-Weight Factors
For every valid cell $i \in \Omega$, six raw fields are computed:

| # | Factor Key | Exact Formula | Units | Underlying Source in Phase 10.2 |
|---:|---|---|---|---|
| 1 | `heat` | $+T$ (`temperature_c`) | °C | Open-Meteo 2 m air temperature (~9–11 km, 5-pt IDW) |
| 2 | `dry_day` | $-P_{24\text{h}}$ (`-precipitation_24h_mm`) | −mm / 24 h | Open-Meteo trailing 24 completed hourly sum (5-pt IDW) |
| 3 | `wind` | $w_{10} \cdot \text{WAF}_{\text{default}}(\text{code})$ | m/s | Open-Meteo 10 m wind (5-pt vector IDW) × table WAF (`0.15–0.40`) |
| 4 | `slope` | $+\text{slope\_deg}$ | degrees | Copernicus DEM GLO-30 UTM central-difference gradient |
| 5 | `dryness` | $-\text{fm}_{1\text{h}} / \max(M_{x,\text{dead}}, 1)$ | −fraction | Simard (1968) EMC proxy / FBFM40 `mx_dead_pct` (`12–40%`) |
| 6 | `fine_load` | $w_{1\text{h}} + w_{\text{lh}} + w_{\text{lw}}$ | short tons/acre | FBFM40 table lookup (provisional WorldCover crosswalk) |

> **Important Table Omission:** `load_10h_tac`, `load_100h_tac`, `sav_*`, `depth_ft`, `heat_content_btu_lb`, `is_dynamic` curing, wind direction, aspect, solar geometry, canopy cover, antecedent drought (>24 h), and live fuel moisture are **not used** by `within_grid_rank_v1`.

### 3.3 Ranking Operator & Equal Weighting
Each factor $k \in \{1,\dots,6\}$ is independently transformed into **within-grid average-tie midrank percentiles** via `scipy.stats.rankdata(v_k[Ω])` (default `method="average"`):

$$r_k(i) = 100 \cdot \frac{\text{rank}_{\text{avg}}(v_k(i); \Omega) - 0.5}{|\Omega|} \in (0, 100)$$

These six percentiles are summed with **strictly equal weights (`1, 1, 1, 1, 1, 1`)**, and the sum is ranked **a second time**:

$$T(i) = \sum_{k=1}^{6} r_k(i) \in (0, 600), \qquad S(i) = 100 \cdot \frac{\text{rank}_{\text{avg}}(T(i); \Omega) - 0.5}{|\Omega|} \in (0, 100)$$

Leave-one-factor-out sensitivity is computed as:

$$\Delta_{\text{sens}}(i) = \max_{k=1..6} \left| \text{pct}\big(T - r_k\big)(i) - S(i) \right|$$

Note: `sensitivity_points` is computed by `environmental_vulnerability()` but **not surfaced** in `pipeline.py`'s returned JSON payload.

### 3.4 Classification Thresholds
In [`pipeline.py:210`](file:///d:/ooty-hacks/fireline/prevent_geospatial/pipeline.py#L210):

```python
bands = np.where(vuln.valid, np.digitize(q, [20, 40, 60, 80]) + 1, 0).astype(np.uint8)
```

| Code | Band Name | Percentile Interval | Color (RGBA) | Semantic Meaning |
|---:|---|---|---|---|
| `0` | `invalid` | Non-burnable / masked / nodata | `(90, 102, 118, 120)` | Excluded from ranking |
| `1` | `low` | $S < 20$ | `(44, 185, 155, 195)` | Bottom quintile **of this BBOX only** |
| `2` | `moderate` | $20 \le S < 40$ | `(193, 213, 97, 195)` | 2nd quintile **of this BBOX only** |
| `3` | `high` | $40 \le S < 60$ | `(255, 202, 69, 200)` | 3rd quintile **of this BBOX only** |
| `4` | `very_high` | $60 \le S < 80$ | `(250, 121, 38, 210)` | 4th quintile **of this BBOX only** |
| `5` | `extreme` | $S \ge 80$ | `(228, 56, 34, 220)` | Top quintile **of this BBOX only** |

---

## 4. Architectural Gaps vs Original PREVENT Objective

| Original PREVENT Objective | Current `within_grid_rank_v1` | Status |
|---|---|---|
| Absolute environmental condition severity (comparable across regions & dates) | Within-grid relative percentile only; identical bands for 5 °C monsoon vs 44 °C heatwave | **MISSING** |
| Multi-day fuel dryness / drought buildup (FFMC, DMC, DC, BUI, FWI / KBDI) | Single-instant T/RH EMC proxy + 24 h rain only (0-day memory) | **MISSING** |
| Fuel model fidelity for India | Provisional global WorldCover 10 m → US USDA FBFM40 crosswalk | **UNVALIDATED** |
| Calibrated ignition probability $P(\text{ignition} \mid X)$ | Explicitly `None` (`unavailable`) | **MISSING** |
| Joint condition × ignition risk regime separation | Impossible without calibrated ignition likelihood | **MISSING** |
| Data-quality abstention (`UNKNOWN` on missing weather/cloud) | Only masks invalid terrain/landcover; no weather staleness/drought-completeness gate | **PARTIAL** |
| Uncertainty quantification | None (`sensitivity_points` dropped from API response) | **MISSING** |

## 5. Key Code-Level Observation on `pipeline.py` Caching & Parameters
- `force_recompute_inference` is accepted and echoed in the response JSON, and `run_region_analysis()` **always** re-runs `environmental_vulnerability()` freshly on either live or cached environmental arrays (`env_*.npz`).
- Grid geometry maps any rectangular BBOX onto a square `grid_size × grid_size` array (`default 64 × 64`), causing anisotropic cell spacing when BBOX width ≠ height (e.g., cached Nilambur BBOX `env_a192148c1f68e4010ea2.json`: `222.25 m × 164.01 m`).
