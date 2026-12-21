"""Reference Backend Adapter connecting FastAPI to existing FIRELINE AI modules.

Does NOT modify any existing AI code. Copy into `backend/app/adapters/`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from integration.schemas.python import models as M
from integration.schemas.python import geo as G


class FirelineAIAdapter:
    """Thin service wrapper around Predictor, environmental_vulnerability, and WildfireSimEnv."""

    def __init__(self, models_dir: Path = Path("artifacts/models/phase3_v1")) -> None:
        self.models_dir = Path(models_dir)
        self._predictor: Any = None

    def load_models(self) -> None:
        """Load frozen Phase 3 checkpoints once during FastAPI lifespan startup."""
        import torch
        from fireline.predictive.forecast import Predictor

        torch.set_num_threads(2)
        self._predictor = Predictor(self.models_dir)

    def run_react_standard(
        self, sample_npz_path: Path, issue_time_utc: str, hours: int = 48
    ) -> dict[str, Any]:
        """Run offline REACT inference on a standard canonical NPZ sample."""
        if self._predictor is None:
            raise RuntimeError("Call load_models() at startup before inference.")
        if "2024" in sample_npz_path.name:
            raise PermissionError("2024 chronological holdout is locked.")

        from fireline.data.adapters.base import CanonicalSample
        from fireline.data.preprocess import load_canonical_sample_npz
        from fireline.data.schema import CanonicalSampleMetadata
        from fireline.predictive.forecast import from_canonical

        data = load_canonical_sample_npz(sample_npz_path)
        meta = CanonicalSampleMetadata.model_validate(data["metadata"])
        sample = CanonicalSample(metadata=meta, **data["arrays"])
        sc, wx, frp = from_canonical(sample, issue_time_utc)
        pred = self._predictor.predict(sc, wx, frp=frp, hours=hours)
        return {
            "hours": list(pred.hours),
            "growth_probability": [float(v) for v in pred.growth_probability],
            "new_burn_probability": [G.array_to_json_grid(p, decimals=4) for p in pred.new_burn_probability],
            "new_burn_mask": [G.array_to_json_grid(m, as_bool=True) for m in pred.new_burn_mask],
            "cumulative_mask": [G.array_to_json_grid(m, as_bool=True) for m in pred.cumulative_mask],
            "uncertainty_entropy_bits": [G.array_to_json_grid(u, decimals=4) for u in pred.uncertainty],
            "model_id": pred.model,
            "weather_mode": pred.weather_mode,
        }

    @staticmethod
    def run_prevent(
        fuel_model_40: np.ndarray,
        slope_deg: np.ndarray,
        dead_fm_1h_pct: np.ndarray,
        wind_speed_ms: np.ndarray,
        temperature_c: np.ndarray,
        precipitation_24h_mm: np.ndarray,
        valid_mask: np.ndarray | None = None,
    ) -> dict[str, Any]:
        """Run deterministic within-grid relative susceptibility (ignition_probability=None)."""
        from fireline.predictive.prevent import environmental_vulnerability

        vuln = environmental_vulnerability(
            fuel_model_40=fuel_model_40,
            slope_deg=slope_deg,
            dead_fm_1h_pct=dead_fm_1h_pct,
            wind_speed_ms=wind_speed_ms,
            temperature_c=temperature_c,
            precipitation_24h_mm=precipitation_24h_mm,
            valid_mask=valid_mask,
        )
        return {
            "model": vuln.model,
            "relative_percentile": G.array_to_json_grid(vuln.relative_percentile, decimals=2),
            "valid_mask": G.array_to_json_grid(vuln.valid, as_bool=True),
            "sensitivity_points": G.array_to_json_grid(vuln.sensitivity_points, decimals=2),
            "ignition_probability": None,  # Scientific invariant
        }
