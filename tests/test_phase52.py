"""Regression tests for isolated Phase 5.2 experiments."""

import numpy as np
import pandas as pd
import pytest
import torch
from fireline.research.spread import transform, inverse, rank_cut, deficit, context
from scripts.p52_data import manifest, distances, path_for
from scripts.p52_fit import projected
from fireline.predictive.inputs import project


@pytest.mark.parametrize("k", range(4))
@pytest.mark.parametrize("flip", [True, False])
def test_cartesian_symmetry(k, flip):
    x = torch.zeros((1, 29, 4, 4))
    x[:, 0, 1, 2] = 1
    x[:, 12, 1, 2] = 1
    x[:, 5, 1, 2] = -2
    y = transform(x, k, flip)
    assert torch.equal(inverse(y[:, 0], k, flip), x[:, 0])
    east, north = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
    assert y[:, 12].sum() == (-east if flip else east)
    assert y[:, 13].sum() == north
    assert y[:, 4].sum() == (-1 if flip else 1) * 2 * north
    assert y[:, 5].sum() == -2 * east
    assert x[:, 12].sum() == 1


def test_projection_and_differentiation():
    z = torch.zeros(1, 3, 3, requires_grad=True)
    seed = torch.zeros_like(z)
    seed[0, 0, 0] = 1
    w = torch.full((1, 1, 3), 1 / 3)
    p = projected(z, seed, w, w)
    q = project((0.5 * (1 - seed[0])).numpy(), w[0].numpy(), w[0].numpy())
    assert p.item() == pytest.approx(q.item())
    p.sum().backward()
    assert z.grad[0, 0, 0] == 0 and z.grad[0, 1, 1] > 0


def test_rank_against_all_subsets():
    p = np.array([0.6, 0.4, 0.4, 0.15, 0.03])

    def j(m):
        return p[m].sum() / (m.sum() + p[~m].sum())

    import itertools

    assert j(p >= rank_cut(p)) == pytest.approx(
        max(j(np.array(x)) for x in itertools.product([False, True], repeat=len(p)))
    )
    assert rank_cut(np.zeros_like(p)) == 1


def test_no_cross_fold_neighbors():
    a = manifest(True).query("h==12")
    assert a.groupby("event_id").fold.nunique().max() == 1
    fold = a.fold.to_numpy()
    assert distances(a)[fold[:, None] != fold[None, :]].min() >= 10000


def test_time_and_input_lock():
    with pytest.raises(ValueError):
        path_for("TX11020240731_0", 2024)
    with pytest.raises(ValueError):
        path_for("../20230101_0", 2023)
    t = pd.Timestamp("2019-01-01T14:00Z")
    d = pd.DataFrame([[20.0, 10.0]] * 7, index=pd.date_range(end=t, periods=7, freq="h"))
    d.columns = ["temperature_c", "dewpoint_c"]
    v = np.zeros((64, 64), bool)
    with pytest.raises(ValueError):
        context(t, 5, v, v, d.iloc[:, ::-1])
    assert deficit(20.0, 10.0) == pytest.approx(1.110, abs=0.002)
    assert context(t, 5, v, v, d).shape == (6, 64, 64)
    with pytest.raises(ValueError):
        context(t - pd.Timedelta(hours=1), 5, v, v, d)
    with pytest.raises(ValueError):
        deficit(-999, 10)


from pathlib import Path
from scripts.p52_data import OUT
from fireline.research.portfolio import allocate, choose, COSTS
from fireline.contain.scenarios import build


def test_geographic_panel():
    from scripts.p52_control import panel
    from scripts.p52_data import separation

    d = panel()
    assert d.tile.tolist() == pd.read_csv(OUT / "panel.csv").tile.tolist()[:55]
    b = d[d.panel == "reserve"]
    assert b.event_id.nunique() == 24
    assert b.merge(separation(), on="tile").nearest_m.min() >= 10000
    assert len(pd.read_csv(OUT / "geography.csv").query("nearest_m>=10000").event_id.unique()) == 146


def test_context_missing_data_fallback():
    d = pd.read_csv(OUT / "progression.csv")
    assert len(d) == 9 * 634 and d.event_id.str[-8:-4].eq("2023").all()
    p = d.query("tile in ['CA4194112400320230815_0','NJ3963507444620230531_0']")
    for rule in ["rank", "fixed", "open"]:
        left = p[p.model == "native_" + rule].drop(columns="model").reset_index(drop=True)
        right = p[p.model == "context_" + rule].drop(columns="model").reset_index(drop=True)
        assert len(left) > 0
        pd.testing.assert_frame_equal(left, right)


