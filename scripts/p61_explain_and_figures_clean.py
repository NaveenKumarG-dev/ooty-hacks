"""Generate Phase 6.1 SHAP explainability, unbiased case studies, and 7 publication figures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import matplotlib
import numpy as np
import pandas as pd
import shap
import torch
from scipy.special import expit
from scipy.stats import rankdata

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from fireline.prevent.features import ALL_FEATURES
from fireline.prevent.model import LearnedPreventModel
from scripts.p61_train_clean import DATA_DIR, MODEL_DIR, OUT_DIR, build_tabular, load_year_cubes

FIG_DIR = OUT_DIR / "figures"
plt.rcParams.update({
    "figure.dpi": 160, "savefig.dpi": 160, "font.size": 9,
    "axes.titlesize": 10, "axes.labelsize": 9, "legend.fontsize": 7.5,
    "axes.grid": True, "grid.alpha": 0.25,
    "axes.spines.top": False, "axes.spines.right": False,
})


def fig1_bias_and_exposure() -> None:
    bc = pd.read_csv(OUT_DIR / "bias_centering_2019.csv")
    ed = pd.read_csv(OUT_DIR / "bias_exposure_decay_2019.csv")
    fb = pd.read_csv(OUT_DIR / "bias_subgrid_burnable_2019.csv")
    fig, axes = plt.subplots(1, 3, figsize=(13.8, 3.8))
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
    axes[1].bar(xd, ed["p_post_burn"] * 100, color="#16a085", alpha=0.85, label="Final post-issue (%)")
    axes[1].plot(xd, ed["p_48h_burn"] * 100, "o-", color="#e67e22", lw=1.6, label="48 h post-issue (%)")
    axes[1].set_xticks(xd)
    axes[1].set_xticklabels(ed["dist_to_t0_m"], rotation=38, ha="right", fontsize=7)
    axes[1].set_ylabel("Observed burn rate (%)")
    axes[1].set_title("B. Fire Exposure Decay from t0 (2019)")
    axes[1].legend(frameon=True)

    xf = np.arange(len(fb))
    axes[2].bar(xf, fb["p_post_burn"] * 100, color="#8e44ad", alpha=0.85)
    for i, r in fb.iterrows():
        axes[2].text(i, r["p_post_burn"] * 100 + 0.3, f"{r['p_post_burn']*100:.1f}%", ha="center", fontsize=7.5)
    axes[2].set_xticks(xf)
    axes[2].set_xticklabels(fb["frac_burnable_bin"], rotation=25, ha="right", fontsize=7.5)
    axes[2].set_ylabel("Observed 300 m burn rate (%)")
    axes[2].set_title("C. Mixed-Pixel 30 m Burnable Fraction (2019)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_bias_and_exposure.png", bbox_inches="tight")
    plt.close(fig)


def fig2_forest() -> None:
    d19 = pd.read_csv(OUT_DIR / "cv_2019_clean_results.csv")
    d23 = pd.read_csv(OUT_DIR / "eval_dev_2023_summary.csv")
    d14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_summary.csv")
    models = [
        "rothermel_ros_head", "rothermel_ir", "logistic_static", "logistic_core_sp",
        "logistic_ext_sp", "lgbm_static", "lgbm_core_sp_wf", "lgbm_ext_pu",
        "xgb_core_sp", "xgb_ext_sp", "dilated_net_core_sp", "dilated_net_ext_sp",
        "unet_core_sp", "unet_ext_sp",
    ]
    fig, axes = plt.subplots(1, 3, figsize=(14.8, 5.4), sharey=True)
    panels = [
        ("2019 Spatial CV (WF, 5-fold)", d19, "wf_d_auc", "wf_d_auc_lo", "wf_d_auc_hi", "#2c3e50"),
        ("2023 Dev Eval (WF, n=166)", d23[d23["slice"] == "wildfire_all"], "d_auc", "d_auc_lo", "d_auc_hi", "#2980b9"),
        ("2014 Fresh Eval (WF, n=178)", d14[d14["slice"] == "wildfire_all"], "d_auc", "d_auc_lo", "d_auc_hi", "#16a085"),
    ]
    for ax, (title, df, dc, lo_c, hi_c, col) in zip(axes, panels):
        ax.axvline(0.0, color="#c0392b", linestyle="--", lw=1.2)
        for i, mn in enumerate(models):
            sub = df[df["model"] == mn]
            if len(sub) == 0 or pd.isna(sub.iloc[0].get(dc, np.nan)):
                continue
            r = sub.iloc[0]
            delta = float(r[dc])
            lo = r.get(lo_c, np.nan)
            hi = r.get(hi_c, np.nan)
            if pd.notna(lo) and pd.notna(hi):
                ax.errorbar(delta, i, xerr=[[delta - float(lo)], [float(hi) - delta]], fmt="o", color=col, capsize=3, markersize=4.8, lw=1.3)
                ax.text(float(hi) + 0.004, i, f"{delta:+.3f}", va="center", fontsize=7.2)
            else:
                ax.plot(delta, i, "s", color=col, markersize=4.8)
                ax.text(delta + 0.004, i, f"{delta:+.3f}", va="center", fontsize=7.2)
        ax.set_yticks(range(len(models)))
        ax.set_yticklabels(models, fontsize=7.8)
        ax.set_xlabel("Paired Δ Within-Incident ROC-AUC\n(vs within_grid_rank_v1, 95% CI)")
        ax.set_title(title)
        ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_model_comparison_forest.png", bbox_inches="tight")
    plt.close(fig)


def fig3_rings_and_geo() -> None:
    r23 = pd.read_csv(OUT_DIR / "eval_dev_2023_rings.csv")
    r14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_rings.csv")
    geo = pd.read_csv(OUT_DIR / "lmro_geo_transfer_2019.csv")
    fig, axes = plt.subplots(1, 3, figsize=(14.6, 4.2))
    pal = {
        "within_grid_rank_v1": ("#7f8c8d", "--", "o"),
        "logistic_core_sp": ("#e67e22", ":", "^"),
        "lgbm_core_sp_wf": ("#2980b9", "-", "s"),
        "dilated_net_core_sp": ("#8e44ad", "-.", "v"),
        "unet_core_sp": ("#16a085", "-", "D"),
    }
    ring_order = ["(0,600]", "(600,1200]", "(1200,2400]", "(2400,4800]", ">4800"]
    for ax, df, title in ((axes[0], r23, "A. Equal-Exposure Rings (2023 Dev WF)"), (axes[1], r14, "B. Equal-Exposure Rings (2014 Fresh WF)")):
        for mn, (col, ls, mk) in pal.items():
            sub = df[df["model"] == mn].set_index("ring_m")
            xs, ys = [i for i, rl in enumerate(ring_order) if rl in sub.index], [float(sub.loc[rl, "inc_auc"]) for rl in ring_order if rl in sub.index]
            if xs:
                ax.plot(xs, ys, linestyle=ls, marker=mk, color=col, lw=1.6, markersize=4.8, label=mn)
        ax.axhline(0.5, color="#bdc3c7", lw=0.8)
        ax.set_xticks(range(len(ring_order)))
        ax.set_xticklabels(ring_order, rotation=28, ha="right", fontsize=7.5)
        ax.set_xlabel("Distance from t0 fire perimeter (m)")
        ax.set_ylabel("Mean Within-Incident ROC-AUC")
        ax.set_title(title)
        ax.legend(fontsize=7.0, frameon=True)

    xg = np.arange(len(geo))
    w = 0.25
    axes[2].bar(xg - w, geo["base_rank_auc"], w, color="#95a5a6", label="within_grid_rank_v1")
    axes[2].bar(xg, geo["lgbm_core_sp_auc"], w, color="#2980b9", label="lgbm_core_sp")
    axes[2].bar(xg + w, geo["lgbm_ext_pu_auc"], w, color="#16a085", label="lgbm_ext_pu")
    axes[2].axhline(0.5, color="#bdc3c7", lw=0.8)
    axes[2].set_xticks(xg)
    axes[2].set_xticklabels([f"{r.macro_region}\n(n={int(r.n_wf_incidents)})" for r in geo.itertuples()], rotation=32, ha="right", fontsize=6.8)
    axes[2].set_ylabel("Mean Within-Incident ROC-AUC")
    axes[2].set_title("C. Leave-Macro-Region-Out Transfer (2019)")
    axes[2].legend(fontsize=7.0, frameon=True)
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
    axes[0].set_ylabel("Within-Incident ROC-AUC (2019 CV)")
    axes[0].set_title("A. Cumulative Feature-Group Addition (lgbm_ext_pu)")
    axes[0].legend(frameon=True)

    xl = np.arange(len(logo))
    cols = ["#c0392b" if d < 0 else "#27ae60" for d in logo["delta_auc_vs_full"]]
    axes[1].barh(xl, logo["delta_auc_vs_full"], color=cols, alpha=0.85)
    axes[1].axvline(0.0, color="#2c3e50", lw=1.0)
    axes[1].set_yticks(xl)
    axes[1].set_yticklabels([s.replace("drop_", "−") for s in logo["experiment"]], fontsize=8)
    axes[1].set_xlabel("Δ Within-Incident ROC-AUC when removed")
    axes[1].set_title("B. Leave-One-Group-Out Ablation (EXT_SP, 66 feats)")
    axes[1].invert_yaxis()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_ablations.png", bbox_inches="tight")
    plt.close(fig)


def fig5_calibration() -> None:
    r23 = pd.read_csv(OUT_DIR / "eval_dev_2023_reliability.csv")
    r14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_reliability.csv")
    show = [("logistic_core_sp", "#e67e22"), ("lgbm_ext_pu", "#2980b9"), ("xgb_ext_sp", "#7f8c8d"), ("dilated_net_core_sp", "#8e44ad"), ("unet_core_sp", "#16a085"), ("unet_ext_sp", "#c0392b")]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))
    for ax, df, title in ((axes[0], r23, "A. Reliability Diagram (2023 Dev WF)"), (axes[1], r14, "B. Reliability Diagram (2014 Fresh WF)")):
        ax.plot([0, 1], [0, 1], "--", color="#2c3e50", lw=1.0, label="Perfect calibration")
        for mn, col in show:
            sub = df[(df["model"] == mn) & (df["n"] >= 50)]
            if len(sub):
                ece = float(sub["ece10"].iloc[0])
                ax.plot(sub["mean_prob"], sub["obs_rate"], "o-", color=col, lw=1.5, markersize=4.5, label=f"{mn} (ECE={ece:.3f})")
        ax.set_xlim(0, 0.7)
        ax.set_ylim(0, 0.7)
        ax.set_xlabel("Mean predicted conditional susceptibility")
        ax.set_ylabel("Observed post-issue burn fraction")
        ax.set_title(title)
        ax.legend(fontsize=7.0, frameon=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig5_calibration_reliability.png", bbox_inches="tight")
    plt.close(fig)


def fig6_shap(model_name: str = "lgbm_core_sp_wf") -> dict[str, Any]:
    mdir = MODEL_DIR / model_name
    spec = json.loads((mdir / "model_spec.json").read_text())
    bst = lgb.Booster(model_file=str(mdir / spec["artifact_file"]))
    feat_names = list(spec["features"])
    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    meta23 = inv[(inv["year"] == 2023) & (inv["status"] == "ok") & (inv["incid_type"] == "Wildfire")].reset_index(drop=True)
    tab23 = build_tabular(load_year_cubes(2023, meta23))
    fidx = np.array([ALL_FEATURES.index(k) for k in feat_names], dtype=np.int32)
    rng = np.random.default_rng(2026)
    sel = rng.choice(len(tab23["y"]), size=min(4000, len(tab23["y"])), replace=False)
    df_x = pd.DataFrame(tab23["X"][sel][:, fidx], columns=feat_names)
    sv = shap.TreeExplainer(bst).shap_values(df_x)
    if isinstance(sv, list):
        sv = sv[1]
    imp = pd.DataFrame({"feature": feat_names, "mean_abs_shap": np.abs(sv).mean(axis=0)}).sort_values("mean_abs_shap", ascending=False)
    imp.to_csv(OUT_DIR / f"shap_importance_{model_name}_2023wf.csv", index=False)

    fig = plt.figure(figsize=(12.6, 5.5))
    ax1 = fig.add_subplot(1, 2, 1)
    top = imp.head(16).iloc[::-1]
    ax1.barh(top["feature"], top["mean_abs_shap"], color="#16a085", alpha=0.9)
    ax1.set_xlabel("Mean |SHAP| (log-odds contribution)")
    ax1.set_title(f"A. Top 16 Drivers ({model_name}, 2023 WF)")
    ax2 = fig.add_subplot(1, 2, 2)
    plt.sca(ax2)
    shap.summary_plot(sv, df_x, max_display=16, show=False, plot_size=None)
    ax2.set_title("B. SHAP Beeswarm (Effect Direction)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_shap_explainability.png", bbox_inches="tight")
    plt.close(fig)
    return {"model": model_name, "n_sample": int(len(sel)), "top_12": imp.head(12).to_dict(orient="records")}


def fig7_cases(model_name: str = "unet_core_sp") -> list[dict[str, Any]]:
    pi = pd.read_csv(OUT_DIR / "eval_dev_2023_per_incident_wf.csv")
    col = f"{model_name}_auc"
    pi = pi.dropna(subset=[col, "base_auc"]).copy()
    pi = pi[pi["n_pos"] >= 10].copy()
    pi["delta"] = pi[col] - pi["base_auc"]
    pi = pi.sort_values("delta").reset_index(drop=True)
    picks = [("p90_win", pi.iloc[int(0.90 * (len(pi) - 1))]), ("p50_median", pi.iloc[int(0.50 * (len(pi) - 1))]), ("p10_failure", pi.iloc[int(0.10 * (len(pi) - 1))])]

    mdl = LearnedPreventModel(MODEL_DIR / model_name)
    fidx = np.array([ALL_FEATURES.index(k) for k in mdl.features], dtype=np.int32)
    med, mean, std = mdl.fill_medians, mdl.scaler_mean, np.maximum(mdl.scaler_std, 1e-8)
    a, b = mdl.calibration
    fine_i = ALL_FEATURES.index("fine_load_tac")

    fig, axes = plt.subplots(3, 5, figsize=(15.5, 9.2))
    out_meta = []
    for ri, (lbl, row) in enumerate(picks):
        eid = str(row["event_id"])
        with np.load(DATA_DIR / "cubes_2023" / f"{eid}.npz") as d:
            feats, bv, yi, yf, vf, br = d["features"], d["burnable_valid"], d["y_init"], d["y_final"], d["valid_final_any"], d["base_within_grid_rank_v1"]
        m_eval = vf & (~yi) & bv
        x_chw = feats[fidx].astype(np.float64)
        xf = np.where(np.isfinite(x_chw), x_chw, med[:, None, None])
        xs = np.clip((xf - mean[:, None, None]) / std[:, None, None], -8, 8).astype(np.float32)
        with torch.no_grad():
            z = mdl._torch_net(torch.from_numpy(xs[None])).numpy()[0]
        pm = expit(a * z + b)
        pp = np.full(bv.shape, np.nan, dtype=np.float32)
        err = np.zeros(bv.shape, dtype=np.int8)
        if m_eval.sum() >= 2:
            pp[m_eval] = 100.0 * (rankdata(pm[m_eval]) - 0.5) / m_eval.sum()
            thr = float(np.nanpercentile(pm[m_eval], 80))
            hi = m_eval & (pm >= thr)
            err[hi & yf] = 1; err[hi & (~yf)] = 2; err[m_eval & (~hi) & yf] = 3
        err[yi] = 4

        im0 = axes[ri, 0].imshow(np.where(bv, feats[fine_i], np.nan), cmap="YlGn", interpolation="nearest")
        axes[ri, 0].set_title(f"{lbl}: {eid}\nFine fuel load (t/ac)" if ri == 0 else f"{lbl}: {eid}")
        plt.colorbar(im0, ax=axes[ri, 0], fraction=0.046, pad=0.04)
        im1 = axes[ri, 1].imshow(np.where(m_eval, br, np.nan), cmap="magma_r", vmin=0, vmax=100, interpolation="nearest")
        axes[ri, 1].set_title(f"Baseline Rank\nAUC={row['base_auc']:.3f}")
        plt.colorbar(im1, ax=axes[ri, 1], fraction=0.046, pad=0.04)
        im2 = axes[ri, 2].imshow(pp, cmap="magma_r", vmin=0, vmax=100, interpolation="nearest")
        axes[ri, 2].set_title(f"{model_name}\nAUC={row[col]:.3f} (Δ={row['delta']:+.3f})")
        plt.colorbar(im2, ax=axes[ri, 2], fraction=0.046, pad=0.04)
        obs = np.zeros(bv.shape, dtype=np.int8); obs[yf & m_eval] = 1; obs[yi] = 2
        axes[ri, 3].imshow(obs, cmap=ListedColormap(["#ecf0f1", "#e74c3c", "#2c3e50"]), vmin=0, vmax=2, interpolation="nearest")
        axes[ri, 3].set_title(f"Observed Burn\n(grey=t0, red=post n={int(row['n_pos'])})")
        axes[ri, 4].imshow(err, cmap=ListedColormap(["#ecf0f1", "#27ae60", "#f39c12", "#c0392b", "#2c3e50"]), vmin=0, vmax=4, interpolation="nearest")
        axes[ri, 4].set_title("Top-20% Errors\n(grn=TP org=FP red=FN)")
        for ax in axes[ri]:
            ax.set_xticks([]); ax.set_yticks([])
        out_meta.append({"label": lbl, "event_id": eid, "n_pos": int(row["n_pos"]), "base_auc": float(row["base_auc"]), "model_auc": float(row[col]), "delta_auc": float(row["delta"])})
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig7_case_studies.png", bbox_inches="tight")
    plt.close(fig)
    return out_meta


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig1_bias_and_exposure(); print("fig1 ok", flush=True)
    fig2_forest(); print("fig2 ok", flush=True)
    fig3_rings_and_geo(); print("fig3 ok", flush=True)
    fig4_ablations(); print("fig4 ok", flush=True)
    fig5_calibration(); print("fig5 ok", flush=True)
    sh = fig6_shap("lgbm_core_sp_wf"); print("fig6 ok", flush=True)
    cs = fig7_cases("unet_core_sp"); print("fig7 ok", flush=True)
    (OUT_DIR / "explainability_summary.json").write_text(json.dumps({"shap": sh, "cases": cs}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
