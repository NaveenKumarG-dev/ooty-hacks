"""Generate experiment-derived Phase 9 scientific figures under reports/phase_9/figures/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REP_DIR = Path("reports/phase_9")
FIG_DIR = REP_DIR / "figures"


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "font.size": 8.5, "axes.titlesize": 9.5})

    obs = json.loads((REP_DIR / "observability_eval_raw.json").read_text(encoding="utf-8"))
    ce = json.loads((REP_DIR / "contain_eval_raw.json").read_text(encoding="utf-8"))
    bo = json.loads((REP_DIR / "blackout_generalized_eval.json").read_text(encoding="utf-8"))

    # Fig 1: PyroStack 2023 disjoint validation reconstruction baselines
    vr = obs["val_2023_reconstruction"]
    methods = list(vr.keys())
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    xm = np.arange(len(methods))
    axes[0].bar(xm, [vr[m]["mean_brier"] for m in methods], color=["gray" if m != "generalized_hybrid" else "forestgreen" for m in methods])
    axes[0].set_xticks(xm); axes[0].set_xticklabels(methods, rotation=24, ha="right", fontsize=7.5)
    axes[0].set_ylabel("Mean Brier Score (4 targets, lower better)")
    axes[0].set_title("Disjoint PyroStack 2023 Val: Reconstruction Brier")
    axes[0].grid(axis="y", alpha=0.3)
    axes[1].bar(xm, [vr[m]["mean_roc_auc"] for m in methods], color=["steelblue" if m != "generalized_hybrid" else "forestgreen" for m in methods])
    axes[1].set_xticks(xm); axes[1].set_xticklabels(methods, rotation=24, ha="right", fontsize=7.5)
    axes[1].set_ylabel("Mean ROC-AUC (4 targets, higher better)")
    axes[1].set_ylim(0.4, 1.02)
    axes[1].set_title("Disjoint PyroStack 2023 Val: Reconstruction ROC-AUC")
    axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p9_fig01_reconstruction_2023.png")
    plt.close(fig)

    # Fig 2: PyroStack 2023 robustness sweep
    rb = obs["val_2023_robustness"]
    rl = list(rb.keys())
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))
    yr = np.arange(len(rl))
    axes[0].barh(yr, [rb[k]["mean_brier"] for k in rl], color="steelblue")
    axes[0].set_yticks(yr); axes[0].set_yticklabels(rl, fontsize=8)
    axes[0].invert_yaxis(); axes[0].set_xlabel("Mean Brier Score")
    axes[0].set_title("PyroStack 2023 Robustness: Brier")
    axes[1].barh(yr, [rb[k]["mean_roc_auc"] for k in rl], color="darkorange")
    axes[1].set_yticks(yr); axes[1].set_yticklabels([""] * len(rl))
    axes[1].invert_yaxis(); axes[1].set_xlabel("Mean ROC-AUC")
    axes[1].set_title("PyroStack 2023 Robustness: ROC-AUC")
    for ax in axes:
        ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p9_fig02_robustness_2023.png")
    plt.close(fig)

    # Fig 3: Matched CONTAIN benchmark (14 synthetic + PyroStack 2023 val)
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.4))
    for ax, coh, title in (
        (axes[0], "synthetic_14", "14 Synthetic Controls: Mean Avoided Area (km²)"),
        (axes[1], "pyrostack_2023_val", "PyroStack 2023 Val: Mean Avoided Area (km²)"),
    ):
        cd = ce["summary"][coh]
        pols = list(cd.keys())
        xp = np.arange(len(pols))
        vals = [cd[p]["mean_avoided_km2"] for p in pols]
        ax.bar(xp, vals, color=["gray" if p == "none" else "forestgreen" if "generalized" in p else "steelblue" for p in pols])
        ax.set_xticks(xp); ax.set_xticklabels(pols, rotation=24, ha="right", fontsize=7.5)
        ax.set_ylabel("Mean Avoided Area vs none (km²)")
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p9_fig03_contain_benchmark.png")
    plt.close(fig)

    # Fig 4: Generalized Eval-Only BLACKOUT vs Phase 1 CAL01-Calibrated comparison
    p1_eval = json.loads(Path("reports/blackout/cal01_evaluation_raw.json").read_text(encoding="utf-8"))["experiments"]["F_full_uncertainty"]["aggregate"]
    gen_m = bo["cal01_post_freeze_eval_only_metrics"]
    tgts = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0))
    xt = np.arange(len(tgts))
    w = 0.35
    axes[0].bar(xt - w / 2, [p1_eval[t]["brier"] for t in tgts], w, label="Phase 1 CAL01-Calibrated", color="steelblue")
    axes[0].bar(xt + w / 2, [gen_m[t]["brier"] for t in tgts], w, label="Phase 9 Generalized (Eval-Only)", color="forestgreen")
    axes[0].set_xticks(xt); axes[0].set_xticklabels(tgts, rotation=16)
    axes[0].set_ylabel("Brier Score (lower better)")
    axes[0].set_title("CAL01: Phase 1 Calibrated vs Phase 9 Generalized")
    axes[0].legend(fontsize=7.5); axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(xt - w / 2, [p1_eval[t]["roc_auc"] for t in tgts], w, label="Phase 1 CAL01-Calibrated", color="steelblue")
    axes[1].bar(xt + w / 2, [gen_m[t]["roc_auc"] for t in tgts], w, label="Phase 9 Generalized (Eval-Only)", color="forestgreen")
    axes[1].set_xticks(xt); axes[1].set_xticklabels(tgts, rotation=16)
    axes[1].set_ylabel("ROC-AUC (higher better)")
    axes[1].set_ylim(0.5, 1.03)
    axes[1].set_title("CAL01 ROC-AUC: Generalization Comparison")
    axes[1].legend(fontsize=7.5); axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p9_fig04_blackout_generalized_vs_p1.png")
    plt.close(fig)

    print(f"Generated 4 Phase 9 figures in {FIG_DIR}.")


if __name__ == "__main__":
    main()
