"""Standard Scott & Burgan (2005) FBFM40 surface fuel model lookup table.

Reference:
    Scott, J. H., & Burgan, R. E. (2005). Standard fire behavior fuel models:
    a comprehensive set for use with Rothermel's surface fire spread model.
    USDA Forest Service, Gen. Tech. Rep. RMRS-GTR-153.

All physical parameters are stored in native USDA Rothermel imperial units:
- Loads (`w0_*`): short tons/acre (converted inside Rothermel to lb/ft^2 via * 0.0459137)
- SAV (`sav_*`): ft^-1
- Fuel bed depth (`depth_ft`): ft
- Moisture of extinction (`mx_dead_pct`): percent (%)
- Heat content: 8,000 Btu/lb standard
- Default 20-ft -> midflame wind adjustment factor (WAF): Albini & Baughman (1979)
  sheltered/unsheltered representative values by fuel group.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class FuelModelParams:
    code: int
    name: str
    group: str  # "NB", "GR", "GS", "SH", "TU", "TL", "SB"
    is_burnable: bool
    is_dynamic: bool
    load_1h_tac: float
    load_10h_tac: float
    load_100h_tac: float
    load_lh_tac: float
    load_lw_tac: float
    sav_1h_ft: float
    sav_lh_ft: float
    sav_lw_ft: float
    depth_ft: float
    mx_dead_pct: float
    heat_content_btu_lb: float = 8000.0
    waf_default: float = 0.30


# Complete Scott & Burgan (2005) RMRS-GTR-153 table (40 burnable + 5 non-burnable codes)
FBFM40_TABLE: dict[int, FuelModelParams] = {
    # Non-burnable (NB1–NB9)
    91: FuelModelParams(91, "NB1", "NB", False, False, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0),
    92: FuelModelParams(92, "NB2", "NB", False, False, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0),
    93: FuelModelParams(93, "NB3", "NB", False, False, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0),
    98: FuelModelParams(98, "NB8", "NB", False, False, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0),
    99: FuelModelParams(99, "NB9", "NB", False, False, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0),
    # Grass (GR1–GR9) — unsheltered WAF ~ 0.40
    101: FuelModelParams(101, "GR1", "GR", True, True, 0.10, 0.00, 0.00, 0.30, 0.00, 2200, 2000, 0, 0.4, 15, 8000, 0.40),
    102: FuelModelParams(102, "GR2", "GR", True, True, 0.10, 0.00, 0.00, 1.00, 0.00, 2000, 1800, 0, 1.0, 15, 8000, 0.40),
    103: FuelModelParams(103, "GR3", "GR", True, True, 0.10, 0.40, 0.00, 1.50, 0.00, 1500, 1300, 0, 2.0, 30, 8000, 0.40),
    104: FuelModelParams(104, "GR4", "GR", True, True, 0.25, 0.00, 0.00, 1.90, 0.00, 2000, 1800, 0, 2.0, 15, 8000, 0.40),
    105: FuelModelParams(105, "GR5", "GR", True, True, 0.40, 0.00, 0.00, 2.50, 0.00, 1800, 1600, 0, 1.5, 40, 8000, 0.40),
    106: FuelModelParams(106, "GR6", "GR", True, True, 0.10, 0.00, 0.00, 3.40, 0.00, 2200, 2000, 0, 1.5, 40, 9000, 0.40),
    107: FuelModelParams(107, "GR7", "GR", True, True, 1.00, 0.00, 0.00, 5.40, 0.00, 2000, 1800, 0, 3.0, 15, 8000, 0.40),
    108: FuelModelParams(108, "GR8", "GR", True, True, 0.50, 1.00, 0.00, 7.30, 0.00, 1500, 1300, 0, 4.0, 30, 8000, 0.40),
    109: FuelModelParams(109, "GR9", "GR", True, True, 1.00, 1.00, 0.00, 9.00, 0.00, 1800, 1600, 0, 5.0, 40, 8000, 0.40),
    # Grass-Shrub (GS1–GS4) — WAF ~ 0.35
    121: FuelModelParams(121, "GS1", "GS", True, True, 0.20, 0.00, 0.00, 0.50, 0.65, 2000, 1800, 1800, 0.9, 15, 8000, 0.35),
    122: FuelModelParams(122, "GS2", "GS", True, True, 0.50, 0.50, 0.00, 0.60, 1.00, 2000, 1800, 1800, 1.5, 15, 8000, 0.35),
    123: FuelModelParams(123, "GS3", "GS", True, True, 0.30, 0.25, 0.00, 1.45, 1.25, 1800, 1600, 1600, 1.8, 40, 8000, 0.35),
    124: FuelModelParams(124, "GS4", "GS", True, True, 1.90, 0.30, 0.10, 3.40, 7.10, 1800, 1600, 1600, 2.1, 40, 8000, 0.35),
    # Shrub (SH1–SH9) — WAF ~ 0.30
    141: FuelModelParams(141, "SH1", "SH", True, True, 0.25, 0.25, 0.00, 0.15, 1.30, 2000, 1800, 1600, 1.0, 15, 8000, 0.30),
    142: FuelModelParams(142, "SH2", "SH", True, False, 1.35, 2.40, 0.75, 0.00, 3.85, 2000, 0, 1600, 1.0, 15, 8000, 0.30),
    143: FuelModelParams(143, "SH3", "SH", True, False, 0.45, 3.00, 0.00, 0.00, 6.20, 1600, 0, 1400, 2.4, 40, 8000, 0.30),
    144: FuelModelParams(144, "SH4", "SH", True, False, 0.85, 1.15, 0.20, 0.00, 2.55, 2000, 0, 1600, 3.0, 30, 8000, 0.30),
    145: FuelModelParams(145, "SH5", "SH", True, False, 3.60, 2.10, 0.00, 0.00, 2.90, 750, 0, 1600, 6.0, 15, 8000, 0.30),
    146: FuelModelParams(146, "SH6", "SH", True, False, 2.90, 1.45, 0.00, 0.00, 1.40, 750, 0, 1600, 2.0, 30, 8000, 0.30),
    147: FuelModelParams(147, "SH7", "SH", True, False, 3.50, 5.30, 2.20, 0.00, 3.40, 750, 0, 1600, 6.0, 15, 8000, 0.30),
    148: FuelModelParams(148, "SH8", "SH", True, False, 2.05, 3.40, 0.85, 0.00, 4.35, 750, 0, 1600, 3.0, 40, 8000, 0.30),
    149: FuelModelParams(149, "SH9", "SH", True, True, 4.50, 2.45, 0.00, 1.55, 7.00, 750, 1800, 1500, 4.4, 40, 8000, 0.30),
    # Timber-Understory (TU1–TU5) — sheltered WAF ~ 0.20
    161: FuelModelParams(161, "TU1", "TU", True, True, 0.20, 0.90, 1.50, 0.20, 0.90, 2000, 1800, 1600, 0.6, 20, 8000, 0.20),
    162: FuelModelParams(162, "TU2", "TU", True, False, 0.95, 1.80, 1.25, 0.00, 0.20, 2000, 0, 1600, 1.0, 30, 8000, 0.20),
    163: FuelModelParams(163, "TU3", "TU", True, True, 1.10, 0.15, 0.25, 0.65, 1.10, 1800, 1600, 1400, 1.3, 30, 8000, 0.20),
    164: FuelModelParams(164, "TU4", "TU", True, False, 4.50, 0.00, 0.00, 0.00, 2.00, 2300, 0, 2000, 0.5, 12, 8000, 0.20),
    165: FuelModelParams(165, "TU5", "TU", True, False, 4.00, 4.00, 3.00, 0.00, 3.00, 1500, 0, 750, 1.0, 25, 8000, 0.20),
    # Timber Litter (TL1–TL9) — heavily sheltered WAF ~ 0.15
    181: FuelModelParams(181, "TL1", "TL", True, False, 1.00, 2.20, 3.60, 0.00, 0.00, 2000, 0, 0, 0.2, 30, 8000, 0.15),
    182: FuelModelParams(182, "TL2", "TL", True, False, 1.40, 2.30, 2.20, 0.00, 0.00, 2000, 0, 0, 0.2, 25, 8000, 0.15),
    183: FuelModelParams(183, "TL3", "TL", True, False, 0.50, 2.20, 2.80, 0.00, 0.00, 2000, 0, 0, 0.3, 20, 8000, 0.15),
    184: FuelModelParams(184, "TL4", "TL", True, False, 0.50, 1.50, 4.20, 0.00, 0.00, 2000, 0, 0, 0.4, 25, 8000, 0.15),
    185: FuelModelParams(185, "TL5", "TL", True, False, 1.15, 2.50, 4.40, 0.00, 0.00, 2000, 0, 0, 0.6, 25, 8000, 0.15),
    186: FuelModelParams(186, "TL6", "TL", True, False, 2.40, 1.20, 1.20, 0.00, 0.00, 2000, 0, 0, 0.3, 25, 8000, 0.15),
    187: FuelModelParams(187, "TL7", "TL", True, False, 0.30, 1.40, 8.10, 0.00, 0.00, 2000, 0, 0, 0.4, 25, 8000, 0.15),
    188: FuelModelParams(188, "TL8", "TL", True, False, 5.80, 1.40, 1.10, 0.00, 0.00, 1800, 0, 0, 0.3, 35, 8000, 0.15),
    189: FuelModelParams(189, "TL9", "TL", True, False, 6.65, 3.30, 4.15, 0.00, 0.00, 1800, 0, 0, 0.6, 35, 8000, 0.15),
    # Slash-Blowdown (SB1–SB4) — WAF ~ 0.25
    201: FuelModelParams(201, "SB1", "SB", True, False, 1.50, 3.00, 11.00, 0.00, 0.00, 2000, 0, 0, 1.0, 25, 8000, 0.25),
    202: FuelModelParams(202, "SB2", "SB", True, False, 4.50, 4.25, 4.00, 0.00, 0.00, 2000, 0, 0, 1.0, 25, 8000, 0.25),
    203: FuelModelParams(203, "SB3", "SB", True, False, 5.50, 2.75, 3.00, 0.00, 0.00, 2000, 0, 0, 1.2, 25, 8000, 0.25),
    204: FuelModelParams(204, "SB4", "SB", True, False, 5.25, 3.50, 5.25, 0.00, 0.00, 2000, 0, 0, 2.7, 25, 8000, 0.25),
}

# Approximate Anderson 13 -> Scott & Burgan 40 fallback (only if FBFM40 missing)
FBFM13_TO_40_FALLBACK: dict[int, int] = {
    1: 101, 2: 122, 3: 107, 4: 147, 5: 142, 6: 144, 7: 146,
    8: 183, 9: 188, 10: 165, 11: 201, 12: 202, 13: 204,
    91: 91, 92: 92, 93: 93, 98: 98, 99: 99,
}

# Fallback burnable fuel for unmapped valid codes (tracked explicitly, never silent)
DEFAULT_FALLBACK_CODE = 122  # GS2 moderate grass-shrub


def build_fuel_arrays(
    fuel_code_grid: np.ndarray,
    valid_mask: np.ndarray | None = None,
) -> tuple[dict[str, np.ndarray], np.ndarray, int]:
    """Vectorize an FBFM40 grid `(H, W)` into per-cell Rothermel parameter arrays.

    Returns `(param_dict, burnable_mask, n_unmapped_codes)`.
    """
    h, w = fuel_code_grid.shape
    codes = np.where(np.isfinite(fuel_code_grid), np.rint(fuel_code_grid), 99).astype(np.int32)
    if valid_mask is not None:
        codes = np.where(valid_mask, codes, 99)

    keys = (
        "load_1h_tac", "load_10h_tac", "load_100h_tac", "load_lh_tac", "load_lw_tac",
        "sav_1h_ft", "sav_lh_ft", "sav_lw_ft", "depth_ft", "mx_dead_pct",
        "heat_content_btu_lb", "waf_default",
    )
    out: dict[str, np.ndarray] = {k: np.zeros((h, w), dtype=np.float32) for k in keys}
    is_dynamic = np.zeros((h, w), dtype=bool)
    burnable = np.zeros((h, w), dtype=bool)

    unique_codes = np.unique(codes)
    n_unmapped = 0
    for c in unique_codes.tolist():
        mask = codes == c
        params = FBFM40_TABLE.get(c)
        if params is None:
            n_unmapped += int(mask.sum())
            params = FBFM40_TABLE[DEFAULT_FALLBACK_CODE]
        burnable[mask] = params.is_burnable
        is_dynamic[mask] = params.is_dynamic
        for k in keys:
            out[k][mask] = np.float32(getattr(params, k))
    out["is_dynamic"] = is_dynamic.astype(np.float32)
    return out, burnable, n_unmapped
