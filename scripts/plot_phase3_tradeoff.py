"""Generate Phase 3 false-growth vs growth-IoU trade-off and paired CI summary figure."""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("reports/phase_3")


def main():
    scores = pd.read_csv(OUT / "scores.csv")
    scores = scores[scores["cohort"] == "wildfire_only"].copy()
    pairs = pd.read_csv(OUT / "pairs.csv")
    pairs = pairs[pairs["cohort"] == "wildfire_only"].copy()

    plt.rcParams.update(
        {"axes.spines.top": False, "axes.spines.right": False, "font.size": 9, "figure.dpi": 150}
    )
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11.6, 4.7), layout="constrained", gridspec_kw={"width_ratios": [1.08, 1.15]}
    )

    palette = {
        "aniso": ("#b64318", "s", 72),
        "gated": ("#007668", "o", 98),
        "gated_ca": ("#0e9f8c", "D", 76),
        "direct_net": ("#39568d", "^", 76),
        "guided_net": ("#5d7bb2", "v", 72),
        "direct_tree": ("#7c6c9e", "P", 65),
        "guided_tree": ("#9d8ec0", "X", 65),
        "iso": ("#a67c52", "o", 56),
        "roth": ("#8a2b2b", "s", 60),
        "replay_aniso": ("#e08e68", "s", 56),
        "replay_roth": ("#c96a6a", "s", 56),
        "persistence": ("#444444", "*", 115),
    }
    offsets = {
        "aniso": (12, 22),
        "gated": (-14, -18),
        "gated_ca": (-46, 10),
        "direct_net": (2, 28),
        "guided_net": (-10, -28),
        "direct_tree": (-56, -24),
        "guided_tree": (-64, -4),
        "iso": (-42, 6),
        "roth": (-10, -16),
        "replay_aniso": (-38, 22),
        "replay_roth": (-42, -16),
        "persistence": (8, 4),
    }
    for r in scores.itertuples():
        c, mk, sz = palette[r.model]
        ax1.scatter(
            r.false_growth * 100, r.growth, c=c, marker=mk, s=sz, zorder=4, edgecolors="white", linewidth=0.6
        )
        dx, dy = offsets.get(r.model, (5, 5))
        ax1.annotate(
            r.model,
            (r.false_growth * 100, r.growth),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.1,
            color="#222222",
            arrowprops=dict(arrowstyle="-", color="#999999", lw=0.5, shrinkA=2, shrinkB=4)
            if r.model in {"aniso", "guided_net", "direct_tree", "guided_tree", "replay_aniso", "iso"}
            else None,
            ha="center" if r.model in {"direct_net", "gated", "aniso"} else "left",
        )

    a = scores.set_index("model").loc["aniso"]
    g = scores.set_index("model").loc["gated"]
    ax1.annotate(
        "",
        xy=(g.false_growth * 100, g.growth),
        xytext=(a.false_growth * 100, a.growth),
        arrowprops=dict(arrowstyle="->", color="#007668", lw=1.6, ls="--", shrinkA=6, shrinkB=6),
        zorder=3,
    )
    ax1.text(
        52.0,
        0.228,
        "−39.3 pp false growth\n−0.034 growth IoU",
        fontsize=7.3,
        color="#005a4f",
        fontweight="bold",
        ha="center",
        bbox=dict(boxstyle="round,pad=0.25", fc="#e9f5f3", ec="#007668", lw=0.7),
    )
    ax1.set(
        xlabel="False growth rate on no-growth steps (%)  ↓ better",
        ylabel="Growth IoU on growth steps  ↑ better",
        title="2023 wildfires: false-growth vs growth-IoU trade-off",
        xlim=(-5, 112),
        ylim=(-0.015, 0.270),
    )
    ax1.grid(alpha=0.18)

    comps = [
        ("gated", "aniso", "gated − aniso"),
        ("gated_ca", "aniso", "gated_ca − aniso"),
        ("gated", "guided_net", "gated − guided_net"),
        ("guided_net", "direct_net", "guided_net − direct_net"),
        ("aniso", "replay_aniso", "issue − replay aniso"),
        ("roth", "replay_roth", "issue − replay roth"),
    ]
    metrics = [
        ("growth", "Growth IoU (n=145)", "#007668"),
        ("iou", "Total IoU (n=178)", "#39568d"),
        ("false_growth", "False growth (n=64)", "#b64318"),
    ]
    y_base = np.arange(len(comps))[::-1]
    for k_idx, (mkey, mlabel, mcol) in enumerate(metrics):
        dy = (1 - k_idx) * 0.24
        for y_idx, (mod, ctrl, _) in zip(y_base, comps):
            row = pairs[(pairs.model == mod) & (pairs.control == ctrl) & (pairs.metric == mkey)]
            if row.empty:
                continue
            r = row.iloc[0]
            ax2.errorbar(
                r.delta,
                y_idx + dy,
                xerr=[[r.delta - r.lo], [r.hi - r.delta]],
                fmt="o",
                ms=4.5,
                color=mcol,
                ecolor=mcol,
                elinewidth=1.4,
                capsize=2.5,
                label=mlabel if y_idx == y_base[0] else None,
            )
    ax2.axvline(0, color="#444444", ls="--", lw=1)
    ax2.set_yticks(y_base)
    ax2.set_yticklabels([c[2] for c in comps], fontsize=8)
    ax2.set(
        xlabel="Paired incident difference (95% bootstrap CI, B=5,000)",
        title="Paired differences (wildfire_only, native 300 m grid)",
    )
    ax2.legend(loc="lower left", fontsize=7.5, frameon=True)
    ax2.grid(axis="x", alpha=0.18)

    fig.suptitle(
        "Phase 3 REACT validation   /   2023 wildfires   /   frozen 2019 checkpoints", fontweight="bold"
    )
    fig.savefig(OUT / "tradeoff_and_paired.png", dpi=150)
    plt.close(fig)
    print("Saved", OUT / "tradeoff_and_paired.png")


if __name__ == "__main__":
    main()
