"""Regenerate the scientific figures from versioned numerical outputs."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import pandas as pd, numpy as np
from scripts.p51_stats import OUT

navy = "#12324a"
teal = "#08776b"
orange = "#c65020"
blue = "#346daa"
gold = "#dba734"
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#b3c2c9",
        "text.color": navy,
        "axes.labelcolor": navy,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 10,
        "xtick.color": navy,
        "ytick.color": navy,
    }
)


def save(fig, name):
    fig.savefig(OUT / (name + ".png"), dpi=145, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def predictions():
    a = np.load(OUT / "react_case.npz")
    fig, axes = plt.subplots(1, 5, figsize=(12, 3), layout="constrained")
    fig.suptitle(
        "NJ3999007442620230411   /   +12 h     •     A well-ranked forecast can still miss all growth",
        fontweight="bold",
    )
    for ax, k, title in zip(
        axes,
        ["truth", "v1", "v2", "adaptive", "v2_p"],
        ["Observed", "Stable v1", "Phase 5 v2", "Adaptive gate", "v2 probability"],
    ):
        if k.endswith("_p"):
            im = ax.imshow(a[k], vmin=0, vmax=0.24, cmap="magma", interpolation="nearest")
            fig.colorbar(im, ax=ax, shrink=0.7)
        else:
            ax.imshow(
                np.where(a["seed"], 2, a[k].astype(int)),
                cmap=ListedColormap(["#e9f0f2", orange, navy]),
                vmin=0,
                vmax=2,
            )
        ax.set_title(title, fontsize=10)
        ax.axis("off")
    save(fig, "prediction")
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), layout="constrained")
    tbl = pd.read_csv(OUT / "forecast_scores.csv").query("study=='initial'")
    rel = pd.read_csv(OUT / "initial_reliability.csv")
    for k, color in [
        ("v1", navy),
        ("v2", orange),
        ("adaptive", teal),
        ("direct_net", blue),
        ("joint", gold),
    ]:
        g = tbl[(tbl.model == k) & (tbl.h > 0)]
        label = k.replace("_net", "")
        for ax, m in zip(axes, ["growth", "false_growth"]):
            ax.plot(g.h, g[m], "o-", c=color, label=label)
            ax.set_xticks(g.h)
            ax.set_xlabel("Lead (h)")
        r = rel[rel.model == k].groupby("bin")[["n", "obs", "prob"]].sum()
        r = r[r.n >= 30]
        axes[2].plot(r.prob / r.n, r.obs / r.n, "o-", ms=4, c=color)
    for ax, t in zip(axes, ["Growth IoU", "False growth rate", "Reliability  /  pooled pixels"]):
        ax.set_title(t)
        ax.grid(alpha=0.17)
    axes[0].legend(fontsize=8)
    axes[2].plot([0, 1], [0, 1], "--", c="#a6b8bf")
    axes[2].set(xlabel="Forecast probability", ylabel="Observed frequency")
    save(fig, "tradeoffs")


def containment():
    a = np.load(OUT / "reference_fire.npz")
    b = np.load(OUT / "sequence_fire.npz")
    fig, axes = plt.subplots(
        1, 3, figsize=(11.5, 3.7), layout="constrained", gridspec_kw={"width_ratios": [1, 1, 1.35]}
    )
    for ax, fire, title in zip(
        axes, [a["none"], b["fire"]], ["Untreated  /  12 h", "Two decisions  /  12 h"]
    ):
        ax.imshow(
            np.where(a["seed"], 2, fire.astype(int)),
            vmin=0,
            vmax=2,
            cmap=ListedColormap(["#edf2f5", orange, navy]),
        )
        ax.axis("off")
        ax.set_title(title)
    r, c = b["points"].T
    axes[1].scatter(c, r, s=10, facecolors="none", edgecolor=teal)
    r, c = np.where(b["line"])
    axes[1].scatter(c, r, s=10, c=teal, marker="s")
    g = (
        pd.read_csv(OUT / "control_pairs.csv")
        .query(
            "ref=='both' and h==12 and metric=='avoided' and model in ['sequence','top64','linked','twin','delayed','slow_build','budget110','distant']"
        )
        .sort_values("delta")
    )
    ax = axes[2]
    ax.axvline(0, c="#95aab4", lw=1)
    for row in g.itertuples():
        ax.errorbar(
            row.delta,
            row.model,
            xerr=[[row.delta - row.lo], [row.hi - row.delta]],
            fmt="o",
            capsize=3,
            c=teal if row.delta > 0 else orange,
        )
    ax.set_title("Change vs combined dispatch")
    ax.set_xlabel("Avoided area (km²)   /   paired 95% interval")
    save(fig, "containment")


def transfer():
    g = pd.read_csv(OUT / "transfer.csv").dropna(subset=["site"])
    fig, ax = plt.subplots(figsize=(10, 3.2), layout="constrained")
    for k, col, c, label, marker in [
        ("p", "prevalence", navy, "Observed", "o"),
        ("p", "score", orange, "Original", "x"),
        ("local", "score", teal, "Adapted", "D"),
    ]:
        rows = g[g.method == k].sort_values("prevalence")
        ax.scatter(rows.site, rows[col], c=c, label=label, marker=marker)
    ax.set_title("Oregon recorded starts   /   2020–23 mean circle-day probabilities")
    ax.grid(axis="y", alpha=0.18)
    ax.legend()
    ax.set_ylim(-0.008, 0.25)
    save(fig, "sites")


if __name__ == "__main__":
    predictions()
    containment()
    transfer()
