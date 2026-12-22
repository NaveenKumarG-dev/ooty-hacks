"""Evaluation-only generalized adapter for THE BLACKOUT mission bundle.

CRITICAL PROVENANCE GUARANTEE:
- Loads ONLY the frozen Phase 9 artifact trained on independent PyroStack 2019 + synthetic
  corruptions (`artifacts/phase_9/generalized_frozen_config.json`).
- NEVER reads `calibration_truth.csv` or `core_reference/historical_transitions.csv` to fit
  any parameter, sensor histogram, threshold, or reliability weight.
- Unknown mission sensors (`DRONE_A`, `DRONE_B`, `SAT_A`, `GROUND_A`) are handled strictly
  through the generic conservative `r_unknown` prior + packet `quality_hint` + conflict gating.
- Writes blind submission to `outputs/blackout_generalized/blackout_submission.csv` without
  touching Phase 1's `outputs/blackout/blackout_submission.csv`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .packet_store import GenericCausalPacketStore, normalize_thermal_packets, normalize_weather_packets
from .reconstruction import (
    GenericSensorModel,
    GenericTerrain,
    GenericTransitionModel,
    build_generic_terrain,
    forecast_paired_generalized,
    reconstruct_state_generalized,
)

GRID_H, GRID_W = 64, 64
FT_TO_M = 0.3048
SENTINEL = -999.0


def load_blackout_terrain_adapter(terrain_csv: Path) -> GenericTerrain:
    """Pure schema/unit adaptation (`ft->m`, dedup, rock burnability mask) — zero label access."""
    df = pd.read_csv(terrain_csv).drop_duplicates("cell_id", keep="first").copy()
    elev = pd.to_numeric(df["elevation"], errors="coerce")
    unit = df["elevation_unit"].astype(str).str.strip().str.lower()
    elev_m = np.where(unit == "ft", elev * FT_TO_M, elev)
    elev_m = np.where(np.isclose(elev_m, SENTINEL) | ~np.isfinite(elev_m), np.nan, elev_m)

    fd = pd.to_numeric(df["fuel_density"], errors="coerce")
    fd = np.where(np.isclose(fd, SENTINEL) | (fd < 0) | (fd > 1.5), np.nan, fd)
    fm = pd.to_numeric(df["fuel_moisture"], errors="coerce")
    fm_miss = np.isnan(fm) | np.isclose(fm.fillna(0.0), SENTINEL) | (fm < 0) | (fm > 1.0)
    fm = np.where(fm_miss, np.nan, fm)

    lc = df["land_cover"].astype(str).str.strip().str.lower()
    burnable = (lc != "rock").astype(bool)
    df["elev_m"] = pd.Series(elev_m).fillna(float(np.nanmedian(elev_m))).values
    df["fd"] = pd.Series(fd).fillna(float(np.nanmedian(fd))).values
    df["fm"] = pd.Series(fm).fillna(float(np.nanmedian(fm))).values
    df["fm_miss"] = fm_miss.astype(float)
    df["burn"] = burnable.astype(bool)
    df.loc[~df["burn"], "fd"] = 0.0
    df["_idx"] = df["cell_id"].str[1:].astype(int)
    df = df.sort_values("_idx").reset_index(drop=True)
    return build_generic_terrain(
        df["elev_m"].to_numpy().reshape(GRID_H, GRID_W),
        df["fd"].to_numpy().reshape(GRID_H, GRID_W),
        df["fm"].to_numpy().reshape(GRID_H, GRID_W),
        df["burn"].to_numpy().reshape(GRID_H, GRID_W),
        df["fm_miss"].to_numpy().reshape(GRID_H, GRID_W),
        res_m=100.0,
    )


def build_blackout_packet_store(thermal_csv: Path, weather_csv: Path) -> GenericCausalPacketStore:
    tp = normalize_thermal_packets(pd.read_csv(thermal_csv))
    wp = normalize_weather_packets(pd.read_csv(weather_csv))
    return GenericCausalPacketStore(tp, wp)


def run_frozen_generalized_blackout(
    frozen_cfg_path: Path,
    store: GenericCausalPacketStore,
    terrain: GenericTerrain,
    scenario_id: str,
    cutoff_step: int,
    ignition_cell: str = "C2015",
    *,
    n_ensemble: int | None = None,
) -> tuple[Any, Any]:
    """Run strictly evaluation-only inference using frozen Phase 9 generalized parameters."""
    cfg = json.loads(frozen_cfg_path.read_text(encoding="utf-8"))
    tmodel = GenericTransitionModel.load(Path(cfg["transition_model_path"]))
    sm_d = cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability={},  # Unknown BLACKOUT sensors strictly use conservative r_unknown prior!
        r_unknown=sm_d["r_unknown"],
        conflict_penalty=sm_d["conflict_penalty"],
    )
    init_mask = np.zeros((GRID_H, GRID_W), dtype=bool)
    idx = int(ignition_cell[1:])
    init_mask[idx // GRID_W, idx % GRID_W] = True
    snap = store.get_available(scenario_id, cutoff_step)
    rec = reconstruct_state_generalized(
        snap, terrain, init_mask, tmodel, smodel,
        burn_duration=cfg["burn_duration"],
        rate_scale=cfg["rate_scale"],
        obs_weight=cfg["obs_weight"],
        max_step_llr=cfg["max_step_llr"],
        use_observations=True,
        use_reliability=True,
        use_delayed=True,
        use_robust_weather=True,
        forecast_horizon=6,
    )
    fc = forecast_paired_generalized(
        rec, terrain, tmodel,
        h1_steps=3, h2_steps=6,
        n_ensemble=int(n_ensemble or cfg["n_ensemble"]),
        use_uncertainty=True,
        rate_scale=cfg["rate_scale"],
        seed=cfg["seed"],
    )
    return rec, fc
