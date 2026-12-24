# Sentinel-2 Acquisition Architecture

**Module:** `fireline/react_satellite/acquisition.py`  
**STAC Provider:** Element84 Earth Search STAC v1 (`https://earth-search.aws.element84.com/v1/search`)

---

## 1. Product Selection (`sentinel-2-l2a` vs `sentinel-2-l1c`)

Direct probing of Element84 Earth Search confirmed:
- **`sentinel-2-l2a`:** Anonymous public HTTPS Cloud-Optimized GeoTIFFs (`sentinel-cogs.s3.us-west-2.amazonaws.com`) for all 6 required bands (`blue`, `green`, `red`, `nir08`, `swir16`, `swir22`) **plus** Sen2Cor **`scl`** (`Scene Classification Layer`).
- **`sentinel-2-l1c`:** Returns `s3://sentinel-s2-l1c/.../*.jp2` requester-pays URIs — not streamable anonymously over HTTPS COGs.

Therefore, live automated acquisition targets `sentinel-2-l2a` COGs, while offline/local `sentinel-2-l1c` GeoTIFF stacks remain supported. Because the detector was trained on mixed L1C/L2A scenes, every detection explicitly classifies and warns about its observed radiometric regime (`L2A_BOA_or_low_min` vs `L1C_TOA_or_offset`).

---

## 2. Processing Baseline PB04.00 Offset Correction

Sentinel-2 products from Processing Baseline `>= 04.00` (`2022-01-25` onward) include a `+1000` DN radiometric offset. When `s2:processing_baseline >= 4.0` and `apply_pb04_offset=True`, valid pixels (`> 0`) are shifted via `max(dn - 1000.0, 1.0)` to match the pre-PB04 August 2020 training distribution. `pb04_offset_applied` is persisted in metadata and API responses.

---

## 3. Temporal Causality & Scene Ranking Policy

- Search window is strictly bounded to `[requested_date - lookback_days 00:00:00Z, requested_date 23:59:59Z]`.
- Client-side post-filtering re-verifies `acquisition_timestamp_utc <= cutoff_dt` (`requested_date 23:59:59Z`).
- **No future imagery is ever queried or silently substituted.**
- Exact-date vs earlier-date scenes are distinguished explicitly (`is_exact_date`, `observation_age_days`, `availability_status`: `exact_date_available` | `earlier_date_available` | `no_eligible_imagery`).
- Ranking criteria use **data quality and temporal proximity only** (eligibility → exact date → coverage bucket → recency → scene cloud cover) — **never detection outcomes**.

---

## 4. Spectral Alignment, Resampling & Cloud Masking

| Band | STAC Asset Key | Native Res. | Reprojection Resampling | Role |
|---|---|---:|---|---|
| `B02` | `blue` | 10 m | Bilinear → 20 m | Detector ch 0 + RGB |
| `B03` | `green` | 10 m | Bilinear → 20 m | Detector ch 1 + RGB |
| `B04` | `red` | 10 m | Bilinear → 20 m | Detector ch 2 + RGB/SWIR |
| `B8A` | `nir08` | 20 m | Bilinear → 20 m | Detector ch 3 + skip `B12-B8A` |
| `B11` | `swir16` | 20 m | Bilinear → 20 m | Detector ch 4 + skip `B12-B11` |
| `B12` | `swir22` | 20 m | Bilinear → 20 m | Detector ch 5 + thermal spike |
| `SCL` | `scl` | 20 m | Nearest → 20 m | Cloud/shadow/snow/NoData mask |

- Target CRS: Local metric **WGS84 UTM** (`select_utm_epsg`) at exact `20.0 m` pixel spacing, `row 0 = NORTH`.
- BBOX limits: `min_side = 0.5 km`, `max_area = 900 km²`, `max_aspect = 6:1`.
- Large BBOXes are **never** resized to `256×256`; the full BBOX is processed via overlapping `256×256` Hann-blended tiled inference (`stride = 192`).
- Sen2Cor SCL classes `{0, 3, 8, 9, 10, 11}` are masked unobservable; class `1` (saturated/defective) is kept observable with a warning so extreme fire cores are not blindly dropped.
- Strict HTTPS host allowlist reused from `fireline.prevent_geospatial.spec.ALLOWED_HOSTS`.
- Disk cache stored in gitignored `artifacts/react_satellite_cache/scenes/`.
