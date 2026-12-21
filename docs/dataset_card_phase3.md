# Dataset Card — Phase 3 Evaluation & Proxy Datasets (`phase3_v1`)

## 1. REACT Development Dataset (`artifacts/processed/phase3_v1/`)

- **Purpose:** Issue-time predictive modeling and native-resolution evaluation for FIRELINE `REACT` without exposing the locked 2024 chronological test set.
- **Source:** Read-only local PyroStack cubes (`fires_2019`, `fires_2023`) referenced via SHA-256-verified compact CONUS archives (`reports/phase_2_1/inputs.csv`, 437 development incidents) and `reports/phase_1_1/split_assignments_v2.csv`.
- **Locked Holdout Protection:** `scripts/build_phase3.py:validate()` rejects any incident ID outside `(2019, train, wildfire_only)`, `(2023, val, wildfire_only)`, or `(2023, val, prescribed_only)`. Zero 2024 files were opened, processed, or evaluated.
- **Build runtime & storage:** `111.91 s` (4 worker processes); **457 files**, **244.48 MB** (`artifacts/processed/phase3_v1/`).

### Multi-Cluster Window Recovery

Legacy Phase 2 windows centered on the initial incident centroid missed at least one eight-connected initial fire cluster in **6** development incidents (3 train, 3 val). Each missed component received an additional `_1` window anchored at the pixel closest to that component's centroid; every tile from an incident inherits the incident's exact split and fold assignment:

| Split | Cohort | Event ID | Extra Tile | Anchor `(r, c)` | Max Horizon |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `train` | `wildfire_only` | `AZ3337311029920190723` | `AZ3337311029920190723_1` | `(12, 52)` | 24 h |
| `train` | `wildfire_only` | `ID4277711552420190806` | `ID4277711552420190806_1` | `(19, 34)` | 24 h |
| `train` | `wildfire_only` | `UT3800311315120190905` | `UT3800311315120190905_1` | `(15, 16)` | 48 h |
| `val` | `wildfire_only` | `CA4185912384020230815` | `CA4185912384020230815_1` | `(79, 42)` | 48 h |
| `val` | `wildfire_only` | `WA4888111947720230729` | `WA4888111947720230729_1` | `(50, 32)` | 48 h |
| `val` | `wildfire_only` | `WA4900011988020230818` | `WA4900011988020230818_1` | `(13, 45)` | 48 h |

### Tile-and-Horizon Counts (`reports/phase_3/samples.csv`)

| Split | Cohort | Year | Incidents | Tiles | 12 h (pos) | 24 h (pos) | 36 h (pos) | 48 h (pos) | Total Rows |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `train` | `wildfire_only` | 2019 | **174** | **177** | 177 (100) | 150 (113) | 128 (104) | 118 (98) | **573** |
| `val` | `wildfire_only` | 2023 | **178** | **181** | 181 (117) | 164 (129) | 150 (122) | 139 (116) | **634** |
| `val` | `prescribed_only` | 2023 | **85** | **85** | 85 (29) | 84 (62) | 58 (40) | 58 (48) | **285** |
| **Total** | | | **437** | **443** | **443 (246)** | **398 (304)** | **336 (266)** | **315 (262)** | **1,492** |

### Native 300 m Evaluation Geometry & Audit (`reports/phase_3/grid_audit.csv`)

- Predictions on the 64 × 64 (100 m) grid are projected onto the original north-up `EPSG:5070` 300 m FEDS raster using exact area-overlap matrix multiplication (`project(mask, wy, wx) >= 0.5 | truth[0]`). Only native 300 m cells fully covered by the 64 × 64 domain (`sum(weights) == 1`) are scored.
- **Audit totals across all 443 unique tiles:**
  - `seed_disagree`: **0**
  - `invalid`: **0**
  - `reversals` (observed burned → unburned): **0**
  - `no_space` (0 unburned valid native cells outside initial fire): **4** horizon records, all from **1** tile (`WA4583112045920230721_0`, where all 20 × 20 = 400 native 300 m cells are already burned at `t = 0`).

