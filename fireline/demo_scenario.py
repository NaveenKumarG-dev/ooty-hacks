"""Single source of truth for FIRELINE's unified Kelly Fire historical lifecycle demo.

Reads `fireline/react_satellite/default_scenario.json` directly so PREVENT, REACT,
CONTAIN, API endpoints, tests, and the frontend share the exact same verified
geographical BBOX, pre-fire assessment date, and satellite observation metadata
without duplicating constants across modules.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_SCENARIO_JSON = Path(__file__).resolve().parent / "react_satellite" / "default_scenario.json"

# Secondary Mudumalai preset preserved from Phase 10.2 (proposed box, NOT official park boundary).
MUDUMALAI_BBOX: tuple[float, float, float, float] = (76.5407, 11.5512, 76.5993, 11.6088)
MUDUMALAI_CENTER: tuple[float, float] = (11.5800, 76.5700)
MUDUMALAI_REGION_NAME = "Mudumalai Forest Region (Proposed Selection, Tamil Nadu, India)"


@lru_cache(maxsize=1)
def load_kelly_scenario_raw() -> dict[str, Any]:
    return json.loads(_SCENARIO_JSON.read_text(encoding="utf-8"))


def get_kelly_bbox() -> tuple[float, float, float, float]:
    b = load_kelly_scenario_raw()["bbox"]
    return (float(b[0]), float(b[1]), float(b[2]), float(b[3]))


def get_kelly_center() -> tuple[float, float]:
    w, s, e, n = get_kelly_bbox()
    return (round(0.5 * (s + n), 6), round(0.5 * (w + e), 6))


def get_unified_demo_scenario() -> dict[str, Any]:
    """Return canonical unified lifecycle metadata for Kelly Fire + secondary Mudumalai preset."""
    raw = load_kelly_scenario_raw()
    pf = raw.get("prevent_unified_replay") or {}
    bbox = [float(x) for x in raw["bbox"]]
    lat_c, lon_c = get_kelly_center()
    return {
        "scenario_id": raw["scenario_id"],
        "label": "Kelly Fire — Historical Lifecycle Replay",
        "name": raw["name"],
        "pyrostack_incident_id": raw["pyrostack_incident_id"],
        "crs": raw["crs"],
        "bbox_wgs84": bbox,
        "center_wgs84": [lat_c, lon_c],
        "prevent_prefire_date": pf.get("default_prefire_date", "2023-08-14"),
        "prevent_prefire_valid_time_utc": pf.get("default_prefire_valid_time_utc", "2023-08-14T20:00:00Z"),
        "prevent_spinup_days": int(pf.get("spinup_days", 120)),
        "prevent_evaluated_dates": list(pf.get("evaluated_dates", ["2023-08-12", "2023-08-13", "2023-08-14", "2023-08-15"])),
        "prevent_selection_rationale": pf.get("selection_rationale", ""),
        "prevent_retrospective_note": pf.get(
            "retrospective_note",
            "Retrospective ERA5 reanalysis replay — NOT an archived operational forecast issued in August 2023.",
        ),
        "satellite_observation_date": raw["default_date"],
        "satellite_product_id": raw["satellite_product_id"],
        "satellite_acquisition_utc": raw["acquisition_timestamp_utc"],
        "recommended_default_model_id": raw["recommended_default_model_id"],
        "fuel_source_tier": raw["fuel_source_tier"],
        "exposure_status": raw.get("exposure_status", {}),
        "is_historical_replay": True,
        "is_curated_demo": True,
        "lifecycle_disclosure": (
            "Unified curated historical replay linking pre-fire ERA5 fire-weather assessment (PREVENT) "
            "to a subsequent recorded Sentinel-2 active-fire observation (REACT) and counterfactual "
            "containment simulation (CONTAIN). PREVENT did NOT predict the exact ignition timestamp "
            "or know the future satellite observation date."
        ),
        "secondary_presets": [
            {
                "id": "kelly_2023_08_14",
                "label": "Kelly Fire — Pre-fire 2023-08-14 (T−1d, default)",
                "region_name": raw["name"],
                "bbox_wgs84": bbox,
                "center_wgs84": [lat_c, lon_c],
                "analysis_date": pf.get("default_prefire_date", "2023-08-14"),
                "is_historical_replay": True,
                "links_to_satellite": True,
            },
            {
                "id": "kelly_2023_08_13",
                "label": "Kelly Fire — Pre-fire 2023-08-13 (T−2d)",
                "region_name": raw["name"],
                "bbox_wgs84": bbox,
                "center_wgs84": [lat_c, lon_c],
                "analysis_date": "2023-08-13",
                "is_historical_replay": True,
                "links_to_satellite": True,
            },
            {
                "id": "kelly_2023_08_12",
                "label": "Kelly Fire — Pre-fire 2023-08-12 (T−3d)",
                "region_name": raw["name"],
                "bbox_wgs84": bbox,
                "center_wgs84": [lat_c, lon_c],
                "analysis_date": "2023-08-12",
                "is_historical_replay": True,
                "links_to_satellite": True,
            },
            {
                "id": "mudumalai_live",
                "label": "Mudumalai (India, proposed BBOX)",
                "region_name": MUDUMALAI_REGION_NAME,
                "bbox_wgs84": list(MUDUMALAI_BBOX),
                "center_wgs84": list(MUDUMALAI_CENTER),
                "analysis_date": None,
                "is_historical_replay": False,
                "links_to_satellite": False,
            },
        ],
    }
