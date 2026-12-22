"""Generate scientific figures for Phase 9.1 under reports/phase_9_1/figures/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT_DIR = Path("reports/phase_9_1")
FIG_DIR = OUT_DIR / "figures"


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "font.size": 8.5, "axes.titlesize": 9.5})

    tr = pd.read_csv(OUT_DIR / "STATE_TRANSITION_TRACE.csv")
    rb = json.loads((OUT_DIR / "regime_benchmark_raw.json").read_text(encoding="utf-8"))["heldout_results"]
    bo91 = json.loads((OUT_DIR / "blackout_p91_eval.json").read_text(encoding="utf-8"))
    bo9 = json.loads(Path("reports/phase_9/blackout_generalized_eval.json").read_text(encoding="utf-8"))
    bo1 = json.loads(Path("reports/blackout/cal01_evaluation_raw.json").read_text(encoding="utf-8"))["experiments"]["F_full_uncertainty"]["aggregate"]

    # Fig 1: Phase 9 extinction trace on CAL01
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.8))
    axes[0].plot(tr["tick"], tr["sum_p_burn_cells"], marker="o", color="crimson", label="Expected burning cells")
    axes[0].plot(tr["tick"], tr["sum_p_aff_cells"], marker="s", color="steelblue", label="Expected affected cells")
    axes[0].set_xlabel("Tick (10 min)"); axes[0].set_ylabel("Expected cell count")
    axes[0].set_title("Phase 9 Extinction Trace (CAL01, Frozen)")
    axes[0].legend(fontsize=7.5); axes[0].grid(alpha=0.3)
    axes[1].plot(tr["tick"], tr["max_p_ign"], marker="^", color="darkorange")
    axes[1].set_xlabel("Tick (10 min)"); axes[1].set_ylabel("Max ignition prob across grid")
    axes[1].set_title("Phase 9 Max Neighbor Ignition Prob (~0.0001)")
    axes[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG_DIR / "p91_fig01_extinction_trace.png"); plt.close(fig)

    # Fig 2: Held-out 4-regime benchmark comparison
    meths = list(rb.keys())
    xm = np.arange(len(meths))
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    cols = ["crimson" if "p9" in m else "forestgreen" if m == "bayesian_regime_adaptive" else "steelblue" for m in meths]
    axes[0].bar(xm, [rb[m]["mean_brier"] for m in meths], color=cols); axes[0].set_title("Mean Brier (lower better)")
    axes[1].bar(xm, [rb[m]["mean_roc_auc"] for m in meths], color=cols); axes[1].set_title("Mean ROC-AUC (higher better)"); axes[1].set_ylim(0.4, 1.02)
    axes[2].bar(xm, [rb[m]["aff_area_mae_cells"] for m in meths], color=cols); axes[2].set_title("Affected Area MAE (cells, lower better)")
    for ax in axes:
        ax.set_xticks(xm); ax.set_xticklabels(meths, rotation=24, ha="right", fontsize=7); ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Held-Out Unseen Regime-Disjoint Validation (4 Regimes, Zero BLACKOUT Data)")
    fig.tight_layout(); fig.savefig(FIG_DIR / "p91_fig02_heldout_regimes.png"); plt.close(fig)

    # Fig 3: Zero-shot CAL01 progression (P9 vs P9.1 vs P1 calibrated)
    tgts = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
    xt = np.arange(len(tgts)); w = 0.26
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.0))
    for ax, metric, title in ((axes[0], "brier", "Brier Score (lower better)"), (axes[1], "roc_auc", "ROC-AUC (higher better)")):
        ax.bar(xt - w, [bo9["cal01_post_freeze_eval_only_metrics"][t][metric] for t in tgts], w, label="P9 Generalized (Zero-Shot)", color="crimson")
        ax.bar(xt, [bo91["cal01_eval_only_metrics"][t][metric] for t in tgts], w, label="P9.1 Multi-Regime (Zero-Shot)", color="forestgreen")
        ax.bar(xt + w, [bo1[t][metric] for t in tgts], w, label="P1 CAL01-Calibrated (Ref)", color="steelblue")
        ax.set_xticks(xt); ax.set_xticklabels(tgts, rotation=16); ax.set_title(f"CAL01: {title}"); ax.legend(fontsize=7); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG_DIR / "p91_fig03_cal01_comparison.png"); plt.close(fig)

    print(f"Generated 3 Phase 9.1 figures in {FIG_DIR}.")


if __name__ == "__main__":
    main()
