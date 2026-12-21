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


def test_physics_baselines():
    root = Path("reports/phase_5")
    frozen = pd.read_csv(root / "physics_scores.csv").query("fit=='frozen'").set_index("engine")
    v1 = pd.read_csv("reports/phase_3/scores.csv").query("cohort=='wildfire_only'").set_index("model")
    for name in ["aniso", "iso", "grouped"]:
        for k in ["iou", "growth", "direction", "false_growth"]:
            assert frozen.loc[name, k] == pytest.approx(v1.loc["roth" if name == "grouped" else name, k])


def test_arms_and_censoring():
    from fireline.refinement.control import edge_audit
    from fireline.contain import build

    env = build("breach", None).start("aniso", "none").env
    # Diagonal to an open cell touching a permanent barrier
    env.cell_progress[7, 31, 32] = 0.25
    assert edge_audit(env) == (1, 1)
    d = pd.concat([pd.read_csv("reports/phase_5/control" + s + ".csv") for s in ("", "_extra")])
    panel = d.query("source=='held' and h==12")
    assert panel.case.nunique() == 31 and panel.groupby("case").arm.nunique().eq(8).all()
    assert not d.duplicated(["case", "h", "arm"]).any()
    assert not ((d.contained == 1) & (d.escape == 1)).any()
    assert d.loc[d.contained == 0, "contain_min"].isna().all()


def test_issue_aware_and_monotone():
    from fireline.refinement.spatial import predictor
    from test_react_physics import _make_uniform_scenario, _make_uniform_weather
    import torch

    torch.set_num_threads(2)
    if not Path("artifacts/models/phase5_v2/spatial.json").exists():
        pytest.skip("Install Phase 5 archive")
    m = predictor("phase5_v2")
    sc, w = _make_uniform_scenario(), _make_uniform_weather()
    t = pd.Timestamp("2020-01-01T00:00Z")
    data = {v: w for v in pd.date_range(t, periods=24, freq="h")}
    with pytest.raises(ValueError):
        m.predict(sc, w, hours=12, forecast=data, as_of=t, issued=t + pd.Timedelta("1h"))
    a = m.predict(sc, w, hours=24, forecast=data, as_of=t, issued=t)
    b = m.predict(sc, w, hours=12)
    np.testing.assert_allclose(a.new_burn_probability[0], b.new_burn_probability[0], atol=1e-5)
    assert (np.diff(a.new_burn_probability, axis=0) >= 0).all()
    assert np.isfinite(a.uncertainty).all()
    assert a.cumulative_mask[:, sc.initial_fire_mask].all()
