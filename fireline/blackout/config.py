"""Frozen mission constants and coordinate helpers for THE BLACKOUT."""

from __future__ import annotations

import math
from pathlib import Path

RAW_DIR = Path("datasets/blackout/raw")
ARTIFACTS_DIR = Path("artifacts/blackout")
REPORTS_DIR = Path("reports/blackout")
OUTPUTS_DIR = Path("outputs/blackout")

GRID_H = 64
GRID_W = 64
N_CELLS = GRID_H * GRID_W  # 4096
RES_M = 100.0
DT_MIN = 10.0

CHECKPOINTS = (18, 30, 42, 54, 66)
CAL_SCENARIO = "CAL01"
BLIND_SCENARIOS = ("BLIND01", "BLIND02")
ALL_SCENARIOS = (CAL_SCENARIO, *BLIND_SCENARIOS)
IGNITION_CELL = "C2015"
IGNITION_STEP = 0
HORIZON_1 = 3  # 30 min
HORIZON_2 = 6  # 60 min

SOURCES = ("DRONE_A", "DRONE_B", "SAT_A", "GROUND_A")
SEED = 2026

# 8-neighbor stencil matching historical_transitions.csv distance_m in {100.0, 141.42}.
# In BLACKOUT coordinates: x_m = col * 100 (East, +u), y_m = row * 100 (North, +v).
NEIGHBORS_8: tuple[tuple[int, int, float, float, float], ...] = tuple(
    (
        dr,
        dc,
        100.0 * math.hypot(dr, dc),
        dc / math.hypot(dr, dc),  # unit East (+u)
        dr / math.hypot(dr, dc),  # unit North (+v; y_m = row * 100!)
    )
    for dr, dc in (
        (-1, 0),
        (1, 0),
        (0, -1),
        (0, 1),
        (-1, -1),
        (-1, 1),
        (1, -1),
        (1, 1),
    )
)


def cell_id_to_rc(cell_id: str) -> tuple[int, int]:
    """Convert 'C0000'..'C4095' to (row, col) with row=y/100 (North), col=x/100 (East)."""
    if not isinstance(cell_id, str) or len(cell_id) != 5 or cell_id[0] != "C":
        raise ValueError(f"Invalid cell_id: {cell_id!r}")
    idx = int(cell_id[1:])
    if not (0 <= idx < N_CELLS):
        raise ValueError(f"cell_id out of bounds: {cell_id!r}")
    return idx // GRID_W, idx % GRID_W


def rc_to_cell_id(row: int, col: int) -> str:
    """Convert (row, col) to 'C0000'..'C4095'."""
    if not (0 <= row < GRID_H and 0 <= col < GRID_W):
        raise ValueError(f"(row, col) out of bounds: {(row, col)!r}")
    return f"C{row * GRID_W + col:04d}"
