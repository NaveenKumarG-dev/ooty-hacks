"""64x64 gridded terrain arrays and precomputed 8-neighbor slope/distance tensors."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import GRID_H, GRID_W, NEIGHBORS_8, cell_id_to_rc


@dataclass(frozen=True)
class TerrainGrid:
    """Canonical (64, 64) grid where row=y_m/100 (North) and col=x_m/100 (East)."""

    elevation_m: np.ndarray  # (64, 64)
    fuel_density: np.ndarray  # (64, 64) imputed
    fuel_moisture: np.ndarray  # (64, 64) imputed
    burnable: np.ndarray  # (64, 64) bool
    land_cover: np.ndarray  # (64, 64) str
    fuel_density_missing: np.ndarray  # (64, 64) bool
    fuel_moisture_missing: np.ndarray  # (64, 64) bool
    # Precomputed directional geometry from source neighbor k -> target cell (r, c):
    # dir_slope_deg[k, r, c] = degrees slope FROM neighbor (r-dr, c-dc) TO target (r, c).
    dir_slope_deg: np.ndarray  # (8, 64, 64)
    distance_m: np.ndarray  # (8,)
    unit_u: np.ndarray  # (8,) East component from src -> target
    unit_v: np.ndarray  # (8,) North component from src -> target
    src_valid_mask: np.ndarray  # (8, 64, 64) bool: neighbor inside grid and burnable


def build_terrain_grid(clean_terrain_df: pd.DataFrame) -> TerrainGrid:
    """Construct verified (64, 64) terrain arrays from `clean_terrain()` output."""
    elev = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    fd = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    fm = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    burn = np.zeros((GRID_H, GRID_W), dtype=bool)
    lc = np.empty((GRID_H, GRID_W), dtype=object)
    fd_miss = np.zeros((GRID_H, GRID_W), dtype=bool)
    fm_miss = np.zeros((GRID_H, GRID_W), dtype=bool)

    for row in clean_terrain_df.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        if int(row.x_m) != c * 100 or int(row.y_m) != r * 100:
            raise ValueError(f"Coordinate mismatch for {row.cell_id}: ({row.x_m},{row.y_m}) vs ({c*100},{r*100})")
        elev[r, c] = float(row.elevation_m)
        fd[r, c] = float(row.fuel_density_imputed)
        fm[r, c] = float(row.fuel_moisture_imputed)
        burn[r, c] = bool(int(row.burnable) == 1)
        lc[r, c] = str(row.land_cover_clean)
        fd_miss[r, c] = bool(int(row.fuel_density_missing) == 1)
        fm_miss[r, c] = bool(int(row.fuel_moisture_missing) == 1)

    dir_slope = np.zeros((8, GRID_H, GRID_W), dtype=np.float64)
    src_valid = np.zeros((8, GRID_H, GRID_W), dtype=bool)
    dist_arr = np.zeros(8, dtype=np.float64)
    uu_arr = np.zeros(8, dtype=np.float64)
    uv_arr = np.zeros(8, dtype=np.float64)

    for k, (dr, dc, dist_m, du, dv) in enumerate(NEIGHBORS_8):
        dist_arr[k] = dist_m
        uu_arr[k] = du
        uv_arr[k] = dv
        # Neighbor source cell is at (r - dr, c - dc) so vector src -> target is (+dr, +dc).
        r_dst_lo, r_dst_hi = max(0, dr), min(GRID_H, GRID_H + dr)
        c_dst_lo, c_dst_hi = max(0, dc), min(GRID_W, GRID_W + dc)
        r_src_lo, r_src_hi = r_dst_lo - dr, r_dst_hi - dr
        c_src_lo, c_src_hi = c_dst_lo - dc, c_dst_hi - dc

        de = elev[r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] - elev[r_src_lo:r_src_hi, c_src_lo:c_src_hi]
        dir_slope[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] = np.rad2deg(np.arctan2(de, dist_m))
        src_valid[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] = (
            burn[r_src_lo:r_src_hi, c_src_lo:c_src_hi] & burn[r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi]
        )

    return TerrainGrid(
        elevation_m=elev,
        fuel_density=fd,
        fuel_moisture=fm,
        burnable=burn,
        land_cover=lc,
        fuel_density_missing=fd_miss,
        fuel_moisture_missing=fm_miss,
        dir_slope_deg=dir_slope,
        distance_m=dist_arr,
        unit_u=uu_arr,
        unit_v=uv_arr,
        src_valid_mask=src_valid,
    )
