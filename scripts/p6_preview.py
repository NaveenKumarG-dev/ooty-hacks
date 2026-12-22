"""Plot only saved demo evidence. True-north wind directions stay separate from grid axes."""

import json
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from shapely.geometry import shape
from shapely.ops import transform
from pyproj import Transformer
from rasterio.features import rasterize
from affine import Affine

BASE = Path("integration/phase6")


def read(p):
    return json.loads(p.read_bytes())


def draw():
    dark = "#19324a"
    flame = "#D95428"
    sea = "#007c76"
    grey = "#e9eff2"
    plt.rcParams.update(
        {"font.size": 10, "axes.titleweight": "bold", "axes.titlecolor": dark, "text.color": dark}
    )
    tr = Transformer.from_crs(4326, 5070, always_xy=True)
    fig, axes = plt.subplots(2, 4, figsize=(12, 7.65))
    fig.subplots_adjust(left=0.035, right=0.97, top=0.79, bottom=0.13, wspace=0.098, hspace=0.51)
    fig.text(0.037, 0.942, "FIRELINE     /     Offline workflow", fontsize=19, fontweight="bold")
    fig.text(
        0.038,
        0.904,
        "64 × 64 cells   ·   100 m spacing   ·   north up   ·   simulated interventions and staging",
        color="#567282",
    )
    for i, (name, label) in enumerate(
        [
            ("model_ar35846_2019", "Arkansas   /   Historical input, 22 Apr 2019"),
            ("firefighting_intervention", "Synthetic   /   Firefighting scenario"),
        ]
    ):
        folder = BASE / "examples" / name
        source = read(BASE / "inputs" / (name + ".json"))
        forecast = read(folder / "react.json")["horizons"][0]
        score = read(folder / "prevent.json")
        state = read(folder / "snapshot.json")
        plan = read(folder / "contain.json")
        masks = read(folder / "layers.json")
        line = read(folder / "timeline.json")
        q = np.array(score["relative_percentile"], float)
        seed = np.array(source["initial_fire_mask"])
        prob = np.array(forecast["new_burn_probability"])
        geo = [(transform(tr.transform, shape(f["geometry"])), 1) for f in masks["baseline"]["features"]]
        ref = rasterize(geo, out_shape=(64, 64), transform=Affine(*source["spatial"]["transform"])).astype(
            bool
        )
        end = np.array(state["state"]["burned_mask"])
        assert (
            ref.sum() == plan["metrics"]["baseline_burned_cells"]
            and end.sum() == plan["metrics"]["intervention_burned_cells"]
        )
        a, b, c, d = axes[i]
        fig.text(0.038, 0.844 - i * 0.397, label, fontsize=11, fontweight="bold", color=sea)
        a.imshow(q, interpolation="nearest", cmap="YlOrRd", vmin=0, vmax=100)
        b.imshow(prob, interpolation="nearest", cmap="YlOrRd", vmin=0, vmax=1)
        for ax in [a, b]:
            ax.contour(seed.astype(float), [0.5], colors=dark, linewidths=0.85)
        for ax, mask in [(c, ref), (d, end)]:
            ax.imshow(
                np.where(seed, 2, np.where(mask, 1, 0)),
                cmap=ListedColormap([grey, flame, dark]),
                vmin=0,
                vmax=2,
                interpolation="nearest",
            )
        for unit in plan["agents"]:
            path = [
                next(
                    (agent["col"], agent["row"])
                    for agent in item["agents"]
                    if agent["agent_id"] == unit["agent_id"]
                )
                for item in line
            ]
            x, y = zip(*path)
            d.plot(x, y, color=sea, lw=0.85, alpha=0.68)
            d.scatter(x[-1], y[-1], s=20, color=sea, edgecolor="white", lw=0.6)
        for ax, title in zip(
            axes[i],
            [
                "Within-grid rank",
                "+12 h growth score",
                f"No action   ·   {ref.sum()*.01:.2f} km²",
                f"Dispatch   ·   {end.sum()*.01:.2f} km²",
            ],
        ):
            ax.set_title(title, pad=7, fontsize=10)
            ax.set_axis_off()
    fig.legend(
        handles=[
            Patch(color=dark, label="Initial fire"),
            Patch(color=flame, label="Simulated growth at 12 h"),
            Line2D([0], [0], lw=1, marker="o", color=sea, label="Unit tracks and final positions"),
        ],
        loc="lower center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.047),
    )
    fig.text(
        0.5,
        0.028,
        "Yellow to red shows increasing rank (0–100) or predicted score (0–1). The ignition probability is unavailable.",
        ha="center",
        fontsize=9,
    )
    fig.savefig("reports/phase_6/workflow.png", dpi=128, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    draw()
