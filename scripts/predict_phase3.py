"""Offline prediction for one canonical NPZ with a JSON metadata sidecar."""

import argparse
from dataclasses import asdict
from pathlib import Path
import numpy as np
from fireline.data.adapters.base import CanonicalSample
from fireline.data.schema import CanonicalSampleMetadata
from fireline.data.preprocess import load_canonical_sample_npz
from fireline.refinement.spatial import predictor as select_model


def load_input(path: Path) -> CanonicalSample:
    """Normalize standard and cropped compact samples to the same named channel order."""
    import json

    meta = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    if meta.get("storage_format", "").startswith("compact_v1"):
        from fireline.data.compact_storage import load_compact_sample

        a = load_compact_sample(path)["arrays"]
        names = a["weather_channels_resampled"]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate compact fields")
        meta["weather_channels"] = names
        arrays = {
            k: a[k]
            for k in [
                "static_data",
                "static_valid_mask",
                "fire_data",
                "fire_valid_mask",
                "valid_domain_mask",
            ]
            if k in a
        }
        arrays.update(
            weather_data=a["weather_data_resampled"], weather_valid_mask=a["weather_valid_mask_resampled"]
        )
    else:
        arrays = load_canonical_sample_npz(path)["arrays"]
    return CanonicalSample(metadata=CanonicalSampleMetadata.model_validate(meta), **arrays)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--issue", required=True)
    parser.add_argument("--hours", type=int, default=48)
    parser.add_argument("--models", type=Path)
    parser.add_argument("--version", choices=["phase3_v1", "phase5_v2"], default="phase3_v1")
    args = parser.parse_args()
    sample = load_input(args.sample)
    import torch

    torch.set_num_threads(2)
    predictor = select_model(args.version, args.models)
    pred = predictor.predict_canonical(sample, args.issue, args.hours)
    with args.output.open("xb") as f:
        np.savez_compressed(
            f,
            **asdict(pred),
            issue=args.issue,
            valid_terrain=sample.static_valid_mask[sample.metadata.static_channels.index("elevation_m")]
            & sample.static_valid_mask[sample.metadata.static_channels.index("slope_deg")],
            transform=sample.metadata.spatial.transform,
            crs=sample.metadata.spatial.crs,
        )


if __name__ == "__main__":
    main()
