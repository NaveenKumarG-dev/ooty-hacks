"""Phase 10.2 real-world geospatial BBOX acquisition and PREVENT integration."""

from .spec import (
    DEFAULT_MUDUMALAI_BBOX,
    DEFAULT_MUDUMALAI_CENTER,
    PREPROCESSING_VERSION,
    WORLDCOVER_LABELS,
    WORLDCOVER_TO_FBFM40_PROVISIONAL,
    compute_grid_geometry,
    validate_bbox,
)

__all__ = [
    "DEFAULT_MUDUMALAI_BBOX",
    "DEFAULT_MUDUMALAI_CENTER",
    "PREPROCESSING_VERSION",
    "WORLDCOVER_LABELS",
    "WORLDCOVER_TO_FBFM40_PROVISIONAL",
    "compute_grid_geometry",
    "validate_bbox",
]
