"""Scientific EDA and publication-quality visualizations for PyroStack and BurnMD."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.discovery import resolve_pyrostack_layers

logger = get_logger(__name__)

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 9,
    }
)


def _read_masked_band(path: Path, band: int = 1) -> tuple[np.ndarray, Any, tuple[float, float, float, float]]:
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(path) as src:
            arr = src.read(band).astype(np.float32)
            nd = src.nodata
            invalid = ~np.isfinite(arr)
            if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                invalid |= arr == np.float32(nd)
            arr[invalid] = np.nan
            extent = (src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top)
            return arr, src.res, extent


def _pick_representative_incidents(inv_df: pd.DataFrame) -> list[dict[str, Any]]:
    elig = inv_df[
        (inv_df["has_fire_times"] == True)  # noqa: E712
        & (inv_df["n_corrupt_files"] == 0)
        & (inv_df["n_feds_steps"] >= 6)
        & (inv_df["farea_burned_px_final"].fillna(0) >= 20)
    ].copy()
    chosen: list[dict[str, Any]] = []
    # Pick a well-observed mid-large CONUS fire (2024 preferred for complete roads/veg)
    conus = elig[(elig["region"] == "CONUS") & (elig["n_layers_present"] == 26)]
    if not conus.empty:
        conus_sorted = conus.sort_values("farea_burned_px_final")
        idx = min(len(conus_sorted) - 1, int(len(conus_sorted) * 0.75))
        chosen.append(conus_sorted.iloc[idx].to_dict())
    # Pick a well-observed AK fire
    ak = elig[elig["region"] == "AK"]
    if not ak.empty:
        ak_sorted = ak.sort_values("farea_burned_px_final")
        idx = min(len(ak_sorted) - 1, int(len(ak_sorted) * 0.70))
        chosen.append(ak_sorted.iloc[idx].to_dict())
    return chosen


def _plot_temporal_spatial_coverage(
    ps_df: pd.DataFrame, bm_audit: dict[str, Any] | None, out_path: Path
) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))

    # 1. PyroStack incidents by year and region
    ct = pd.crosstab(ps_df["year"], ps_df["region"])
    ct.plot(kind="bar", stacked=True, ax=axes[0], color=["#1f77b4", "#d62728"])
    axes[0].set_title("PyroStack Local Incidents by Year & Region")
    axes[0].set_xlabel("Year")
    axes[0].set_ylabel("Incident count")
    axes[0].tick_params(axis="x", rotation=0)

    # 2. Spatial distribution (CONUS + AK lon/lat)
    colors = {2019: "#2ca02c", 2023: "#ff7f0e", 2024: "#1f77b4"}
    for yr, grp in ps_df.dropna(subset=["lon0", "lat0"]).groupby("year"):
        lon = 0.5 * (grp["lon0"] + grp["lon1"])
        lat = 0.5 * (grp["lat0"] + grp["lat1"])
        sizes = np.clip(np.log10(grp["burn_bnd_ac"].fillna(100).clip(lower=1)) * 6.0, 4.0, 38.0)
        axes[1].scatter(lon, lat, s=sizes, alpha=0.55, label=str(yr), color=colors.get(int(yr), "#555"))
    axes[1].set_title("PyroStack Spatial Coverage (CONUS & AK)")
    axes[1].set_xlabel("Longitude (°)")
    axes[1].set_ylabel("Latitude (°)")
    axes[1].legend(title="Year", markerscale=1.2)

    # 3. BurnMD incidents by state
    if bm_audit and bm_audit.get("incidents_by_state"):
        s = pd.Series(bm_audit["incidents_by_state"]).sort_values()
        s.plot(kind="barh", ax=axes[2], color="#9467bd")
        axes[2].set_title("BurnMD Unique Incidents by State (2018–2021)")
        axes[2].set_xlabel("Incident count")
        axes[2].set_ylabel("")
    else:
        axes[2].text(0.5, 0.5, "BurnMD audit unavailable", ha="center", va="center")
        axes[2].set_axis_off()

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_distributions_and_imbalance(ps_df: pd.DataFrame, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2))

    # Burned area (acres, log10)
    ac = ps_df["burn_bnd_ac"].dropna()
    ac = ac[ac > 0]
    axes[0, 0].hist(np.log10(ac), bins=35, color="#d95f02", alpha=0.85, edgecolor="white")
    axes[0, 0].set_title("Incident Size Distribution (log10 BurnBndAc)")
    axes[0, 0].set_xlabel("log10(Acres)")
    axes[0, 0].set_ylabel("Incidents")
    axes[0, 0].axvline(np.log10(ac.median()), color="black", linestyle="--", linewidth=1, label=f"Median: {ac.median():.0f} ac")
    axes[0, 0].legend()

    # Duration (hours)
    dur = ps_df["duration_hours"].dropna()
    axes[0, 1].hist(dur.clip(upper=dur.quantile(0.99)), bins=35, color="#1b9e77", alpha=0.85, edgecolor="white")
    axes[0, 1].set_title("Observation Duration (capped at p99)")
    axes[0, 1].set_xlabel("Hours")
    axes[0, 1].set_ylabel("Incidents")
    axes[0, 1].axvline(dur.median(), color="black", linestyle="--", linewidth=1, label=f"Median: {dur.median():.0f} h")
    axes[0, 1].legend()

    # FEDS 12h observation step count
    feds = ps_df["n_feds_steps"].dropna()
    axes[1, 0].hist(feds.clip(upper=feds.quantile(0.99)), bins=35, color="#7570b3", alpha=0.85, edgecolor="white")
    axes[1, 0].set_title("FEDS 12-Hour Observation Steps per Incident")
    axes[1, 0].set_xlabel("Number of FEDS bands")
    axes[1, 0].set_ylabel("Incidents")
    axes[1, 0].axvline(feds.median(), color="black", linestyle="--", linewidth=1, label=f"Median: {feds.median():.0f}")
    axes[1, 0].legend()

    # Fire-pixel class imbalance (fraction burned across all timesteps & grid cells)
    pr = ps_df["farea_pos_rate_all_steps"].dropna() * 100.0
    axes[1, 1].hist(pr, bins=35, color="#e7298a", alpha=0.85, edgecolor="white")
    axes[1, 1].set_title("Fire-Pixel Positive Rate per Incident (Class Imbalance)")
    axes[1, 1].set_xlabel("Burned pixels (% of all cells × steps)")
    axes[1, 1].set_ylabel("Incidents")
    axes[1, 1].axvline(pr.median(), color="black", linestyle="--", linewidth=1, label=f"Median: {pr.median():.2f}%")
    axes[1, 1].legend()

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_completeness_and_missingness(ps_audit: dict[str, Any], out_path: Path) -> None:
    ls = ps_audit.get("layer_summary", {})
    layers = list(ls.keys())
    presence = [ls[k]["presence_fraction"] * 100.0 for k in layers]
    miss_frac = [
        (ls[k]["sample_stats"]["nan_fraction"] + ls[k]["sample_stats"]["nodata_fraction"]) * 100.0
        for k in layers
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.2), sharey=True)
    y = np.arange(len(layers))

    axes[0].barh(y, presence, color="#2b8cbe")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(layers)
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, 105)
    axes[0].set_xlabel("Incidents with layer present (%)")
    axes[0].set_title("PyroStack Layer Presence (All Local Incidents)")

    axes[1].barh(y, miss_frac, color="#e34a33")
    axes[1].set_xlabel("NaN + NoData pixels (%) [stratified sample]")
    axes[1].set_title("Pixel-Level Missingness (Stratified Sample)")

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_fire_progression(rep_rows: list[dict[str, Any]], root: Path, out_path: Path) -> None:
    if not rep_rows:
        return
    n_rows = len(rep_rows)
    n_cols = 5
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(15, 3.3 * n_rows), squeeze=False)

    for r, row in enumerate(rep_rows):
        inc_dir = root / str(row["rel_dir"])
        layers = resolve_pyrostack_layers(inc_dir)
        ft = pd.read_csv(inc_dir / "fire_times.csv")
        feds_times = ft.loc[ft["feds"].astype(bool), "time"].tolist()
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(layers["farea"]) as src:
                n_bands = src.count
                idxs = np.unique(np.linspace(1, n_bands, num=n_cols, dtype=int))
                # Pad if fewer than n_cols
                while len(idxs) < n_cols:
                    idxs = np.append(idxs, n_bands)
                for c, b in enumerate(idxs[:n_cols]):
                    arr = src.read(int(b)).astype(np.float32)
                    ax = axes[r, c]
                    ax.imshow(arr > 0, cmap="inferno", vmin=0, vmax=1, interpolation="nearest")
                    t_label = feds_times[int(b) - 1][:13] if (int(b) - 1) < len(feds_times) else f"b{b}"
                    px = int((arr > 0).sum())
                    ax.set_title(f"{row['event_id'][:10]}… | {t_label}\n({px} px @ 300m)", fontsize=8)
                    ax.set_xticks([])
                    ax.set_yticks([])

    fig.suptitle("Representative Wildfire Progression (FEDS 12-hour Binary Fire Area)", fontsize=11, y=1.01)
    fig.tight_layout(h_pad=1.6)
    fig.subplots_adjust(hspace=0.32)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_environmental_layers(rep_row: dict[str, Any], root: Path, out_path: Path) -> None:
    inc_dir = root / str(rep_row["rel_dir"])
    layers = resolve_pyrostack_layers(inc_dir)
    panels = [
        ("elev", "Elevation (m) [30 m]", "terrain", 1),
        ("slpd", "Slope (°) [30 m]", "magma", 1),
        ("asp", "Aspect (°) [30 m]", "twilight", 1),
        ("cc", "Canopy Cover (%) [30 m]", "YlGn", 1),
        ("fbfm40", "Fuel Model 40 [30 m]", "tab20", 1),
        ("ws", "Wind Speed (mph) [600 m, t_mid]", "viridis", None),
        ("m1", "1-hr Dead FM (%) [600 m, t_mid]", "YlOrBr_r", None),
        ("farea", "Final Burned Area [300 m]", "inferno", -1),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(15, 7.2))
    for ax, (key, title, cmap, band_spec) in zip(axes.flat, panels):
        if key not in layers:
            ax.text(0.5, 0.5, f"{key}\nMISSING", ha="center", va="center")
            ax.set_axis_off()
            continue
        with rasterio.open(layers[key]) as src:
            cnt = src.count
        b = 1 if band_spec == 1 else (cnt if band_spec == -1 else max(1, cnt // 2))
        arr, _, _ = _read_masked_band(layers[key], band=b)
        im = ax.imshow(arr, cmap=cmap, interpolation="nearest")
        ax.set_title(title, fontsize=8.5)
        ax.set_xticks([])
        ax.set_yticks([])
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.suptitle(
        f"Multi-Resolution Environmental Rasters — {rep_row['event_id']} ({rep_row.get('incid_name','')}, {rep_row['year']})",
        fontsize=11,
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _compute_and_plot_spread_relationships(
    ps_df: pd.DataFrame, root: Path, out_path: Path, sample_n: int = 30
) -> dict[str, Any]:
    """Compare burned vs unburned pixel covariate distributions across sampled fires."""
    from scipy.ndimage import zoom

    elig = ps_df[
        (ps_df["has_fire_times"] == True)  # noqa: E712
        & (ps_df["n_corrupt_files"] == 0)
        & (ps_df["n_feds_steps"] >= 3)
        & (ps_df["farea_burned_px_final"].fillna(0) >= 10)
    ].sort_values("farea_burned_px_final")
    if elig.empty:
        return {}
    idx = np.linspace(0, len(elig) - 1, num=min(sample_n, len(elig)), dtype=int)
    sub = elig.iloc[idx]

    vars_info = [
        ("elev", "Elevation (m)", "static"),
        ("slpd", "Slope (°)", "static"),
        ("cc", "Canopy Cover (%)", "static"),
        ("ws", "Wind Speed (mph)", "weather"),
        ("m1", "1-hr Dead Fuel Moisture (%)", "weather"),
        ("t2m", "Air Temp (K, 9 km)", "weather"),
    ]
    burned_vals: dict[str, list[float]] = {k: [] for k, _, _ in vars_info}
    unburned_vals: dict[str, list[float]] = {k: [] for k, _, _ in vars_info}

    rng = np.random.default_rng(2026)
    for row in sub.to_dict(orient="records"):
        inc_dir = root / str(row["rel_dir"])
        layers = resolve_pyrostack_layers(inc_dir)
        if "farea" not in layers:
            continue
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(layers["farea"]) as fsrc:
                f_final = fsrc.read(fsrc.count).astype(np.float32)
        f_mask = np.isfinite(f_final) & (f_final > 0)
        u_mask = np.isfinite(f_final) & (f_final == 0)
        if f_mask.sum() < 5 or u_mask.sum() < 5:
            continue
        fh, fw = f_final.shape
        for key, _, kind in vars_info:
            if key not in layers:
                continue
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
                with rasterio.open(layers[key]) as lsrc:
                    if kind == "static":
                        arr = lsrc.read(1).astype(np.float32)
                    else:
                        stack = lsrc.read().astype(np.float32)
                        if not np.isfinite(stack).any():
                            continue
                        with np.errstate(all="ignore"):
                            arr = np.nanmedian(stack, axis=0)
                    nd = lsrc.nodata
                    if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                        arr[arr == np.float32(nd)] = np.nan
            if arr.shape != (fh, fw):
                zy, zx = fh / arr.shape[0], fw / arr.shape[1]
                # Nearest keeps no fake NaN smearing across coarse grids
                arr_rs = zoom(np.nan_to_num(arr, nan=-99999.0), (zy, zx), order=0)
                arr_rs[arr_rs <= -99998.0] = np.nan
            else:
                arr_rs = arr
            bv = arr_rs[f_mask]
            uv = arr_rs[u_mask]
            bv = bv[np.isfinite(bv)]
            uv = uv[np.isfinite(uv)]
            if bv.size > 0 and uv.size > 0:
                b_take = rng.choice(bv, size=min(200, bv.size), replace=False)
                u_take = rng.choice(uv, size=min(200, uv.size), replace=False)
                burned_vals[key].extend(b_take.tolist())
                unburned_vals[key].extend(u_take.tolist())

    fig, axes = plt.subplots(2, 3, figsize=(13.5, 7.2))
    stats_out: dict[str, Any] = {}
    for ax, (key, label, _) in zip(axes.flat, vars_info):
        bv = np.array(burned_vals[key], dtype=np.float64)
        uv = np.array(unburned_vals[key], dtype=np.float64)
        if bv.size == 0 or uv.size == 0:
            ax.set_title(f"{label} (no data)")
            continue
        bp = ax.boxplot(
            [uv, bv],
            tick_labels=["Unburned", "Burned"],
            patch_artist=True,
            showfliers=False,
        )
        bp["boxes"][0].set_facecolor("#4c78a8")
        bp["boxes"][1].set_facecolor("#e45756")
        ax.set_title(label, fontsize=9.5)
        stats_out[key] = {
            "burned_n": int(bv.size),
            "unburned_n": int(uv.size),
            "burned_median": float(np.median(bv)),
            "unburned_median": float(np.median(uv)),
            "burned_mean": float(np.mean(bv)),
            "unburned_mean": float(np.mean(uv)),
        }

    fig.suptitle(
        f"Burned vs. Unburned Pixel Covariate Distributions ({len(sub)} Stratified Incidents)",
        fontsize=11,
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return stats_out


def run_eda(cfg: FirelineConfig) -> Path:
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")
    eda_dir = cfg.paths.resolve(root, "eda_dir")
    eda_dir.mkdir(parents=True, exist_ok=True)

    ps_df = pd.read_csv(reports_dir / "pyrostack_inventory.csv")
    ps_audit = json.loads((reports_dir / "pyrostack_audit.json").read_text(encoding="utf-8"))
    bm_path = reports_dir / "burnmd_audit.json"
    bm_audit = json.loads(bm_path.read_text(encoding="utf-8")) if bm_path.is_file() else None

    logger.info("Generating EDA visualisations under %s", eda_dir)
    _plot_temporal_spatial_coverage(ps_df, bm_audit, eda_dir / "01_temporal_spatial_coverage.png")
    _plot_distributions_and_imbalance(ps_df, eda_dir / "02_size_duration_class_imbalance.png")
    _plot_completeness_and_missingness(ps_audit, eda_dir / "03_layer_completeness_missingness.png")

    rep_rows = _pick_representative_incidents(ps_df)
    _plot_fire_progression(rep_rows, root, eda_dir / "04_representative_fire_progression.png")
    if rep_rows:
        _plot_environmental_layers(rep_rows[0], root, eda_dir / "05_environmental_rasters_and_spread.png")

    rel_stats = _compute_and_plot_spread_relationships(
        ps_df, root, eda_dir / "06_terrain_fuel_weather_relationships.png"
    )

    eda_summary = {
        "n_incidents_pyrostack": int(len(ps_df)),
        "representative_incidents": [r["event_id"] for r in rep_rows],
        "burned_vs_unburned_covariate_stats": rel_stats,
        "figures": [
            "01_temporal_spatial_coverage.png",
            "02_size_duration_class_imbalance.png",
            "03_layer_completeness_missingness.png",
            "04_representative_fire_progression.png",
            "05_environmental_rasters_and_spread.png",
            "06_terrain_fuel_weather_relationships.png",
        ],
    }
    out_json = eda_dir / "eda_summary.json"
    out_json.write_text(json.dumps(eda_summary, indent=2), encoding="utf-8")
    logger.info("EDA complete -> %s", out_json)
    return out_json
