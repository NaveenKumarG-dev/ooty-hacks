"""Offline prediction for one canonical NPZ with a JSON metadata sidecar."""

import argparse
from dataclasses import asdict
from pathlib import Path
import numpy as np
from fireline.data.adapters.base import CanonicalSample
from fireline.data.schema import CanonicalSampleMetadata
from fireline.data.preprocess import load_canonical_sample_npz
from fireline.predictive.forecast import Predictor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--issue", required=True)
    parser.add_argument("--hours", type=int, default=48)
    parser.add_argument("--models", type=Path, default=Path("artifacts/models/phase3_v1"))
    args = parser.parse_args()
    data = load_canonical_sample_npz(args.sample)
    sample = CanonicalSample(
        metadata=CanonicalSampleMetadata.model_validate(data["metadata"]), **data["arrays"]
    )
    import torch

    torch.set_num_threads(2)
    predictor = Predictor(args.models)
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
