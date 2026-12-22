"""Offline, versioned integration with no server or global runtime."""

from .contracts import IntegrationError, Settings
from .pipeline import Pipeline

__all__ = ["Pipeline", "IntegrationError", "Settings"]
