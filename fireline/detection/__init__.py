"""Sentinel-2 active wildfire detection package."""

from .manifest import (
    DEFAULT_MANIFEST_ID,
    DetectionManifest,
    load_manifest,
    resolve_verified_artifacts,
    sha256_file,
)
from .model import SegFormerWildfire
from .predictor import (
    ActiveFireDetector,
    DetectedFireRegion,
    DetectionOutput,
    DetectionStatus,
)

__all__ = [
    "ActiveFireDetector",
    "DEFAULT_MANIFEST_ID",
    "DetectedFireRegion",
    "DetectionManifest",
    "DetectionOutput",
    "DetectionStatus",
    "DetectionManifest",
    "SegFormerWildfire",
    "load_manifest",
    "resolve_verified_artifacts",
    "sha256_file",
]
