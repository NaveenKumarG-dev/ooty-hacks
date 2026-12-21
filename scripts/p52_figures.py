"""Visual audit from archived development predictions and counterfactuals."""

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

OUT = Path("reports/phase_5_2")
dark = "#173148"
sub = "#526679"
teal = "#007C76"
orange = "#C44924"
blue = "#4567AF"
paper = "#EDF2F4"
plt.rcParams.update(
    {
        "font.size": 10,
        "text.color": dark,
        "axes.labelcolor": sub,
        "axes.titlecolor": dark,
        "xtick.color": sub,
        "ytick.color": sub,
        "axes.edgecolor": "#bac9d4",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlepad": 12,
        "legend.frameon": False,
    }
)


def save(f, k):
    f.savefig(OUT / (k + ".png"), dpi=145, bbox_inches="tight", pad_inches=0.16)
    plt.close(f)


def data(k):
    return pd.read_csv(OUT / (k + ".csv"))


def maps():
    with np.load(OUT / "example.npz") as d:
        f, axes = plt.subplots(1, 4, figsize=(10.6, 3))
        for ax, k, title in zip(
            axes,
            ["truth", "v1", "native_rank", "context_rank"],
            ["Observed", "Stable v1", "Native rank", "Context rank"],
        ):
            color = np.where(
                d["seed"], 1, np.where(d[k] & d["truth"], 2, np.where(d[k], 3, np.where(d["truth"], 4, 0)))
            )
            colors = [paper, dark, teal, orange, "#E7BF67"]
            ax.imshow(color, interpolation="nearest", cmap=ListedColormap(colors), vmin=0, vmax=4)
            ax.set_title(title + "  ·  " + str(int((d[k] & ~d["seed"]).sum())) + " new", fontsize=10)
            ax.set_axis_off()
        f.legend(
            handles=[
                Patch(color=c, label=l)
                for c, l in zip(colors[1:], ["Initial", "Observed growth covered", "Extra", "Missed"])
            ],
            loc="lower center",
            ncol=4,
            bbox_to_anchor=(0.51, -0.065),
        )
        save(f, "forecast")
    with np.load(OUT / "simulation.npz") as d:
        f, axes = plt.subplots(1, 3, figsize=(10.4, 3.5), gridspec_kw={"width_ratios": [1, 1, 1.4]})
        for ax, k, title in zip(axes, ["none", "result"], ["No action", "Selected baseline"]):
            a = np.where(d["seed"], 1, np.where(d[k], 2, np.where(d["none"], 3, 0)))
            ax.imshow(
                a, interpolation="nearest", cmap=ListedColormap([paper, dark, orange, teal]), vmin=0, vmax=3
            )
            if k == "result":
                r, c = d["actions"].T
                ax.scatter(c, r, marker="x", s=19, lw=1.2, color=blue)
            ax.set_title(f"{title}  ·  {d[k].sum()/100:.2f} km²", fontsize=10)
            ax.set_xlim(18, 49)
            ax.set_ylim(48, 17)
            ax.set_xticks([])
            ax.set_yticks([])
        f.text(
            0.075, 0.08, "Navy   initial      Red   spread      Teal   avoided      ×   action", fontsize=9
        )
        ax = axes[-1]
        p = (
            data("constrained_pairs")
            .query("model=='constrained' and metric=='avoided' and h==12")
            .set_index("panel")
        )
        order = ["legacy", "reserve", "confirmation", "constant", "update"]
        p = p.loc[order]
        y = np.arange(len(p))[::-1]
        ax.axvline(0, color="#a2afbe", lw=1)
        ax.errorbar(
            p.delta * 100,
            y,
            xerr=np.array([p.delta - p.lo, p.hi - p.delta]) * 100,
            fmt="o",
            color=teal,
            capsize=3,
        )
        ax.set_yticks(y, ["Original 31", "Reserve 24", "Further 24", "All 79", "Shift 24"], fontsize=9)
        ax.set_ylim(-0.6, 4.6)
        ax.set_xlabel("Additional area avoided (ha)   ·   95% CI", fontsize=9)
        ax.set_title("Constrained vs baseline at 12 h", fontsize=10)
        f.subplots_adjust(left=0.02, right=0.99, wspace=0.52, bottom=0.19, top=0.87)
        save(f, "dispatch")


def curves():
    f, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    d = data("scores").query("panel=='all' and h>0")
    colors = [
        ("v1", "Stable v1", dark),
        ("v2", "Phase 5", blue),
        ("native_rank", "Native rank", teal),
        ("context_rank", "Context rank", orange),
    ]
    for ax, k, title in zip(
        axes, ["growth", "recall", "false_growth"], ["Growth IoU", "Growth recall", "False growth rate"]
    ):
        for mode, name, color in colors:
            a = d[d.model == mode]
            ax.plot(a.h, a[k], "o-", color=color, label=name, lw=2, ms=4)
        ax.set_xticks([12, 24, 36, 48])
        ax.set_xlabel("Lead (hours)")
        ax.set_title(title, loc="left")
        ax.grid(axis="y", color=paper)
        ax.set_axisbelow(True)
    f.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4)
    f.subplots_adjust(bottom=0.26, wspace=0.28)
    save(f, "leads")
    f, (ax, site) = plt.subplots(1, 2, figsize=(10, 4.4))
    ax.plot([0, 1], [0, 1], "--", color="#adbbc6")
    for mode, name, color in colors[2:]:
        q = data("reliability").query("model==@mode").groupby("bin")[["prob", "n", "obs"]].sum()
        ax.plot(q.prob / q.n, q.obs / q.n, "o-", ms=4, label=name, color=color)
    ax.set(
        xlabel="Mean predicted probability",
        ylabel="Observed fraction",
        title="Pooled free pixels by score bin",
    )
    ax.legend(loc="upper left")
    p = (
        data("occurrence_pairs")
        .query("model=='site_weather' and ref=='adapted' and group not in ['all','temporal','geographic']")
        .sort_values("delta")
    )
    site.axvline(0, color="#adbbc6")
    for i, r in enumerate(p.itertuples()):
        site.errorbar(
            r.delta * 1000,
            i,
            xerr=[[1000 * (r.delta - r.lo)], [1000 * (r.hi - r.delta)]],
            capsize=3,
            fmt="o",
            color=teal if r.hi < 0 else sub,
        )
    site.set_yticks(range(len(p)), p.group.str.title())
    site.invert_yaxis()
    site.set_title("ODF recorded starts by circle")
    site.set_xlabel("Brier change × 1,000   ·   lower is better")
    f.subplots_adjust(wspace=0.56)
    save(f, "calibration")


if __name__ == "__main__":
    maps()
    curves()
