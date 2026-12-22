"""Statistical analysis (paired bootstrap CIs) and experiment-derived figures for Phase 8.3."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT_DIR = Path("reports/phase_8_3")
FIG_DIR = OUT_DIR / "figures"
DATA_DIR = OUT_DIR / "figure_data"
SEED = 2026
N_BOOT = 5000

plt.rcParams.update(
    {
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "figure.dpi": 160,
        "axes.grid": True,
        "grid.alpha": 0.25,
    }
)


def paired_bootstrap(diffs: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED) -> dict[str, Any]:
    diffs = np.asarray(diffs, dtype=float)
    n = len(diffs)
    if n == 0:
        return {"n": 0, "mean": None, "median": None, "ci_lo": None, "ci_hi": None, "wins": 0, "losses": 0, "ties": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    means = diffs[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    # Note: diffs = candidate - reference; negative favors candidate (less burned area)!
    return {
        "n": int(n),
        "mean": float(diffs.mean()),
        "median": float(np.median(diffs)),
        "iqr_lo": float(np.percentile(diffs, 25)),
        "iqr_hi": float(np.percentile(diffs, 75)),
        "ci_lo": float(lo),
        "ci_hi": float(hi),
        "wins_less_burned": int(np.sum(diffs < -1e-9)),
        "losses_more_burned": int(np.sum(diffs > 1e-9)),
        "ties": int(np.sum(np.abs(diffs) <= 1e-9)),
    }


def _save_fig(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(OUT_DIR / "BENCHMARK_RESULTS.csv")
    trajs = json.loads((OUT_DIR / "trajectories.json").read_text(encoding="utf-8"))
    burnmd_path = OUT_DIR / "burnmd_effectiveness.json"
    burnmd = json.loads(burnmd_path.read_text(encoding="utf-8")) if burnmd_path.exists() else None

    ta = df[df["track"] == "A_matched_legacy"].copy()
    tb = df[df["track"] == "B_logistics_ablation"].copy()
    tc = df[df["track"] == "C_weather_stress"].copy()
    td = df[df["track"] == "D_sensitivity"].copy()
    tm = df[df["track"] == "A_mcts_subset"].copy()

    # === 1. PAIRED COMPARISONS JSON ===
    comparisons: dict[str, Any] = {}
    pairs = [
        ("scheduler_v1", "rolling"),
        ("predictive_rollout_no_react", "rolling"),
        ("predictive_rollout_v1", "rolling"),
        ("predictive_robust_v1", "rolling"),
        ("predictive_rollout_v1", "scheduler_v1"),
        ("predictive_rollout_v1", "predictive_rollout_no_react"),
        ("predictive_robust_v1", "predictive_rollout_v1"),
        ("predictive_rollout_v1", "physics_only"),
        ("predictive_rollout_v1", "none"),
        ("rolling", "none"),
    ]
    for cohort in ("historical_2019_2023", "synthetic"):
        sub = ta[ta["cohort"] == cohort]
        piv = sub.pivot(index="scenario", columns="policy", values="burned_km2")
        c_dict: dict[str, Any] = {}
        for cand, ref in pairs:
            if cand in piv.columns and ref in piv.columns:
                c_dict[f"{cand}_minus_{ref}"] = paired_bootstrap((piv[cand] - piv[ref]).values)
        # Aggregate % reduction (consistent denominator = sum(none)).
        agg_red: dict[str, float] = {}
        mean_sc_red: dict[str, float] = {}
        none_sum = float(piv["none"].sum())
        for pol in piv.columns:
            avoided_sum = float((piv["none"] - piv[pol]).sum())
            agg_red[pol] = 100.0 * avoided_sum / none_sum if none_sum > 0 else 0.0
            mean_sc_red[pol] = float(sub[sub["policy"] == pol]["reduction_pct"].mean())
        comparisons[cohort] = {
            "n_scenarios": int(len(piv)),
            "aggregate_reduction_pct": agg_red,
            "mean_scenario_reduction_pct": mean_sc_red,
            "paired_burned_km2_diff_neg_favors_first": c_dict,
            "note": (
                "Development historical-input cohort (2019 train + 2023 val; NOT 2024 holdout or D20)."
                if cohort == "historical_2019_2023"
                else "Hand-designed synthetic control fixtures (descriptive only; not a population sample)."
            ),
        }

    # Also MCTS subset comparison vs rolling & predictive_rollout_v1!
    if not tm.empty:
        mcts_rows = []
        for _, r in tm.iterrows():
            ref_r = ta[(ta["scenario"] == r["scenario"]) & (ta["policy"] == "rolling")].iloc[0]
            ref_p = ta[(ta["scenario"] == r["scenario"]) & (ta["policy"] == "predictive_rollout_v1")].iloc[0]
            mcts_rows.append(
                {
                    "scenario": r["scenario"],
                    "cohort": r["cohort"],
                    "mcts": float(r["burned_km2"]),
                    "rolling": float(ref_r["burned_km2"]),
                    "pred_rollout": float(ref_p["burned_km2"]),
                    "mcts_minus_rolling": float(r["burned_km2"] - ref_r["burned_km2"]),
                    "mcts_minus_pred_rollout": float(r["burned_km2"] - ref_p["burned_km2"]),
                }
            )
        mdf = pd.DataFrame(mcts_rows)
        comparisons["mcts_subset"] = {
            "n_scenarios": int(len(mdf)),
            "mean_mcts_km2": float(mdf["mcts"].mean()),
            "mean_rolling_km2": float(mdf["rolling"].mean()),
            "mean_pred_rollout_km2": float(mdf["pred_rollout"].mean()),
            "mcts_minus_rolling": paired_bootstrap(mdf["mcts_minus_rolling"].values),
            "mcts_minus_pred_rollout": paired_bootstrap(mdf["mcts_minus_pred_rollout"].values),
        }

    # Logistics paired comparisons on Track B!
    if not tb.empty:
        log_comp: dict[str, Any] = {}
        for cfg_name in tb["fleet_config"].unique():
            sub_b = tb[tb["fleet_config"] == cfg_name]
            piv_b = sub_b.pivot(index="scenario", columns="policy", values="burned_km2").dropna()
            if "predictive_rollout_v1" in piv_b.columns and "rolling" in piv_b.columns:
                log_comp[cfg_name] = {
                    "n": int(len(piv_b)),
                    "mean_rolling_km2": float(piv_b["rolling"].mean()),
                    "mean_pred_rollout_km2": float(piv_b["predictive_rollout_v1"].mean()),
                    "pred_minus_rolling": paired_bootstrap((piv_b["predictive_rollout_v1"] - piv_b["rolling"]).values),
                }
        comparisons["track_b_logistics"] = log_comp

    # Weather stress paired comparisons on Track C!
    if not tc.empty:
        piv_c = tc.pivot(index="scenario", columns="policy", values="burned_km2")
        comparisons["track_c_weather_stress"] = {
            "n": int(len(piv_c)),
            "means_km2": {p: float(piv_c[p].mean()) for p in piv_c.columns},
            "robust_minus_rolling": paired_bootstrap((piv_c["predictive_robust_v1"] - piv_c["rolling"]).values),
            "robust_minus_pred": paired_bootstrap((piv_c["predictive_robust_v1"] - piv_c["predictive_rollout_v1"]).values),
        }

    (OUT_DIR / "PAIRED_COMPARISONS.json").write_text(json.dumps(comparisons, indent=2), encoding="utf-8")

    # === 2. FIGURES ===
    # Fig 01: Baseline Failure Causes (from Phase 8.2 pilot + Phase 4 rolling aniso)
    p82_csv = Path("reports/phase_8_2/pilot/matched_scenarios.csv")
    if p82_csv.exists():
        p82 = pd.read_csv(p82_csv)
        rl_sub = p82[p82["policy"] == "rl_assisted"]
        act_c = Counter()
        for s in rl_sub["actions"].dropna():
            for a in json.loads(s):
                act_c[a] += 1
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
        names = ["physics_only", "greedy", "rolling", "nearest"]
        vals = [act_c.get(i, 0) for i in range(4)]
        ax1.bar(names, vals, color=["#6c757d", "#17a2b8", "#d95f02", "#999999"])
        ax1.set_title("Phase 8.2 RL Action Distribution (n=168 decisions)")
        ax1.set_ylabel("Decisions Selected")
        for i, v in enumerate(vals):
            ax1.text(i, v + 2, str(v), ha="center", fontweight="bold")
        # Baseline Phase 8.2 rolling unreachable & utilization per scenario
        rol_p82 = p82[(p82["policy"] == "rolling_milp") & (p82["condition"] == "with_react")].sort_values("unreachable", ascending=False)
        ax2.barh(rol_p82["scenario"], rol_p82["unreachable"], color="#b2182b")
        ax2.set_title("Phase 8.2 Baseline Rolling: Unreachable Events")
        ax2.set_xlabel("Unreachable Planning Opportunities")
        rol_p82[["scenario", "unreachable", "utilisation", "budget_used", "aborts", "violations"]].to_csv(
            DATA_DIR / "fig01_baseline_failure_causes.csv", index=False
        )
        _save_fig(fig, "fig01_baseline_failure_causes.png")

    # Fig 02: Matched Policy Outcomes (Track A)
    pol_order = [
        "none",
        "physics_only",
        "rolling",
        "scheduler_v1",
        "predictive_rollout_no_react",
        "predictive_rollout_v1",
        "predictive_robust_v1",
    ]
    pol_labels = ["None", "PhysOnly", "Rolling", "Sched_v1", "Pred(NoR)", "Pred(R)", "Robust"]
    colors = ["#888888", "#6baed6", "#fd8d3c", "#31a354", "#2b8cbe", "#08519c", "#756bb1"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.3))
    fig2_rows = []
    for ax, (cohort, title) in zip(
        axes,
        [("synthetic", "Synthetic Panel (n=14)"), ("historical_2019_2023", "Historical 2019/2023 Dev (n=24)")],
    ):
        sub = ta[ta["cohort"] == cohort]
        means = [float(sub[sub["policy"] == p]["avoided_km2"].mean()) for p in pol_order]
        ax.bar(pol_labels, means, color=colors)
        ax.set_title(f"Mean Burned Area Avoided — {title}")
        ax.set_ylabel("Mean Avoided Area (km²)")
        ax.tick_params(axis="x", rotation=25)
        for i, v in enumerate(means):
            ax.text(i, v + max(0.002, max(means) * 0.02), f"{v:.3f}", ha="center", fontsize=7.5)
        for p, v in zip(pol_order, means):
            fig2_rows.append({"cohort": cohort, "policy": p, "mean_avoided_km2": v, "mean_burned_km2": float(sub[sub["policy"] == p]["burned_km2"].mean())})
    pd.DataFrame(fig2_rows).to_csv(DATA_DIR / "fig02_matched_policy_outcomes.csv", index=False)
    _save_fig(fig, "fig02_matched_policy_outcomes.png")

    # Fig 03: Paired Forest Plot (Delta vs Rolling MILP)
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.0))
    forest_keys = [
        ("scheduler_v1_minus_rolling", "Sched_v1 − Rolling"),
        ("predictive_rollout_no_react_minus_rolling", "Pred(NoR) − Rolling"),
        ("predictive_rollout_v1_minus_rolling", "Pred(R) − Rolling"),
        ("predictive_robust_v1_minus_rolling", "Robust − Rolling"),
        ("predictive_rollout_v1_minus_predictive_rollout_no_react", "Pred(R) − Pred(NoR)"),
    ]
    for ax, (cohort, title) in zip(
        axes, [("synthetic", "Synthetic (n=14)"), ("historical_2019_2023", "Historical 2019/2023 (n=24)")]
    ):
        cd = comparisons[cohort]["paired_burned_km2_diff_neg_favors_first"]
        ys = np.arange(len(forest_keys))
        for i, (k, lbl) in enumerate(forest_keys):
            s = cd[k]
            color = "#1b7837" if s["ci_hi"] < 0 else ("#b2182b" if s["ci_lo"] > 0 else "#444444")
            ax.errorbar(s["mean"], i, xerr=[[s["mean"] - s["ci_lo"]], [s["ci_hi"] - s["mean"]]], fmt="o", color=color, capsize=4)
        ax.axvline(0.0, color="black", linestyle="--", linewidth=1)
        ax.set_yticks(ys)
        ax.set_yticklabels([lbl for _, lbl in forest_keys])
        ax.invert_yaxis()
        ax.set_xlabel("Δ Burned Area (km²; negative favors first)")
        ax.set_title(title)
    _save_fig(fig, "fig03_paired_delta_vs_rolling.png")

    # Fig 04: Burned-area trajectories
    t_steps = np.arange(0, 73, 6) * 10.0 / 60.0  # hours
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    for ax, (cohort, title) in zip(
        axes, [("synthetic", "Mean Trajectory — Synthetic (n=14)"), ("historical_2019_2023", "Mean Trajectory — Historical (n=24)")]
    ):
        for pol, lbl, col, ls in [
            ("none", "No intervention", "#888888", "--"),
            ("rolling", "Rolling MILP", "#fd8d3c", "-."),
            ("scheduler_v1", "Scheduler v1", "#31a354", ":"),
            ("predictive_rollout_v1", "Predictive Rollout (R)", "#08519c", "-"),
            ("predictive_robust_v1", "Predictive Robust", "#756bb1", "-"),
        ]:
            arrs = [np.asarray(x["series_km2"], dtype=float) for x in trajs if x["cohort"] == cohort and x["policy"] == pol]
            if arrs:
                mat = np.vstack(arrs)
                ax.plot(t_steps[: mat.shape[1]], mat.mean(axis=0), label=lbl, color=col, linestyle=ls, linewidth=1.8)
        ax.set_title(title)
        ax.set_xlabel("Simulation Time (hours)")
        ax.set_ylabel("Mean Burned Area (km²)")
        ax.legend()
    _save_fig(fig, "fig04_burned_area_trajectories.png")

    # Fig 05: Candidate Selection Distribution & REACT Ablation
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.2))
    cand_c = Counter()
    for s in ta[ta["policy"] == "predictive_rollout_v1"]["selected_candidates_json"].dropna():
        for k, v in json.loads(s).items():
            cand_c[k] += int(v)
    if cand_c:
        items = cand_c.most_common()
        ax1.barh([k for k, _ in items], [v for _, v in items], color="#2171b5")
        ax1.invert_yaxis()
        ax1.set_title("predictive_rollout_v1 Selected Candidates (All 38 Cases)")
        ax1.set_xlabel("Replanning Cycles Selected")
    react_piv = ta[ta["policy"].isin(["predictive_rollout_no_react", "predictive_rollout_v1"])].pivot(
        index=["cohort", "scenario"], columns="policy", values="avoided_km2"
    )
    if not react_piv.empty:
        for cohort, col, mk in [("synthetic", "#2171b5", "o"), ("historical_2019_2023", "#d94801", "s")]:
            if cohort in react_piv.index.get_level_values(0):
                sub = react_piv.loc[cohort]
                ax2.scatter(sub["predictive_rollout_no_react"], sub["predictive_rollout_v1"], label=cohort, color=col, marker=mk, alpha=0.8)
        lim = max(0.1, float(react_piv.max().max()) * 1.1)
        ax2.plot([0, lim], [0, lim], "k--", linewidth=1)
        ax2.set_xlabel("Avoided km² — No REACT")
        ax2.set_ylabel("Avoided km² — With Frozen REACT")
        ax2.set_title("REACT Ablation inside Predictive Rollout")
        ax2.legend()
    _save_fig(fig, "fig05_candidate_selection_and_react_ablation.png")

    # Fig 06: Logistics & Fleet Composition Ablation (Track B)
    if not tb.empty:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
        cfgs = ["L1_ext_constraints_5unit", "L2_ext_tender_budget_neutral", "L3_ext_tender_plus_12kL"]
        short_cfgs = ["L1: ExtConstr\n(5-unit)", "L2: +Tender\n(budget-neutral)", "L3: +Tender\n(+12kL reserve)"]
        x = np.arange(len(cfgs))
        w = 0.35
        r_vals = [float(tb[(tb["fleet_config"] == c) & (tb["policy"] == "rolling")]["avoided_km2"].mean()) for c in cfgs]
        p_vals = [float(tb[(tb["fleet_config"] == c) & (tb["policy"] == "predictive_rollout_v1")]["avoided_km2"].mean()) for c in cfgs]
        ax1.bar(x - w / 2, r_vals, w, label="Rolling MILP", color="#fd8d3c")
        ax1.bar(x + w / 2, p_vals, w, label="Predictive Rollout", color="#08519c")
        ax1.set_xticks(x)
        ax1.set_xticklabels(short_cfgs)
        ax1.set_ylabel("Mean Avoided Area (km²)")
        ax1.set_title("Track B: Fleet & Logistics Ablation")
        ax1.legend()
        # Lifecycle friction metrics
        fric = tb[tb["policy"] == "predictive_rollout_v1"].groupby("fleet_config")[
            ["queue_wait_ticks", "wind_hold_ticks", "endurance_rest_ticks", "transfers_completed"]
        ].mean().reindex(cfgs).fillna(0)
        fric.plot(kind="bar", ax=ax2)
        ax2.set_xticklabels(short_cfgs, rotation=0)
        ax2.set_ylabel("Mean Count / Ticks per Episode")
        ax2.set_title("Logistics Friction & Mobile Tender Activity")
        tb.groupby(["fleet_config", "policy"])[
            ["burned_km2", "avoided_km2", "queue_wait_ticks", "wind_hold_ticks", "endurance_rest_ticks", "transfers_completed", "conservation_ok"]
        ].mean().to_csv(DATA_DIR / "fig06_logistics_ablation.csv")
        _save_fig(fig, "fig06_logistics_and_fleet_ablation.png")

    # Fig 07: Robustness (Track C) & Intervention Sensitivity (Track D)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.2))
    if not tc.empty:
        c_pols = ["none", "rolling", "predictive_rollout_v1", "predictive_robust_v1"]
        c_lbls = ["None", "Rolling", "Pred(R)", "Robust"]
        c_vals = [float(tc[tc["policy"] == p]["burned_km2"].mean()) for p in c_pols]
        ax1.bar(c_lbls, c_vals, color=["#888888", "#fd8d3c", "#08519c", "#756bb1"])
        ax1.set_title("Track C: Unannounced +30% Gust / 30° Veer (n=10)")
        ax1.set_ylabel("Mean Burned Area (km²)")
    if not td.empty:
        levels = ["low_0.6x", "nom_1.0x", "high_1.3x"]
        for pol, lbl, col in [("rolling", "Rolling MILP", "#fd8d3c"), ("predictive_rollout_v1", "Predictive Rollout", "#08519c")]:
            vals = [float(td[(td["fleet_config"] == lv) & (td["policy"] == pol)]["avoided_km2"].mean()) for lv in levels]
            ax2.plot(levels, vals, marker="o", label=lbl, color=col, linewidth=2)
        ax2.set_title("Track D: Intervention Strength Sensitivity (n=6)")
        ax2.set_ylabel("Mean Avoided Area (km²)")
        ax2.legend()
    _save_fig(fig, "fig07_robustness_and_sensitivity.png")

    # Fig 08: Runtime & Feasibility Classification Distribution
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    rt_pols = ["rolling", "scheduler_v1", "predictive_rollout_no_react", "predictive_rollout_v1", "predictive_robust_v1"]
    rt_lbls = ["Rolling", "Sched_v1", "Pred(NoR)", "Pred(R)", "Robust"]
    rt_vals = [float(ta[ta["policy"] == p]["wall_s"].mean()) for p in rt_pols]
    ax1.bar(rt_lbls, rt_vals, color=["#fd8d3c", "#31a354", "#2b8cbe", "#08519c", "#756bb1"])
    ax1.set_ylabel("Mean Wall-Clock Time / 12h Episode (s)")
    ax1.set_title("Runtime Comparison (CPU, 72 Ticks / 12 Replans)")
    for i, v in enumerate(rt_vals):
        ax1.text(i, v + 0.05, f"{v:.2f}s", ha="center", fontsize=8)
    feas_counts = ta[ta["policy"] == "predictive_rollout_v1"]["feasibility_status"].value_counts()
    if not feas_counts.empty:
        ax2.barh(feas_counts.index.str.replace("_", " "), feas_counts.values, color="#636363")
        ax2.invert_yaxis()
        ax2.set_xlabel("Episode Count (n=38)")
        ax2.set_title("End-of-Episode Feasibility Screening Status")
    _save_fig(fig, "fig08_runtime_and_feasibility.png")

    # Fig 09: BurnMD 2019 Fireline Effectiveness (R10)
    if burnmd and burnmd.get("summary_by_tolerance"):
        tols = ["50m", "100m", "200m"]
        cats = [("L_held_m", "Held", "#2ca25f"), ("L_breached_m", "Breached", "#de2d26"), ("L_not_engaged_m", "Not engaged", "#bdbdbd"), ("L_indeterminate_m", "Indeterminate", "#fec44f")]
        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        bottom = np.zeros(len(tols))
        for key, lbl, col in cats:
            vals = np.array([burnmd["summary_by_tolerance"][t][key] / 1000.0 for t in tols])
            ax.bar(tols, vals, bottom=bottom, label=lbl, color=col)
            bottom += vals
        ax.set_ylabel("Recorded Line Length (km, BurnMD 2019)")
        ax.set_xlabel("Spatial Tolerance Band (EPSG:5070)")
        ax.set_title("BurnMD 2019 Fireline Classification (n=10 fires; R10 Gannon et al.)")
        ax.legend(loc="upper right")
        _save_fig(fig, "fig09_burnmd_fireline_effectiveness.png")

    print("Generated all figures and PAIRED_COMPARISONS.json!")


if __name__ == "__main__":
    main()
