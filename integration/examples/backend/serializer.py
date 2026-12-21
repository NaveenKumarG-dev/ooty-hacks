"""Reference strict JSON serializer helpers for NumPy simulation outputs."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from integration.schemas.python.geo import array_to_json_grid, mask_to_geojson_polygons


def serialize_observation_for_api(
    obs: dict[str, Any],
    transform: tuple[float, float, float, float, float, float],
    source_crs: str = "EPSG:5070",
) -> str:
    """Convert WildfireSimEnv.get_observation() into strict RFC 8259 JSON (no NaN/Inf)."""
    payload = {
        "step_index": int(obs["step_index"]),
        "simulation_time_min": float(obs["time_min"]),
        "state_grid": array_to_json_grid(obs["state"], as_int=True),
        "arrival_time_min": array_to_json_grid(obs["arrival_time_min"], decimals=2),
        "burned_mask": array_to_json_grid(obs["burned_mask"], as_bool=True),
        "active_front_mask": array_to_json_grid(obs["active_front_mask"], as_bool=True),
        "burned_cells": int(obs["burned_cells"]),
        "burned_area_km2": round(float(obs["burned_area_km2"]), 4),
        "boundary_crossed": bool(obs["boundary_crossed"]),
        "perimeter_geojson": mask_to_geojson_polygons(
            np.asarray(obs["burned_mask"]), transform, source_crs
        ),
    }
    return json.dumps(payload, allow_nan=False)
