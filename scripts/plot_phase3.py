"""REACT diagnostic figures from immutable evaluation outputs."""

from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.metrics import precision_recall_curve
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

OUT = Path("reports/phase_3")
CACHE = Path("artifacts/benchmarks/phase3_v1")
DATA = Path("artifacts/processed/phase3_v1")


def plot():
    plt.rcParams.update(
        {"axes.spines.top": False, "axes.spines.right": False, "font.size": 9, "figure.dpi": 140}
    )
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
    d = pd.read_csv(OUT / "growth.csv").query('cohort=="wildfire_only"')
    w = 1 / d.groupby("event_id").h.transform("size")
    curves = []
    for name, color in zip(["logistic", "lightgbm", "xgboost"], ["#007668", "#b64318", "#39568d"]):
        p, r, _ = precision_recall_curve(d.label, d[name], sample_weight=w)
        axes[0].step(r, p, color=color, label=name, where="post")
        bins = []
        for k, g in d.groupby(np.minimum(9, (d[name] * 10).astype(int))):
            bins.append([np.average(g[name], weights=w[g.index]), np.average(g.label, weights=w[g.index])])
            curves.append(dict(model=name, bin=k, n=len(g), prediction=bins[-1][0], observed=bins[-1][1]))
        axes[1].plot(*np.array(bins).T, "o-", ms=4, color=color, label=name)
    axes[0].axhline(np.average(d.label, weights=w), ls=":", c="#444444")
    axes[1].plot([0, 1], [0, 1], "--", c="#888888")
    axes[0].set(xlabel="Recall", ylabel="Precision", title="Additional observed burn • precision–recall")
    axes[1].set(xlabel="Mean probability", ylabel="Observed frequency", title="Reliability • 0.1-wide bins")
    for ax in axes:
        ax.legend(loc="lower left")
        ax.set(xlim=(0, 1.02), ylim=(0, 1.02))
    fig.suptitle("2023 wildfires  /  178 incidents weighted equally", weight="bold")
    fig.savefig(OUT / "growth_curves.png")
    pd.DataFrame(curves).to_csv(OUT / "reliability.csv", index=False)
    plt.close(fig)
    df = pd.read_csv(OUT / "progression.csv").query('model=="gated" and cohort=="wildfire_only"')
    results = df.dropna(subset=["growth"]).sort_values("growth")
    examples = [
        results.iloc[-1],
        results.iloc[len(results) // 2],
        df[df.tile.str.startswith("CA4185912384020230815_1")].iloc[-1],
        df.dropna(subset=["false_growth"]).sort_values("mae").iloc[-1],
    ]
    fig, axes = plt.subplots(4, 5, figsize=(10, 8.6), layout="constrained")
    for axs, row in zip(axes, examples):
        k = int(row.h // 12)
        with np.load(DATA / (row.tile + ".npz")) as m, np.load(CACHE / (row.tile + ".npz")) as n:
            init, obs = m["truth"][0], m["truth"][k]
            err = obs.astype(int) + 2 * n["gated"][k - 1].astype(int)
            err[init] = 4
            for ax, mask in zip(axs, [init, obs, n["aniso"][k - 1], n["gated"][k - 1], err]):
                if mask.dtype == bool:
                    mask = np.where(init, 4, np.where(mask, 3, 0))
                ax.imshow(
                    mask,
                    cmap=ListedColormap(["#f2f0eb", "#df7738", "#5369a6", "#048576", "#152738"]),
                    vmin=0,
                    vmax=4,
                )
                ax.set_xticks([])
                ax.set_yticks([])
                ax.set_xlabel(f"{row.h} h" if ax == axs[1] else "")
            axs[0].set_xlabel(row.tile, fontsize=7)
    for ax, title in zip(axes[0], ["Initial", "Observed", "Anisotropic CA", "Gated U-Net", "U-Net error"]):
        ax.set_title(title)
    fig.suptitle(
        "Native 300 m cells   /   Navy initial • green growth • orange miss • blue excess", weight="bold"
    )
    fig.savefig(OUT / "native_maps.png")
    plt.close(fig)
    print([r.tile for r in examples])


if __name__ == "__main__":
    plot()
