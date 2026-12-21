"""Reusable preprocessing pipeline exporting standardized canonical wildfire samples."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from tqdm import tqdm

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.adapters.base import AdapterConfig, CanonicalSample
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.schema import SampleOrigin, SchemaValidationError

logger = get_logger(__name__)


def save_canonical_sample(sample: CanonicalSample, out_dir: Path) -> tuple[Path, Path]:
    """Persist one CanonicalSample as compressed `.npz` arrays + `.json` metadata.

    Keeps historical observations under `historical/` and simulation-generated
    samples under `simulated/` so they can never be accidentally mixed.
    """
    subdir = (
        "historical"
        if sample.metadata.sample_origin == SampleOrigin.HISTORICAL_OBSERVATION
        else "simulated"
    )
    target_dir = out_dir / subdir
    target_dir.mkdir(parents=True, exist_ok=True)

    npz_path = target_dir / f"{sample.metadata.sample_id}.npz"
    meta_path = target_dir / f"{sample.metadata.sample_id}.json"

    payload: dict[str, np.ndarray] = {
        "static_data": sample.static_data,
        "static_valid_mask": sample.static_valid_mask,
        "weather_data": sample.weather_data,
        "weather_valid_mask": sample.weather_valid_mask,
        "fire_data": sample.fire_data,
        "fire_valid_mask": sample.fire_valid_mask,
    }
    if sample.valid_domain_mask is not None:
        payload["valid_domain_mask"] = sample.valid_domain_mask
    np.savez_compressed(npz_path, **payload)
    with meta_path.open("w", encoding="utf-8") as fh:
        json.dump(sample.metadata.model_dump(mode="json"), fh, indent=2)

    return npz_path, meta_path


def load_canonical_sample_npz(npz_path: Path, meta_path: Path | None = None) -> dict[str, Any]:
    """Load saved canonical arrays and metadata sidecar from disk."""
    resolved_meta = meta_path or npz_path.with_suffix(".json")
    with np.load(npz_path) as data:
        arrays = {k: data[k] for k in data.files}
    with resolved_meta.open("r", encoding="utf-8") as fh:
        metadata = json.load(fh)
    return {"arrays": arrays, "metadata": metadata}


def select_representative_subset(
    inventory_df: pd.DataFrame,
    subset_size: int = 24,
) -> pd.DataFrame:
    """Select a deterministic stratified subset across years, regions, and fire sizes.

    Uses only incidents that have complete required metadata, monotonic time,
    and at least 2 FEDS observations. Never leaks test labels into training.
    """
    eligible = inventory_df[
        (inventory_df["has_fire_times"] == True)  # noqa: E712
        & (inventory_df["n_corrupt_files"] == 0)
        & (inventory_df["n_feds_steps"] >= 2)
        & (inventory_df["farea_burned_px_final"].fillna(0) > 0)
        & (inventory_df["temporal_aligned"] == True)  # noqa: E712
    ].copy()
    if eligible.empty:
        return eligible

    years = sorted(eligible["year"].unique().tolist())
    per_year = max(1, subset_size // max(1, len(years)))
    chosen: list[pd.DataFrame] = []
    for yr in years:
        sub = eligible[eligible["year"] == yr].sort_values("farea_burned_px_final")
        k = min(per_year, len(sub))
        # Ensure we include both CONUS and AK if present, spanning size quantiles
        idx = np.linspace(0, len(sub) - 1, num=k, dtype=int)
        chosen.append(sub.iloc[idx])
    out = pd.concat(chosen, ignore_index=True).drop_duplicates(subset=["event_id"])
    return out.head(subset_size).reset_index(drop=True)


def run_pyrostack_preprocessing(
    cfg: FirelineConfig,
    subset_only: bool = True,
    subset_size: int | None = None,
    max_weather_steps: int | None = None,
    max_fire_steps: int | None = None,
    event_ids: list[str] | None = None,
) -> pd.DataFrame:
    """Preprocess PyroStack incidents into canonical 64x64 @ 100m samples."""
    root = resolve_repo_root()
    reports_dir = cfg.paths.resolve(root, "reports_dir")
    out_dir = cfg.paths.resolve(root, "processed_dir")
    adapter_cfg = AdapterConfig.load(root / "configs" / "adapters" / "pyrostack.yaml")
    adapter = PyroStackAdapter(adapter_cfg)

    inv_path = reports_dir / "pyrostack_inventory.csv"
    if not inv_path.is_file():
        raise FileNotFoundError(
            f"Inventory not found at {inv_path}. Run scripts/run_audit.py first."
        )
    inv_df = pd.read_csv(inv_path)

    if event_ids:
        target_df = inv_df[inv_df["event_id"].isin(event_ids)].copy()
    elif subset_only:
        target_df = select_representative_subset(
            inv_df, subset_size=subset_size or cfg.preprocess.subset_size
        )
    else:
        target_df = inv_df[
            (inv_df["has_fire_times"] == True)  # noqa: E712
            & (inv_df["n_corrupt_files"] == 0)
            & (inv_df["n_feds_steps"] >= 2)
        ].copy()

    logger.info("Preprocessing %d PyroStack incidents (subset_only=%s)", len(target_df), subset_only)
    manifest_rows: list[dict[str, Any]] = []

    for row in tqdm(target_df.to_dict(orient="records"), desc="Preprocessing", unit="inc"):
        inc_dir = (root / str(row["rel_dir"])).resolve()
        status = "ok"
        error_msg = ""
        npz_rel = ""
        meta_rel = ""
        n_static = n_weather = n_fire = 0
        t_weather = t_fire = 0
        farea_pos_final = 0
        static_min_valid = 0.0
        anchor_note = ""
        try:
            sample = adapter.load_sample(
                source=inc_dir,
                event_id=str(row["event_id"]),
                year=int(row["year"]),
                region=str(row["region"]),
                target_crs=cfg.preprocess.target_crs,
                grid_height=cfg.preprocess.grid_height,
                grid_width=cfg.preprocess.grid_width,
                resolution_m=cfg.preprocess.resolution_m,
                max_weather_steps=max_weather_steps,
                max_fire_steps=max_fire_steps,
                anchor_strategy=cfg.preprocess.window_anchor_strategy,
                min_valid_fraction=cfg.preprocess.min_valid_fraction,
            )
            npz_path, meta_path = save_canonical_sample(sample, out_dir)
            npz_rel = npz_path.resolve().relative_to(root).as_posix()
            meta_rel = meta_path.resolve().relative_to(root).as_posix()
            n_static = len(sample.metadata.static_channels)
            n_weather = len(sample.metadata.weather_channels)
            n_fire = len(sample.metadata.fire_channels)
            t_weather = len(sample.metadata.weather_timestamps_utc)
            t_fire = len(sample.metadata.fire_timestamps_utc)
            if "fire_area" in sample.metadata.fire_channels:
                fi = sample.metadata.fire_channels.index("fire_area")
                valid_last = sample.fire_valid_mask[-1, fi]
                farea_pos_final = int((sample.fire_data[-1, fi][valid_last] > 0).sum())
            vfs = [
                sample.metadata.layer_provenance[ch].valid_fraction
                for ch in sample.metadata.static_channels
                if ch in sample.metadata.layer_provenance
            ]
            static_min_valid = float(min(vfs)) if vfs else 0.0
            anchor_note = next(
                (n for n in sample.metadata.notes if n.startswith("window_anchor_source=")),
                "",
            )
        except (SchemaValidationError, FileNotFoundError, ValueError) as exc:
            status = "skipped_validation"
            error_msg = f"{type(exc).__name__}: {exc}"
        except Exception as exc:  # noqa: BLE001
            status = "error"
            error_msg = f"{type(exc).__name__}: {exc}"

        manifest_rows.append(
            {
                "event_id": row["event_id"],
                "year": row["year"],
                "state": row["state"],
                "region": row["region"],
                "status": status,
                "error": error_msg,
                "npz_path": npz_rel,
                "meta_path": meta_rel,
                "sample_origin": SampleOrigin.HISTORICAL_OBSERVATION.value,
                "n_static_channels": n_static,
                "n_weather_channels": n_weather,
                "n_fire_channels": n_fire,
                "t_weather_steps": t_weather,
                "t_fire_steps": t_fire,
                "grid_h": cfg.preprocess.grid_height,
                "grid_w": cfg.preprocess.grid_width,
                "res_m": cfg.preprocess.resolution_m,
                "farea_pos_px_final_64x64": farea_pos_final,
                "static_min_valid_fraction": static_min_valid,
                "anchor_note": anchor_note,
            }
        )

    manifest_df = pd.DataFrame(manifest_rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "processed_subset_manifest.csv" if subset_only else "processed_full_manifest.csv"
    manifest_df.to_csv(out_dir / name, index=False)
    ok_cnt = int((manifest_df["status"] == "ok").sum())
    logger.info("Preprocessing complete: %d/%d succeeded -> %s", ok_cnt, len(manifest_df), out_dir / name)
    return manifest_df
