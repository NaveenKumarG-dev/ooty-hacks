"""Extracted Pyro Gaurd Sentinel-2 active wildfire detection package.

Provenance:
    Extracted unmodified (weights and preprocessing semantics preserved bit-for-bit)
    from `D:\\Pyro Gaurd` (`models/react_stage1_v1_1/v1_1_exp02_skipv2_smallobj_hn`),
    originally authored by NaveenKumarG-dev on 2026-12-18.
"""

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
