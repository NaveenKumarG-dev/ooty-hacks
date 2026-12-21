# Dataset Card — BurnMD (Local Subset)

## Overview

- **Local location:** `datasets/BurnMD/BurnMD/` (unmodified, excluded from Git; macOS `__MACOSX/` and `.DS_Store` metadata ignored)
- **Size:** `1.11 GB`
- **Total shapefiles:** **616** (`105` state-level summary shapefiles, `511` incident-level shapefiles; `0` read failures)
- **Unique incidents:** **243** across **11 western US states**
  - By year: 2018 (**51**), 2019 (**38**), 2020 (**86**), 2021 (**68**)
  - By state: CA (49), AZ (39), ID (35), WA (22), MT (21), OR (20), NV (19), CO (14), UT (11), NM (8), WY (5)
- **Layer kinds:** `polygons` (**265** shapefiles, 35,926 features), `points` (**199** shapefiles, 158,170 Point + 16 Polygon features), `lines` (**152** shapefiles, 76,268 LineString features)
- **Temporal coverage (parsed date attributes):** `2018-04-02` to `2022-08-30` (note: post-2021 dates reflect updated/repair records on 2021 incidents).

## Operational & Containment Information Available

BurnMD stores NIFC-style wildland-fire operational GIS layers (vector polygons, lines, and points) — **NOT** agent-based simulation logs:

- **Fire perimeters (`polygons.FeatureCat`):**
  - `Wildfire Daily Fire Perimeter`: 32,623
  - `IR Intense Heat`: 1,513; `IR Scattered Heat`: 1,012; `IR Heat Perimeter`: 129
  - `Completed Burnout`: 176; `Wildfire Final Fire Perimeter`: 100
- **Control lines & mitigation (`lines.FeatureCat`):**
  - `Uncontrolled Fire Edge`: 32,235
  - `Completed Dozer Line`: 18,278; `Proposed Dozer Line`: 827
  - `Contained Line`: 6,358; `Completed Line`: 4,395
  - `Completed Hand Line`: 3,976; `Road as Completed Line`: 2,911
  - `Aerial Retardant Drop`: 690; `Air Tanker Retardant`: 116; `Retardant Drop`: 94
  - `Completed Burnout`: 348
- **Tactical infrastructure (`points.FeatureCat`):**
  - `IR Isolated Heat Source`: 41,337; `Drop Point`: 20,972; `Dozer Push`: 11,737
  - `Helispot`: 11,093; `Dip Site`: 5,500; `Water Source`: 4,786; `Safety Zone`: 1,518; `Staging Area`: 2,074

### Explicit Operational Completeness Assessment

| Information Type | Available in BurnMD? |
| --- | --- |
| Daily/final fire perimeters | Yes (`polygons`) |
| Control-line geometries & types (dozer/hand/road/burnout) | Yes (`lines`) |
| Retardant drop lines & water/helispot points | Partial (opportunistic GIS records) |
| Continuous firefighting agent trajectories | **No** |
| Fleet counts, resource capacities, or refill/cooldown histories | **No** |

## Compatibility with `CONTAIN`

- **Well suited for:** Qualitative validation of containment-line placement heuristics, realism checks on control-line lengths/types relative to terrain and roads, and retrospective case-study overlays (e.g., comparing simulated vs. real dozer/hand lines on 2019 overlapping incidents).
- **Not suited for:** Direct supervised cloning of full multi-agent policies, resource-capacity parameter estimation, or cooldown calibration.

## Known Data Quality Issues

1. **Missing `.prj` files:** **125 / 616** shapefiles lack `.prj` projection sidecars (CRS = `MISSING`), while `395` are `EPSG:4326` and `96` are `EPSG:3857`. Never assume CRS silently without verification against matching incident layers.
2. **Invalid geometries:** **270** invalid geometries detected across the 616 shapefiles; apply `geometry.make_valid()` only in derived processing (never modify raw files).
3. **Mixed geometry in `points`:** 16 `Polygon` features appear inside `points` shapefiles.
4. **Irregular timestamps & `Mixed Methods` digitization:** Majority of records use `Mixed Methods` mapping (`MapMethod`), and `DeleteThis` / `RepairStat` flags exist — downstream BurnMD ingestion must filter flagged records.
5. **No local `LICENSE` file:** Verify upstream BurnMD/NIFC licensing before redistribution.

## Cross-Dataset Overlap with PyroStack

Automated matching across the 2019 temporal overlap detected **37 PyroStack-2019 ↔ BurnMD-2019 overlap matches** (**34** exact state+year+name matches + **3** spatial bounding-box matches: AZ *Castle* ↔ *MOQUITCH RX 2019*, CA *Red_Bank* ↔ *RANCH*, and CA *Saddle_Ridge* ↔ *SADDLERIDGE* `CA3432611848120191010`).

In FIRELINE's primary chronological split (`train=2019`, `val=2023`, `test=2024`), **all 37 overlapping incidents reside strictly inside `train`** (zero overlap with `val` or `test`).
