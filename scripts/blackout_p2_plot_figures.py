"""Generate all 8 experiment-derived scientific figures + CSV data for BLACKOUT Phase 2."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fireline.blackout.config import GRID_H, GRID_W, RAW_DIR, cell_id_to_rc
from fireline.blackout.quality_control import clean_terrain
from fireline.blackout.terrain import build_terrain_grid

OUT_DIR = Path("reports/blackout_phase_2")
FIG_DIR = OUT_DIR / "figures"
DATA_DIR = OUT_DIR / "figure_data"


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "font.size": 8.5, "axes.titlesize": 9.5})

    bench = json.loads((OUT_DIR / "phase2_benchmark_raw.json").read_text(encoding="utf-8"))
    feas = json.loads((OUT_DIR / "feasibility_results.json").read_text(encoding="utf-8"))
    feas_npz = np.load(OUT_DIR / "feasibility_maps.npz")
    repro = json.loads((OUT_DIR / "BASELINE_REPRODUCTION.json").read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)

    ta = bench["table_a_60min_matched"]
    tb = bench["table_b_120min_multiperiod"]

    # Fig 1: Existing vs improved containment outcomes (Table A 60-min & Table B 120-min)
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.4))
    labels_a = list(ta.keys())
    av_a = [ta[k]["mean_avoided_cells"] for k in labels_a]
    lo_a = [av_a[i] - ta[labels_a[i]]["avoided_boot_ci95_worlds"][0] for i in range(len(labels_a))]
    hi_a = [ta[labels_a[i]]["avoided_boot_ci95_worlds"][1] - av_a[i] for i in range(len(labels_a))]
    xa = np.arange(len(labels_a))
    axes[0].bar(xa, av_a, yerr=[lo_a, hi_a], capsize=3, color=["gray" if "none" in k else "steelblue" if "v2" not in k else "forestgreen" for k in labels_a])
    axes[0].axhline(0, color="k", lw=0.8)
    axes[0].set_xticks(xa); axes[0].set_xticklabels(labels_a, rotation=28, ha="right", fontsize=7)
    axes[0].set_ylabel("Mean Simulated Cells Avoided (95% CRN world CI)")
    axes[0].set_title("Table A: Matched 60-min Single-Task (U1–U6, M=64)")
    axes[0].grid(axis="y", alpha=0.3)

    labels_b = list(tb.keys())
    av_b = [tb[k]["mean_avoided_cells"] for k in labels_b]
    lo_b = [av_b[i] - tb[labels_b[i]]["avoided_boot_ci95_worlds"][0] for i in range(len(labels_b))]
    hi_b = [tb[labels_b[i]]["avoided_boot_ci95_worlds"][1] - av_b[i] for i in range(len(labels_b))]
    xb = np.arange(len(labels_b))
    axes[1].bar(xb, av_b, yerr=[lo_b, hi_b], capsize=3, color=["gray" if "none" in k else "darkorange" if "mp" not in k else "teal" for k in labels_b])
    axes[1].axhline(0, color="k", lw=0.8)
    axes[1].set_xticks(xb); axes[1].set_xticklabels(labels_b, rotation=24, ha="right", fontsize=7)
    axes[1].set_ylabel("Mean Simulated Cells Avoided (95% CRN world CI)")
    axes[1].set_title("Table B: 120-min Multi-Period Schedule (U1–U6, M=64)")
    axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig01_containment_comparison.png")
    plt.close(fig)

    # Fig 2: Resource utilization by checkpoint (Phase 1 rolling vs v2 Table A vs v2 Table B)
    cks = [18, 30, 42, 54, 66]
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    w = 0.25
    xp = np.arange(len(cks))
    ax.bar(xp - w, [c["treated"] for c in ta["rolling_milp_fixed6"]["checkpoints"]], w, label="Phase 1 rolling_milp_fixed6 (60m)")
    ax.bar(xp, [c["treated"] for c in ta["blackout_predictive_contain_v2"]["checkpoints"]], w, label="Phase 2 v2 (60m, 1-task)")
    v2b_key = [k for k in tb if k.startswith("blackout_predictive_contain_v2")][0]
    ax.bar(xp + w, [c["treated"] for c in tb[v2b_key]["checkpoints"]], w, label="Phase 2 v2 (120m, multi-period)")
    ax.set_xticks(xp); ax.set_xticklabels([f"ck {c}" for c in cks])
    ax.set_ylabel("Cells Treated (Verified Feasible)")
    ax.set_title("Resource Utilization by Checkpoint (Official U1–U6, Total Cap = 59)")
    ax.legend(fontsize=7.5)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig02_utilization_by_checkpoint.png")
    plt.close(fig)

    # Fig 3: Resource travel & intervention failure-risk comparison
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0))
    comp_pols = ["rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware", "nearest_feasible", "v2_candidate_gen_only", "blackout_predictive_contain_v2"]
    xc = np.arange(len(comp_pols))
    axes[0].bar(xc, [ta[p]["mean_failure_risk"] for p in comp_pols], color=["crimson", "orangered", "salmon", "gold", "steelblue", "forestgreen"])
    axes[0].set_xticks(xc); axes[0].set_xticklabels(comp_pols, rotation=24, ha="right", fontsize=7)
    axes[0].set_ylabel("Mean P(target burning before arrival)")
    axes[0].set_title("Late-Arrival Failure Risk (Lower is Better)")
    axes[0].set_ylim(0, 1.05); axes[0].grid(axis="y", alpha=0.3)
    axes[1].bar(xc, [ta[p]["total_travel_km"] for p in comp_pols], color=["crimson", "orangered", "salmon", "gold", "steelblue", "forestgreen"])
    axes[1].set_xticks(xc); axes[1].set_xticklabels(comp_pols, rotation=24, ha="right", fontsize=7)
    axes[1].set_ylabel("Cumulative Fleet Travel (km)")
    axes[1].set_title("Total Travel Across 5 Checkpoints")
    axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig03_failure_risk_and_travel.png")
    plt.close(fig)

    # Fig 4: Expected intervention benefit / assigned unit placement heatmap @ ck=42
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4))
    p_thr42 = feas_npz["ck42_p_threat"]
    im0 = axes[0].imshow(p_thr42, origin="lower", cmap="hot_r", vmin=0, vmax=1)
    axes[0].set_title("CAL01 ck42: Threatened Cells (P_burn_60m)")
    plt.colorbar(im0, ax=axes[0], shrink=0.8)
    for uid, cid in ta["rolling_milp_fixed6"]["checkpoints"][2]["assignments"].items():
        r, c = cell_id_to_rc(cid)
        axes[0].scatter([c], [r], c="cyan", edgecolor="black", s=55, marker="x")
        axes[0].text(c + 1, r + 1, uid, color="cyan", fontsize=7, fontweight="bold")
    im1 = axes[1].imshow(p_thr42, origin="lower", cmap="hot_r", vmin=0, vmax=1)
    axes[1].set_title("CAL01 ck42: Phase 2 v2 Timely Assignments")
    plt.colorbar(im1, ax=axes[1], shrink=0.8)
    for uid, cids in tb[v2b_key]["checkpoints"][2]["schedule"].items():
        for cid in cids:
            r, c = cell_id_to_rc(cid)
            axes[1].scatter([c], [r], c="lime", edgecolor="black", s=55, marker="s")
            axes[1].text(c + 1, r + 1, uid, color="black", fontsize=6.5, fontweight="bold")
    for ax in axes:
        ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig04_assignment_benefit_map.png")
    plt.close(fig)

    # Fig 5: Reachability & fire-arrival feasibility maps (ck=18 & ck=42)
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 8.2))
    for i, ck in enumerate((18, 42)):
        im_a = axes[i, 0].imshow(feas_npz[f"ck{ck}_expected_arr"], origin="lower", cmap="plasma_r", vmin=0, vmax=7)
        axes[i, 0].set_title(f"CAL01 ck{ck}: Expected Fire Arrival Step (0..7)")
        plt.colorbar(im_a, ax=axes[i, 0], shrink=0.8)
        im_b = axes[i, 1].imshow(feas_npz[f"ck{ck}_timely50"], origin="lower", cmap="Greens", vmin=0, vmax=1)
        axes[i, 1].set_title(f"CAL01 ck{ck}: Timely Feasible Targets (P_timely≥0.5)")
        plt.colorbar(im_b, ax=axes[i, 1], shrink=0.8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig05_reachability_feasibility_maps.png")
    plt.close(fig)

    # Fig 6: Predicted vs simulated intervention outcomes (cumulative avoided by checkpoint)
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    for label, d, color in (
        ("Phase 1 rolling_milp_fixed6 (60m)", ta["rolling_milp_fixed6"], "crimson"),
        ("Phase 1 predictive_uncertainty_aware (60m)", ta["predictive_uncertainty_aware"], "darkorange"),
        ("Phase 2 v2 (60m, 1-task)", ta["blackout_predictive_contain_v2"], "forestgreen"),
        ("Phase 2 v2 (120m, multi-period)", tb[v2b_key], "teal"),
    ):
        cum = np.cumsum([c["eval_mean_avoided"] for c in d["checkpoints"]])
        ax.plot(cks, cum, marker="o", label=label, color=color, lw=2)
    ax.set_xticks(cks)
    ax.set_xlabel("Checkpoint step")
    ax.set_ylabel("Cumulative Simulated Cells Avoided")
    ax.set_title("Cumulative Area Avoided Across Checkpoints (CAL01, M=64)")
    ax.legend(fontsize=7.5); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig06_cumulative_avoided.png")
    plt.close(fig)

    # Fig 7: Ensemble-size sensitivity & multi-seed stability
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0))
    ms = sorted(int(k) for k in bench["ensemble_size_sweep"])
    m_av = [bench["ensemble_size_sweep"][str(m)]["mean_avoided"] for m in ms]
    m_lo = [m_av[i] - bench["ensemble_size_sweep"][str(ms[i])]["ci95"][0] for i in range(len(ms))]
    m_hi = [bench["ensemble_size_sweep"][str(ms[i])]["ci95"][1] - m_av[i] for i in range(len(ms))]
    axes[0].errorbar(ms, m_av, yerr=[m_lo, m_hi], marker="o", capsize=4, color="forestgreen")
    axes[0].set_xscale("log", base=2); axes[0].set_xticks(ms); axes[0].set_xticklabels([str(m) for m in ms])
    axes[0].set_xlabel("Evaluation Ensemble Size M")
    axes[0].set_ylabel("Mean Avoided Cells (95% CI)")
    axes[0].set_title("v2 Stability vs Ensemble Size (Table A)")
    axes[0].grid(alpha=0.3)

    sds = list(bench["multi_seed_check"].keys())
    xs = np.arange(len(sds))
    for i, pol in enumerate(("rolling_milp_fixed6", "predictive_uncertainty_aware", "v2_marginal_expected", "blackout_predictive_contain_v2")):
        vals = [bench["multi_seed_check"][sd][pol]["avoided"] for sd in sds]
        axes[1].bar(xs + (i - 1.5) * 0.18, vals, 0.18, label=pol)
    axes[1].set_xticks(xs); axes[1].set_xticklabels([f"seed {s}" for s in sds])
    axes[1].set_ylabel("Mean Avoided Cells (60m, M=64)")
    axes[1].set_title("Multi-Seed Reproducibility Check")
    axes[1].legend(fontsize=6.5); axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig07_ensemble_and_seed_stability.png")
    plt.close(fig)

    # Fig 8: Containment performance vs planning runtime (Pareto scatter)
    fig, ax = plt.subplots(figsize=(8.0, 4.4))
    rt_rows = []
    for k, d in ta.items():
        ax.scatter(d["mean_latency_ms"], d["mean_avoided_cells"], s=80, color="forestgreen" if "v2" in k else "steelblue")
        ax.text(d["mean_latency_ms"] * 1.04 + 2, d["mean_avoided_cells"], k, fontsize=6.5)
        rt_rows.append({"table": "A", "policy": k, "latency_ms": d["mean_latency_ms"], "avoided_cells": d["mean_avoided_cells"]})
    ax.set_xlabel("Mean Planning Latency per Checkpoint (ms)")
    ax.set_ylabel("Mean Simulated Cells Avoided (60m)")
    ax.set_title("Containment Performance vs Runtime Trade-off (Table A)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "p2_fig08_performance_vs_runtime.png")
    plt.close(fig)
    pd.DataFrame(rt_rows).to_csv(DATA_DIR / "p2_fig08_pareto.csv", index=False)

    print(f"Generated 8 Phase 2 figures in {FIG_DIR}.")


if __name__ == "__main__":
    main()