### Forcing & Fold Integrity

- **Forecast-style forcing:** Issue time equals the first FEDS observation (`ft[0]`), with the single issue-hour weather field held constant for 12/24/36/48 h. Historical hourly weather replay is stored separately (`replay`) for 2023 validation only as a diagnostic oracle (`replay_aniso`, `replay_roth`).
- **3-fold deterministic physics cross-fitting:** Training incidents are assigned `fold = int(sha256(eid), 16) % 3`. Training feature tensors were simulated using `CAL["fold_choices"][fold]` from Phase 2.1; validation tensors and production inference use `CAL["full_train"]`.
- **Limitations:** 12-hour FEDS observations are not 10-minute ground truth; boundary-truncated 64 × 64 windows omit spread outside the tile; weather persistence ignores diurnal swings and frontal passages; 1-tile saturation (`WA4583112045920230721_0`) yields `n = 177` (instead of 178) for incident-averaged pixel Brier score.

---

## 2. PREVENT Ignition Blocker & Lagged Fire-Day Proxy Dataset

### Ignition Data Blocker

- **Blocked authoritative source:** Alberta historical wildfire registry (distinguishing estimated start vs. discovery dates) returned **HTTP 403**, preventing programmatic acquisition of true ignition-date + negative-day records.
- **Existing US sources (PyroStack / BurnMD):** Document discovery/observation dates rather than true new-ignition timestamps, and lack complete no-fire weather negative records.
- **Consequence:** No calibrated ignition probability model was trained. `environmental_vulnerability()` exposes `ignition_probability: None` by design.

### UCI Algerian Forest Fires Dataset (`uci547`, Lagged Fire-Day Proxy)

- **Source:** F. Abid, *Algerian Forest Fires*, UCI Machine Learning Repository, 2019, `doi:10.24432/C5KW4N` (CC BY 4.0).
- **URL:** `https://archive.ics.uci.edu/static/public/547/algerian+forest+fires+dataset.zip`
- **SHA-256:** `9a8b34893cd99a91e0d04a1220356c48dcb2a4aa9767113bd6f26ed03b71b7b8` (cached locally at `artifacts/benchmarks/phase3_v1/uci547.zip`, gitignored).
- **Data cleaning note:** On `Sidi Bel Abbes` row `2012-07-14`, columns `DC` and `ISI` are merged (13 CSV fields instead of 14). Neither column enters the selected feature prefix (`temp_c`, `rh_pct`, `wind_kmh`, `rain_mm`, `ffmc`, `dmc`) or final `fire` / `not fire` label.
- **Strict 1-day lag:** Every predictor is shifted forward by 1 calendar day (`target - issue_day == 1 day`) to eliminate same-day leakage. Calendar continuity verified across `2012-06-01` to `2012-09-30` (`121` lagged rows per region; `1` day gap between `train`→`calibrate` and `calibrate`→`temporal`).

| Region | Split | Rows | Positive (`fire`) | Positive Rate |
| :--- | :--- | :---: | :---: | :---: |
| Bejaia | `train` (`≤ 2012-07-20`) | 49 | 20 | 40.8% |
| Bejaia | `calibrate` (`2012-07-22 – 2012-08-20`) | 30 | 22 | **73.3%** |
| Bejaia | `temporal` (`≥ 2012-08-22`) | 40 | 15 | **37.5%** |
| Bejaia | `unused` (gap days) | 2 | 2 | 100.0% |
| Sidi Bel Abbes | `transfer` (`≥ 2012-08-22`) | 40 | 25 | 62.5% |
| Sidi Bel Abbes | `unused` (`< 2012-08-22`) | 81 | 54 | 66.7% |

- **Scientific limitation:** The UCI binary label denotes **fire-day presence**, NOT confirmed new ignitions. Scores from `FireDayProxy` must never be presented as calibrated ignition probabilities or combined with the PyroStack grid susceptibility ranking.
