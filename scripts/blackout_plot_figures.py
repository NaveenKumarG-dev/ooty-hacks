"""Generate all 15 experiment-derived scientific figures + underlying CSV figure data for THE BLACKOUT.

Never fabricates ground truth for blind scenarios (BLIND01, BLIND02).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fireline.blackout.config import ARTIFACTS_DIR, BLIND_SCENARIOS, CAL_SCENARIO, CHECKPOINTS, GRID_H, GRID_W, RAW_DIR, REPORTS_DIR, cell_id_to_rc
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import clean_terrain, clean_thermal_packets, clean_weather_packets
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.weather import reconstruct_weather

FIG_DIR = REPORTS_DIR / "figures"
DATA_DIR = REPORTS_DIR / "figure_data"


def _setup() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "font.size": 9, "axes.titlesize": 10})


def _truth_grid(cal_truth: pd.DataFrame, ck: int, col: str) -> np.ndarray:
    sub = cal_truth[cal_truth["cutoff_step"] == ck].copy()
    sub["_idx"] = sub["cell_id"].str[1:].astype(int)
    sub = sub.sort_values("_idx")
    return sub[col].to_numpy(dtype=np.float64).reshape(GRID_H, GRID_W)


def _latest_obs_grid(store: CausalPacketStore, scen: str, ck: int) -> np.ndarray:
    pkts = store.get_available_packets(scen, ck)
    tok = pkts.thermal[pkts.thermal["is_valid"]].sort_values("event_step")
    g = np.full((GRID_H, GRID_W), np.nan)
    for row in tok.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        g[r, c] = float(row.thermal_norm)
    return g


def main() -> None:
    _setup()
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    store = CausalPacketStore(tp_df, wp_df)

    cal_npz = np.load(ARTIFACTS_DIR / "cal01_maps_cache.npz")
    blind_npz = np.load(ARTIFACTS_DIR / "blind_maps_cache.npz")
    eval_raw = json.loads((REPORTS_DIR / "cal01_evaluation_raw.json").read_text(encoding="utf-8"))
    stress = json.loads((REPORTS_DIR / "stress_test_results.json").read_text(encoding="utf-8"))
    contain = json.loads((REPORTS_DIR / "containment_results.json").read_text(encoding="utf-8"))
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))

    # Fig 01: Terrain elevation & burnability map (+ official 6 unit start markers & C2015 ignition)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5))
    im0 = axes[0].imshow(terrain.elevation_m, origin="lower", cmap="terrain")
    axes[0].set_title("Elevation (m) — 64×64 (100 m cells)")
    plt.colorbar(im0, ax=axes[0], shrink=0.8)
    lc_map = {"rock": 0, "grass": 1, "shrub": 2, "forest": 3}
    lc_arr = ter_df["land_cover_clean"].map(lc_map).to_numpy().reshape(GRID_H, GRID_W)
    im1 = axes[1].imshow(lc_arr, origin="lower", cmap="YlGn", vmin=0, vmax=3)
    axes[1].set_title("Land Cover & Burnability (Rock=206 Non-Burnable)")
    ir, ic = cell_id_to_rc("C2015")
    axes[1].scatter([ic], [ir], c="red", marker="*", s=90, label="Ignition C2015")
    for u in contain["official_resources"]:
        axes[1].scatter([u["col"]], [u["row"]], c="dodgerblue", edgecolor="black", s=50, zorder=5)
        axes[1].text(u["col"] + 1, u["row"] + 1, u["unit_id"], color="white", fontsize=7, fontweight="bold")
    axes[1].legend(loc="lower right", fontsize=7)
    for ax in axes:
        ax.set_xlabel("col (East, x/100 m)")
        ax.set_ylabel("row (North, y/100 m)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig01_terrain_burnability.png")
    plt.close(fig)
    pd.DataFrame({"cell_id": ter_df["cell_id"], "elevation_m": ter_df["elevation_m"], "land_cover": ter_df["land_cover_clean"], "burnable": ter_df["burnable"]}).to_csv(DATA_DIR / "fig01_terrain.csv", index=False)

    # Fig 02: Thermal observation coverage by checkpoint across scenarios
    cov_rows = []
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    for scen in (CAL_SCENARIO, *BLIND_SCENARIOS):
        fracs = []
        for ck in CHECKPOINTS:
            pkts = store.get_available_packets(scen, ck)
            tok = pkts.thermal[pkts.thermal["is_valid"]]
            frac = 100.0 * tok["cell_id"].nunique() / 4096.0
            fracs.append(frac)
            cov_rows.append({"scenario_id": scen, "cutoff_step": ck, "unique_cells_pct": frac, "valid_packets": len(tok)})
        ax.plot(CHECKPOINTS, fracs, marker="o", label=scen)
    ax.set_xlabel("Checkpoint step (10 min/step)")
    ax.set_ylabel("Cells with ≥1 valid causal packet (%)")
    ax.set_title("Cumulative Causal Thermal Coverage by Checkpoint")
    ax.set_xticks(CHECKPOINTS)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig02_thermal_coverage.png")
    plt.close(fig)
    pd.DataFrame(cov_rows).to_csv(DATA_DIR / "fig02_coverage.csv", index=False)

    # Fig 03: Sensor latency distribution
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    lat_rows = []
    bins = np.arange(-0.5, 13.5, 1.0)
    for src in ("GROUND_A", "DRONE_A", "DRONE_B", "SAT_A"):
        d = tp_df.loc[tp_df["source_id"] == src, "delay_steps"].to_numpy()
        ax.hist(d, bins=bins, histtype="step", linewidth=1.8, density=True, label=src)
        for val in range(13):
            lat_rows.append({"source_id": src, "delay_steps": val, "count": int((d == val).sum())})
    ax.set_xlabel("Arrival delay (available_step - event_step, 10-min steps)")
    ax.set_ylabel("Density")
    ax.set_title("Multi-Source Thermal Packet Latency Distribution (0–12 steps)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig03_sensor_latency.png")
    plt.close(fig)
    pd.DataFrame(lat_rows).to_csv(DATA_DIR / "fig03_latency.csv", index=False)

    # Fig 04: Sensor conflict visualization (CAL01 cumulative at t=66 + source reliability bars)
    sdiag = json.loads((REPORTS_DIR / "sensor_diagnostics.json").read_text(encoding="utf-8"))
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))
    im = axes[0].imshow(cal_npz["CAL01_ck66_conflict"], origin="lower", cmap="magma")
    axes[0].set_title("CAL01 Conflicting Valid Thermal Packets (≤ step 66)")
    plt.colorbar(im, ax=axes[0], shrink=0.8)
    srcs = list(sdiag.keys())
    x = np.arange(len(srcs))
    axes[1].bar(x - 0.2, [sdiag[s]["burning_tpr_at_0.5"] for s in srcs], 0.2, label="Burning TPR@0.5")
    axes[1].bar(x, [sdiag[s]["unburned_fpr_at_0.5"] for s in srcs], 0.2, label="Unburned FPR@0.5")
    axes[1].bar(x + 0.2, [sdiag[s]["cooled_gt_0.5_rate"] for s in srcs], 0.2, label="Cooled ≥0.5 Rate")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(srcs)
    axes[1].set_ylim(0, 1.08)
    axes[1].set_title("Empirical Source Discrimination (CAL01)")
    axes[1].legend(fontsize=7)
    axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig04_sensor_conflict_reliability.png")
    plt.close(fig)

    # Fig 05 & Fig 06: Weather vector reconstruction + detected wind shifts across scenarios
    fig5, axes5 = plt.subplots(1, 3, figsize=(12.0, 3.8))
    fig6, axes6 = plt.subplots(3, 1, figsize=(9.5, 6.8), sharex=True)
    w_rows = []
    for i, scen in enumerate((CAL_SCENARIO, *BLIND_SCENARIOS)):
        pkts = store.get_available_packets(scen, 66)
        wx = reconstruct_weather(pkts.weather, 66, robust=True)
        steps = sorted(wx.history)
        us = [wx.history[s].u_ms for s in steps]
        vs = [wx.history[s].v_ms for s in steps]
        spds = [wx.history[s].speed_ms for s in steps]
        dirs = [wx.history[s].wind_from_deg for s in steps]
        for s, u, v, sp, wd in zip(steps, us, vs, spds, dirs):
            w_rows.append({"scenario_id": scen, "step": s, "u_ms": u, "v_ms": v, "speed_ms": sp, "wind_from_deg": wd, "shift": wx.history[s].shift_detected})
        # Fig 05: spatial vector field snapshot at step 42
        est = wx.history[42]
        sl = slice(4, 64, 8)
        yy, xx = np.mgrid[4:64:8, 4:64:8]
        axes5[i].imshow(np.hypot(est.u_grid, est.v_grid), origin="lower", cmap="Blues", vmin=0, vmax=12)
        axes5[i].quiver(xx, yy, est.u_grid[sl, sl], est.v_grid[sl, sl], color="crimson", scale=70)
        axes5[i].set_title(f"{scen} Wind @ step 42\n({est.speed_ms:.1f} m/s from {est.wind_from_deg:.0f}°)")
        # Fig 06: causal wind direction/speed timeline + shift markers
        axes6[i].plot(steps, spds, color="steelblue", label="Speed (m/s)")
        axr = axes6[i].twinx()
        axr.plot(steps, dirs, color="darkorange", alpha=0.8, linestyle="--", label="From deg")
        for sh in wx.detected_shifts:
            axes6[i].axvline(sh["step"], color="red", linestyle=":", linewidth=1.6)
            axes6[i].text(sh["step"] + 0.5, max(spds) * 0.85, f"shift {sh['step']}", color="red", fontsize=7)
        axes6[i].set_ylabel(f"{scen}\nm/s")
        axr.set_ylabel("deg")
        axes6[i].set_title(f"{scen}: Detected Causal Wind Shifts = {len(wx.detected_shifts)}")
        axes6[i].grid(alpha=0.25)
    axes6[-1].set_xlabel("Simulation step (10 min/step)")
    fig5.suptitle("Reconstructed Vector Wind Field (step 42, causal packets only)")
    fig5.tight_layout()
    fig5.savefig(FIG_DIR / "fig05_weather_vector_reconstruction.png")
    plt.close(fig5)
    fig6.tight_layout()
    fig6.savefig(FIG_DIR / "fig06_detected_wind_shifts.png")
    plt.close(fig6)
    pd.DataFrame(w_rows).to_csv(DATA_DIR / "fig05_06_weather.csv", index=False)

    # Helper for CAL01 4-panel matched comparisons (Figs 07-10)
    def _plot_4panel(fname: str, ck: int, target: str, title: str, unc_key: str) -> None:
        obs_g = _latest_obs_grid(store, CAL_SCENARIO, ck)
        gt_g = _truth_grid(cal_truth, ck, target)
        rec_g = cal_npz[f"CAL01_ck{ck}_{target}"]
        unc_g = cal_npz[f"CAL01_ck{ck}_{unc_key}"]
        fig, axes = plt.subplots(1, 4, figsize=(13.5, 3.3))
        cmap_obs = plt.cm.inferno.copy()
        cmap_obs.set_bad(color="#d9d9d9")
        im0 = axes[0].imshow(obs_g, origin="lower", cmap=cmap_obs, vmin=0, vmax=1)
        axes[0].set_title("Available Thermal Obs")
        im1 = axes[1].imshow(gt_g, origin="lower", cmap="hot_r", vmin=0, vmax=1)
        axes[1].set_title("Ground Truth (CAL01)")
        im2 = axes[2].imshow(rec_g, origin="lower", cmap="hot_r", vmin=0, vmax=1)
        axes[2].set_title("Reconstruction / Forecast")
        im3 = axes[3].imshow(unc_g, origin="lower", cmap="viridis")
        axes[3].set_title("Uncertainty (std / H)")
        for ax, im in zip(axes, (im0, im1, im2, im3)):
            plt.colorbar(im, ax=ax, shrink=0.75)
            ax.set_xticks([]); ax.set_yticks([])
        fig.suptitle(title)
        fig.tight_layout()
        fig.savefig(FIG_DIR / fname)
        plt.close(fig)

    # Fig 07: CAL01 active burning (step 42)
    _plot_4panel("fig07_cal01_burning_ck42.png", 42, "burning_now", "CAL01 Active Burning — Checkpoint 42 (420 min)", "entropy_aff")
    # Fig 08: CAL01 cumulative affected (step 42)
    _plot_4panel("fig08_cal01_affected_ck42.png", 42, "affected_now", "CAL01 Cumulative Affected — Checkpoint 42 (420 min)", "unc_aff")
    # Fig 09: CAL01 30-min forecast new_affected_3 (step 42)
    _plot_4panel("fig09_cal01_new3_ck42.png", 42, "new_affected_3", "CAL01 30-min New Spread (new_affected_3) — Checkpoint 42", "unc_new6")
    # Fig 10: CAL01 60-min forecast new_affected_6 (step 42)
    _plot_4panel("fig10_cal01_new6_ck42.png", 42, "new_affected_6", "CAL01 60-min New Spread (new_affected_6) — Checkpoint 42", "unc_new6")

    # Fig 11: Uncertainty maps across checkpoints (step 18, 42, 66)
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.5))
    for i, ck in enumerate((18, 42, 66)):
        im = axes[i].imshow(cal_npz[f"CAL01_ck{ck}_entropy_aff"], origin="lower", cmap="viridis", vmin=0, vmax=0.7)
        axes[i].set_title(f"CAL01 Entropy(affected) @ step {ck}")
        plt.colorbar(im, ax=axes[i], shrink=0.8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig11_uncertainty_maps.png")
    plt.close(fig)

    # Fig 12: Reliability calibration diagram (all 4 targets on CAL01)
    fig, axes = plt.subplots(2, 2, figsize=(8.2, 7.2))
    cal_rows = []
    for ax, tgt in zip(axes.ravel(), ("burning_now", "affected_now", "new_affected_3", "new_affected_6")):
        yp_list, yt_list = [], []
        for ck in CHECKPOINTS:
            gt = _truth_grid(cal_truth, ck, tgt)
            yp = cal_npz[f"CAL01_ck{ck}_{tgt}"]
            bm = terrain.burnable
            yp_list.append(yp[bm])
            yt_list.append(gt[bm])
        yp_a, yt_a = np.concatenate(yp_list), np.concatenate(yt_list)
        edges = np.linspace(0, 1, 11)
        px, py = [], []
        for i in range(10):
            m = (yp_a >= edges[i]) & (yp_a <= edges[i + 1] if i == 9 else yp_a < edges[i + 1])
            if m.sum() >= 10:
                px.append(float(yp_a[m].mean()))
                py.append(float(yt_a[m].mean()))
                cal_rows.append({"target": tgt, "bin_lo": edges[i], "bin_hi": edges[i + 1], "n": int(m.sum()), "mean_pred": px[-1], "obs_rate": py[-1]})
        ax.plot([0, 1], [0, 1], "k--", linewidth=1, label="Perfect")
        ax.plot(px, py, marker="o", color="crimson", label=tgt)
        m_ece = eval_raw["experiments"][cfg["selected_experiment"]]["aggregate"][tgt]["ece"]
        m_br = eval_raw["experiments"][cfg["selected_experiment"]]["aggregate"][tgt]["brier"]
        ax.set_title(f"{tgt} (Brier={m_br:.4f}, ECE={m_ece:.4f})")
        ax.set_xlabel("Predicted probability")
        ax.set_ylabel("Observed frequency")
        ax.grid(alpha=0.3)
    fig.suptitle("CAL01 Reliability Calibration (Frozen Selected Model)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig12_reliability_calibration.png")
    plt.close(fig)
    pd.DataFrame(cal_rows).to_csv(DATA_DIR / "fig12_calibration.csv", index=False)

    # Fig 13: Stress-test performance
    st_labels = list(stress.keys())
    st_brier = [stress[k]["mean_brier"] for k in st_labels]
    st_ent = [stress[k]["mean_entropy_affected"] for k in st_labels]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    y = np.arange(len(st_labels))
    axes[0].barh(y, st_brier, color="steelblue")
    axes[0].set_yticks(y); axes[0].set_yticklabels(st_labels, fontsize=8)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Mean Brier score (4 targets, lower is better)")
    axes[0].set_title("CAL01 Stress-Test Brier Score")
    axes[1].barh(y, st_ent, color="darkorange")
    axes[1].set_yticks(y); axes[1].set_yticklabels([""] * len(st_labels))
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Mean Entropy (affected_now)")
    axes[1].set_title("Uncertainty Response Under Perturbation")
    for ax in axes:
        ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig13_stress_tests.png")
    plt.close(fig)
    pd.DataFrame({"stress_case": st_labels, "mean_brier": st_brier, "mean_entropy_affected": st_ent}).to_csv(DATA_DIR / "fig13_stress.csv", index=False)

    # Fig 14: Fixed 6-unit containment comparison
    pols = list(contain["policies"].keys())
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))
    xp = np.arange(len(pols))
    new_c = [contain["policies"][p]["sum_eval_mean_new_burned_cells"] for p in pols]
    std_c = [contain["policies"][p]["mean_outcome_std_cells"] for p in pols]
    avoid = [contain["policies"][p]["simulated_cells_avoided"] for p in pols]
    axes[0].bar(xp, new_c, yerr=std_c, capsize=4, color=["gray", "steelblue", "darkorange", "forestgreen"][: len(pols)])
    axes[0].set_xticks(xp); axes[0].set_xticklabels(pols, rotation=18, ha="right", fontsize=8)
    axes[0].set_ylabel("Sum 60-min New Burned Cells (± mean std)")
    axes[0].set_title("CAL01 Fixed 6-Unit Containment (Synthetic Eval)")
    axes[1].bar(xp, avoid, color=["gray", "steelblue", "darkorange", "forestgreen"][: len(pols)])
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_xticks(xp); axes[1].set_xticklabels(pols, rotation=18, ha="right", fontsize=8)
    axes[1].set_ylabel("Simulated Cells Avoided vs No Intervention")
    axes[1].set_title("Simulated Area Avoided (Official U1–U6 Only)")
    for ax in axes:
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig14_containment_comparison.png")
    plt.close(fig)

    # Fig 15: BLIND01 & BLIND02 probability maps (step 42 & 66 — NO fabricated ground truth!)
    fig, axes = plt.subplots(2, 4, figsize=(13.5, 6.4))
    for row_i, scen in enumerate(BLIND_SCENARIOS):
        for col_i, (tgt, lbl) in enumerate((("burning_now", "Burning Now"), ("affected_now", "Affected Now"), ("new_affected_3", "New +30 min"), ("new_affected_6", "New +60 min"))):
            im = axes[row_i, col_i].imshow(blind_npz[f"{scen}_ck42_{tgt}"], origin="lower", cmap="hot_r", vmin=0, vmax=1)
            axes[row_i, col_i].set_title(f"{scen} ck42: {lbl}")
            plt.colorbar(im, ax=axes[row_i, col_i], shrink=0.75)
            axes[row_i, col_i].set_xticks([]); axes[row_i, col_i].set_yticks([])
    fig.suptitle("BLIND01 & BLIND02 Inferred Probability Maps (Checkpoint 42 — No Ground Truth Available)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig15_blind_probability_maps.png")
    plt.close(fig)

    print(f"Generated 15 figures in {FIG_DIR} and CSV figure data in {DATA_DIR}.")


if __name__ == "__main__":
    main()
