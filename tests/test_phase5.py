import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scripts.p5_ignition import calibrate
from scripts.predict_phase3 import load_input
from fireline.predictive.forecast import Predictor


def test_no_reversed_calibration():
    a, b = calibrate(np.arange(10), np.array([1] * 5 + [0] * 5))
    assert a > 0 and np.isfinite(b)


def test_calendar():
    d = pd.read_csv("reports/phase_5/odf_manifest.csv")

    def sites(k):
        return set(d[d.split == k].site)

    assert sites("train") == sites("cal") == sites("temporal")
    assert sites("geographic").isdisjoint(sites("train"))
    assert d.days.sum() == 51130


def test_expansion_boundaries():
    d = pd.read_csv("reports/phase_5/expanded.csv")
    assert d.event_id.nunique() == 71 and d.samples.sum() == 234
    assert (d.year == 2014).all() and (d.split == "train").all()
    assert set(d.event_id).isdisjoint(pd.read_csv("reports/phase_3/samples.csv").event_id)


def test_format_parity(tmp_path):
    import torch

    torch.set_num_threads(2)
    p = Path("artifacts/processed/compact_conus/historical/pyrostack_CA3433711905320191031_g64x64_100m.npz")
    if not p.exists():
        pytest.skip("Local development example required")
    compact = load_input(p)
    q = tmp_path / "standard.npz"
    np.savez(
        q,
        **{
            k: getattr(compact, k)
            for k in (
                "weather_data",
                "weather_valid_mask",
                "fire_data",
                "fire_valid_mask",
                "static_data",
                "static_valid_mask",
            )
        },
    )
    q.with_suffix(".json").write_text(compact.metadata.model_dump_json())
    standard = load_input(q)
    engine = Predictor("artifacts/models/phase3_v1")
    a, b = [engine.predict_canonical(s, s.metadata.fire_timestamps_utc[0], 12) for s in (compact, standard)]
    for k in vars(a):
        np.testing.assert_equal(getattr(a, k), getattr(b, k))
