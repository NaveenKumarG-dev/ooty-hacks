"""Read-only Phase 5.1 checkpoint verification. Run from the repository root."""

import json, hashlib, zipfile
from pathlib import Path
import pandas as pd, numpy as np, torch
from fireline.refinement import ignition
from fireline.refinement.spatial import Refined
from scripts import p5_train as t, p5_control as c
from sklearn.metrics import average_precision_score

R = Path("reports/phase_5")


def table(name):
    return pd.read_csv(R / (name + ".csv"))


def ci(x):
    return np.r_[
        np.mean(x),
        np.quantile(
            np.random.default_rng(2026).choice(np.array(x), (5000, len(x))).mean(1), [0.025, 0.975]
        ),
    ]


for name, phase in [("phase3_v1", 3), ("phase5_v2", 5)]:
    spec = json.loads(Path(f"reports/phase_{phase}/release.json").read_text())
    z = Path(f"releases/{name}.zip")
    assert hashlib.sha256(z.read_bytes()).hexdigest() == spec["sha256"]
    with zipfile.ZipFile(z) as f:
        assert len(f.namelist()) == len(spec["files"])
        for k, v in spec["files"].items():
            b = f.read(name + "/" + k)
            local = (
                Path("artifacts/benchmarks/phase3_v1") / Path(k).name
                if k.startswith("folds/")
                else Path("artifacts/models") / name / k
            )
            assert hashlib.sha256(b).hexdigest() == v and local.read_bytes() == b
    print(name, len(spec["files"]), spec["sha256"])
df = table("spatial_trials")
np.testing.assert_allclose(
    df.J, 0.65 * df.growth + 0.35 * df.iou - 0.06 * df.false_growth - 0.25 * df.brier
)
model = Refined()
assert df.loc[df.J.idxmax(), "name"] == model.name
print(model.name, model.cfg["threshold"], model.cfg["power"])
for k, v in json.loads(Path("artifacts/models/phase5_v2/spatial.json").read_text())["variants"].items():
    sub = df[df.name == k]
    np.testing.assert_allclose(
        sub.loc[sub.J.idxmax(), ["threshold", "power", "J"]].astype(float),
        [v["threshold"], v["power"], v["J"]],
    )
a = table("physics_predictions")
assert set(a.year) == {2023}
d = a[a.engine == "aniso"]
m = d.groupby(["event_id", "fit"]).direction.mean().unstack()
print("available", m.agg(["mean", "count"]), "matched incidents", ci((m.expanded - m.frozen).dropna()))
q = d.pivot(index=["event_id", "tile", "h"], columns="fit", values="direction")[
    ["frozen", "expanded"]
].dropna()
n = q.groupby("event_id").mean()
print("strict pairs", len(q), len(n), n.mean(), ci(n.expanded - n.frozen))
sp = pd.concat([table("spatial_predictions"), table("hazard_predictions")])
s = sp[sp.chosen].rename(columns={"name": "model"})
b = pd.read_csv("reports/phase_3/incidents.csv").query("cohort=='wildfire_only'")
ctl = pd.concat([table("control"), table("control_extra")]).query("source=='held'")
assert len(ctl[ctl.h == 24]) == 93 and ctl[ctl.h == 24].contained.sum() == 0
for r in table("paired").itertuples():
    if r.study == "control":
        m = ctl[ctl.h == 12].pivot(index="case", columns="arm", values=r.metric)
    elif r.study == "react":
        m = pd.concat([s, b]).groupby(["event_id", "model"])[r.metric].mean().unstack()
    else:
        m = a[a.engine == r.study].groupby(["event_id", "fit"])[r.metric].mean().unstack()
    x = (m[r.model] - m[r.reference]).dropna()
    assert len(x) == r.n
    np.testing.assert_allclose(ci(x), [r.delta, r.lo, r.hi], atol=1e-9)
print(len(table("paired")), "paired summaries matched")
for split in ["temporal", "geographic"]:
    v = pd.read_csv(f"artifacts/phase5/{split}.csv")
    assert v.date.max() < "2024"
    for key in ["lightgbm", "logistic", "season", "xgboost"]:
        p = ignition.estimate(v, key)
        np.testing.assert_allclose(p, v[key], atol=1e-6)
        print(split, key, average_precision_score(v.y, p), np.mean((v.y - p) ** 2))
X, Y, V, d, native = t.load(True)
frame = pd.DataFrame([t.summaries(a) for a in X])
torch.set_num_threads(2)
for net in [model, Refined(variant="hazard")]:
    z = t.predict(net.net.to(t.device), torch.from_numpy(X).to(t.device))
    p, g = t.probabilities(X, z, frame, native, net.cfg)
    scores = t.group(t.metrics(d, native, p, net.cfg["threshold"], X[:, 0] > 0, True))
    print(net.name, len(d), d.event_id.nunique(), scores)
    ref = table("spatial_scores").query("chosen").set_index("name").loc[net.name]
    np.testing.assert_allclose(list(scores.values()), [ref[k] for k in scores], atol=1e-5)
tile = ctl.iloc[0]["case"]
for row in c.run(tile):
    ref = ctl[(ctl["case"] == tile) & (ctl.arm == row["arm"]) & (ctl.h == row["h"])].iloc[0]
    for k in [
        "pending",
        "blocked",
        "burned_km2",
        "contained",
        "violations",
        "line_m",
        "escape",
        "travel_km",
    ]:
        np.testing.assert_allclose(row[k], ref[k])
print("matched control", tile)
choices = table("physics_fit")
best = choices.loc[choices.groupby(["engine", "fit"]).J.idxmax()]
assert (
    best.set_index(["engine", "fit"]).scale.sort_index()
    == table("physics_choices").set_index(["engine", "fit"]).scale.sort_index()
).all()
spec = json.loads((ignition.ROOT / "odf.json").read_text())
assert (
    min((v["logloss"], k) for k, v in spec.items() if isinstance(v, dict) and "logloss" in v)[1]
    == spec["selected"]
)
assert (
    hashlib.sha256(Path("reports/phase_1_1/split_manifest_v2.json").read_bytes()).hexdigest()
    == "a393d4a301784145828c538fe14c5a0e3f18bc91f2f1c674466dfc4134bad085"
)
assert set(pd.read_csv("reports/phase_3/samples.csv").year) == {2019, 2023}
