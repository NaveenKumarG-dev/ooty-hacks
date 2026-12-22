"""Phase 8.1: Statistical analysis, subgroup breakdowns, failure cases, and publication figures.

Strictly evaluation-only:
- Reads verified Phase 8.1 CSVs, Phase 3 reference scores, and saved native prediction NPZs.
- Uses incident-level macro averaging (unit of independence = event_id).
- Paired incident-clustered bootstrap: B=5000, np.random.default_rng(2026), 95% percentile CI.
- Rare/zero binary events: Wilson 95% score intervals.
- Predetermined case selection (zero cherry-picking): p90, p50, p10, min on paired
  (gated - aniso) cumulative IoU delta, plus max_observed_growth, worst_no_growth_fp, max_gap.
- Saves underlying numerical CSVs for every figure under reports/phase_8_1/figure_data/.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve

OUT = Path("reports/phase_8_1")
FIG = OUT / "figures"
FDAT = OUT / "figure_data"
CACHE = Path("artifacts/phase81/benchmarks")
DATA = Path("artifacts/phase81/phase81_v1")

plt.rcParams.update(
    {
        "figure.dpi": 160,
        "savefig.dpi": 160,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 8.5,
    }
)

METRIC_COLS = [
    "iou",
    "dice",
    "precision",
    "recall",
    "growth",
    "growth_f1",
    "false_growth",
    "mae",
    "bias",
    "direction",
    "pixel_ap",
    "brier",
]
COHORT_DEFS = [
    ("A_temporal_all_ok", "cohort_A"),
    ("B_p5_untouched", "cohort_B"),
    ("C_geo20km_19_23", "cohort_C"),
    ("D10_strict_indep_10km", "cohort_D10"),
    ("D20_strict_indep_20km", "cohort_D20"),
]


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def paired_bootstrap_ci(diff: np.ndarray, b: int = 5000, seed: int = 2026) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    boot = rng.choice(diff, size=(b, len(diff)), replace=True).mean(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return float(lo), float(hi)


def dominant_fuel_group_map(samples_df: pd.DataFrame) -> dict[str, str]:
    """Extract issue-time dominant fuel group from tile-0 static tensor."""
    t0 = samples_df[samples_df["tile_idx"] == 0].drop_duplicates("event_id")
    out = {}
    for r in t0.itertuples():
        with np.load(DATA / f"{r.tile}.npz") as d:
            x0 = d["x"][0]
            # Channels 8: grass, 9: shrub, 10: timber, 11: burnable
            g_f = float(x0[8].mean())
            s_f = float(x0[9].mean())
            t_f = float(x0[10].mean())
        mx = max(g_f, s_f, t_f)
        if mx < 0.05:
            out[r.event_id] = "other_low_veg"
        elif g_f == mx:
            out[r.event_id] = "grass"
        elif s_f == mx:
            out[r.event_id] = "shrub"
        else:
            out[r.event_id] = "timber"
    return out


def season_from_month(m: float) -> str:
    if pd.isna(m):
        return "unknown"
    mi = int(m)
    if mi in (12, 1, 2):
        return "winter"
    if mi in (3, 4, 5):
        return "spring"
    if mi in (6, 7, 8):
        return "summer"
    return "autumn"


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    FDAT.mkdir(parents=True, exist_ok=True)

    prog = pd.read_csv(OUT / "react_progression_2014.csv")
    ev = pd.read_csv(OUT / "react_growth_events_2014.csv")
    samples = pd.read_csv(OUT / "samples_2014.csv")
    audit = pd.read_csv(OUT / "prior_use_audit_2014.csv")
    prev_sum = pd.read_csv(OUT / "prevent_summary.csv")
    prev_300 = pd.read_csv(OUT / "prevent_incidents_native300.csv")
    c_runs = pd.read_csv(OUT / "contain_runs_2014.csv")
    c_sum = pd.read_csv(OUT / "contain_summary_2014.csv")
    c_pair = pd.read_csv(OUT / "contain_paired_2014.csv")
    c_sens = pd.read_csv(OUT / "contain_sensitivity_2014.csv")
    p3_scores = pd.read_csv("reports/phase_3/scores.csv")
    p3_ev = pd.read_csv("reports/phase_3/growth_scores.csv")

    # 1. Paired incident-clustered bootstrap CIs across all cohorts
    pair_specs = [
        ("gated", "aniso"),
        ("gated", "gated_ca"),
        ("gated", "guided_net"),
        ("gated", "direct_net"),
        ("gated", "persistence"),
        ("gated_ca", "aniso"),
        ("direct_net", "aniso"),
        ("guided_net", "aniso"),
        ("guided_net", "direct_net"),
        ("guided_tree", "direct_tree"),
        ("aniso", "iso"),
        ("aniso", "roth"),
        ("aniso", "replay_aniso"),
        ("roth", "replay_roth"),
        ("aniso", "persistence"),
    ]
    pair_rows = []
    for cname, ccol in COHORT_DEFS:
        sub = prog[prog[ccol] == True]  # noqa: E712
        for itype in ("Wildfire", "Prescribed Fire"):
            d = sub[sub["Incid_Type"] == itype]
            if d.empty:
                continue
            for a, b in pair_specs:
                for mk in METRIC_COLS:
                    panel = (
                        d[d["model"].isin([a, b])]
                        .pivot(index=["event_id", "tile", "h"], columns="model", values=mk)
                        .dropna()
                    )
                    if panel.empty:
                        continue
                    common = panel.groupby("event_id").mean()
                    diff = (common[a] - common[b]).to_numpy()
                    if len(diff) < 2:
                        lo, hi = (float("nan"), float("nan"))
                    else:
                        lo, hi = paired_bootstrap_ci(diff, b=5000, seed=2026)
                    pair_rows.append(
                        dict(
                            cohort=cname,
                            Incid_Type=itype,
                            model=a,
                            control=b,
                            metric=mk,
                            n=int(len(diff)),
                            first=float(common[a].mean()),
                            second=float(common[b].mean()),
                            delta=float(diff.mean()),
                            lo=lo,
                            hi=hi,
                            low_power=bool(len(diff) < 10),
                        )
                    )
    pairs_df = pd.DataFrame(pair_rows)
    pairs_df.to_csv(OUT / "react_pairs_2014.csv", index=False)

    # 2. Distributions (median, IQR, mean, std) for D20 WF and RX
    dist_rows = []
    for cname in ("A_temporal_all_ok", "D20_strict_indep_20km"):
        ccol = dict(COHORT_DEFS)[cname]
        sub = prog[prog[ccol] == True]  # noqa: E712
        for itype in ("Wildfire", "Prescribed Fire"):
            d = sub[sub["Incid_Type"] == itype]
            if d.empty:
                continue
            inc = d.groupby(["model", "event_id"])[METRIC_COLS].mean().reset_index()
            for model, mg in inc.groupby("model"):
                for mk in METRIC_COLS:
                    vals = mg[mk].dropna().to_numpy()
                    if not len(vals):
                        continue
                    dist_rows.append(
                        dict(
                            cohort=cname,
                            Incid_Type=itype,
                            model=model,
                            metric=mk,
                            n=int(len(vals)),
                            mean=float(vals.mean()),
                            std=float(vals.std(ddof=1)) if len(vals) > 1 else 0.0,
                            median=float(np.median(vals)),
                            q25=float(np.quantile(vals, 0.25)),
                            q75=float(np.quantile(vals, 0.75)),
                            iqr=float(np.quantile(vals, 0.75) - np.quantile(vals, 0.25)),
                        )
                    )
    pd.DataFrame(dist_rows).to_csv(OUT / "react_distributions_2014.csv", index=False)

    # 3. Horizon breakdown (12/24/36/48 h)
    hz_rows = []
    for cname in ("A_temporal_all_ok", "D20_strict_indep_20km"):
        ccol = dict(COHORT_DEFS)[cname]
        sub = prog[prog[ccol] == True]  # noqa: E712
        for itype in ("Wildfire", "Prescribed Fire"):
            d = sub[sub["Incid_Type"] == itype]
            if d.empty:
                continue
            inc = d.groupby(["model", "h", "event_id"])[METRIC_COLS].mean().reset_index()
            for (model, h), mg in inc.groupby(["model", "h"]):
                rec = dict(cohort=cname, Incid_Type=itype, model=model, h=int(h), n_events=int(len(mg)))
                for mk in METRIC_COLS:
                    rec[mk] = float(mg[mk].mean())
                    rec["n_" + mk] = int(mg[mk].notna().sum())
                hz_rows.append(rec)
    hz_df = pd.DataFrame(hz_rows)
    hz_df.to_csv(OUT / "react_scores_by_horizon_2014.csv", index=False)

    # 4. Rare/zero event Wilson CIs for CONTAIN and false growth
    wilson_rows = []
    for lbl, g in c_runs.groupby("label"):
        n = len(g)
        kc = int(g["contained"].sum())
        ke = int(g["escape"].sum())
        clo, chi = wilson_ci(kc, n)
        elo, ehi = wilson_ci(ke, n)
        wilson_rows.append(
            dict(
                module="CONTAIN",
                group=lbl,
                event="strict_contained",
                k=kc,
                n=n,
                rate=kc / n,
                wilson_lo=clo,
                wilson_hi=chi,
            )
        )
        wilson_rows.append(
            dict(
                module="CONTAIN",
                group=lbl,
                event="escape",
                k=ke,
                n=n,
                rate=ke / n,
                wilson_lo=elo,
                wilson_hi=ehi,
            )
        )
    # False growth on D20 WF (at event-horizon level & any-no-growth incident level)
    for model in ("persistence", "iso", "aniso", "roth", "gated", "gated_ca", "guided_net", "direct_net"):
        ng = prog[prog["cohort_D20"] & (prog["Incid_Type"] == "Wildfire") & (prog["model"] == model)].dropna(subset=["false_growth"])
        k = int((ng["false_growth"] > 0).sum())
        n = len(ng)
        lo, hi = wilson_ci(k, n)
        wilson_rows.append(
            dict(module="REACT_D20_WF", group=model, event="false_growth_tile_h", k=k, n=n, rate=k / max(n, 1), wilson_lo=lo, wilson_hi=hi)
        )
    pd.DataFrame(wilson_rows).to_csv(OUT / "wilson_binary_cis.csv", index=False)

    # 5. Subgroups (on Cohort A Wildfire n=191 for power + D20 n=53 for independence)
    fuel_map = dominant_fuel_group_map(samples)
    prog_wf = prog[prog["Incid_Type"] == "Wildfire"].copy()
    prog_wf["dominant_fuel_group"] = prog_wf["event_id"].map(fuel_map)
    prog_wf["season"] = prog_wf["month"].map(season_from_month)
    prog_wf["growth_status"] = np.where(prog_wf["growth_px"] > 0, "growing", "no_growth")
    prog_wf["gap_bin"] = pd.cut(
        prog_wf["gap_box_19_23_all_m"] / 1000.0,
        bins=[-0.001, 10.0, 20.0, 50.0, 1e6],
        labels=["<10 km", "10-20 km", "20-50 km", ">=50 km"],
    ).astype(str)
    prog_wf["missing_bin"] = np.where((prog_wf["miss_ws"] > 0) | (prog_wf["miss_m1"] > 0) | (prog_wf["miss_tp24"] > 0), "has_missing_input", "complete_inputs")
    # Incident-level tertiles
    inc_meta = prog_wf.groupby("event_id")[["slope_mean_deg", "wind_speed_ms", "m1_pct", "initial"]].mean()
    for col, lbl in [
        ("slope_mean_deg", "slope_tertile"),
        ("wind_speed_ms", "wind_tertile"),
        ("m1_pct", "m1_tertile"),
        ("initial", "initial_size_tertile"),
    ]:
        bins = pd.qcut(inc_meta[col], q=3, labels=["low", "mid", "high"], duplicates="drop")
        prog_wf[lbl] = prog_wf["event_id"].map(bins).astype(str)

    sg_cols = [
        "macro_region",
        "dominant_fuel_group",
        "slope_tertile",
        "wind_tertile",
        "m1_tertile",
        "season",
        "initial_size_tertile",
        "growth_status",
        "missing_bin",
        "gap_bin",
    ]
    sg_rows = []
    for scope_lbl, mask in [("A_WF", prog_wf["cohort_A"]), ("D20_WF", prog_wf["cohort_D20"])]:
        ds = prog_wf[mask]
        for sc_col in sg_cols:
            for gval, gg in ds.groupby(sc_col):
                inc = gg.groupby(["model", "event_id"])[METRIC_COLS].mean().reset_index()
                for model in ("persistence", "iso", "aniso", "roth", "gated", "gated_ca", "direct_net"):
                    mg = inc[inc["model"] == model]
                    if mg.empty:
                        continue
                    n_ev = int(mg["event_id"].nunique())
                    sg_rows.append(
                        dict(
                            scope=scope_lbl,
                            subgroup_var=sc_col,
                            subgroup=str(gval),
                            model=model,
                            n_events=n_ev,
                            low_power=bool(n_ev < 10),
                            iou=float(mg["iou"].mean()),
                            growth=float(mg["growth"].mean()),
                            mae=float(mg["mae"].mean()),
                            pixel_ap=float(mg["pixel_ap"].mean()),
                            brier=float(mg["brier"].mean()),
                        )
                    )
    sg_df = pd.DataFrame(sg_rows)
    sg_df.to_csv(OUT / "subgroups_2014.csv", index=False)

    # 6. Predetermined failure/success case selection on D20 Wildfire
    d20_wf = prog[prog["cohort_D20"] & (prog["Incid_Type"] == "Wildfire")].copy()
    piv_iou = (
        d20_wf[d20_wf["model"].isin(["gated", "aniso"])]
        .groupby(["event_id", "model"])["iou"]
        .mean()
        .unstack()
    )
    piv_iou["delta_iou"] = piv_iou["gated"] - piv_iou["aniso"]
    piv_iou = piv_iou.sort_values("delta_iou").reset_index()
    n_c = len(piv_iou)
    meta_c = d20_wf.groupby("event_id").agg(
        macro_region=("macro_region", "first"),
        gap_km=("gap_box_19_23_all_m", lambda s: float(s.iloc[0] / 1000.0)),
        max_growth_px=("growth_px", "max"),
        mean_init_px=("initial", "mean"),
        best_tile=("tile", "first"),
        best_h=("h", "max"),
    )
    piv_iou = piv_iou.join(meta_c, on="event_id")
    # Worst no-growth FP case
    ng_fp = (
        d20_wf[(d20_wf["model"] == "gated") & (d20_wf["growth_px"] == 0)]
        .groupby("event_id")["mae"]
        .mean()
        .sort_values(ascending=False)
    )
    cases = [
        ("p90_success", piv_iou.iloc[int(round(0.90 * (n_c - 1)))]),
        ("p50_median", piv_iou.iloc[int(round(0.50 * (n_c - 1)))]),
        ("p10_poor", piv_iou.iloc[int(round(0.10 * (n_c - 1)))]),
        ("min_worst", piv_iou.iloc[0]),
        ("max_observed_growth", piv_iou.loc[piv_iou["max_growth_px"].idxmax()]),
        ("max_gap_novel", piv_iou.loc[piv_iou["gap_km"].idxmax()]),
    ]
    if len(ng_fp):
        ng_eid = ng_fp.index[0]
        cases.append(("worst_no_growth_fp", piv_iou[piv_iou["event_id"] == ng_eid].iloc[0]))
    case_rows = [dict(role=role, **dict(r)) for role, r in cases]
    cases_df = pd.DataFrame(case_rows)
    cases_df.to_csv(OUT / "selected_cases_2014.csv", index=False)

    # 7. Cross-cohort comparison table (2023 Phase 3 dev vs 2014 A/B/C/D10/D20)
    r_sum = pd.read_csv(OUT / "react_scores_by_cohort.csv")
    cmp_rows = []
    for m in ("persistence", "iso", "aniso", "roth", "replay_aniso", "direct_net", "guided_net", "gated", "gated_ca"):
        ref_wf = p3_scores[(p3_scores["cohort"] == "wildfire_only") & (p3_scores["model"] == m)].iloc[0]
        cmp_rows.append(
            dict(
                cohort="2023_dev_val (Phase 3)",
                Incid_Type="Wildfire",
                model=m,
                n_events=int(ref_wf["n_iou"]),
                iou=float(ref_wf["iou"]),
                growth=float(ref_wf["growth"]),
                false_growth=float(ref_wf["false_growth"]),
                mae=float(ref_wf["mae"]),
                pixel_ap=float(ref_wf["pixel_ap"]),
                brier=float(ref_wf["brier"]),
                direction=float(ref_wf["direction"]),
            )
        )
        for cname in ("A_temporal_all_ok", "B_p5_untouched", "C_geo20km_19_23", "D10_strict_indep_10km", "D20_strict_indep_20km"):
            rr = r_sum[(r_sum["cohort"] == cname) & (r_sum["Incid_Type"] == "Wildfire") & (r_sum["model"] == m)].iloc[0]
            cmp_rows.append(
                dict(
                    cohort=f"2014_{cname}",
                    Incid_Type="Wildfire",
                    model=m,
                    n_events=int(rr["n_events"]),
                    iou=float(rr["iou"]),
                    growth=float(rr["growth"]),
                    false_growth=float(rr["false_growth"]),
                    mae=float(rr["mae"]),
                    pixel_ap=float(rr["pixel_ap"]),
                    brier=float(rr["brier"]),
                    direction=float(rr["direction"]),
                )
            )
    cmp_df = pd.DataFrame(cmp_rows)
    cmp_df.to_csv(OUT / "cross_cohort_2023_vs_2014.csv", index=False)

    # =================== FIGURES ===================
    # Fig 01: Geographic coverage (2019/2023 manifest centroids vs 2014 A/D20)
    man = pd.read_csv("datasets/PyroStack/manifest.csv")
    m_dev = man[man["Year"].isin([2019, 2023])].copy()
    m_dev["lon"] = 0.5 * (m_dev["lon0"] + m_dev["lon1"]) if "lon0" in m_dev.columns else np.nan
    inv_geo = pd.read_csv("reports/phase_6_1/cube_inventory.csv")
    inv_geo = inv_geo[inv_geo["year"].isin([2019, 2023]) & (inv_geo["status"] == "ok")].copy()
    from pyproj import Transformer

    tr = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True)
    lon_dev, lat_dev = tr.transform(inv_geo["center_x_m"].to_numpy(), inv_geo["center_y_m"].to_numpy())
    inv_geo["lon"], inv_geo["lat"] = lon_dev, lat_dev
    a_ok = audit[audit["cohort_A_temporal_all_ok"]].copy()
    lon_14, lat_14 = tr.transform(a_ok["center_x_m"].to_numpy(), a_ok["center_y_m"].to_numpy())
    a_ok["lon"], a_ok["lat"] = lon_14, lat_14

    f1_df = pd.concat(
        [
            inv_geo[["event_id", "year", "lon", "lat"]].assign(group=lambda z: z["year"].astype(str) + "_dev"),
            a_ok[["event_id", "lon", "lat", "Incid_Type", "cohort_D_strict_indep"]].assign(
                year=2014,
                group=np.where(
                    a_ok["cohort_D_strict_indep"] & (a_ok["Incid_Type"] == "Wildfire"),
                    "2014_D20_WF",
                    np.where(a_ok["cohort_D_strict_indep"] & (a_ok["Incid_Type"] == "Prescribed Fire"), "2014_D20_RX", "2014_other_CONUS"),
                ),
            )[["event_id", "year", "lon", "lat", "group"]],
        ]
    )
    f1_df.to_csv(FDAT / "fig01_geographic_coverage.csv", index=False)

    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    for grp, col, sz, al, mk, lbl in [
        ("2019_dev", "#94a3b8", 12, 0.45, "o", "2019 Dev/Train (n=400)"),
        ("2023_dev", "#cbd5e1", 12, 0.55, "s", "2023 Dev/Val (n=322)"),
        ("2014_other_CONUS", "#fbbf24", 16, 0.55, "o", "2014 Cohort A excl. D20"),
        ("2014_D20_RX", "#10b981", 34, 0.85, "^", "2014 D20 Prescribed (n=31 all / 16 dyn)"),
        ("2014_D20_WF", "#dc2626", 38, 0.90, "D", "2014 D20 Wildfire (n=56 all / 53 dyn)"),
    ]:
        g = f1_df[f1_df["group"] == grp]
        ax.scatter(g["lon"], g["lat"], s=sz, c=col, alpha=al, marker=mk, edgecolors="white", linewidths=0.3, label=lbl)
    ax.set_xlim(-126, -66)
    ax.set_ylim(24, 50)
    ax.set_xlabel("Longitude (°E, WGS84)")
    ax.set_ylabel("Latitude (°N, WGS84)")
    ax.set_title("CONUS Geographic Coverage: Development (2019/2023) vs 2014 Evaluation Cohorts (2024 Locked & Excluded)")
    ax.legend(loc="lower left", fontsize=7.5, frameon=True)
    fig.tight_layout()
    fig.savefig(FIG / "fig01_geographic_coverage.png")
    plt.close(fig)

    # Fig 02: D20 Wildfire model comparison
    models_ord = ["persistence", "iso", "aniso", "roth", "replay_aniso", "direct_net", "guided_net", "gated", "gated_ca"]
    f2_df = r_sum[(r_sum["cohort"] == "D20_strict_indep_20km") & (r_sum["Incid_Type"] == "Wildfire") & r_sum["model"].isin(models_ord)].copy()
    f2_df["model"] = pd.Categorical(f2_df["model"], categories=models_ord, ordered=True)
    f2_df = f2_df.sort_values("model")
    f2_df.to_csv(FDAT / "fig02_react_model_comparison.csv", index=False)

    panels = [
        ("iou", "Cumulative IoU (n=53)", "#1d4ed8"),
        ("growth", "Growth IoU (n=48)", "#0f766e"),
        ("pixel_ap", "Growth Pixel AP (n=48)", "#7c3aed"),
        ("brier", "Pixel Brier Score ↓ (n=53)", "#b45309"),
        ("false_growth", "False Growth Rate ↓ (n=12)", "#dc2626"),
    ]
    fig, axes = plt.subplots(1, 5, figsize=(15.6, 4.0))
    x = np.arange(len(f2_df))
    lbls = [m.replace("_", "\n") for m in f2_df["model"]]
    for ax, (mk, title, col) in zip(axes, panels):
        vals = f2_df[mk].to_numpy()
        bars = ax.bar(x, vals, color=col, alpha=0.82, width=0.68)
        for xi, m in enumerate(f2_df["model"]):
            if m == "replay_aniso":
                bars[xi].set_hatch("//")
                bars[xi].set_alpha(0.55)
            elif m == "gated":
                bars[xi].set_edgecolor("black")
                bars[xi].set_linewidth(1.4)
        ax.set_xticks(x)
        ax.set_xticklabels(lbls, fontsize=5.8, rotation=45, ha="right")
        ax.set_title(title, fontsize=8.3, fontweight="bold")
        for xi, v in enumerate(vals):
            if np.isfinite(v):
                ax.text(xi, v + 0.012, f"{v:.2f}", ha="center", va="bottom", fontsize=5.6, rotation=90)
        ax.set_ylim(0, max(0.05, np.nanmax(vals) * 1.28))
    fig.suptitle("2014 D20 Strict Independent Wildfires (≥20 km, Zero Phase 5 Exposure) — Native 300 m Scores\n(Hatched = retrospective future weather replay, NOT forecast; bold border = default gated model)", fontsize=9.5, y=1.03)
    fig.tight_layout()
    fig.savefig(FIG / "fig02_react_model_comparison.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 03: Forecast horizon curves (D20 WF)
    f3_df = hz_df[(hz_df["cohort"] == "D20_strict_indep_20km") & (hz_df["Incid_Type"] == "Wildfire") & hz_df["model"].isin(["persistence", "iso", "aniso", "roth", "gated", "gated_ca"])].copy()
    f3_df.to_csv(FDAT / "fig03_horizon_curves.csv", index=False)
    styles = {
        "persistence": ("#64748b", ":", "o"),
        "iso": ("#0ea5e9", "--", "s"),
        "aniso": ("#f97316", "-", "^"),
        "roth": ("#10b981", "-.", "v"),
        "gated": ("#7c3aed", "-", "D"),
        "gated_ca": ("#1d4ed8", "-", "P"),
    }
    fig, axes = plt.subplots(1, 4, figsize=(13.2, 3.6))
    for ax, (mk, title) in zip(axes, [("iou", "Cumulative IoU"), ("growth", "Growth IoU"), ("pixel_ap", "Growth Pixel AP"), ("mae", "Burned-Area MAE (km²)") ]):
        for m, (col, ls, mrk) in styles.items():
            g = f3_df[f3_df["model"] == m].sort_values("h")
            ax.plot(g["h"], g[mk], color=col, linestyle=ls, marker=mrk, markersize=5, linewidth=1.6, label=m)
        ax.set_xticks([12, 24, 36, 48])
        ax.set_xlabel("Forecast horizon (h)")
        ax.set_title(title, fontsize=9)
    axes[0].legend(fontsize=7, frameon=True)
    fig.suptitle("Forecast Horizon Curves on 2014 D20 Strict Independent Wildfires (n: 53→49→44→42)", fontsize=10, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig03_horizon_curves.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 04: Paired bootstrap forest plot (D20 WF)
    f4_df = pairs_df[
        (pairs_df["cohort"] == "D20_strict_indep_20km")
        & (pairs_df["Incid_Type"] == "Wildfire")
        & (pairs_df["metric"].isin(["iou", "growth", "pixel_ap", "brier"]))
        & pairs_df["model"].isin(["gated", "gated_ca", "direct_net", "aniso"])
    ].copy()
    f4_pairs = [("gated", "aniso"), ("gated", "gated_ca"), ("gated", "guided_net"), ("gated_ca", "aniso"), ("direct_net", "aniso"), ("aniso", "iso"), ("aniso", "roth"), ("aniso", "replay_aniso")]
    f4_df = f4_df[f4_df.apply(lambda r: (r["model"], r["control"]) in f4_pairs, axis=1)].copy()
    f4_df.to_csv(FDAT / "fig04_paired_forest_ci.csv", index=False)

    fig, axes = plt.subplots(1, 4, figsize=(13.6, 4.2), sharey=True)
    ylabels = [f"{a} − {b}" for a, b in f4_pairs]
    for ax, (mk, title) in zip(axes, [("iou", "Δ Cumulative IoU"), ("growth", "Δ Growth IoU"), ("pixel_ap", "Δ Pixel AP"), ("brier", "Δ Brier (neg=better)")]):
        ax.axvline(0, color="#334155", linewidth=0.9, linestyle="--")
        for yi, (a, b) in enumerate(f4_pairs):
            row = f4_df[(f4_df["model"] == a) & (f4_df["control"] == b) & (f4_df["metric"] == mk)]
            if row.empty:
                continue
            r = row.iloc[0]
            col = "#dc2626" if (r["hi"] < 0) else ("#16a34a" if r["lo"] > 0 else "#475569")
            ax.plot([r["lo"], r["hi"]], [yi, yi], color=col, linewidth=2.0)
            ax.scatter([r["delta"]], [yi], color=col, s=30, zorder=4)
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("Paired difference (95% CI)")
    axes[0].set_yticks(range(len(ylabels)))
    axes[0].set_yticklabels(ylabels, fontsize=8)
    axes[0].invert_yaxis()
    fig.suptitle("Paired Incident-Clustered Bootstrap Differences (B=5,000, seed=2026) — 2014 D20 Wildfires", fontsize=10, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig04_paired_forest_ci.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 05: Growth-event PR & reliability diagram (D20 WF & RX)
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.1))
    f5_rows = []
    for itype, col_map in [("Wildfire", {"logistic": "#1d4ed8", "lightgbm": "#0f766e", "xgboost": "#f97316"}), ("Prescribed Fire", {"logistic": "#93c5fd"})]:
        sub = ev[ev["cohort_D20"] & (ev["Incid_Type"] == itype)]
        if sub.empty:
            continue
        w = 1.0 / sub.groupby("event_id")["h"].transform("size").to_numpy()
        y = sub["label"].to_numpy()
        for em, col in col_map.items():
            p = sub[em].to_numpy()
            pr, rc, _ = precision_recall_curve(y, p, sample_weight=w)
            ap = average_precision_score(y, p, sample_weight=w)
            ls = "-" if itype == "Wildfire" else "--"
            axes[0].plot(rc, pr, color=col, linestyle=ls, linewidth=1.7, label=f"{itype[:2]} {em} (AP={ap:.3f})")
            # Reliability bins
            bins = np.linspace(0, 1, 6)
            bx, by, bn = [], [], []
            for bi in range(5):
                m = (p >= bins[bi]) & (p < (bins[bi + 1] if bi < 4 else 1.01))
                if m.sum() >= 3:
                    bx.append(float(np.average(p[m], weights=w[m])))
                    by.append(float(np.average(y[m], weights=w[m])))
                    bn.append(int(m.sum()))
                    f5_rows.append(dict(Incid_Type=itype, model=em, bin=bi, mean_pred=bx[-1], obs_freq=by[-1], count=bn[-1]))
            axes[1].plot(bx, by, color=col, linestyle=ls, marker="o", linewidth=1.6, label=f"{itype[:2]} {em}")
    axes[1].plot([0, 1], [0, 1], "k:", linewidth=0.9, label="Perfect")
    axes[0].set_xlabel("Recall"); axes[0].set_ylabel("Precision"); axes[0].set_title("Growth-Event Precision-Recall (D20)"); axes[0].legend(fontsize=7)
    axes[1].set_xlabel("Predicted growth probability"); axes[1].set_ylabel("Observed frequency"); axes[1].set_title("Growth-Event Reliability Diagram (D20)"); axes[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "fig05_growth_pr_calibration.png")
    plt.close(fig)
    pd.DataFrame(f5_rows).to_csv(FDAT / "fig05_growth_calibration_bins.csv", index=False)

    # Fig 06: PREVENT negative controls exposing outcome-derived crop bias
    f6_300 = prev_sum[(prev_sum["grid"] == "native_300m") & (prev_sum["cohort"] == "D20_strict_indep_20km") & (prev_sum["Incid_Type"] == "Wildfire") & (prev_sum["target"] == "exposure_new_48h")].sort_values("auc", ascending=True)
    f6_100 = prev_sum[(prev_sum["grid"] == "window_100m") & (prev_sum["cohort"] == "D20_strict_indep_20km") & (prev_sum["Incid_Type"] == "Wildfire")].set_index("model")
    f6_300.to_csv(FDAT / "fig06_prevent_controls_300m.csv", index=False)
    f6_100.reset_index().to_csv(FDAT / "fig06_prevent_controls_100m.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), sharey=True)
    y = np.arange(len(f6_300))
    colors = ["#dc2626" if m.startswith("ctrl_dist") else ("#64748b" if m == "ctrl_random_perm" else ("#1d4ed8" if m == "within_grid_rank_v1" else "#0f766e")) for m in f6_300["model"]]
    axes[0].axvline(0.5, color="#334155", linestyle=":", linewidth=1.0)
    axes[0].barh(y, f6_300["auc"], color=colors, alpha=0.86)
    axes[0].set_title("Native 300 m Exposure Target (n=48 D20 WF)")
    axes[0].set_xlabel("Within-Incident ROC-AUC")
    for yi, v in enumerate(f6_300["auc"]):
        axes[0].text(v + 0.008, yi, f"{v:.3f}", va="center", fontsize=7.2)

    vals100 = [float(f6_100.loc[m, "auc"]) if m in f6_100.index else np.nan for m in f6_300["model"]]
    axes[1].axvline(0.5, color="#334155", linestyle=":", linewidth=1.0)
    axes[1].barh(y, vals100, color=colors, alpha=0.86)
    axes[1].set_title("Canonical 64×64@100 m Issue Window (n=48 D20 WF)")
    axes[1].set_xlabel("Within-Incident ROC-AUC")
    for yi, v in enumerate(vals100):
        if np.isfinite(v):
            axes[1].text(v + 0.008, yi, f"{v:.3f}", va="center", fontsize=7.2)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(f6_300["model"], fontsize=8)
    axes[0].set_xlim(0.4, 1.04); axes[1].set_xlim(0.4, 1.04)
    fig.suptitle("PREVENT (within_grid_rank_v1) vs Simple Baselines & Geometric Negative Controls\n(Red = geometric bias controls exposing outcome-derived crop & exposure effects; blue = default PREVENT)", fontsize=9.5, y=1.03)
    fig.tight_layout()
    fig.savefig(FIG / "fig06_prevent_controls.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 07: Predetermined observed vs predicted fire footprints (error maps)
    cases_show = cases_df.head(6)
    fig, axes = plt.subplots(len(cases_show), 3, figsize=(9.4, 2.5 * len(cases_show)))
    for ri, cr in enumerate(cases_show.itertuples()):
        tile = cr.best_tile
        with np.load(CACHE / f"{tile}.npz") as z:
            truth = z["truth"]
            valid = z["valid"]
            hi = truth.shape[0] - 1
            init = truth[0]
            obs = truth[hi] & valid[hi] & valid[0]
            for ci, mname in enumerate(("aniso", "gated", "gated_ca")):
                pred = z[mname][hi - 1] & valid[hi] & valid[0]
                img = np.zeros((*obs.shape, 3), dtype=np.float32)
                img[:] = [0.95, 0.95, 0.95]
                img[init] = [0.15, 0.15, 0.15]  # initial seed
                img[(pred & obs) & ~init] = [0.10, 0.65, 0.30]  # TP growth
                img[(pred & ~obs)] = [0.90, 0.35, 0.15]  # FP
                img[(~pred & obs)] = [0.20, 0.45, 0.90]  # FN
                ax = axes[ri, ci]
                ax.imshow(img, interpolation="nearest")
                ax.set_xticks([]); ax.set_yticks([])
                if ri == 0:
                    ax.set_title(f"{mname} (final observed step)", fontsize=8.5, fontweight="bold")
                if ci == 0:
                    ax.set_ylabel(f"{cr.role}\n{cr.event_id}\nΔIoU={cr.delta_iou:+.3f}", fontsize=6.6)
    # Legend patch
    from matplotlib.patches import Patch

    leg = [
        Patch(facecolor=[0.15, 0.15, 0.15], label="Initial t=0"),
        Patch(facecolor=[0.10, 0.65, 0.30], label="TP Growth"),
        Patch(facecolor=[0.90, 0.35, 0.15], label="False Positive"),
        Patch(facecolor=[0.20, 0.45, 0.90], label="False Negative"),
    ]
    fig.legend(handles=leg, loc="lower center", ncol=4, fontsize=8, frameon=True, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle("Predetermined D20 Wildfire Case Studies (Native 300 m, Zero Cherry-Picking)", fontsize=10, y=1.005)
    fig.tight_layout(rect=[0, 0.02, 1, 1])
    fig.savefig(FIG / "fig07_case_studies_footprints.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 08: Matched CONTAIN counterfactuals & sensitivity
    p_ord = ["none", "static", "greedy", "hungarian", "milp", "rolling_no_ai", "physics_only", "both"]
    cs = c_sum.set_index("label").loc[p_ord].reset_index()
    cs.to_csv(FDAT / "fig08_contain_summary.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    xx = np.arange(len(cs))
    col_c = ["#94a3b8" if p == "none" else ("#1d4ed8" if p == "both" else "#0f766e") for p in cs["label"]]
    axes[0].bar(xx, cs["reduction_pct"], color=col_c, alpha=0.86)
    axes[0].set_xticks(xx); axes[0].set_xticklabels(cs["label"], rotation=35, ha="right", fontsize=7.5)
    axes[0].set_ylabel("Burned area reduction (%)"); axes[0].set_title("Matched Area Reduction (n=24 D20 WF)")
    for xi, v in enumerate(cs["reduction_pct"]):
        axes[0].text(xi, v + 0.12, f"{v:.1f}%", ha="center", fontsize=6.4)

    # Water / retardant / line stacked norm
    w_k = cs["water_l"] / 1000.0
    r_k = cs["retardant_l"] / 1000.0
    l_k = cs["line_m"] / 100.0
    axes[1].bar(xx - 0.25, w_k, width=0.25, label="Water (kL)", color="#0ea5e9")
    axes[1].bar(xx, r_k, width=0.25, label="Retardant (kL)", color="#f97316")
    axes[1].bar(xx + 0.25, l_k, width=0.25, label="Line (×100 m)", color="#64748b")
    axes[1].set_xticks(xx); axes[1].set_xticklabels(cs["label"], rotation=35, ha="right", fontsize=7.5)
    axes[1].set_title("Mean Resource Consumption (12 h)"); axes[1].legend(fontsize=7)

    # Sensitivity subplot (n=6)
    sv = c_sens[c_sens["label"].isin(["physics_only", "both"])].groupby(["variant", "label"])["reduction_pct"].mean().unstack()
    sv = sv.loc[["depot_half", "baseline", "depot_double", "wind_plus_50pct", "engine_grouped"]]
    sv.to_csv(FDAT / "fig08_contain_sensitivity.csv")
    sx = np.arange(len(sv))
    axes[2].bar(sx - 0.18, sv["physics_only"], width=0.35, label="physics_only", color="#0f766e", alpha=0.85)
    axes[2].bar(sx + 0.18, sv["both"], width=0.35, label="both (default)", color="#1d4ed8", alpha=0.85)
    axes[2].set_xticks(sx); axes[2].set_xticklabels(sv.index, rotation=28, ha="right", fontsize=7.2)
    axes[2].set_ylabel("Burned area reduction (%)"); axes[2].set_title("Sensitivity Subset (n=6 D20 WF)"); axes[2].legend(fontsize=7)
    fig.suptitle("CONTAIN Counterfactual Simulations on 2014 D20 Wildfires (Synthetic Resources — Not Historical Suppression Truth)", fontsize=9.5, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig08_contain_matched.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 09: Subgroup performance heatmap (Cohort A WF n=191 for power)
    hm_vars = ["macro_region", "dominant_fuel_group", "wind_tertile", "m1_tertile", "season", "gap_bin"]
    hm = sg_df[(sg_df["scope"] == "A_WF") & sg_df["subgroup_var"].isin(hm_vars) & sg_df["model"].isin(["persistence", "iso", "aniso", "roth", "gated", "gated_ca"])].copy()
    hm_piv = hm.pivot_table(index=["subgroup_var", "subgroup", "n_events"], columns="model", values="iou")[["persistence", "iso", "aniso", "roth", "gated", "gated_ca"]]
    hm_piv.to_csv(FDAT / "fig09_subgroups_heatmap.csv")

    fig, ax = plt.subplots(figsize=(8.4, max(5.2, 0.34 * len(hm_piv))))
    mat = hm_piv.to_numpy()
    im = ax.imshow(mat, cmap="viridis", aspect="auto", vmin=0.25, vmax=0.80)
    ax.set_xticks(range(len(hm_piv.columns))); ax.set_xticklabels(hm_piv.columns, fontsize=8.2)
    yl = [f"{v}: {g} (n={n}{'*' if n<10 else ''})" for v, g, n in hm_piv.index]
    ax.set_yticks(range(len(yl))); ax.set_yticklabels(yl, fontsize=7.0)
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            val = mat[r, c]
            if np.isfinite(val):
                ax.text(c, r, f"{val:.2f}", ha="center", va="center", fontsize=6.5, color="white" if val < 0.52 else "black")
    fig.colorbar(im, ax=ax, label="Mean Cumulative IoU")
    ax.set_title("Subgroup Cumulative IoU — 2014 Cohort A Wildfires (* = low power n<10)")
    fig.tight_layout()
    fig.savefig(FIG / "fig09_subgroups_heatmap.png", bbox_inches="tight")
    plt.close(fig)

    # Fig 10: Cross-cohort shift 2023 dev vs 2014 A/B/C/D10/D20
    c_ord = ["2023_dev_val (Phase 3)", "2014_A_temporal_all_ok", "2014_B_p5_untouched", "2014_C_geo20km_19_23", "2014_D10_strict_indep_10km", "2014_D20_strict_indep_20km"]
    f10 = cmp_df[cmp_df["model"].isin(["persistence", "aniso", "gated", "gated_ca"])].copy()
    f10.to_csv(FDAT / "fig10_cohort_shift.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.0))
    for ax, (mk, title) in zip(axes, [("iou", "Cumulative IoU"), ("growth", "Growth IoU"), ("pixel_ap", "Growth Pixel AP")]):
        for m, col, mk_s in [("persistence", "#64748b", "o"), ("aniso", "#f97316", "^"), ("gated", "#7c3aed", "D"), ("gated_ca", "#1d4ed8", "P")]:
            g = f10[f10["model"] == m].set_index("cohort").loc[c_ord]
            ax.plot(range(len(c_ord)), g[mk], color=col, marker=mk_s, linewidth=1.7, label=m)
        ax.set_xticks(range(len(c_ord)))
        ax.set_xticklabels(["2023\ndev", "2014\nA", "2014\nB", "2014\nC", "2014\nD10", "2014\nD20"], fontsize=7.5)
        ax.set_title(title)
    axes[0].legend(fontsize=7.2)
    fig.suptitle("Cross-Cohort Performance Shift: 2023 Dev vs 2014 Cohorts (Different Regional & Prevalence Compositions)", fontsize=9.8, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig10_cohort_shift_2023_vs_2014.png", bbox_inches="tight")
    plt.close(fig)

    print(f"[p81_stats] Saved statistical CSVs and 10 figures to {OUT} / {FIG}.", flush=True)


if __name__ == "__main__":
    main()
