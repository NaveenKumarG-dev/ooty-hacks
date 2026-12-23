"""Allowlisted historical PyroStack (2019 & 2023) incident catalogue & metadata index.

Design guarantees:
- Reads only allowlisted metadata filtered strictly to years 2019 and 2023.
- Verifies every incident path resolves inside `datasets/PyroStack/fires_{2019,2023}/cubes`.
- NEVER calls unrestricted directory scans across `datasets/PyroStack/` or touches 2024.
- Persists a lightweight JSON index under gitignored `artifacts/react_historical_cache/`.
- Keeps `eligible_for_inference` and `eligible_for_evaluation` strictly separate.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd

from .allowlist import (
    ALLOWED_YEARS,
    CONUS_LAT_BOUNDS,
    CONUS_LON_BOUNDS,
    HoldoutAccessError,
    InvalidIdentifierError,
    resolve_allowed_incident_dir,
    validate_incident_id,
)

CATALOGUE_VERSION = "1.0.1"

# Structurally diverse demonstration incidents chosen purely by data completeness,
# varied year (2019/2023), fire type (Wildfire / Prescribed Fire), native grid shape,
# macro-region, and reliable names — NOT selected by model score.
SHOWCASE_INCIDENTS: dict[str, str] = {
    "AZ3150111115820230701": "Demo example · 2023 Wildfire · Southwest (60×30 rectangular native grid, 14 FEDS obs)",
    "CO3939110807420230624": "Demo example · 2023 Wildfire · Rockies SW (30×30 elevated terrain, 44 FEDS obs)",
    "CA4185912384020230815": "Demo example · 2023 Wildfire · California (120×90 large multi-tile, 77 FEDS obs)",
    "TX3481010118720230823": "Demo example · 2023 Wildfire · Plains South (30×30 grass/wind regime, 45 FEDS obs)",
    "AZ3338911013820190715": "Demo example · 2019 Wildfire · Southwest (60×60 native, in-sample training exposure)",
    "AR3462309335020190316": "Demo example · 2019 Prescribed Fire · East (30×30 native, unexposed transfer cohort)",
}

# Fallback showcase lookup helper in case any ID above isn't present in a subset
def _safe_float(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _clean_incident_name(raw: Any, event_id: str) -> tuple[str, str | None, bool]:
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return event_id, None, False
    text = str(raw).strip()
    if not text or text.upper() in {"UNNAMED", "UNKNOWN", "N/A", "NA", "NONE", "NULL"}:
        return event_id, None, False
    return text, text, True


def _format_utc(raw: Any) -> str | None:
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None
    ts = pd.to_datetime(raw, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.isoformat().replace("+00:00", "Z")


def _macro_region_fallback(state: str) -> str:
    from fireline.data.splits import _macro_region

    return _macro_region(state)


class HistoricalIncidentCatalogue:
    """Fast indexed metadata catalogue strictly scoped to PyroStack 2019 & 2023."""

    def __init__(self, repo_root: Path | None = None, cache_path: Path | None = None) -> None:
        self.repo_root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.cache_path = cache_path or (
            self.repo_root / "artifacts" / "react_historical_cache" / "incident_catalogue_v1.json"
        )
        self._lock = Lock()
        self._records: list[dict[str, Any]] | None = None
        self._by_id: dict[str, dict[str, Any]] = {}
        self._summary_counts: dict[str, Any] = {}

    def _load_or_build(self) -> None:
        if self._records is not None:
            return
        with self._lock:
            if self._records is not None:
                return
            if self.cache_path.is_file():
                try:
                    cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
                    if (
                        cached.get("version") == CATALOGUE_VERSION
                        and cached.get("allowed_years") == list(ALLOWED_YEARS)
                        and isinstance(cached.get("items"), list)
                    ):
                        # Validate no locked year ever slipped into cache
                        if all(int(it.get("year", -1)) in ALLOWED_YEARS for it in cached["items"]):
                            self._records = cached["items"]
                            self._by_id = {it["incident_id"]: it for it in self._records}
                            self._summary_counts = cached.get("summary_counts", {})
                            return
                except Exception:
                    pass
            items = self._build_index()
            counts = self._compute_summary_counts(items)
            self._records = items
            self._by_id = {it["incident_id"]: it for it in items}
            self._summary_counts = counts
            try:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(
                    json.dumps(
                        {
                            "version": CATALOGUE_VERSION,
                            "allowed_years": list(ALLOWED_YEARS),
                            "summary_counts": counts,
                            "items": items,
                        },
                        indent=2,
                        allow_nan=False,
                    ),
                    encoding="utf-8",
                )
            except OSError:
                pass

    def _build_index(self) -> list[dict[str, Any]]:
        inv_path = self.repo_root / "reports" / "archive_phase1" / "pyrostack_inventory.csv"
        if not inv_path.is_file():
            raise FileNotFoundError(
                "Historical inventory metadata missing: reports/archive_phase1/pyrostack_inventory.csv"
            )
        inv = pd.read_csv(inv_path)
        # Immediately discard anything outside the explicit 2019/2023 allowlist
        inv = inv[inv["year"].isin(ALLOWED_YEARS)].copy()

        splits_path = self.repo_root / "reports" / "phase_1_1" / "split_assignments_v2.csv"
        splits_map: dict[str, dict[str, Any]] = {}
        if splits_path.is_file():
            sdf = pd.read_csv(splits_path)
            sdf = sdf[sdf["year"].isin(ALLOWED_YEARS)].copy()
            for r in sdf.to_dict("records"):
                splits_map[str(r["event_id"])] = r

        p3_path = self.repo_root / "reports" / "phase_3" / "samples.csv"
        p3_exposure: dict[str, tuple[str, str]] = {}
        if p3_path.is_file():
            p3df = pd.read_csv(p3_path, usecols=["event_id", "year", "split", "cohort"])
            p3df = p3df[p3df["year"].isin(ALLOWED_YEARS)].drop_duplicates("event_id")
            for r in p3df.to_dict("records"):
                p3_exposure[str(r["event_id"])] = (str(r["split"]), str(r["cohort"]))

        items: list[dict[str, Any]] = []
        for row in inv.to_dict("records"):
            eid = str(row["event_id"])
            try:
                inc_dir, year = resolve_allowed_incident_dir(self.repo_root, eid)
            except (HoldoutAccessError, InvalidIdentifierError):
                continue
            if year != int(row["year"]) or not inc_dir.is_dir():
                continue

            state = str(row.get("state") or eid[:2]).upper()
            region = str(row.get("region") or ("AK" if state == "AK" else "CONUS"))
            sp_row = splits_map.get(eid, {})
            macro_region = str(sp_row.get("macro_region") or _macro_region_fallback(state))
            overlaps_burnmd = bool(sp_row.get("overlaps_burnmd_2019", False))
            fire_type = str(row.get("incid_type") or "Unknown")
            display_name, incid_name, has_name = _clean_incident_name(row.get("incid_name"), eid)

            missing_raw = row.get("missing_layers")
            missing = (
                [s.strip() for s in str(missing_raw).split(";") if s.strip()]
                if pd.notna(missing_raw) and str(missing_raw).strip()
                else []
            )
            has_fire_times = bool(row.get("has_fire_times", False))
            n_corrupt = int(row.get("n_corrupt_files", 0) or 0)
            temporal_aligned = bool(row.get("temporal_aligned", False))
            crs_consistent = bool(row.get("crs_consistent", False))
            n_feds_steps = int(row.get("n_feds_steps", 0) or 0)
            n_weather_steps = int(row.get("n_time_steps", 0) or 0)
            res_x = _safe_float(row.get("farea_res_x")) or 300.0
            res_y = _safe_float(row.get("farea_res_y")) or 300.0
            farea_h = int(row.get("farea_h", 0) or 0)
            farea_w = int(row.get("farea_w", 0) or 0)
            final_px = _safe_float(row.get("farea_burned_px_final"))
            final_km2 = (
                round(final_px * (res_x * res_y) / 1_000_000.0, 4) if final_px is not None else None
            )

            lon0, lon1 = _safe_float(row.get("lon0")), _safe_float(row.get("lon1"))
            lat0, lat1 = _safe_float(row.get("lat0")), _safe_float(row.get("lat1"))
            bbox_wgs84 = (
                [lon0, lat0, lon1, lat1]
                if all(v is not None for v in (lon0, lon1, lat0, lat1))
                else None
            )
            centroid_wgs84 = (
                [round(0.5 * (lon0 + lon1), 6), round(0.5 * (lat0 + lat1), 6)]
                if bbox_wgs84 is not None
                else None
            )

            # Determine strict inference eligibility (separate from evaluation!)
            unavail_reasons: list[str] = []
            if region != "CONUS":
                unavail_reasons.append(
                    "Outside CONUS EPSG:5070 production domain (Alaska RTMA weather unavailable)."
                )
            elif bbox_wgs84 is not None and not (
                CONUS_LON_BOUNDS[0] < lon0 < lon1 < CONUS_LON_BOUNDS[1]
                and CONUS_LAT_BOUNDS[0] < lat0 < lat1 < CONUS_LAT_BOUNDS[1]
            ):
                unavail_reasons.append("Bounding box falls outside CONUS EPSG:5070 domain.")
            if not has_fire_times:
                unavail_reasons.append("Missing fire_times.csv timestamp index.")
            if n_corrupt > 0:
                unavail_reasons.append(f"Detected {n_corrupt} corrupt raster file(s).")
            if not temporal_aligned:
                unavail_reasons.append("Temporal alignment check failed.")
            if not crs_consistent:
                unavail_reasons.append("Inconsistent CRS across incident raster layers.")
            if n_feds_steps < 1:
                unavail_reasons.append("No observed FEDS fire timesteps available.")
            if final_px is None or final_px <= 0:
                unavail_reasons.append("No positive observed fire-area pixels.")
            missing_req = [
                k for k in ("fbfm40", "ws", "wd", "m1", "m10", "m100", "lh", "lw", "elev", "slpd", "asp", "t2m", "tp")
                if k in missing
            ]
            if missing_req:
                unavail_reasons.append(
                    "Missing required environmental raster(s): " + ", ".join(missing_req) + "."
                )

            eligible_infer = len(unavail_reasons) == 0

            # Separate evaluation eligibility (requires >=2 FEDS steps so future labels exist)
            eval_unavail: str | None = None
            if not eligible_infer:
                eval_unavail = "Inference prerequisites not met."
            elif n_feds_steps < 2:
                eval_unavail = "Only 1 FEDS observation available; no future observations exist for retrospective evaluation."
            eligible_eval = eligible_infer and n_feds_steps >= 2

            # Exposure classification (never conflate train/val/unexposed)
            if eid in p3_exposure:
                sp, coh = p3_exposure[eid]
                if sp == "train":
                    exposure = "train_2019_wildfire"
                elif sp == "val" and coh == "wildfire_only":
                    exposure = "val_2023_wildfire"
                elif sp == "val" and coh == "prescribed_only":
                    exposure = "val_2023_prescribed"
                else:
                    exposure = f"{sp}_{coh}"
            elif not eligible_infer:
                exposure = "excluded_unusable"
            elif year == 2019 and fire_type == "Prescribed Fire":
                exposure = "unexposed_2019_prescribed"
            elif n_feds_steps == 1:
                exposure = "unexposed_single_obs"
            else:
                exposure = "unexposed_other"

            warnings: list[str] = []
            if "roads" in missing:
                warnings.append("Optional roads layer unavailable (not required for REACT spread).")
            if farea_h > 64 or farea_w > 64:
                warnings.append(
                    f"Large native grid ({farea_h}×{farea_w} @ {int(res_x)} m): production REACT uses a 6.4×6.4 km (64×64 @ 100 m) window anchored on the selected origin."
                )
            elif farea_h * res_y > 6400 or farea_w * res_x > 6400:
                warnings.append(
                    f"Native extent ({farea_h * res_y / 1000:.1f}×{farea_w * res_x / 1000:.1f} km) exceeds the 6.4×6.4 km production model tile."
                )
            if overlaps_burnmd:
                warnings.append("PyroStack 2019 incident overlaps BurnMD 2019 (confined strictly to train split).")
            if fire_type == "Prescribed Fire":
                warnings.append("Prescribed fire: production REACT models were trained on 2019 wildfires only.")
            if not has_name:
                warnings.append("No reliable incident name in manifest; displaying actual PyroStack identifier.")
            if not eligible_infer and eid in p3_exposure:
                warnings.append(
                    "Appeared in legacy phase3_v1 manifest with missing required raster(s); marked unavailable here for strict completeness."
                )

            quality_status = (
                "ready"
                if eligible_eval
                else ("infer_only" if eligible_infer else "unavailable")
            )
            showcase_note = SHOWCASE_INCIDENTS.get(eid) if eligible_eval else None

            items.append(
                {
                    "incident_id": eid,
                    "display_name": display_name,
                    "incident_name": incid_name,
                    "has_reliable_name": has_name,
                    "year": year,
                    "state": state,
                    "region": region,
                    "macro_region": macro_region,
                    "dataset_source": "PyroStack",
                    "fire_type": fire_type,
                    "centroid_wgs84": centroid_wgs84,
                    "bbox_wgs84": bbox_wgs84,
                    "native_crs": "EPSG:5070",
                    "native_shape": [farea_h, farea_w],
                    "native_res_m": [res_x, res_y],
                    "n_feds_steps": n_feds_steps,
                    "n_weather_steps": n_weather_steps,
                    "t_start_utc": _format_utc(row.get("t_start")),
                    "t_end_utc": _format_utc(row.get("t_end")),
                    "duration_hours": _safe_float(row.get("duration_hours")),
                    "feds_cadence_hours": _safe_float(row.get("feds_step_modes_h")),
                    "final_burned_area_native_km2": final_km2,
                    "eligible_for_inference": eligible_infer,
                    "eligible_for_evaluation": eligible_eval,
                    "unavailable_reason": " ".join(unavail_reasons) if unavail_reasons else None,
                    "evaluation_unavailable_reason": eval_unavail,
                    "model_exposure": exposure,
                    "overlaps_burnmd_2019": overlaps_burnmd,
                    "data_quality_status": quality_status,
                    "missing_layers": missing,
                    "is_showcase_example": showcase_note is not None,
                    "showcase_note": showcase_note,
                    "warnings": warnings,
                }
            )

        # Sort showcase first? No, keep deterministic chronological+ID order so browsing is unbiased;
        # showcase filter is explicit.
        items.sort(key=lambda r: (-int(r["year"]), r["incident_id"]))
        return items

    @staticmethod
    def _compute_summary_counts(items: list[dict[str, Any]]) -> dict[str, Any]:
        by_year: dict[str, int] = {}
        by_type: dict[str, int] = {}
        by_exposure: dict[str, int] = {}
        by_region: dict[str, int] = {}
        infer_ok = 0
        eval_ok = 0
        showcase = 0
        for it in items:
            by_year[str(it["year"])] = by_year.get(str(it["year"]), 0) + 1
            by_type[it["fire_type"]] = by_type.get(it["fire_type"], 0) + 1
            by_exposure[it["model_exposure"]] = by_exposure.get(it["model_exposure"], 0) + 1
            if it["eligible_for_inference"]:
                infer_ok += 1
                by_region[it["macro_region"]] = by_region.get(it["macro_region"], 0) + 1
            if it["eligible_for_evaluation"]:
                eval_ok += 1
            if it["is_showcase_example"]:
                showcase += 1
        return {
            "total_catalogued": len(items),
            "eligible_for_inference": infer_ok,
            "eligible_for_evaluation": eval_ok,
            "inference_only_single_obs": infer_ok - eval_ok,
            "unavailable": len(items) - infer_ok,
            "showcase_examples": showcase,
            "by_year": dict(sorted(by_year.items())),
            "by_fire_type": dict(sorted(by_type.items())),
            "by_exposure": dict(sorted(by_exposure.items())),
            "by_macro_region_eligible": dict(sorted(by_region.items())),
            "allowed_years": list(ALLOWED_YEARS),
            "locked_2024_holdout_accessed": False,
        }

    def list_incidents(
        self,
        *,
        q: str | None = None,
        year: int | None = None,
        fire_type: str | None = None,
        macro_region: str | None = None,
        exposure: str | None = None,
        eligible_only: bool = False,
        has_eval_only: bool = False,
        showcase_only: bool = False,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        self._load_or_build()
        assert self._records is not None
        if year is not None and year not in ALLOWED_YEARS:
            raise HoldoutAccessError(f"Year {year} is not allowlisted (allowed: {ALLOWED_YEARS}).")
        rows = self._records
        if q:
            needle = q.strip().lower()
            rows = [
                r
                for r in rows
                if needle in r["incident_id"].lower()
                or needle in r["display_name"].lower()
                or needle in r["state"].lower()
                or needle in r["macro_region"].lower()
            ]
        if year is not None:
            rows = [r for r in rows if r["year"] == year]
        if fire_type:
            rows = [r for r in rows if r["fire_type"].lower() == fire_type.lower()]
        if macro_region:
            rows = [r for r in rows if r["macro_region"].lower() == macro_region.lower()]
        if exposure:
            rows = [r for r in rows if r["model_exposure"] == exposure]
        if eligible_only:
            rows = [r for r in rows if r["eligible_for_inference"]]
        if has_eval_only:
            rows = [r for r in rows if r["eligible_for_evaluation"]]
        if showcase_only:
            rows = [r for r in rows if r["is_showcase_example"]]

        page_size = max(1, min(100, int(page_size)))
        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(total_pages, int(page)))
        start = (page - 1) * page_size
        return {
            "total_matching": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "summary_counts": self._summary_counts,
            "items": rows[start : start + page_size],
            "disclaimer": (
                "PyroStack 2019/2023 historical incidents only. Locked 2024 holdout excluded. "
                "Showcase entries are structural demonstration examples, not representative performance claims."
            ),
        }

    def get_incident(self, incident_id: str) -> dict[str, Any]:
        validate_incident_id(incident_id)
        self._load_or_build()
        rec = self._by_id.get(incident_id)
        if rec is None:
            raise KeyError(f"Unknown incident identifier: {incident_id}")
        return dict(rec)

    def get_checkpoints(self, incident_id: str) -> dict[str, Any]:
        """Inspect `fire_times.csv` ONLY (never reads future fire rasters) to list valid origins."""
        rec = self.get_incident(incident_id)
        inc_dir, _ = resolve_allowed_incident_dir(self.repo_root, incident_id)
        ft_path = inc_dir / "fire_times.csv"
        if not ft_path.is_file():
            raise FileNotFoundError(f"Missing fire_times.csv for incident {incident_id}")
        ft_df = pd.read_csv(ft_path)
        if "time" not in ft_df.columns or "feds" not in ft_df.columns:
            raise ValueError("Invalid fire_times.csv schema.")
        wx_ts = pd.DatetimeIndex(pd.to_datetime(ft_df["time"], utc=True))
        feds_mask = ft_df["feds"].astype(bool).to_numpy()
        fire_ts = wx_ts[feds_mask]
        if len(fire_ts) == 0:
            return {
                "incident_id": incident_id,
                "display_name": rec["display_name"],
                "year": rec["year"],
                "feds_cadence_hours": rec["feds_cadence_hours"],
                "total_feds_observations": 0,
                "eligible_checkpoint_count": 0,
                "checkpoints": [],
                "observation_semantics": "cumulative_affected_area_only",
                "note": "No FEDS observations found in fire_times.csv.",
            }

        fire_set = set(fire_ts)
        wx_set = set(wx_ts)
        t0 = fire_ts[0]
        checkpoints: list[dict[str, Any]] = []
        eligible_count = 0

        for idx, t in enumerate(fire_ts):
            w_idx = int(wx_ts.searchsorted(t, side="right")) - 1
            weather_ok = (
                w_idx >= 24
                and wx_ts[w_idx] == t
                and wx_ts[w_idx - 24 : w_idx + 1].equals(pd.date_range(end=t, periods=25, freq="h").as_unit(wx_ts.unit))
            )
            prev_12h = (t - pd.Timedelta(hours=12)) in fire_set
            prev_ts_str = (
                (t - pd.Timedelta(hours=12)).isoformat().replace("+00:00", "Z") if prev_12h else None
            )

            eval_horizons = [
                h for h in (12, 24, 36, 48) if (t + pd.Timedelta(hours=h)) in fire_set
            ]
            retro_wx_horizons = [
                h
                for h in (12, 24, 36, 48)
                if all((t + pd.Timedelta(hours=off)) in wx_set for off in range(h))
            ]

            ineligible_reason = None
            if not rec["eligible_for_inference"]:
                ineligible_reason = rec["unavailable_reason"] or "Incident ineligible for inference."
            elif not weather_ok:
                ineligible_reason = (
                    "Insufficient prior hourly weather at this origin (requires 25 consecutive hourly steps ending at origin for 24 h precipitation)."
                )
            ok = ineligible_reason is None
            if ok:
                eligible_count += 1

            modes = ["issue_persistence"] if ok else []
            if ok and 12 in retro_wx_horizons:
                modes.append("retrospective_historical_weather")

            checkpoints.append(
                {
                    "checkpoint_index": idx,
                    "feds_band_index": idx + 1,
                    "timestamp_utc": t.isoformat().replace("+00:00", "Z"),
                    "elapsed_since_start_hours": round((t - t0).total_seconds() / 3600.0, 2),
                    "eligible_for_inference": ok,
                    "ineligible_reason": ineligible_reason,
                    "weather_ready_24h": bool(weather_ok),
                    "prev_12h_available": bool(prev_12h),
                    "prev_12h_timestamp_utc": prev_ts_str,
                    "supported_horizons_h": [12, 24, 36, 48] if ok else [],
                    "history_supported_horizons_h": [12, 24, 36] if (ok and prev_12h) else [],
                    "retrospective_weather_horizons_h": retro_wx_horizons if ok else [],
                    "evaluation_available": bool(ok and len(eval_horizons) > 0),
                    "evaluation_horizons_h": eval_horizons if ok else [],
                    "supported_weather_modes": modes,
                }
            )

        return {
            "incident_id": incident_id,
            "display_name": rec["display_name"],
            "year": rec["year"],
            "feds_cadence_hours": rec["feds_cadence_hours"],
            "total_feds_observations": len(checkpoints),
            "eligible_checkpoint_count": eligible_count,
            "checkpoints": checkpoints,
            "observation_semantics": "cumulative_affected_area_only",
            "note": (
                "PyroStack FEDS `farea` records cumulative affected area (NOT active-burning flame fronts). "
                "Future observation bands are NOT read during checkpoint listing or forecast inference."
            ),
        }
