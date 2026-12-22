"""Generalized partial-observability wildfire reconstruction and synthetic corruption framework.

Developed strictly on independent authorized PyroStack (2019/2023) data and synthetic
corruptions — zero training, tuning, or parameter copying from THE BLACKOUT bundle.
"""

from .corruption import CorruptionConfig, corrupt_trajectory
from .packet_store import AvailableSnapshot, GenericCausalPacketStore
from .weather_recon import GenericWeatherEstimate, GenericWeatherTimeline, reconstruct_vector_weather

__all__ = [
    "CorruptionConfig",
    "corrupt_trajectory",
    "AvailableSnapshot",
    "GenericCausalPacketStore",
    "GenericWeatherEstimate",
    "GenericWeatherTimeline",
    "reconstruct_vector_weather",
]
