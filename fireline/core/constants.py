"""Official FIRELINE competition constants and physical unit conversion factors."""

from __future__ import annotations

# Official Ooty Hacks 2026 simulation constraints
GRID_HEIGHT: int = 64
GRID_WIDTH: int = 64
SPATIAL_RESOLUTION_M: float = 100.0
TIME_STEP_MINUTES: int = 10
SIMULATION_AREA_KM2: float = (
    (GRID_HEIGHT * SPATIAL_RESOLUTION_M) * (GRID_WIDTH * SPATIAL_RESOLUTION_M) / 1_000_000.0
)

# Canonical coordinate reference system for CONUS/AK raster alignment
CANONICAL_CRS: str = "EPSG:5070"

# Physical unit conversion constants
MPH_TO_MS: float = 0.44704
KELVIN_OFFSET: float = 273.15
M_TO_MM: float = 1000.0
PA_TO_HPA: float = 0.01

# Ignored OS metadata directory/file names
IGNORED_FS_NAMES: frozenset[str] = frozenset(
    {"__MACOSX", ".DS_Store", "Thumbs.db", "desktop.ini"}
)

# Schema version identifier
CANONICAL_SCHEMA_VERSION: str = "1.0.0"
