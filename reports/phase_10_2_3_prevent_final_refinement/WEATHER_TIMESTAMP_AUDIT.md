# Phase 10.2.3 — Weather Timestamp Audit

**Bug Discovered (Phase 10.2.2 live JSON, [`before_audit.json`](before_audit.json)):**
- `retrieved_utc`: `"2026-12-23T08:55:32.415188Z"`
- `forecast_issue_time_utc`: **`"2026-12-23T08:55:32.415188Z"`** ← **retrieval time falsely copied into issuance time!**
- `valid_time_utc`: `"2026-12-23T07:00:00Z"` ← **1h 55m earlier than the mislabeled issuance timestamp!**

**Fix Implemented ([`fireline/prevent_geospatial/weather_v3.py`](../../fireline/prevent_geospatial/weather_v3.py), `pipeline.py`):**
- `forecast_issue_time_utc`: now explicitly **`null`** (`Not supplied` in UI) with `forecast_issue_time_note` explaining Open-Meteo `/v1/forecast` does not expose upstream NWP run issuance time.
- Distinct timestamps displayed cleanly in the `Weather` tab (`shortUtc` fixed to `YYYY-MM-DD HH:MM UTC` — zero stray colon):
  - **`Valid (12:00 LST)`:** `2026-12-23 07:00 UTC`
  - **`Data retrieved`:** `2026-12-23 08:55 UTC`
  - **`Analysis computed`:** `2026-12-23 09:40 UTC`
  - **`Upstream issuance`:** `Not supplied`
- Added `is_future_valid_time` and `valid_time_status` (`forecast_future` | `elapsed_model_estimate` | `historical_reanalysis`) so future valid times are never labeled as already observed.
