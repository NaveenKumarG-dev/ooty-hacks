# FIRELINE — Data & Model Provenance

Complete provenance record for every dataset, cache, pre-trained model, and mission submission artifact in FIRELINE (`release/phase-10.6.3-final-verification`, commit `23bf740`).

---

## 1. Datasets

| Dataset | Local Location (Gitignored) | Source / License | Usage in FIRELINE | Exposure / Restrictions |
|---|---|---|---|---|
| **PyroStack v1** | `datasets/PyroStack/` (`11.44 GB`, `1,184` incidents) | Kondur et al., Zenodo `20434804` (`CC BY 4.0`) | `2019` train/selection (`174` WF); `2023` dev val (`178` WF); `2014` `D20` strict independent (`53` WF); `2024` **locked holdout** | Read-only. `2024` strictly untouched. Alaska RTMA `100% NaN` excluded. |
| **BurnMD** | `datasets/BurnMD/` (`1.11 GB`, `616` SHPs, `243` incidents) | Local read-only archive | Phase 1 quality audit & overlap check (`37` 2019 overlaps isolated in `train`) | Read-only. Not used to fabricate agent trajectories/capacities. |
| **Sentinel-2 L2A (Element84 Earth Search v1)** | Streamed / cached in `artifacts/react_satellite_cache/` (`7.47 MB`, `36` files) | ESA Copernicus / Element84 STAC (`earthsearch:boa_offset_applied=true`) | Live causal active-fire detection (`[B02, B03, B04, B8A, B11, B12]` + `SCL`) & natural RGB display | Cache key versioned `rad=zbo1`. Only raw source inputs cached — never predictions. |
| **Copernicus DEM GLO-30 & ESA WorldCover 10 m** | Cached per BBOX | Copernicus / ESA | Elevation, slope, aspect, and provisional non-CONUS fuel crosswalk | Crosswalk requires explicit user acknowledgment outside US `FBFM40`. |
| **Open-Meteo Weather** | `artifacts/prevent_geospatial_cache/`, `artifacts/react_satellite_cache/weather/` | Open-Meteo API (`~9–25 km` native) | PREVENT CFFDRS/FWI v3 & REACT `t0` weather persistence | Cached locally for offline demo reliability. |
| **BLACKOUT Wind-Shift Dataset** | `datasets/blackout/raw/` (from `hackathon_details/PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip`) | Ooty Hacks Bonus Mission PS 01 organizer bundle | `CAL01` (dev calibration only), `BLIND01` & `BLIND02` (blind inference), `resources.csv` (`U1–U6`) | Raw bundle gitignored (`hackathon_details/`). `BLIND01/02` labels hidden. |
| **Oregon Dept. of Forestry + NASA POWER** | Historical Phase 5 study cache | ODF `fa7z-shhx` + NASA POWER (`CC BY 4.0`) | Research-only `site_weather` Oregon recorded-start study (not default UI) | ODF raw metadata lacks explicit reuse license; do not redistribute raw rows. |

---

## 2. Trained & Calibrated Models

| Model | Original Repo / Author | Training Date | Training Data | License / Extraction | Artifact & SHA-256 |
|---|---|---|---|---|---|
| **`SegFormerWildfire` v1.1** (`v1_1_exp02_skipv2_smallobj_hn`) | **`D:\Pyro Gaurd`**, `NaveenKumarG-dev <naveen13524g@gmail.com>` | **`2026-12-18`** *(prior to `ooty-hacks` `2026-12-21` initial commit)* | `sentinel2_manual_annotated_croped_and_scene` (16 Aug 2020 global scenes; **0 PyroStack exposure**) | Source `pyproject.toml` declares `MIT` (no root `LICENSE` in `D:\Pyro Gaurd`). Commits: `4919528`, `368478c`, `98f3e3d`, `ba7610b`, `6c3d6a6`, `456c288`. Extracted unmodified; `208/208` key bridge. | `best_checkpoint.pt` (`14,983,495` B): `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` · `norm_stats.json` (`466` B): `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659` |
| **`phase3_v1` (`logistic` + `guided_net`)** | `ooty-hacks` (in-repo) | `2026-12-21` (Phase 3) | PyroStack 2019 (`174` WF incidents, 3-fold spatial CV) | `MIT` (this repo) | `releases/phase3_v1.zip` (`2,239,595` B): `5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf` |
| **`phase52_v4` (archived candidates)** | `ooty-hacks` (in-repo) | `2026-12-22` (Phase 5.2) | PyroStack 2019 (`174` WF) | `MIT` (this repo) | `releases/phase52_v4.zip` (`4,127,873` B): `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` |
| **`phase61_prevent_v1`** | `ooty-hacks` (in-repo) | `2026-12-22` (Phase 6.1) | PyroStack 2019 | `MIT` (this repo) | `releases/phase61_prevent_v1.zip` (`2,432,906` B): `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d` |
| **`F_full_uncertainty` (`mission_calibrated_blackout`)** | `ooty-hacks` (in-repo) | `2026-12-22` (BLACKOUT Phase 1) | `CAL01` (`LOCO` across 5 checkpoints) | `MIT` (this repo) | Output: `outputs/blackout/blackout_submission.csv` (`1,755,302` B): `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a` |
| **`regime_adaptive` (Phase 9.2 archive)** | `ooty-hacks` (in-repo) | `2026-12-22` (Phase 9.2) | **Zero BLACKOUT fitting** (5 synthetic scenarios) | `MIT` (this repo) | Output: `outputs/blackout_phase_9_2/blackout_submission.csv`: `b6e56d884441e600978af77119d9efcc6c31dcb00aeebd07ac47dd6b733c90235` |

*(Full per-file checkpoint hashes are also tracked in `reports/phase_10_6_3_final_verification/PROTECTED_ARTIFACT_MANIFEST.json` and `FINAL_ARTIFACT_MANIFEST.json`.)*

---

## 3. Pre-Event Model Disclosure (Integrity Statement)

> [!IMPORTANT]
> **`SegFormerWildfire` v1.1** (`best_checkpoint.pt`) was trained by the project author (`NaveenKumarG-dev`) on **`2026-12-18`** in `D:\Pyro Gaurd`, **3 days before** this repository's initial commit (`1a7fb6c`, `2026-12-21`). No Git history was rewritten, no timestamps were altered, and the original repository remains clean and read-only. If competition rules prohibit reusing pre-event self-trained weights, **flag this for organizer review** before final submission (see [`SUBMISSION_COMPLIANCE_CHECKLIST.md`](SUBMISSION_COMPLIANCE_CHECKLIST.md)).