def test_forecast_pairing():
    from scripts.p52_score import paired

    d = pd.DataFrame(
        dict(
            model=["test", "v1", "test", "v1"],
            event_id=["a"] * 4,
            tile=["a_0"] * 4,
            h=[12, 12, 24, 24],
            direction=[22.0, 20.0, 11.0, np.nan],
        )
    )
    row = paired(d, ["direction"], ["v1"]).iloc[0]
    assert row.delta == 2 and row.n == 1


def test_portfolio_rejects_unsafe_gains():
    base = dict.fromkeys(COSTS, 10.0)
    base.update(contained=0, contain_min=None)
    win = dict(base, burned_km2=8.0)
    for field in COSTS:
        loss = dict(win, **{field: 11.0})
        assert choose({"both": {12: base, 24: base}, "wide": {12: win, 24: loss}}) == "both"
    assert choose({"both": {12: base, 24: base}, "wide": {12: win, 24: win}}) == "wide"


def test_portfolio_no_advance():
    case = build("corridor", None)
    sim = allocate(case)
    before = sim.env.state.copy()
    sim.preview(case.weather[0])
    assert sim.now == 0 and not sim.events and not sim.jobs
    np.testing.assert_array_equal(before, sim.env.state)
    assert len(sim.choices) == 1
    sim.step(case.weather[0])
    assert sim.now == 1 and len(sim.choices) == 1


def test_portfolio_original_endpoints_and_reserves():
    a = pd.read_csv(OUT / "control.csv").query("panel!='fixture'")
    for k in COSTS:
        b = a.pivot(index=["tile", "h"], columns="model", values=k)
        assert len(b) == 110
        assert (b.portfolio <= b.both + 1e-7).all()
    assert a.contained.sum() == 0 and a.contain_min.isna().all()
    assert (a.observed_min == a.h * 60).all()


def test_shift_replanning():
    d = pd.read_csv(OUT / "stress.csv").query("model=='portfolio' and h==12")
    assert len(d) == 24 and d.choice.str.contains("36-").all()


def test_calendar_cutoff_and_unseen():
    from scripts.p52_calendar import fit
    from fireline.research.calendar import probability

    t = pd.date_range("2019-12-01", periods=33)
    d = pd.DataFrame(
        dict(
            date=t,
            last_weather=t - pd.Timedelta(days=2),
            site=np.where(t.day % 2, "medford", "pendleton"),
            y=(t.day % 3 == 0).astype(int),
            sin=np.sin(t.day),
            cos=np.cos(t.day),
            weekend=t.weekday > 4,
            T2M_MAX=22.0,
            RH2M=70.0,
            WS10M=2.0,
            PRECTOTCORR=0.0,
            heat7=22.0,
            rh7=70.0,
            rain7=0.0,
            rain30=2.0,
        )
    )
    with pytest.raises(ValueError):
        fit(d, True, True)
    section = d[(d.date.dt.year == 2019) & d.site.isin(["medford", "pendleton"])]
    cfg = fit(section, True, True)
    assert cfg["sites"] == ["medford", "pendleton"]
    # A change to outcome labels must never change the prediction.
    np.testing.assert_array_equal(probability(section, cfg), probability(section.assign(y=1), cfg))


def test_calendar_known_study_effect():
    d = pd.read_csv(OUT / "occurrence_pairs.csv")
    result = d.query("group=='all' and model=='site_weather' and ref=='adapted'").iloc[0]
    assert result.hi < 0
    assert d.query("group=='all' and model=='leave_one'").iloc[0].lo > 0


def test_cluster_case_weighting():
    from scripts.p52_stats import cluster_interval

    d = pd.DataFrame(dict(cluster=[0, 0, 1], event_id=list("abc"), tile=list("abc"), h=12))
    x = pd.concat([d.assign(model="a", q=[1, 1, 4]), d.assign(model="b", q=0)])
    r = cluster_interval(x, "a", "b", "q")
    assert (r["n"], r["groups"], r["delta"], r["lo"], r["hi"]) == (3, 2, 2, 1, 4)


@pytest.mark.parametrize("field", ["withdrawal_used", "budget_used"])
def test_dispatch_budget_veto(field):
    base = dict.fromkeys(COSTS, 10.0)
    base.update(contained=0, contain_min=None, withdrawal_used=0, budget_used=9)
    win = dict(base, burned_km2=8.0)
    loss = {**win, field: base[field] + 1}
    options = {"both": {12: base, 24: base}, "wide": {12: win, 24: loss}}
    assert choose(options) == "wide"
    assert choose(options, reserve=True) == "both"


