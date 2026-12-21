# Dataset Card — Phase 5 Expansion & Oregon Recorded-Start Registry

**Version:** `phase5_v2` · **Date:** `2026-12-21` · **Locked 2024 Holdout:** **Strictly Unopened (`203` CONUS incidents locked)**

---

## 1. Oregon Department of Forestry (ODF) + NASA POWER Recorded-Start Dataset

- **Sources & Provenance (`reports/phase_5/odf_sources.json`):**
  - ODF wildfire registry (`data.oregon.gov/resource/fa7z-shhx.csv`, `2010–2023`): **`13,667`** records (`98` missing timestamps/coords, **`13,528`** valid, **`2,731`** same-day discovery where `discover_datetime == ign_datetime`). SHA-256: `14ff39260ca2f5290062a53864db4c0b084c218d015ef71884a4febe54591e39`.
  - NASA POWER daily point weather (`2009-12-01` to `2023-12-31`, `T2M_MAX`, `RH2M`, `WS10M`, `PRECTOTCORR`) at 10 fixed 40 km circle centers across Oregon (`medford`, `roseburg`, `klamath`, `bend`, `pendleton`, `eugene`, `burns`, `baker`, `coos`, `hillsboro`).
- **Label:** Binary indicator of ≥ 1 ODF **recorded estimated start** during local day `D` inside a fixed **40 km radius circle** around each center.
- **Temporal Lag Guard:** Daily weather ends strictly on **`D-2`** (30-day rolling window ending `D-2`), preventing any day-`D` or discovery-date leakage.
- **Splits (`reports/phase_5/odf_manifest.csv`, total = `51,130` site-days):**

| Split | Sites | Years | Site-Days | Recorded Starts | Positive Days | Prevalence |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `train` | 8 | 2010–2017 | 23,376 | 1,921 | 1,500 | 6.42% |
| `cal` | 8 | 2018–2019 | 5,840 | 547 | 439 | 7.52% |
| `temporal` | 8 | 2020–2023 | 11,688 | 1,086 | 841 | 7.20% |
| `geographic` | 2 (`medford`, `pendleton`) | 2020–2023 | 2,922 | 600 | 362 | 12.39% |
| `unused` | 2 (`medford`, `pendleton`) | 2010–2019 | 7,304 | 1,545 | 882 | 12.08% |
| **Total** | **10** | **2010–2023** | **51,130** | **5,699** | **4,024** | **7.87%** |

- **Critical Limitations:**
  - Measures **recorded estimated starts in a 40 km circle**, NOT true sub-cell ignition probability or unrecorded ignitions.
  - Severe geographic base-rate shift (`6.4%` train → `12.4%` geographic holdout; `medford` `23.2%`, `pendleton` `1.6%`, `burns` `0.07%`).
  - Does **not** populate the canonical `ignition_probability` field (`ignition_probability = None`).

---

## 2. PyroStack 2014 Expansion (`artifacts/phase5/windows/`)

- **Source (`reports/phase_5/expansion.json`, `prefix.json`):** Partial prefix of Zenodo `fires_2014.zip` (`1,164,380,710 B` remote; **`241,921,730 B`** prefix cached locally, SHA-256 `b46d1e548d94d44f9be593648a33801e5ead9b6845583a0d0f0a1583b4e40ca7`, index SHA-256 `ddb4a3d17d2eb8b00e1203bd759ea1c88b58a43eee30296bd869134952d14d40`).
- **Yield (`reports/phase_5/expanded.csv`):**
  - `80` 2014 incidents attempted; **`9`** excluded due to missing regular 12-hour follow-up (`TX3608010012020140320`, `OR4485911972220140730`, `OR4473411775220140717`, `ID4255511311720140811`, `ID4294111425620140627`, `ID4311811407220140705`, `WA4676312055420140617`, `KS3949009662020140320`, `CA3341811755020140516`).
  - **`71`** eligible incidents, **`74`** tiles, **`234`** forecast samples (all verified year `2014`).
- **Training Pool (`reports/phase_5/training.json`):** `train = 617` samples (up from `573` in Phase 3), `cal = 190` samples (held 2019 fold). Validation remained strictly on the **`178`** 2023 `wildfire_only` incidents.

---

## 3. Expanded CONTAIN Benchmark Set

- **`31`** unique 2023 held-out development incidents (`11` from Phase 4 `control_cases.csv` + `20` from `control_extra_cases.csv`, **`0`** overlap) + `4` synthetic scenarios (`pocket`, `veer`, `breach`, `corridor`) + `4` 2019 train cases (`AZ3525811164320190721`, `AZ3326110999720190625`, `CA4186612267020190905`, `NM3361010740620190713`).
- Zero `2024` holdout incidents appear in any Phase 5 training, calibration, evaluation, or containment artifact.
