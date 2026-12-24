"""Strict dataset allowlist, locked-holdout guards, and identifier validation.

Only PyroStack 2019 and 2023 incident directories are permitted in Phase 10.3.
The locked 2024 holdout must never be opened, enumerated, hashed, or inspected.
"""

from __future__ import annotations

import re
from pathlib import Path

ALLOWED_YEARS: tuple[int, ...] = (2019, 2023)
ALLOWED_DATASET_SUBPATHS: dict[int, Path] = {
    2019: Path("datasets/PyroStack/fires_2019/cubes"),
    2023: Path("datasets/PyroStack/fires_2023/cubes"),
}

# Explicit projection override for PyroStack rasters serialized as LOCAL_CS
# under this Windows GDAL/PROJ build (verified NAD83 / Conus Albers == EPSG:5070).
PYROSTACK_LOCAL_CS_SUBSTRING = "NAD83 / Conus Albers"
PYROSTACK_LOCAL_CS_OVERRIDE = "EPSG:5070"

# CONUS geographic bounds enforced by Scene (fireline/integration/scenario.py)
CONUS_LON_BOUNDS = (-135.0, -55.0)
CONUS_LAT_BOUNDS = (17.0, 55.0)

INCIDENT_ID_RE = re.compile(r"^[A-Z]{2}\d+(2019|2023)\d{4}$")
FORECAST_ID_RE = re.compile(r"^rf-[0-9a-f]{12,32}$")
HANDOVER_ID_RE = re.compile(r"^ho-[0-9a-f]{12,32}$")


class HoldoutAccessError(PermissionError):
    """Raised whenever an identifier or path attempts to reference locked 2024 data."""


class InvalidIdentifierError(ValueError):
    """Raised for malformed or unsafe incident/forecast/handover identifiers."""


def validate_incident_id(incident_id: str) -> int:
    """Validate an incident ID against the 2019/2023 allowlist and return its year."""
    if not isinstance(incident_id, str) or not incident_id:
        raise InvalidIdentifierError("Incident identifier must be a non-empty string.")
    lower = incident_id.lower()
    if "2024" in incident_id or "holdout" in lower or "blind" in lower:
        raise HoldoutAccessError("Access to the locked 2024 holdout is prohibited.")
    if any(tok in incident_id for tok in ("/", "\\", "..", "\x00")):
        raise InvalidIdentifierError("Invalid path characters in incident identifier.")
    match = INCIDENT_ID_RE.fullmatch(incident_id)
    if match is None:
        raise InvalidIdentifierError(
            "Incident identifier must match PyroStack 2019/2023 format (e.g., AR3584609352320190422)."
        )
    year = int(match.group(1))
    if year not in ALLOWED_YEARS:
        raise HoldoutAccessError(f"Dataset year {year} is not allowlisted.")
    return year


def resolve_allowed_incident_dir(repo_root: Path, incident_id: str) -> tuple[Path, int]:
    """Resolve an incident ID strictly inside an allowlisted 2019 or 2023 cubes directory."""
    year = validate_incident_id(incident_id)
    base = (repo_root / ALLOWED_DATASET_SUBPATHS[year]).resolve()
    candidate = (base / incident_id).resolve()
    if not candidate.is_relative_to(base) or candidate.parent != base:
        raise InvalidIdentifierError("Incident path escaped the allowlisted dataset directory.")
    return candidate, year


def validate_forecast_id(forecast_id: str) -> str:
    if not isinstance(forecast_id, str) or not FORECAST_ID_RE.fullmatch(forecast_id):
        raise InvalidIdentifierError("Malformed forecast identifier.")
    return forecast_id


def validate_handover_id(handover_id: str) -> str:
    if not isinstance(handover_id, str) or not HANDOVER_ID_RE.fullmatch(handover_id):
        raise InvalidIdentifierError("Malformed handover identifier.")
    return handover_id


def assert_not_holdout_year(year: int) -> None:
    if int(year) not in ALLOWED_YEARS:
        raise HoldoutAccessError(f"Year {year} is blocked; only {ALLOWED_YEARS} are allowed.")
