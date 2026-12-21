"""Reconcile validation artifacts, compute matched differences and render audit figures."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

OUT = Path("reports/phase_2_1")
CACHE = Path("artifacts/benchmarks/phase21")
FIELDS = [
    "iou",
    "new_burn_iou",
    "dice",
    "precision",
    "recall",
    "new_burn_dice",
    "area_mae_km2",
    "area_bias_km2",
    "chamfer_m",
    "hausdorff_p95_m",
    "direction_err_deg",
    "first_iou",
    "first_growth",
    "iou_300m",
    "rollout_ms",
    "ms_step",
    "boundary",
    "still_iou",
    "still_mae",
    "false_growth",
    "growth_precision",
    "growth_recall",
]
PAIRS = [
    ("hourly_canopy_waf", "original_canopy_waf"),
    ("same_input", "hourly_canopy_waf"),
    ("fixed", "same_input"),
    ("grouped", "fixed"),
    ("grouped", "uniform"),
    ("grouped", "hourly_canopy_waf"),
    ("grouped", "original_canopy_waf"),
    ("grouped", "iso"),
    ("grouped", "aniso"),
    ("grouped", "original_isotropic_ca"),
    ("aniso", "original_anisotropic_ca"),
    ("aniso", "original_isotropic_ca"),
    ("iso_fixed", "original_isotropic_ca"),
    ("iso", "iso_fixed"),
    ("aniso", "iso"),
    ("grouped", "grid_wind"),
    ("grouped", "no_wind"),
    ("grouped", "no_slope"),
    ("grouped", "no_canopy"),
    ("grouped", "limit"),
    ("aniso", "hourly_anisotropic_ca"),
    ("aniso", "hourly_canopy_waf"),
    ("uniform", "hourly_canopy_waf"),
]


def reconcile(old):
    ref = pd.read_csv("reports/phase_2/wildfire_val_incident_metrics.csv")
    ref["model"] = "original_" + ref.model
    merged = ref.merge(old, on=["model", "event_id"], validate="one_to_one")
    assert len(merged) == 890
    err = {}
    for key in FIELDS[:11] + ["iou_300m"]:
        if key not in ref:
            continue
        x, y = merged[key + "_x"], merged[key + "_y"]
        assert x.isna().equals(y.isna())
        err[key] = (x - y).abs().max()
    print("Max absolute replay errors", err)
    (OUT / "reproduction.json").write_text(json.dumps(err, indent=2))


def summarize(d, keys):
    a = d.groupby(keys)
    out = a[FIELDS].mean()
    out["n"] = a.size()
    for k in ("new_burn_iou", "direction_err_deg", "still_iou", "chamfer_m"):
        out["n_" + k] = a[k].count()
    out["J"] = (out.iou + out.new_burn_iou) / 2
    return out


def pairs(data):
    records = []
    for cohort, df in data.groupby("cohort"):
        models = {name: d.set_index("event_id").sort_index() for name, d in df.groupby("model")}
        for a, b in PAIRS:
            if a not in models or b not in models:
                continue
            x, y = models[a], models[b]
            assert x.index.equals(y.index)
            for key in FIELDS:
                delta = (x[key].astype(float) - y[key].astype(float)).dropna()
                n = len(delta)
                if not n:
                    continue
                i = np.random.default_rng(2026).integers(n, size=(5000, n))
                lo, hi = np.quantile(delta.to_numpy()[i].mean(1), [0.025, 0.975])
                records.append(
                    dict(
                        cohort=cohort,
                        a=a,
                        b=b,
                        metric=key,
                        n=n,
                        first=x.loc[delta.index, key].mean(),
                        second=y.loc[delta.index, key].mean(),
                        diff=delta.mean(),
                        lo=lo,
                        hi=hi,
                    )
                )
    pd.DataFrame(records).to_csv(OUT / "paired.csv", index=False)


def charts(d, stats):
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.axisbelow": True,
            "figure.dpi": 150,
        }
    )
    labels = [
        "original_canopy_waf",
        "hourly_canopy_waf",
        "same_input",
        "fixed",
        "uniform",
        "grouped",
        "iso",
        "aniso",
        "persistence",
    ]
    names = [
        "Phase 2 canopy",
        "Hourly fix only",
        "+ solver and physics",
        "+ true north correction",
        "Uniform calibration",
        "Grouped calibration",
        "Isotropic CA",
        "Anisotropic CA",
        "Persistence",
    ]
    colors = ["#7c8896"] * 4 + ["#50899a", "#006a66", "#cb7430", "#854810", "#474967"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.5), sharey=True, layout="constrained")
    for ax, field, title in zip(
        axes, ["iou", "new_burn_iou", "area_mae_km2"], ["Final IoU", "Growth IoU", "Area MAE (km²)"]
    ):
        vals = stats.loc[labels, field]
        bars = ax.barh(names, vals, color=colors, height=0.65)
        ax.bar_label(bars, fmt="%.3f" if field != "area_mae_km2" else "%.2f", padding=4)
        ax.set_xlim(0, vals.max() * 1.25)
        ax.grid(axis="x", alpha=0.2)
        ax.set_title(title, loc="left", weight="bold")
    axes[0].invert_yaxis()
    fig.suptitle("2023 wildfires   /   178 final observations, 147 with growth", weight="bold")
    fig.savefig(OUT / "comparison.png")
    plt.close(fig)
    grid = pd.read_csv(OUT / "grid_bias.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    axes[0].scatter(np.degrees(grid.angle), grid.delay_pct, s=4, color="#136c70")
    axes[0].set(
        xlabel="Azimuth from +x (degrees)",
        ylabel="Arrival delay (%)",
        title="Isotropic error against Euclidean travel",
    )
    groups = ["GR", "GS", "SH", "TU", "TL", "SB"]
    sample = d[d.model == "grouped"]
    counts = sample.groupby("group").size()
    for j, (model, col) in enumerate(
        [("hourly_canopy_waf", "#7c8896"), ("uniform", "#ca722e"), ("grouped", "#006a66")]
    ):
        g = d[d.model == model].groupby("group").area_bias_km2.mean()
        axes[1].bar(
            np.arange(len(groups)) + (j - 1) * 0.25, g.reindex(groups), 0.24, color=col, label=model
        )
    axes[1].set_xticks(range(len(groups)), [f"{g}\nn={counts.get(g,0)}" for g in groups])
    axes[1].axhline(0, color="k", lw=0.6)
    axes[1].legend(fontsize=8)
    axes[1].set(title="Bias by dominant initial burnable fuel", ylabel="Predicted − observed area (km²)")
    fig.savefig(OUT / "diagnostics.png")
    plt.close(fig)
    examples = [
        "NE4198909911020230411",
        "AZ3364211155220230604",
        "recentered",
        sample[sample.has_observed_growth].sort_values("new_burn_iou").event_id.iloc[-1],
    ]
    fig, axes = plt.subplots(len(examples), 4, figsize=(9, 9.8), layout="constrained")
    for axs, event in zip(axes, examples):
        with np.load(CACHE / (event + ".npz")) as m:
            for ax, name in zip(axs, ["target", "iso", "aniso", "grouped"]):
                mask = m["target"].astype(int) + 2 * m[name].astype(int)
                mask[m["initial"]] = 4
                ax.imshow(
                    mask,
                    vmin=0,
                    vmax=4,
                    cmap=ListedColormap(["#faf7ef", "#d87927", "#4061a2", "#087668", "#1c2536"]),
                    interpolation="nearest",
                )
                ax.set_xticks([])
                ax.set_yticks([])
                ax.set_title(
                    name if name != "target" else ("CA • new window" if event == "recentered" else event),
                    fontsize=8,
                )
    fig.suptitle(
        "Initial in navy    /    Missed in orange    /    Excess in blue    /    Overlap in green",
        weight="bold",
    )
    fig.savefig(OUT / "footprints.png")
    plt.close(fig)


if __name__ == "__main__":
    old = pd.read_csv(OUT / "replay.csv")
    new = pd.read_csv(OUT / "validation.csv")
    reconcile(old)
    meta = new[new.model == "iso"][["event_id", "region", "group", "initial", "clipped", "wind_ms", "year"]]
    d = pd.concat([old.merge(meta, on="event_id", validate="many_to_one"), new], ignore_index=True)
    assert set(d.year) == {2023} and not d.duplicated(["model", "event_id"]).any()
    assert (
        d.groupby("event_id")[["obs_area_km2", "horizon_hours", "has_observed_growth", "n_sim_steps"]]
        .nunique()
        .max()
        .max()
        == 1
    )
    d["ms_step"] = d.rollout_ms / d.n_sim_steps
    d["still_iou"] = d.iou.where(~d.has_observed_growth)
    d["still_mae"] = d.area_mae_km2.where(~d.has_observed_growth)
    d["false_growth"] = (
        ((d.pred_area_km2 - d.initial * 0.01) > 1e-8).astype(float).where(~d.has_observed_growth)
    )
    # Count growth precision and recall from actual masks on revised runs.
    for eid, group in new.groupby("event_id"):
        with np.load(CACHE / (eid + ".npz")) as m:
            v = m["valid"] & ~m["initial"]
            obs = v & m["target"]
            if not obs.any():
                continue
            for model in group.model:
                pred = m[model] & v
                tp = (pred & obs).sum()
                d.loc[(d.model == model) & (d.event_id == eid), ["growth_precision", "growth_recall"]] = [
                    tp / max(1, pred.sum()),
                    tp / obs.sum(),
                ]
    stats = summarize(d, ["cohort", "model"])
    stats.to_csv(OUT / "summary.csv")
    pairs(d)
    common = d[
        d.model.isin(
            [
                "original_isotropic_ca",
                "original_canopy_waf",
                "hourly_canopy_waf",
                "iso",
                "aniso",
                "uniform",
                "grouped",
            ]
        )
        & (d.cohort == "wildfire_only")
    ]
    common = common.pivot(index="event_id", columns="model", values="direction_err_deg").dropna()
    common.to_csv(OUT / "common_direction.csv")
    print("Common direction", len(common), common.mean())

    wf = d[d.cohort == "wildfire_only"].copy()
    for field in ("wind_ms", "obs_area_km2"):
        wf[field + "_bin"] = pd.qcut(wf[field], 3, labels=["low", "middle", "high"])
    for k in ("group", "region", "clipped", "wind_ms_bin", "obs_area_km2_bin", "horizon_hours"):
        summarize(wf, ["model", k]).to_csv(OUT / f"by_{k}.csv")
    charts(wf, stats.loc["wildfire_only"])
    print(
        stats.loc["wildfire_only"][
            ["iou", "new_burn_iou", "area_mae_km2", "area_bias_km2", "J"]
        ].to_string()
    )