def test_budget_confirmation_geography_and_endpoints():
    from scripts.p52_constraints import panels, separation

    p = panels()
    assert p.tile.tolist() == pd.read_csv(OUT / "constraints_panel.csv").tile.tolist()
    assert p.event_id.nunique() == len(p) == 79
    assert p.tail(24).merge(separation(), on="tile").nearest_m.min() >= 10000
    g = distances(manifest(False).query("h==12").set_index("tile").loc[p.tile])
    np.fill_diagonal(g, np.inf)
    assert g[-24:].min() >= 10000
    a = pd.read_csv(OUT / "constrained.csv").query("panel!='update'")
    for k in (*COSTS, "withdrawal_used", "budget_used"):
        d = a.pivot(index=["tile", "h"], columns="model", values=k)
        assert len(d) == 158 and (d.constrained <= d.both + 1e-7).all()
    s = a.query("model=='constrained' and h==12")
    assert s.contained.sum() == 1 and s.contain_min.dropna().item() == 330
    assert (s.observed_min == 720).sum() == 78


from scripts.p52_release import SPEC, BASE, ARCHIVE, EX, read, digest, verify


@pytest.fixture()
def bundle(tmp_path):
    import zipfile

    meta = read(OUT / "release.json")
    assert digest(ARCHIVE.read_bytes()) == meta["sha256"]
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert digest(archive.read(SPEC)) == meta["manifest_sha256"]
        names = set(read(OUT / SPEC)["files"]) | {SPEC}
        assert len(archive.namelist()) == len(names) and set(archive.namelist()) == names
        archive.extractall(tmp_path)
    assert verify(tmp_path, read(tmp_path / SPEC))
    return tmp_path


def test_verified_bundle_and_defaults(bundle):
    spec = read(bundle / SPEC)
    old = read(BASE / SPEC)
    assert spec == read(OUT / SPEC)
    assert spec["locked_test_authorized"] is False
    assert old["files"].items() <= spec["files"].items()
    for k in ["defaults", "split_sha256", "physics", "input"]:
        assert old[k] == spec[k]
    for name, sha in read(OUT / "training.json")["freeze"].items():
        assert spec["files"]["phase52_v4/" + name] == sha
    (bundle / "phase52_v4/native.pt").write_bytes(b"changed")
    with pytest.raises(ValueError, match="integrity"):
        verify(bundle, spec)


@pytest.mark.parametrize("name", ["react", "native_rank", "contain"])
def test_examples_match_contract(name):
    import jsonschema

    contract = "contain" if name == "contain" else "react"
    obj = read(EX / (name + ".json"))
    jsonschema.validate(obj, read("tests/contracts/" + contract + "_v1.json"))
    if contract == "react":
        assert obj["model_version"] == ("phase3_v1" if name == "react" else "phase52_v4")
        active = np.zeros((64, 64), bool)
        for h in obj["horizons"]:
            assert h["growth_gate_open"] == (h["growth_probability"] >= h["growth_gate_threshold"])
            if h["growth_gate_open"]:
                active |= np.array(h["new_burn_probability"]) >= h["spatial_probability_threshold"]
            np.testing.assert_array_equal(active, h["new_burn_mask"])


def test_calendar_archive_and_dates(bundle):
    from fireline.research.calendar import record

    w = pd.DataFrame(
        dict(T2M_MAX=24.0, RH2M=53.0, WS10M=3.0, PRECTOTCORR=0.0),
        index=pd.date_range(end="2021-07-01", periods=30),
    )
    a = record("roseburg", "2021-07-03", w, bundle)
    assert a["ignition_probability"] is None and 0 < a["recorded_start_probability"] < 1
    for site, day in [("foreign", "2021-07-03"), ("roseburg", "2021-07-02")]:
        with pytest.raises(ValueError):
            record(site, day, w, bundle)
    with pytest.raises(ValueError):
        record("roseburg", "2021-07-03", w.assign(WS10M=-999), bundle)


def test_offline_context_fallback_and_prefix(bundle):
    from fireline.research.offline import forecast
    from fireline.selection.offline import load_model

    case = build("assets", load_model(root=bundle))
    sc = case.scenario
    template = read(EX / "react.json")
    template["initial_fire_mask"] = sc.initial_fire_mask.tolist()
    x = (template, sc, case.weather[0], np.zeros((64, 64), np.float32))
    a = forecast(*x, root=bundle, name="context")
    assert a["model_id"] == "native_rank" and "Missing" in a["notes"][-1]
    template["horizons"] = template["horizons"][:1]
    b = forecast(*x, root=bundle)
    np.testing.assert_allclose(
        a["horizons"][0]["new_burn_probability"], b["horizons"][0]["new_burn_probability"], atol=1e-6
    )
    template["initial_fire_mask"] = np.zeros((64, 64), bool).tolist()
    with pytest.raises(ValueError, match="footprint"):
        forecast(*x, root=bundle)
