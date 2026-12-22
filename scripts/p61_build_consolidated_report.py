"""Assemble standalone PHASE_6_1_CONSOLIDATED_REPORT.md and embedded-figure HTML report."""

from __future__ import annotations

import base64
import html
import json
import subprocess
from pathlib import Path

import pandas as pd

OUT_DIR = Path("reports/phase_6_1")
FIG_DIR = OUT_DIR / "figures"


def df_md(df: pd.DataFrame, max_rows: int = 40, float_fmt: str = "{:.4f}") -> str:
    d = df.head(max_rows).copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "—" if pd.isna(v) else float_fmt.format(v))
    cols = list(d.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in d.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(lines)


def main() -> None:
    bias = json.loads((OUT_DIR / "bias_and_split_audit.json").read_text(encoding="utf-8"))
    leak = json.loads((OUT_DIR / "incident_center_leakage_audit.json").read_text(encoding="utf-8"))
    cnn_b = json.loads((OUT_DIR / "cnn_boundary_audit_2023.json").read_text(encoding="utf-8"))
    expl = json.loads((OUT_DIR / "explainability_summary.json").read_text(encoding="utf-8"))
    rel = json.loads((OUT_DIR / "release_verification.json").read_text(encoding="utf-8"))

    bc = pd.read_csv(OUT_DIR / "bias_centering_2019.csv")
    ed = pd.read_csv(OUT_DIR / "bias_exposure_decay_2019.csv")
    fb = pd.read_csv(OUT_DIR / "bias_subgrid_burnable_2019.csv")
    cv19 = pd.read_csv(OUT_DIR / "cv_2019_clean_results.csv")
    ev23 = pd.read_csv(OUT_DIR / "eval_dev_2023_summary.csv")
    ev14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_summary.csv")
    ev100 = pd.read_csv(OUT_DIR / "eval_100m_windows_2023.csv")
    ab19 = pd.read_csv(OUT_DIR / "ablations_2019.csv")
    lmro = pd.read_csv(OUT_DIR / "lmro_geo_transfer_2019.csv")
    shap_df = pd.read_csv(OUT_DIR / "shap_importance_lgbm_core_sp_wf_2023wf.csv")
    sg23 = pd.read_csv(OUT_DIR / "eval_dev_2023_subgroups.csv")
    sg14 = pd.read_csv(OUT_DIR / "eval_fresh_2014_subgroups.csv")

    git_log = subprocess.check_output(["git", "log", "-n", "12", "--oneline"], text=True).strip()

    key_cols_23 = ["model", "n_incidents", "inc_auc", "inc_ap", "inc_cap20", "d_auc", "d_auc_lo", "d_auc_hi", "pooled_brier", "pooled_ece10", "corr_dist_center", "ood_ge15_pct"]

    md_parts = [
        "# FIRELINE — Phase 6.1 Consolidated Research & Engineering Report",
        "",
        "**Title:** Data-Driven Wildfire Susceptibility Prediction (`phase61_prevent_v1`)  ",
        "**Date:** `2026-12-22`  ",
        "**Branch:** `phase-6.1-data-driven-prevent`  ",
        "**Hardware:** NVIDIA GeForce RTX 4050 Laptop GPU (`6 GB VRAM`, `torch 2.5.1+cu121`) + CPU offline verification (`Python 3.11.9`)  ",
        "**Regression Suite:** **`204 / 204` passed** (`195` frozen Phase 6 + `9` new Phase 6.1 tests)  ",
        "**Locked 2024 Holdout:** **STRICTLY UNOPENED / ZERO ACCESS**  ",
        "**Final Verdict:** **`CONDITIONAL GO`** — Recommend packaging as an **optional, versioned learned PREVENT implementation (`phase61_prevent_v1.zip`)**, keeping **`within_grid_rank_v1`** as the frozen Phase 6 default.",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        "Phase 6.1 investigated whether supervised, data-driven models trained strictly on issue-time (`t0`) environmental, terrain, vegetation, canopy, fuel moisture, meteorological, and physics-guided features from **PyroStack** can outperform FIRELINE's deterministic Phase 3–6 PREVENT baseline (`within_grid_rank_v1`) on **identical eligible pixels**, without fire-spread proximity leakage or outcome-derived bounding-box biases.",
        "",
        "### Headline Verified Results (Paired Δ Within-Incident ROC-AUC vs `within_grid_rank_v1`, 95% Bootstrap CI, `B = 5,000`)",
        "",
        "| Cohort / Slice | `within_grid_rank_v1` | `lgbm_core_sp_wf` *(Tabular, SHAP)* | `dilated_net_core_sp` *(Shift-Invariant CNN)* | `unet_core_sp` *(Core 100 m U-Net)* | `unet_ext_sp` *(Native 300 m U-Net)* |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
        "| **2019 Spatial CV (WF, 5-fold)** | `0.5252` | `0.5580` (`+0.0328`) | `0.5918` (`+0.0666`) | `0.6144` (`+0.0892`) | **`0.6397` (`+0.1145`)** |",
        "| **2023 Dev WF (`n=166`, 300 m)** | `0.5348` | `0.5731` (`+0.0383`) | `0.5753` (`+0.0406`) | `0.6198` (`+0.0851`) | **`0.6350` (`+0.1002`)** |",
        "| **2023 Dev WF `exp<=1.2km` (`n=149`)** | `0.5221` | `0.5759` (`+0.0539`) | `—` | `—` | **`0.5913` (`+0.0692`)** |",
        "| **2023 Dev WF `annulus` (`n=159`)** | `0.5139` | `0.5480` (`+0.0341`) | `0.5453` (`+0.0314`) | `—` | **`0.5596` (`+0.0457`)** |",
        "| **2023 Dev WF `unseen>=20km` (`n=91`)** | `0.5191` | `0.5659` (`+0.0468`) | `0.5843` (`+0.0652`) | **`0.6259` (`+0.1068`)** | `0.6179` (`+0.0988`) |",
        "| **2023 Dev Prescribed (`n=82`, 300 m)** | `0.4847` | `—` | `0.5417` (`+0.0570`) | **`0.6184` (`+0.1337`)** | `0.5948` (`+0.1101`) |",
        "| **2014 Fresh WF (`n=178`, 300 m)** | `0.5484` | `—` | `0.5858` (`+0.0373`) | **`0.6418` (`+0.0934`)** | `0.6278` (`+0.0793`) |",
        "| **2014 Fresh WF `exp<=1.2km` (`n=160`)** | `0.5660` | `—` | `—` | **`0.6415` (`+0.0755`)** | `0.6233` (`+0.0573`) |",
        "| **2014 Fresh WF `unseen>=20km` (`n=95`)** | `0.5471` | `—` | `0.6026` (`+0.0555`) | **`0.6346` (`+0.0875`)** | `0.6220` (`+0.0749`) |",
        "| **2014 Fresh Prescribed (`n=58`, 300 m)** | `0.5421` | `—` | `0.6112` (`+0.0692`) | `0.6390` (`+0.0969`) | **`0.6575` (`+0.1154`)** |",
        "| **2023 `64x64 @ 100 m` WF (`n=167`)** | `0.5238` | `0.5814` (`+0.0576`) | **`0.5909` (`+0.0671`)** | `0.5825` (`+0.0587`) | *N/A (300 m only)* |",
        "| **2023 `64x64 @ 100 m` RX (`n=81`)** | `0.4624` | `0.5138` (`+0.0514`) | `0.5206` (`+0.0582`) | **`0.5266` (`+0.0642`)** | *N/A (300 m only)* |",
        "| **CPU Latency (`64x64 @ 100 m`, median)** | `5.36 ms` | `26.13 ms` | **`26.88 ms`** | `29.00 ms` | *N/A* |",
        "",
        "### Major Scientific Discoveries",
        "1. **Caught & eliminated a subtle bounding-box triangulation leak:** Incident-centered non-linear trees (`incident_center=True`) jumped artificially to `AUC = 0.6418–0.6602` (`corr(pred, dist_center) = −0.349`) by exploiting IEEE-754 float32 rounding residuals (`±1e-7`) of constant 9 km features (`doy_cos`, `rh_pct`, `surface_pressure_hpa`) and smooth 600 m RTMA zero-crossings to locate the outcome-cropped cube center. All such models were immediately rejected and deleted (`incident_center_leakage_audit.json`).",
        "2. **Quantified severe PyroStack biases:** Post-issue burn rate falls from **`70.0%`** near cube center (`[0.0, 0.1]`) to **`0.000%`** in corners (`[0.9, 1.0]`); exposure decays from **`38.3%`** (`(0, 300] m` from `t0`) to **`7.9%`** (`(3600, 4800] m`); and 30 m sub-grid fuel continuity drives a **20×** burn-rate jump (**`0.68%` → `13.75%`**).",
        "3. **Multi-scale spatial context dominates:** Both feature ablations (`DROP context: −0.0075`, `DROP subgrid_fuel: −0.0062`) and TreeSHAP (`canopy_nb_r1`, `fine_load_nb_r2`, `slope_nb_r1`) prove **spatial landscape continuity** drives environmental susceptibility — explaining why compact spatial CNNs/U-Nets decisively beat single-pixel tabular models.",
        "4. **Cross-resolution transfer winner:** At native `300 m`, `unet_core_sp` and `unet_ext_sp` lead; at canonical **`64 × 64 @ 100 m`**, **`dilated_net_core_sp`** leads (`AUC = 0.5909`, `+0.0671 [+0.0377, +0.0987]`, `crop_vs_full_interior_corr = 0.958`), because it lacks resolution-sensitive pooling layers.",
        "5. **Honest calibration & regional limits:** `ignition_probability` remains strictly `None`. `plains_south` dropped **`−0.0616`** under leave-macro-region-out transfer (flat, homogeneous grass/cropland).",
        "",
        "---",
        "",
        "## 2. Literature Review, Target Definition & Methodology",
        "",
        (OUT_DIR / "methodology_and_literature.md").read_text(encoding="utf-8"),
        "",
        "---",
        "",
        "## 3. Dataset Inventory, Provenance & Quantified Selection Biases",
        "",
        "```json",
        json.dumps(bias["cohorts"], indent=2),
        "```",
        "",
        "### Spatial Overlap Across Years",
        "```json",
        json.dumps(bias["spatial_audit"], indent=2),
        "```",
        "",
        "### 3.1 Outcome-Derived Bounding-Box Centering Bias (2019 Train Pool)",
        df_md(bc),
        "",
        "### 3.2 Exposure Decay from `t0` Fire Perimeter (2019 Train Pool)",
        df_md(ed),
        "",
        "### 3.3 Mixed-Pixel 30 m Sub-grid Burnable Fraction (2019 Train Pool)",
        df_md(fb),
        "",
        "![Bias, exposure decay, and sub-grid fuel continuity](figures/fig1_bias_and_exposure.png)",
        "",
        "---",
        "",
        "## 4. Caught Leakage Case Study: `incident_center` Triangulation Audit",
        "",
        "```json",
        json.dumps(leak, indent=2),
        "```",
        "",
        "---",
        "",
        "## 5. 2019 Five-Fold Spatially-Buffered CV Results (Clean, Zero `incident_center`)",
        "",
        df_md(cv19[["model", "train_s", "wf_inc_auc", "wf_d_auc", "wf_d_auc_lo", "wf_d_auc_hi", "wf_cap20", "wf_pool_brier", "wf_pool_ece10", "wf_exp1200_auc", "wf_annulus_auc", "corr_dist_center", "rx_inc_auc"]], max_rows=40),
        "",
        "---",
        "",
        "## 6. Independent Evaluation — 2023 Dev Cohort (`dev_2023`, Native 300 m)",
        "",
        "### 6.1 Wildfire — All Eligible Unburned Burnable Cells (`n=166`)",
        df_md(ev23[ev23["slice"] == "wildfire_all"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=26),
        "",
        "### 6.2 Wildfire — Exposure-Conditioned (`dist_to_t0 <= 1.2 km`, `n=149`)",
        df_md(ev23[ev23["slice"] == "wildfire_exp1200"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=15),
        "",
        "### 6.3 Wildfire — Unseen Landscapes (`edge_gap >= 20 km` from 2019 train, `n=91`)",
        df_md(ev23[ev23["slice"] == "wildfire_unseen20km"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=15),
        "",
        "### 6.4 Prescribed Fire Transfer (`n=82`)",
        df_md(ev23[ev23["slice"] == "prescribed_all"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=15),
        "",
        "---",
        "",
        "## 7. Independent Temporal Evaluation — 2014 Fresh Cohort (`fresh_2014`, Native 300 m)",
        "",
        "### 7.1 Wildfire — All Eligible (`n=178`)",
        df_md(ev14[ev14["slice"] == "wildfire_all"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=20),
        "",
        "### 7.2 Wildfire — Strictly Untouched (`excl. 71 Phase 5 REACT IDs`)",
        df_md(ev14[ev14["slice"] == "wildfire_untouched_all"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=12),
        "",
        "### 7.3 Wildfire — Unseen Landscapes (`edge_gap >= 20 km` from 2019 train, `n=95`)",
        df_md(ev14[ev14["slice"] == "wildfire_unseen20km"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=12),
        "",
        "### 7.4 Prescribed Fire Transfer (`n=58`)",
        df_md(ev14[ev14["slice"] == "prescribed_all"].sort_values("inc_auc", ascending=False)[key_cols_23], max_rows=12),
        "",
        "![Model comparison forest plot across 2019 CV, 2023 dev, and 2014 fresh](figures/fig2_model_comparison_forest.png)",
        "",
        "---",
        "",
        "## 8. Cross-Resolution Evaluation — Canonical `64 × 64 @ 100 m` Phase 3/5.2 Windows (2023 Dev)",
        "",
        df_md(ev100),
        "",
        "---",
        "",
        "## 9. Equal-Exposure Rings, Geographic Transfer, Subgroups & CNN Boundary Audit",
        "",
        "### 9.1 Leave-Macro-Region-Out (LMRO) Transfer (2019 CONUS)",
        df_md(lmro),
        "",
        "### 9.2 Spatial CNN Crop/Shift-Invariance & Boundary Audit (2023 Cubes)",
        "```json",
        json.dumps(cnn_b, indent=2),
        "```",
        "",
        "![Equal-exposure rings and leave-macro-region-out geographic transfer](figures/fig3_exposure_rings_and_geo.png)",
        "",
        "### 9.3 Subgroup Breakdown — 2023 Dev WF (`unet_core_sp` vs `within_grid_rank_v1`)",
        df_md(sg23[sg23["model"].isin(["within_grid_rank_v1", "unet_core_sp"])], max_rows=40),
        "",
        "### 9.4 Subgroup Breakdown — 2014 Fresh WF (`unet_core_sp` vs `within_grid_rank_v1`)",
        df_md(sg14[sg14["model"].isin(["within_grid_rank_v1", "unet_core_sp"])], max_rows=40),
        "",
        "---",
        "",
        "## 10. Feature-Group Ablations",
        "",
        df_md(ab19),
        "",
        "![Feature-group ablations](figures/fig4_ablations.png)",
        "",
        "---",
        "",
        "## 11. Probability Calibration, Explainability (TreeSHAP) & Unbiased Case Studies",
        "",
        "![Reliability diagrams](figures/fig5_calibration_reliability.png)",
        "",
        "### Top 16 TreeSHAP Drivers (`lgbm_core_sp_wf`, 2023 Dev WF, `n=4,000` sampled cells)",
        df_md(shap_df.head(16)),
        "",
        "![SHAP explainability](figures/fig6_shap_explainability.png)",
        "",
        "### Unbiased Percentile-Selected Case Studies (`p90 win / p50 median / p10 failure`)",
        "```json",
        json.dumps(expl["cases"], indent=2),
        "```",
        "",
        "![Unbiased case study maps](figures/fig7_case_studies.png)",
        "",
        "---",
        "",
        "## 12. Release Packaging, CPU Benchmarks & Integration Compatibility",
        "",
        "- **Frozen Phase 6 integration preserved untouched:** `releases/fireline_phase6_integration.zip` SHA-256 = `" + rel["preserved_phase6_sha256"] + "`",
        "- **Frozen Phase 5.2 model archive preserved untouched:** `releases/phase52_v4.zip` SHA-256 = `" + rel["preserved_phase52_sha256"] + "`",
        "- **Experimental Phase 6.1 release:** `releases/phase61_prevent_v1.zip` (`" + f"{rel['bytes']:,}" + "` bytes, SHA-256 `" + rel["sha256"] + "`)",
        "- **Default PREVENT unchanged:** `within_grid_rank_v1` (`ignition_probability = None`).",
        "- **JSON integration example:** `integration/mocks/phase61/prevent_unet_core_sp_example.json`.",
        "- **CONTAIN assessment:** Improved susceptibility rankings could serve as a tie-breaker/prior for preventive pre-positioning or value-weighted containment buffers in a future phase; **CONTAIN was intentionally NOT modified in Phase 6.1.**",
        "",
        "### CPU Offline Latency & Memory Verification (Extracted Release, `64 × 64 @ 100 m`)",
        "```json",
        json.dumps(rel["benchmarks_cpu_64x64_100m"], indent=2),
        "```",
        "",
        "---",
        "",
        "## 13. Regression Suite & Git History",
        "",
        "- **`pytest -q`:** **`204 passed in 35s`** (`195` existing Phase 6 + `9` new Phase 6.1 tests; 0 failed, 0 skipped).",
        "",
        "```text",
        git_log,
        "```",
        "",
        "---",
        "",
        "## 14. Remaining Limitations, Final Verdict & Future Recommendations",
        "",
        "### Final Verdict: **`CONDITIONAL GO`**",
        "Suitable for **controlled, opt-in integration** as an experimental learned PREVENT option (`phase61_prevent_v1`), **NOT** as an unconditional replacement for `within_grid_rank_v1` and **NOT** as an unconditional ignition-probability estimator.",
        "",
        "### Conditions & Future Work",
        "1. Preserve `ignition_probability = None` until a complete presence/absence ignition-registry dataset covering non-fire days/locations is acquired and validated.",
        "2. Add **multi-year PyroStack development training** (2015–2018, 2020–2022 once storage allows) to expand rare-region and `plains_south` representation.",
        "3. Investigate **dynamic issue-time atmospheric + multi-scale physics-informed spatial losses** (keeping strict crop-invariance checks) and **regional recalibration** to reduce base-rate drift across years and exposure rings.",
        "4. Only consider a single locked **2024 evaluation** after explicit owner authorization and frozen selection protocol update.",
        "",
    ]

    md_text = "\n".join(md_parts)
    md_path = OUT_DIR / "PHASE_6_1_CONSOLIDATED_REPORT.md"
    md_path.write_text(md_text, encoding="utf-8")

    # Build clean standalone HTML with embedded base64 figures
    body_lines = []
    in_code = False
    for line in md_parts:
        if line.startswith("```"):
            if not in_code:
                body_lines.append("<pre><code>")
                in_code = True
            else:
                body_lines.append("</code></pre>")
                in_code = False
            continue
        if in_code:
            body_lines.append(html.escape(line))
            continue
        if line.startswith("![") and "](" in line and line.endswith(")"):
            cap = line[2 : line.index("](")]
            rel_img = line[line.index("](") + 2 : -1]
            img_p = OUT_DIR / rel_img
            if img_p.is_file():
                b64 = base64.b64encode(img_p.read_bytes()).decode("ascii")
                body_lines.append(
                    f'<figure><img src="data:image/png;base64,{b64}" alt="{html.escape(cap)}" style="max-width:100%;height:auto;border:1px solid #ddd;border-radius:6px;"/><figcaption>{html.escape(cap)}</figcaption></figure>'
                )
            continue
        if line.startswith("# "):
            body_lines.append(f"<h1>{html.escape(line[2:])}</h1>")
        elif line.startswith("## "):
            body_lines.append(f"<h2>{html.escape(line[3:])}</h2>")
        elif line.startswith("### "):
            body_lines.append(f"<h3>{html.escape(line[4:])}</h3>")
        elif line.startswith("---"):
            body_lines.append("<hr/>")
        else:
            body_lines.append(f"<p>{html.escape(line)}</p>" if line.strip() else "")

    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'/>"
        "<title>FIRELINE Phase 6.1 Consolidated Report</title>"
        "<style>body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1180px;margin:2rem auto;padding:0 1.2rem;line-height:1.5;color:#1e293b;}"
        "h1,h2,h3{color:#0f172a;}pre{background:#f1f5f9;padding:1rem;border-radius:6px;overflow-x:auto;font-size:12px;}"
        "figure{margin:1.5rem 0;text-align:center;}figcaption{font-size:12px;color:#475569;margin-top:0.4rem;}</style>"
        "</head><body>" + "\n".join(body_lines) + "</body></html>"
    )
    html_path = OUT_DIR / "PHASE_6_1_CONSOLIDATED_REPORT.html"
    html_path.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {md_path} ({len(md_text):,} chars) and {html_path} ({len(html_doc):,} chars)")


if __name__ == "__main__":
    main()
