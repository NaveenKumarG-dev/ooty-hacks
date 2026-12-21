"""Dataset adapters separating source formats from the canonical schema."""

from fireline.data.adapters.base import AdapterConfig, BaseDatasetAdapter, CanonicalSample
from fireline.data.adapters.generic import GenericGeoAdapter
from fireline.data.adapters.pyrostack import PyroStackAdapter

__all__ = [
    "AdapterConfig",
    "BaseDatasetAdapter",
    "CanonicalSample",
    "GenericGeoAdapter",
    "PyroStackAdapter",
]
