"""Paired incident bootstrap, matched policy tests and study calibration diagnostics."""

from pathlib import Path
import json
import numpy as np, pandas as pd
from sklearn.metrics import precision_recall_curve, average_precision_score, roc_auc_score
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("reports/phase_5")
SRC = Path("artifacts/phase5")
keys = ["iou", "growth", "false_growth", "pixel_ap", "brier"]
pairs = []


def pair(d, a, b, k, label):
    p = d.pivot(index="id", columns="model", values=k)[[a, b]].dropna()
    x = (p[a] - p[b]).to_numpy()
    low, high = np.quantile(np.random.default_rng(2026).choice(x, (5000, len(x))).mean(1), [0.025, 0.975])
    pairs.append(
        dict(study=label, model=a, reference=b, metric=k, n=len(x), delta=x.mean(), lo=low, hi=high)
    )


def react():
    d = pd.concat([pd.read_csv(OUT / (f + "_predictions.csv")) for f in ("spatial", "hazard")])
    raw = d.groupby(["name", "power", "chosen", "threshold", "event_id"])[keys].mean().reset_index()
    summary = raw.groupby(["name", "power", "chosen", "threshold"])[keys].mean().reset_index()
    summary.to_csv(OUT / "spatial_scores.csv", index=False)
    v = d[d.chosen].copy()
    v.groupby(["name", "h", "event_id"])[keys].mean().groupby(["name", "h"]).mean().to_csv(
        OUT / "spatial_h.csv"
    )
    baseline = pd.read_csv("reports/phase_3/incidents.csv").query("cohort=='wildfire_only'")[
        ["event_id", "model", *keys]
    ]
    z = pd.concat([raw[raw.chosen].rename(columns={"name": "model"}), baseline]).rename(
        columns={"event_id": "id"}
    )
    for a, b in [
        ("expanded_bce", "current_bce"),
        ("expanded_fusion", "current_fusion"),
        ("expanded_fusion", "expanded_fixed"),
        ("expanded_fusion", "gated"),
        ("expanded_fusion", "direct_net"),
        ("hazard", "expanded_bce"),
    ]:
        for k in keys:
            pair(z, a, b, k, "react")
    val = v[v.name == "expanded_fusion"]
    q = (
        val.groupby("event_id")[keys]
        .mean()
        .join(baseline[baseline.model == "gated"].set_index("event_id")[keys], rsuffix="_v1")
    )
    q["delta"] = q.growth - q.growth_v1
    q.sort_values("delta").to_csv(OUT / "failures.csv")
    phys = pd.read_csv(OUT / "physics_predictions.csv")
    for name, g in phys.groupby("engine"):
        for k in ["iou", "growth", "direction", "false_growth"]:
            pair(
                g.groupby(["event_id", "fit"])[k]
                .mean()
                .reset_index()
                .rename(columns={"event_id": "id", "fit": "model"}),
                "expanded",
                "frozen",
                k,
                name,
            )
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    for name, g in summary.groupby("name"):
        ax.plot(g.false_growth, g.growth, color="#99b5bc", lw=1)
    for power, g in summary.groupby("power"):
        ax.scatter(
            g.false_growth,
            g.growth,
            c="#167560" if power else "#d66732",
            label="Soft gate" if power else "No gate",
            s=48,
        )
    for name, offset in [
        ("expanded_fusion", (8, -4)),
        ("expanded_hard", (6, 5)),
        ("hazard", (6, -8)),
        ("expanded_fixed", (5, -3)),
        ("expanded_focal", (6, -4)),
    ]:
        r = summary.query("name==@name and chosen").iloc[0]
        ax.annotate(name, (r.false_growth, r.growth), xytext=offset, textcoords="offset points", fontsize=8)
    ax.set(
        xlabel="False growth rate on no-growth tiles",
        ylabel="Newly burned IoU",
        title="2023 wildfires  /  178 incidents   •   paired operating points",
    )
    ax.legend()
    ax.grid(alpha=0.2)
    fig.savefig(OUT / "tradeoff.png", dpi=150)
    return summary


def control():
    d = pd.concat([pd.read_csv(OUT / ("control" + suffix + ".csv")) for suffix in ("", "_extra")])
    d["stale_only"] = (d.blocked > 0) & (d.pending == d.blocked) & (d.no_active == 1) & (d.escape == 0)
    metrics = [
        "avoided",
        "burned_km2",
        "asset_km2",
        "water_l",
        "retardant_l",
        "line_m",
        "travel_km",
        "planner_s",
    ]
    a = (
        d.groupby(["source", "h", "arm"])[metrics]
        .mean()
        .join(
            d.groupby(["source", "h", "arm"])[
                ["contained", "escape", "violations", "blocked", "stale_only"]
            ].sum()
        )
    )
    a.to_csv(OUT / "control_summary.csv")
    panel = d.query("source=='held' and h==12").rename(columns={"case": "id", "arm": "model"})
    for m, b in [
        ("prevent", "physics"),
        ("react", "physics"),
        ("react_u", "react"),
        ("both", "physics"),
        ("both_u", "both"),
        ("both_u", "physics"),
        ("guarded", "both_u"),
    ]:
        for k in ["avoided", "violations", "asset_km2", "travel_km"]:
            pair(panel, m, b, k, "control")
    return a


def ignition():
    fig, axes = plt.subplots(2, 2, figsize=(9, 7), layout="constrained")
    site = []
    for (pr, re), name in zip(axes, ["temporal", "geographic"]):
        d = pd.read_csv(SRC / (name + ".csv"))
        for key in ("season", "logistic", "lightgbm", "xgboost"):
            y = d.y.to_numpy()
            p = d[key].to_numpy()
            prec, rec, _ = precision_recall_curve(y, p)
            pr.step(rec, prec, where="post", label=key)
            rel = pd.read_csv(OUT / "odf_reliability.csv").query("split==@name and model==@key")
            re.plot(rel.score, rel.observed, "o-", ms=4, label=key)
        for town, g in d.groupby("site"):
            site.append(
                dict(
                    site=town,
                    split=name,
                    prevalence=g.y.mean(),
                    score=g.lightgbm.mean(),
                    ap=average_precision_score(g.y, g.lightgbm),
                    brier=((g.lightgbm - g.y) ** 2).mean(),
                )
            )
        pr.axhline(y.mean(), ls=":", c="grey")
        pr.set(xlabel="Recall", ylabel="Precision", title=name + " / 2020–23")
        re.plot([0, 1], [0, 1], ls=":", c="grey")
        re.set(xlabel="Mean probability", ylabel="Observed frequency", title="Reliability • 10 bins")
        pr.legend(fontsize=8)
    pd.DataFrame(site).to_csv(OUT / "odf_sites.csv", index=False)
    fig.suptitle("ODF estimated start on a circle-day  /  sparse upper bins are unstable")
    fig.savefig(OUT / "ignition.png", dpi=150)


if __name__ == "__main__":
    react()
    control()
    ignition()
    pd.DataFrame(pairs).to_csv(OUT / "paired.csv", index=False)
