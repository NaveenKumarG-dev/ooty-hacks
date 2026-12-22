"""PREVENT: susceptibility, exposure-aware modeling, and offline inference (Phase 6.1)."""

from fireline.prevent.features import (
    ALL_FEATURES,
    CORE_FEATURES,
    EXTENDED_FEATURES,
    FEATURE_GROUPS_CORE,
    FEATURE_GROUPS_EXTENDED,
    FORBIDDEN_LEAKAGE_FEATURES,
    compute_core_features,
    magnus_rh_and_vpd,
)
from fireline.prevent.model import LearnedPreventModel, LearnedSusceptibility, select_prevent_model

__all__ = [
    "ALL_FEATURES",
    "CORE_FEATURES",
    "EXTENDED_FEATURES",
    "FEATURE_GROUPS_CORE",
    "FEATURE_GROUPS_EXTENDED",
    "FORBIDDEN_LEAKAGE_FEATURES",
    "LearnedPreventModel",
    "LearnedSusceptibility",
    "compute_core_features",
    "magnus_rh_and_vpd",
    "select_prevent_model",
]
