"""Phase 6.1 PREVENT: SHAP Explainability, Sensitivity Analysis & Scientific Figures.

Generates publication-grade figures in reports/phase_6_1/figures/:
  1. fig1_bias_and_exposure.png — Cube-center bias, exposure decay from t0, sub-grid 30m burnable effect
  2. fig2_model_comparison_forest.png — Paired delta AUC vs within_grid_rank_v1 (95% CIs) on 2019 CV, 2023 dev, 2014 fresh
  3. fig3_exposure_rings_and_geo.png — Skill at equal exposure distance rings & macro-region transfer
  4. fig4_ablations.png — Feature-group forward addition & leave-one-group-out ablation
  5. fig5_calibration_reliability.png — 10-bin reliability diagrams (2023 dev & 2014 fresh) + OOD flags
  6. fig6_shap_explainability.png — TreeSHAP global importance & beeswarm summary + dependence
  7. fig7_case_studies.png — Unbiased percentile-selected (p90 win / p50 median / p10 failure) spatial maps
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import matplotlib
import numpy as np
import pandas as pd
import shap

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from fireline.prevent.features import ALL_FEATURES
from fireline.prevent.model import LearnedPreventModel
from scripts.p61_train_cv import DATA_DIR, MODEL_DIR, OUT_DIR, build_tabular, load_year_cubes

FIG_DIR = OUT_DIR / "figures"

plt.rcParams.update({
    "figure.dpi": 160,
    "savefig.dpi": 160,
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def fig1_bias_and_exposure() -> None:
    bc = pd.read_csv(OUT_DIR / "bias_centering_2019.csv")
    ed = pd.read_csv(OUT_DIR / "bias_exposure_decay_2019.csv")
    fb = pd.read_csv(OUT_DIR / "bias_subgrid_burnable_2019.csv")

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 3.8))
    x = np.arange(len(bc))
    axes[0].plot(x, bc["p_any_final"] * 100, "o-", color="#c0392b", label="Naive final burn (incl. t0)")
    axes[0].plot(x, bc["p_post_issue_burn"] * 100, "s-", color="#2980b9", label="Post-issue burn (excl. t0)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"{i/10:.1f}" for i in range(len(bc))], fontsize=7.5)
    axes[0].set_xlabel("Normalized distance from cube center")
    axes[0].set_ylabel("Observed burn rate (%)")
    axes[0].set_title("A. Bounding-Box Centering Bias (2019)")
    axes[0].legend(frameon=True)

    xd = np.arange(len(ed))
    ax2 = axes[1]
    ax2.bar(xd, ed["p_post_burn"] * 100, color="#16a085", alpha=0.85, label="Final post-issue burn (%)")
    ax2.plot(xd, ed["p_48h_burn"] * 100, "o-", color="#e67e22", lw=1.6, label="48h post-issue burn (%)")
    ax2.set_xticks(xd)
    ax2.set_xticklabels(ed["dist_to_t0_m"], rotation=38, ha="right", fontsize=7)
    ax2.set_ylabel("Observed burn rate (%)")
    ax2.set_title("B. Fire Exposure Decay from t0 (2019)")
    ax2.legend(loc="upper right", frameon=True, fontsize=7.5)

    xf = np.arange(len(fb))
    axes[2].bar(xf, fb["p_post_burn"] * 100, color="#8e44ad", alpha=0.85)
    for i, r in fb.iterrows():
        axes[2].text(i, r["p_post_burn"] * 100 + 0.3, f"{r['p_post_burn']*100:.1f}%", ha="center", fontsize=7.5)
    axes[2].set_xticks(xf)
    axes[2].set_xticklabels(fb["frac_burnable_bin"], rotation=25, ha="right", fontsize=7.5)
    axes[2].set_ylabel("Observed 300 m burn rate (%)")
    axes[2].set_title("C. Mixed-Pixel 30m Burnable Fraction (2019)")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_bias_and_exposure.png", bbox_inches="tight")
    plt.close(fig)


def fig2_model_comparison_forest(selected_models: list[str]) -> None:
    d23 = pd.read_csv(OUT_DIR / "eval_dev_2023_summary.csv")
    d14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_summary.csv")
    d19 = pd.read_csv(OUT_DIR / "cv_2019_results.csv")

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 5.2), sharey=True)
    panels = [
        ("2019 Spatial CV (5-fold)", d19, "wf_d_auc", "wf_d_auc_lo", "wf_d_auc_hi", "#2c3e50"),
        ("2023 Dev Eval (Wildfire)", d23[d23["slice"] == "wildfire_all"], "d_auc", "d_auc_lo", "d_auc_hi", "#2980b9"),
        ("2014 Fresh Eval (Wildfire)", d14[d14["slice"] == "wildfire_all"], "d_auc", "d_auc_lo", "d_auc_hi", "#16a085"),
    ]
    y_pos = np.arange(len(selected_models))
    for ax, (title, df, dc, lo_c, hi_c, col) in zip(axes, panels):
        ax.axvline(0.0, color="#c0392b", linestyle="--", linewidth=1.2, label="Baseline (within_grid_rank_v1)")
        for i, mn in enumerate(selected_models):
            sub = df[df["model"] == mn]
            if len(sub) == 0 or pd.isna(sub.iloc[0].get(dc, np.nan)):
                continue
            r = sub.iloc[0]
            delta = float(r[dc])
            lo = float(r[lo_c])
            hi = float(r[hi_c])
            ax.errorbar(delta, i, xerr=[[delta - lo], [hi - delta]], fmt="o", color=col, capsize=3, markersize=5, lw=1.4)
            ax.text(hi + 0.004, i, f"{delta:+.3f}", va="center", fontsize=7.5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(selected_models, fontsize=8)
        ax.set_xlabel("Paired Δ Within-Incident ROC-AUC\n(vs within_grid_rank_v1, 95% CI)")
        ax.set_title(title)
        ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_model_comparison_forest.png", bbox_inches="tight")
    plt.close(fig)


def fig3_rings_and_geo(core_model: str, ext_model: str) -> None:
    r23 = pd.read_csv(OUT_DIR / "eval_dev_2023_rings.csv")
    r14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_rings.csv")
    geo = pd.read_csv(OUT_DIR / "lmro_geo_transfer_2019.csv")

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.2))
    palette = {
        "within_grid_rank_v1": ("#7f8c8d", "--", "o"),
        "rothermel_ros_head": ("#e67e22", ":", "^"),
        core_model: ("#2980b9", "-", "s"),
        ext_model: ("#16a085", "-", "D"),
    }
    ring_order = ["(0,600]", "(600,1200]", "(1200,2400]", "(2400,4800]", ">4800"]
    for ax, df, title in ((axes[0], r23, "A. Equal-Exposure Rings (2023 Dev WF)"), (axes[1], r14, "B. Equal-Exposure Rings (2014 Fresh WF)")):
        for mn, (col, ls, mk) in palette.items():
            sub = df[df["model"] == mn].set_index("ring_m")
            xs, ys = [], []
            for i, rl in enumerate(ring_order):
                if rl in sub.index and pd.notna(sub.loc[rl, "inc_auc"]):
                    xs.append(i)
                    ys.append(float(sub.loc[rl, "inc_auc"]))
            if xs:
                ax.plot(xs, ys, linestyle=ls, marker=mk, color=col, lw=1.6, markersize=5, label=mn)
        ax.axhline(0.5, color="#bdc3c7", lw=0.8)
        ax.set_xticks(range(len(ring_order)))
        ax.set_xticklabels(ring_order, rotation=28, ha="right", fontsize=7.5)
        ax.set_xlabel("Distance from t0 fire perimeter (m)")
        ax.set_ylabel("Mean Within-Incident ROC-AUC")
        ax.set_title(title)
        ax.legend(fontsize=7.2, frameon=True)

    # Panel C: LMRO geographic transfer (2019)
    xg = np.arange(len(geo))
    w = 0.25
    axes[2].bar(xg - w, geo["base_rank_auc"], w, color="#95a5a6", label="within_grid_rank_v1")
    axes[2].bar(xg, geo["lgbm_core_exp_auc"], w, color="#2980b9", label="lgbm_core_exp")
    axes[2].bar(xg + w, geo["lgbm_ext_exp_auc"], w, color="#16a085", label="lgbm_ext_exp")
    axes[2].axhline(0.5, color="#bdc3c7", lw=0.8)
    axes[2].set_xticks(xg)
    axes[2].set_xticklabels([f"{r.macro_region}\n(n={int(r.n_wf_incidents)})" for r in geo.itertuples()], rotation=32, ha="right", fontsize=7)
    axes[2].set_ylabel("Mean Within-Incident ROC-AUC")
    axes[2].set_title("C. Leave-Macro-Region-Out Transfer (2019)")
    axes[2].legend(fontsize=7.2, frameon=True)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_exposure_rings_and_geo.png", bbox_inches="tight")
    plt.close(fig)


def fig4_ablations() -> None:
    ab = pd.read_csv(OUT_DIR / "ablations_2019.csv")
    fwd = ab[ab["kind"] == "forward"]
    logo = ab[ab["kind"] == "logo"].sort_values("delta_auc_vs_full")

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.2))
    xf = np.arange(len(fwd))
    axes[0].plot(xf, fwd["wf_inc_auc"], "o-", color="#2980b9", lw=1.8, label="All unburned valid")
    axes[0].plot(xf, fwd["wf_exp1200_auc"], "s--", color="#16a085", lw=1.5, label="Exposed <=1.2 km")
    axes[0].set_xticks(xf)
    axes[0].set_xticklabels([s.replace("add_", "+") for s in fwd["experiment"]], rotation=35, ha="right", fontsize=7.5)
    axes[0].set_ylabel("Within-Incident ROC-AUC (2019 5-fold CV)")
    axes[0].set_title("A. Cumulative Feature-Group Addition")
    axes[0].legend(frameon=True)

    xl = np.arange(len(logo))
    colors = ["#c0392b" if d < 0 else "#27ae60" for d in logo["delta_auc_vs_full"]]
    axes[1].barh(xl, logo["delta_auc_vs_full"], color=colors, alpha=0.85)
    axes[1].axvline(0.0, color="#2c3e50", lw=1.0)
    axes[1].set_yticks(xl)
    axes[1].set_yticklabels([s.replace("drop_", "−") for s in logo["experiment"]], fontsize=8)
    axes[1].set_xlabel("Δ Within-Incident ROC-AUC when group removed")
    axes[1].set_title("B. Leave-One-Group-Out Ablation (vs Full 75/all)")
    axes[1].invert_yaxis()

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_ablations.png", bbox_inches="tight")
    plt.close(fig)


def fig5_calibration() -> None:
    rel23 = pd.read_csv(OUT_DIR / "eval_dev_2023_reliability.csv")
    rel14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_reliability.csv")
    show = [("logistic_core_exp", "#7f8c8d"), ("lgbm_core_exp", "#2980b9"), ("lgbm_ext_exp", "#16a085"), ("lgbm_ext_unw", "#e67e22"), ("dilated_net_ext", "#8e44ad")]

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.4))
    for ax, df, title in ((axes[0], rel23, "A. Reliability Diagram (2023 Dev WF)"), (axes[1], rel14, "B. Reliability Diagram (2014 Fresh WF)")):
        ax.plot([0, 1], [0, 1], "--", color="#2c3e50", lw=1.0, label="Perfect calibration")
        for mn, col in show:
            sub = df[(df["model"] == mn) & (df["n"] >= 30)]
            if len(sub) == 0:
                continue
            ece = float(sub["ece10"].iloc[0])
            ax.plot(sub["mean_prob"], sub["obs_rate"], "o-", color=col, lw=1.5, markersize=4.5, label=f"{mn} (ECE={ece:.3f})")
        ax.set_xlim(0, 0.85)
        ax.set_ylim(0, 0.85)
        ax.set_xlabel("Mean predicted conditional susceptibility")
        ax.set_ylabel("Observed post-issue burn fraction")
        ax.set_title(title)
        ax.legend(fontsize=7.2, frameon=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig5_calibration_reliability.png", bbox_inches="tight")
    plt.close(fig)


def fig6_shap(model_name: str = "lgbm_ext_exp") -> dict[str, Any]:
    mdir = MODEL_DIR / model_name
    spec = json.loads((mdir / "model_spec.json").read_text())
    bst = lgb.Booster(model_file=str(mdir / spec["artifact_file"]))
    feat_names = list(spec["features"])

    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    meta_23 = inv[(inv["year"] == 2023) & (inv["status"] == "ok") & (inv["incid_type"] == "Wildfire")].reset_index(drop=True)
    cubes23 = load_year_cubes(2023, meta_23)
    fidx = np.array([ALL_FEATURES.index(k) for k in feat_names], dtype=np.int32)
    tab23 = build_tabular(cubes23, fidx)
    rng = np.random.default_rng(2026)
    sel = rng.choice(len(tab23["y"]), size=min(4000, len(tab23["y"])), replace=False)
    Xs = tab23["X"][sel]
    df_x = pd.DataFrame(Xs, columns=feat_names)

    explainer = shap.TreeExplainer(bst)
    shap_vals = explainer.shap_values(df_x)
    if isinstance(shap_vals, list):
        shap_vals = shap_vals[1]
    mean_abs = np.abs(shap_vals).mean(axis=0)
    imp_df = pd.DataFrame({"feature": feat_names, "mean_abs_shap": mean_abs}).sort_values("mean_abs_shap", ascending=False)
    imp_df.to_csv(OUT_DIR / f"shap_importance_{model_name}_2023wf.csv", index=False)

    top_k = 18
    fig = plt.figure(figsize=(12.2, 5.4))
    ax1 = fig.add_subplot(1, 2, 1)
    top = imp_df.head(top_k).iloc[::-1]
    ax1.barh(top["feature"], top["mean_abs_shap"], color="#16a085", alpha=0.9)
    ax1.set_xlabel("Mean |SHAP value| (log-odds contribution)")
    ax1.set_title(f"A. Top {top_k} Global Drivers ({model_name}, 2023 WF)")

    ax2 = fig.add_subplot(1, 2, 2)
    plt.sca(ax2)
    shap.summary_plot(shap_vals, df_x, max_display=top_k, show=False, plot_size=None)
    ax2.set_title("B. SHAP Beeswarm (Direction of Effect)")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_shap_explainability.png", bbox_inches="tight")
    plt.close(fig)
    return {"top_10": imp_df.head(10).to_dict(orient="records"), "n_sample": int(len(sel))}


def fig7_case_studies(model_name: str = "lgbm_ext_exp") -> list[dict[str, Any]]:
    """Unbiased percentile selection: p90 win, p50 median, p10 failure on 2023 dev Wildfire."""
    pi = pd.read_csv(OUT_DIR / "eval_dev_2023_per_incident_wf.csv")
    col = f"{model_name}_auc"
    pi = pi.dropna(subset=[col, "base_auc"]).copy()
    pi = pi[pi["n_pos"] >= 8].copy()  # require visible burn patch for informative map
    pi["delta"] = pi[col] - pi["base_auc"]
    pi = pi.sort_values("delta").reset_index(drop=True)
    picks = [
        ("p90_win", pi.iloc[int(0.90 * (len(pi) - 1))]),
        ("p50_median", pi.iloc[int(0.50 * (len(pi) - 1))]),
        ("p10_failure", pi.iloc[int(0.10 * (len(pi) - 1))]),
    ]

    mdl = LearnedPreventModel(MODEL_DIR / model_name)
    fidx = np.array([ALL_FEATURES.index(k) for k in mdl.features], dtype=np.int32)
    fine_i = ALL_FEATURES.index("fine_load_tac")

    fig, axes = plt.subplots(3, 5, figsize=(15.5, 9.2))
    chosen_meta = []
    for r_i, (label, row) in enumerate(picks):
        eid = str(row["event_id"])
        with np.load(DATA_DIR / "cubes_2023" / f"{eid}.npz") as d:
            feats = d["features"]
            bv = d["burnable_valid"]
            yi = d["y_init"]
            yf = d["y_final"]
            vf = d["valid_final_any"]
            br = d["base_within_grid_rank_v1"]
        m_eval = vf & (~yi) & bv
        stack = feats[fidx]
        pred_map = np.full(bv.shape, np.nan, dtype=np.float32)
        ood_map = np.full(bv.shape, np.nan, dtype=np.float32)
        if bv.any():
            _, p, ood = mdl.predict_matrix(stack[:, bv].T, calibrated=True)
            pred_map[bv] = p
            ood_map[bv] = ood

        # Percentile map for fair visual scale
        from scipy.stats import rankdata

        pred_pct = np.full(bv.shape, np.nan, dtype=np.float32)
        if m_eval.sum() >= 2:
            pred_pct[m_eval] = 100.0 * (rankdata(pred_map[m_eval]) - 0.5) / m_eval.sum()

        # Error map at top-20% susceptibility threshold
        err = np.zeros(bv.shape, dtype=np.int8)
        if m_eval.sum() >= 2:
            thr = float(np.nanpercentile(pred_map[m_eval], 80))
            hi = m_eval & (pred_map >= thr)
            err[hi & yf] = 1  # TP
            err[hi & (~yf)] = 2  # FP
            err[m_eval & (~hi) & yf] = 3  # FN
        err[yi] = 4  # initial t0 fire

        # Plot 5 panels
        im0 = axes[r_i, 0].imshow(np.where(bv, feats[fine_i], np.nan), cmap="YlGn", interpolation="nearest")
        axes[r_i, 0].set_title(f"{label}: {eid}\nFine fuel load (t/ac)" if r_i == 0 else f"{label}: {eid}")
        plt.colorbar(im0, ax=axes[r_i, 0], fraction=0.046, pad=0.04)

        im1 = axes[r_i, 1].imshow(np.where(m_eval, br, np.nan), cmap="magma_r", vmin=0, vmax=100, interpolation="nearest")
        axes[r_i, 1].set_title(f"Baseline Rank\nAUC={row['base_auc']:.3f}")
        plt.colorbar(im1, ax=axes[r_i, 1], fraction=0.046, pad=0.04)

        im2 = axes[r_i, 2].imshow(pred_pct, cmap="magma_r", vmin=0, vmax=100, interpolation="nearest")
        axes[r_i, 2].set_title(f"{model_name} Pct\nAUC={row[col]:.3f} (Δ={row['delta']:+.3f})")
        plt.colorbar(im2, ax=axes[r_i, 2], fraction=0.046, pad=0.04)

        obs = np.zeros(bv.shape, dtype=np.int8)
        obs[yf & m_eval] = 1
        obs[yi] = 2
        cmap_obs = ListedColormap(["#ecf0f1", "#e74c3c", "#2c3e50"])
        axes[r_i, 3].imshow(obs, cmap=cmap_obs, vmin=0, vmax=2, interpolation="nearest")
        axes[r_i, 3].set_title(f"Observed Burn\n(grey=t0, red=post n={int(row['n_pos'])})")

        cmap_err = ListedColormap(["#ecf0f1", "#27ae60", "#f39c12", "#c0392b", "#2c3e50"])
        axes[r_i, 4].imshow(err, cmap=cmap_err, vmin=0, vmax=4, interpolation="nearest")
        axes[r_i, 4].set_title("Top-20% Errors\n(grn=TP org=FP red=FN)")

        for ax in axes[r_i]:
            ax.set_xticks([])
            ax.set_yticks([])

        chosen_meta.append({
            "label": label,
            "event_id": eid,
            "n_pos": int(row["n_pos"]),
            "base_auc": float(row["base_auc"]),
            "model_auc": float(row[col]),
            "delta_auc": float(row["delta"]),
        })

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig7_case_studies.png", bbox_inches="tight")
    plt.close(fig)
    (OUT_DIR / "case_studies_meta.json").write_text(json.dumps(chosen_meta, indent=2), encoding="utf-8")
    return chosen_meta


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig1_bias_and_exposure()
    print("Saved fig1_bias_and_exposure.png", flush=True)

    selected = [
        "rothermel_ros_head",
        "logistic_core_exp",
        "lgbm_core_unw",
        "lgbm_core_exp",
        "lgbm_core_pu",
        "lgbm_core_rank",
        "xgb_core_exp",
        "dilated_net_core",
        "unet_core",
        "lgbm_ext_unw",
        "lgbm_ext_exp",
        "lgbm_ext_rank",
        "xgb_ext_exp",
        "dilated_net_ext",
        "unet_ext",
    ]
    fig2_model_comparison_forest(selected)
    print("Saved fig2_model_comparison_forest.png", flush=True)
    fig3_rings_and_geo("lgbm_core_exp", "lgbm_ext_exp")
    print("Saved fig3_exposure_rings_and_geo.png", flush=True)
    fig4_ablations()
    print("Saved fig4_ablations.png", flush=True)
    fig5_calibration()
    print("Saved fig5_calibration_reliability.png", flush=True)
    shap_info = fig6_shap("lgbm_ext_exp")
    print("Saved fig6_shap_explainability.png", flush=True)
    cases = fig7_case_studies("lgbm_ext_exp")
    print("Saved fig7_case_studies.png", flush=True)
    (OUT_DIR / "explainability_summary.json").write_text(json.dumps({"shap": shap_info, "cases": cases}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
