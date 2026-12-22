# Dataset Exposure Audit — Phase 9

> [!IMPORTANT]
> **Full transparency on prior exposure:** Because the team examined `CAL01` and the BLACKOUT bundle during BLACKOUT Phases 1–2, we do **not** claim the entire project had zero prior exposure to the hidden mission. Instead, Phase 9 constructs and freezes a **separately trained, independently configured generalized system** using **zero** BLACKOUT rows, **zero** `2024` holdout files, and **zero** Phase 8.1 `D20` (`2014`) incidents, and runs BLACKOUT strictly in evaluation-only mode through a schema adapter.

## Exposure Matrix

| Dataset / Partition | Size | Used in Phase 9 Training / Calibration? | Used in Phase 9 Validation? | Notes |
|---|---|---|---|---|
| PyroStack `2019` (`wildfire_only` `train`) | `10` selected (`174` available) | **YES** (terrain + weather + Phase 2.1 CA synthetic supervision + `fireline.observability` corruptions) | Training CV (`GroupKFold` by `event_id`) | Zero `2024`, zero `D20`, zero BLACKOUT |
| PyroStack `2023` (`wildfire_only` `val`) | `10` selected (`263` available) | **NO** | **YES** (incident-disjoint & spatial-bbox-disjoint) | `bbox_overlaps = 0` with selected `2019` |
| Synthetic controls (`SYNTH`, Phase 4/8.2) | `14` fixtures | **NO** | **YES** (matched CONTAIN benchmark) | Deterministic test fixtures |
| BurnMD `2019` | local retrospective | **NO** (previously audited in Phase 8.3 only) | NO | No causal training performed |
| PyroStack `2014` (`D20` independent cohort) | `20` incidents | **NO (STRICTLY EXCLUDED)** | **NO** | Zero overlap verified |
| PyroStack `2024` holdout | locked | **NO (STRICTLY EXCLUDED)** | **NO** | Never accessed |
| BLACKOUT `historical_transitions.csv` | `12,120` rows | **NO (EXCLUDED)** | **NO** | Archived from Phase 1 only |
| BLACKOUT `CAL01` | `20,480` rows | **NO (EXCLUDED)** | Post-freeze **eval-only** comparison | Team had prior Phase 1–2 exposure |
| BLACKOUT `BLIND01` / `BLIND02` | `40,960` rows | **NO (EXCLUDED)** | Blind output generation only | Written to separate `outputs/blackout_generalized/` |
