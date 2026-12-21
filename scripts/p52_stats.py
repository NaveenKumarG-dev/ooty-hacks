"""Uncertainty at the incident and spatial component levels. Matched deterministic simulation diagnostics."""

import numpy as np, pandas as pd
from scripts.p51_stats import CONTROL, METRICS
from scripts.p52_score import means, paired
from scripts.p52_data import OUT

KEYS = CONTROL + ["budget_used", "aborts", "fallbacks", "withdrawal_used"]


def cluster_interval(frame, model, ref, key):
    diff = frame.pivot(index=["cluster", "event_id", "tile", "h"], columns="model", values=key)
    inc = (diff[model] - diff[ref]).dropna().groupby(level=[0, 1]).mean()
    v = inc.groupby(level=0).agg(["sum", "size"]).to_numpy()
    if not len(v):
        return dict(n=0, groups=0, delta=np.nan, lo=np.nan, hi=np.nan)
    s = v[np.random.default_rng(2026).integers(len(v), size=(5000, len(v)))].sum(1)
    return dict(
        n=len(inc),
        groups=len(v),
        delta=inc.mean(),
        lo=np.quantile(s[:, 0] / s[:, 1], 0.025),
        hi=np.quantile(s[:, 0] / s[:, 1], 0.975),
    )


def control():
    d = pd.concat([pd.read_csv(OUT / (f + ".csv")) for f in ["control", "stress"]])
    d.event_id = d.event_id.fillna(d.tile)
    d = d.merge(
        pd.read_csv(OUT / "geography.csv")[["tile", "cluster"]],
        how="left",
        on="tile",
        validate="many_to_one",
    )
    frames = []
    for (panel, h), g in d.groupby(["panel", "h"]):
        frames.append((panel, h, g))
    for h, g in d[d.panel.isin(["legacy", "reserve"])].groupby("h"):
        frames.append(("combined", h, g))
    stats = []
    contrasts = []
    effects = []
    for panel, h, frame in frames:
        stats.append(means(frame, KEYS).assign(panel=panel, h=h))
        contrasts.append(paired(frame, KEYS, ["both"]).assign(panel=panel, h=h))
        if panel != "fixture":
            for k in KEYS:
                a = frame.pivot(index="tile", columns="model", values=k)
                delta = a.portfolio - a.both
                effects.append(
                    dict(
                        panel=panel,
                        h=h,
                        metric=k,
                        plus=(delta > 1e-8).sum(),
                        minus=(delta < -1e-8).sum(),
                        **cluster_interval(frame, "portfolio", "both", k),
                    )
                )
    pd.concat(stats).to_csv(OUT / "control_scores.csv", index=False)
    pd.concat(contrasts).to_csv(OUT / "control_pairs.csv", index=False)
    pd.DataFrame(effects).to_csv(OUT / "control_cluster.csv", index=False)


def react():
    d = pd.concat([pd.read_csv("reports/phase_5_1/initial.csv"), pd.read_csv(OUT / "progression.csv")])
    geo = pd.read_csv(OUT / "geography.csv")
    d = d.merge(geo, on=["tile", "event_id"], validate="many_to_one")
    rows = []
    for panel, a in [("all", d), ("buffer", d[d.nearest_m >= 10000])]:
        for name in ["native_rank", "context_rank", "augment_rank"]:
            for k in METRICS:
                rows.append(dict(panel=panel, model=name, metric=k, **cluster_interval(a, name, "v1", k)))
    pd.DataFrame(rows).to_csv(OUT / "spatial_pairs.csv", index=False)


if __name__ == "__main__":
    control()
    react()
