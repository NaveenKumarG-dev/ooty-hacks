"""Quantify PyroStack target biases: cube-center bias, exposure decay, mixed-pixel FBFM40,
and spatial/temporal cohort statistics (2019 train, 2023 dev, 2014 fresh; NO 2024!).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fireline.prevent.eval import check_spatial_overlap, spatial_connected_folds

DATA_DIR = Path("artifacts/prevent_p61")
OUT_DIR = Path("reports/phase_6_1")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inv = pd.read_csv(OUT_DIR / "cube_inventory.csv")
    ok = inv[inv["status"] == "ok"].copy()

    # Spatial proximity audit across cohorts
    tr19 = ok[ok["year"] == 2019].copy().reset_index(drop=True)
    ev23 = ok[ok["year"] == 2023].copy().reset_index(drop=True)
    ev14 = ok[ok["year"] == 2014].copy().reset_index(drop=True)

    tr19["spatial_fold_20km"] = spatial_connected_folds(tr19, buffer_m=20_000.0, n_folds=5, seed=2026)
    tr19[["event_id", "year", "macro_region", "incid_type", "center_x_m", "center_y_m", "h300", "w300", "spatial_fold_20km"]].to_csv(
        OUT_DIR / "train_2019_spatial_folds.csv", index=False
    )

    spatial_audit = {
        "train_2019_fold_sizes": {int(k): int(v) for k, v in tr19["spatial_fold_20km"].value_counts().sort_index().items()},
        "train_2019_vs_dev_2023_10km": check_spatial_overlap(tr19, ev23, buffer_m=10_000.0),
        "train_2019_vs_dev_2023_20km": check_spatial_overlap(tr19, ev23, buffer_m=20_000.0),
        "train_2019_vs_fresh_2014_10km": check_spatial_overlap(tr19, ev14, buffer_m=10_000.0),
        "train_2019_vs_fresh_2014_20km": check_spatial_overlap(tr19, ev14, buffer_m=20_000.0),
        "dev_2023_vs_fresh_2014_10km": check_spatial_overlap(ev23, ev14, buffer_m=10_000.0),
    }

    # Pixel-level bias audit across 2019 (train pool) & 2023 (descriptive)
    center_bins = np.linspace(0.0, 1.0, 11)
    dist_bins = [0.0, 300.0, 600.0, 900.0, 1200.0, 1800.0, 2400.0, 3600.0, 4800.0, 7200.0, 1e9]
    dist_labels = [
        "(0, 300]", "(300, 600]", "(600, 900]", "(900, 1200]", "(1200, 1800]",
        "(1800, 2400]", "(2400, 3600]", "(3600, 4800]", "(4800, 7200]", ">7200",
    ]
    fb_bins = [-0.01, 0.0, 0.25, 0.5, 0.75, 0.99, 1.01]
    fb_labels = ["0%", "(0,25%]", "(25,50%]", "(50,75%]", "(75,99%)", "100%"]

    center_stats = {i: {"n_all": 0, "y_any": 0, "n_unburn": 0, "y_final": 0} for i in range(10)}
    dist_stats = {l: {"n_unburn": 0, "y_final": 0, "n_48h": 0, "y_48h": 0} for l in dist_labels}
    fb_stats = {l: {"n_unburn": 0, "y_final": 0} for l in fb_labels}
    nonburn_check = {"burnable_n": 0, "burnable_y": 0, "nonburnable_n": 0, "nonburnable_y": 0}

    # Inspect 2019 training pool only for target design decisions (avoids tuning on eval!)
    meta = json.loads((DATA_DIR / "feature_meta.json").read_text())
    fb_idx = meta["all_features"].index("frac_burnable")

    for row in tr19.itertuples(index=False):
        with np.load(DATA_DIR / "cubes_2019" / f"{row.event_id}.npz") as d:
            dom = d["domain_valid"]
            burn = d["burnable_valid"]
            vf = d["valid_final_any"]
            yi = d["y_init"]
            yf = d["y_final"]
            yany = d["y_any_final"]
            y48 = d["y_48h"]
            dt0 = d["dist_to_t0_m"]
            dc = d["dist_to_center_norm"]
            fb = d["features"][fb_idx]

        # 1. Centering bias (all domain valid vs unburned final-valid burnable)
        cb = np.clip(np.digitize(dc, center_bins) - 1, 0, 9)
        m_any = dom & burn
        m_post = vf & (~yi) & burn
        for i in range(10):
            s1 = m_any & (cb == i)
            s2 = m_post & (cb == i)
            center_stats[i]["n_all"] += int(s1.sum())
            center_stats[i]["y_any"] += int(yany[s1].sum())
            center_stats[i]["n_unburn"] += int(s2.sum())
            center_stats[i]["y_final"] += int(yf[s2].sum())

        # 2. Exposure decay by distance from t0
        if m_post.any():
            di = np.clip(np.digitize(dt0[m_post], dist_bins, right=True) - 1, 0, len(dist_labels) - 1)
            yf_m = yf[m_post]
            y48_m = y48[m_post]
            for i, lbl in enumerate(dist_labels):
                sel = di == i
                dist_stats[lbl]["n_unburn"] += int(sel.sum())
                dist_stats[lbl]["y_final"] += int(yf_m[sel].sum())
                if row.has_step_48h:
                    dist_stats[lbl]["n_48h"] += int(sel.sum())
                    dist_stats[lbl]["y_48h"] += int(y48_m[sel].sum())

        # 3. Sub-grid 30m burnable fraction vs 300m FEDS burn (ALL domain-valid unburned!)
        m_dom_post = vf & (~yi) & dom & np.isfinite(fb)
        if m_dom_post.any():
            nonburn_check["burnable_n"] += int((m_dom_post & burn).sum())
            nonburn_check["burnable_y"] += int(yf[m_dom_post & burn].sum())
            nonburn_check["nonburnable_n"] += int((m_dom_post & (~burn)).sum())
            nonburn_check["nonburnable_y"] += int(yf[m_dom_post & (~burn)].sum())
            fbi = np.clip(np.digitize(fb[m_dom_post], fb_bins, right=True) - 1, 0, len(fb_labels) - 1)
            yf_d = yf[m_dom_post]
            for i, lbl in enumerate(fb_labels):
                sel = fbi == i
                fb_stats[lbl]["n_unburn"] += int(sel.sum())
                fb_stats[lbl]["y_final"] += int(yf_d[sel].sum())

    center_rows = []
    for i, s in center_stats.items():
        center_rows.append({
            "bin": i,
            "dist_center_range": f"[{center_bins[i]:.1f}, {center_bins[i+1]:.1f}]",
            "n_all": s["n_all"],
            "p_any_final": s["y_any"] / max(s["n_all"], 1),
            "n_unburn_post": s["n_unburn"],
            "p_post_issue_burn": s["y_final"] / max(s["n_unburn"], 1),
        })
    pd.DataFrame(center_rows).to_csv(OUT_DIR / "bias_centering_2019.csv", index=False)

    tot_y_post = sum(s["y_final"] for s in dist_stats.values())
    dist_rows = []
    cum_y = 0
    for lbl, s in dist_stats.items():
        cum_y += s["y_final"]
        dist_rows.append({
            "dist_to_t0_m": lbl,
            "n_unburn": s["n_unburn"],
            "y_final": s["y_final"],
            "p_post_burn": s["y_final"] / max(s["n_unburn"], 1),
            "share_of_all_future_burn": s["y_final"] / max(tot_y_post, 1),
            "cum_share_future_burn": cum_y / max(tot_y_post, 1),
            "n_48h": s["n_48h"],
            "y_48h": s["y_48h"],
            "p_48h_burn": s["y_48h"] / max(s["n_48h"], 1),
        })
    pd.DataFrame(dist_rows).to_csv(OUT_DIR / "bias_exposure_decay_2019.csv", index=False)

    fb_rows = [
        {
            "frac_burnable_bin": lbl,
            "n_unburn": s["n_unburn"],
            "y_final": s["y_final"],
            "p_post_burn": s["y_final"] / max(s["n_unburn"], 1),
        }
        for lbl, s in fb_stats.items()
    ]
    pd.DataFrame(fb_rows).to_csv(OUT_DIR / "bias_subgrid_burnable_2019.csv", index=False)

    # Cohort summary
    cohort_summary = {}
    for yr, dfy in ((2019, tr19), (2023, ev23), (2014, ev14)):
        cohort_summary[str(yr)] = {
            "total_ok": int(len(dfy)),
            "by_type": {str(k): int(v) for k, v in dfy["incid_type"].value_counts().items()},
            "by_region": {str(k): int(v) for k, v in dfy["macro_region"].value_counts().items()},
            "with_ge2_steps": int((dfy["n_feds_steps"] >= 2).sum()),
            "with_48h_step": int(dfy["has_step_48h"].sum()),
            "with_tp24_valid": int((dfy["n_tp24_valid"] > 0).sum()),
            "with_base_rank_valid": int((dfy["n_base_rank_valid"] >= 2).sum()),
            "touched_phase5_react": int(dfy["touched_phase5_react"].sum()),
            "burnmd_2019_overlaps": int(dfy["overlaps_burnmd_2019"].sum()),
            "total_unburned_final_valid_cells": int(dfy["n_unburned_valid_final"].sum()),
            "total_y_final_burnable": int(dfy["n_y_final_burnable"].sum()),
            "total_y_48h_burnable": int(dfy["n_y_48h_burnable"].sum()),
        }

    out = {
        "cohorts": cohort_summary,
        "spatial_audit": spatial_audit,
        "mixed_pixel_majority_check_2019": {
            **nonburn_check,
            "p_burnable": nonburn_check["burnable_y"] / max(nonburn_check["burnable_n"], 1),
            "p_nonburnable_majority": nonburn_check["nonburnable_y"] / max(nonburn_check["nonburnable_n"], 1),
        },
        "locked_2024_accessed": False,
    }
    (OUT_DIR / "bias_and_split_audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== Cohort Summary ===")
    for yr, info in cohort_summary.items():
        print(f"  {yr}: total={info['total_ok']} types={info['by_type']} >=2steps={info['with_ge2_steps']} 48h={info['with_48h_step']} p5_touched={info['touched_phase5_react']} burnable_post_cells={info['total_unburned_final_valid_cells']} pos={info['total_y_final_burnable']}")
    print("\n=== Centering Bias (2019) ===")
    print(pd.DataFrame(center_rows).to_string(index=False))
    print("\n=== Exposure Decay from t0 (2019) ===")
    print(pd.DataFrame(dist_rows).to_string(index=False))
    print("\n=== 30m Sub-grid Burnable Fraction vs 300m FEDS Burn (2019) ===")
    print(pd.DataFrame(fb_rows).to_string(index=False))
    print("\n=== Spatial Overlap Audit ===")
    print(json.dumps(spatial_audit, indent=2))


if __name__ == "__main__":
    main()
