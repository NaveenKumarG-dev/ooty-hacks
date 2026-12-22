"""Issue-time, leakage-free environmental susceptibility features for PREVENT (Phase 6.1).

Design guarantees:
- Purely environmental & meteorological features available at declared issue time `t0`.
- ZERO outcome features (`farea`, `fline`, `nfp`, `frp`, final duration, burned area).
- ZERO fire-spread proximity leakage (`dist_to_t0` is NEVER included here).
- ZERO bounding-box position leakage (`lat`, `lon`, `x`, `y`, `dist_to_center`, `dist_to_edge` excluded).
- Shared semantics between native 300 m PyroStack cubes and canonical 64 x 64 @ 100 m Phase 6 grids.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter

from fireline.data.feature_registry import wind_met_to_uv
from fireline.predictive.prevent import environmental_vulnerability
from fireline.react.fuel_models import FBFM40_TABLE, build_fuel_arrays
from fireline.react.rothermel import RothermelParams, compute_rothermel_field

FUEL_GROUPS: tuple[str, ...] = ("GR", "GS", "SH", "TU", "TL", "SB")

# Features defined identically on BOTH native 300 m PyroStack and 64 x 64 @ 100 m Phase 6 grids.
# (All Phase 6 Environment required/optional fields map 1:1 to this core set.)
FEATURE_GROUPS_CORE: dict[str, tuple[str, ...]] = {
    "topo": (
        "elevation_m",
        "slope_deg",
        "slope_sin",
        "asp_sin",
        "asp_cos",
        "asp_valid",
    ),
    "fuel": (
        "load_1h_tac",
        "load_10h_tac",
        "load_100h_tac",
        "load_lh_tac",
        "load_lw_tac",
        "fine_load_tac",
        "depth_ft",
        "mx_dead_pct",
        "sav_1h_ft",
        "waf_default",
        "is_dynamic",
        "is_GR",
        "is_GS",
        "is_SH",
        "is_TU",
        "is_TL",
        "is_SB",
    ),
    "canopy": (
        "canopy_cover_pct",
        "canopy_cover_valid",
    ),
    "moisture": (
        "dead_fm_1h_pct",
        "dead_fm_10h_pct",
        "dead_fm_100h_pct",
        "live_herb_fm_pct",
        "live_woody_fm_pct",
        "m1_over_mx",
        "live_to_dead_ratio",
    ),
    "weather": (
        "temperature_c",
        "dewpoint_c",
        "surface_pressure_hpa",
        "precip_24h_mm",
        "rh_pct",
        "vpd_kpa",
        "wind_speed_ms",
        "wind_u_east",
        "wind_v_north",
        "wind_midflame_ms",
    ),
    "physics": (
        "upslope_wind_align",
        "rothermel_ros_head_log1p",
        "rothermel_r0_log1p",
        "rothermel_ir_log1p",
        "burning_dryness_index",
        "effective_wind_load",
    ),
    "context": (
        "tpi_r1",
        "tpi_r2",
        "slope_nb_r1",
        "fine_load_nb_r1",
        "fine_load_nb_r2",
        "mx_dead_nb_r1",
        "canopy_nb_r1",
    ),
    "season": (
        "doy_sin",
        "doy_cos",
    ),
}

# Features strictly computable on native 300 m PyroStack cubes from 30 m LANDFIRE sub-grids.
FEATURE_GROUPS_EXTENDED: dict[str, tuple[str, ...]] = {
    "subgrid_fuel": (
        "frac_burnable",
        "frac_nb",
        "frac_GR",
        "frac_GS",
        "frac_SH",
        "frac_TU",
        "frac_TL",
        "frac_SB",
        "frac_burnable_nb_r1",
        "frac_burnable_nb_r2",
        "frac_roads",
        "roads_valid",
    ),
    "subgrid_structure": (
        "elev_std_sub",
        "slope_std_sub",
        "canopy_height_m",
        "canopy_base_height_m",
        "canopy_bulk_density_kg_m3",
        "canopy_struct_valid",
    ),
}

# Note: CORE_NO_WX_EXTRA excludes dewpoint/pressure/precip for strict compatibility when optional
# ERA5 fields are omitted in a minimal Phase 6 Environment payload.
MINIMAL_ENV_FEATURES: tuple[str, ...] = tuple(
    f
    for g, cols in FEATURE_GROUPS_CORE.items()
    for f in cols
    if f not in ("dewpoint_c", "surface_pressure_hpa", "rh_pct", "vpd_kpa", "burning_dryness_index")
)

CORE_FEATURES: tuple[str, ...] = tuple(f for cols in FEATURE_GROUPS_CORE.values() for f in cols)
EXTENDED_FEATURES: tuple[str, ...] = tuple(f for cols in FEATURE_GROUPS_EXTENDED.values() for f in cols)
ALL_FEATURES: tuple[str, ...] = CORE_FEATURES + EXTENDED_FEATURES

# Explicit denylist asserted in tests to guard against accidental leakage.
FORBIDDEN_LEAKAGE_FEATURES: frozenset[str] = frozenset(
    {
        "farea", "fline", "nfp", "frp", "frp_w_m2", "fire_area", "fire_line", "new_fire_pixels",
        "y_init", "y_48h", "y_final", "y_any_final", "dist_to_t0_m", "dist_to_center_norm",
        "dist_to_edge_m", "lat", "lon", "x", "y", "state", "event_id", "duration_hours",
        "burn_bnd_ac", "BurnBndAc", "n_feds_steps", "incid_type", "Incid_Type",
        "row", "col", "rel_row", "rel_col",
    }
)


def magnus_rh_and_vpd(
    temp_c: np.ndarray, dewpoint_c: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Compute relative humidity (%) and vapor pressure deficit (kPa) via Tetens/Magnus (FAO-56)."""
    t = np.asarray(temp_c, dtype=np.float64)
    td = np.asarray(dewpoint_c, dtype=np.float64)
    valid = np.isfinite(t) & np.isfinite(td) & (t > -60.0) & (t < 65.0) & (td > -70.0) & (td < 50.0)
    es = np.where(valid, 0.61078 * np.exp((17.27 * t) / (t + 237.3)), np.nan)
    ea = np.where(valid, 0.61078 * np.exp((17.27 * td) / (td + 237.3)), np.nan)
    rh = np.clip(100.0 * ea / np.maximum(es, 1e-6), 0.0, 100.0)
    vpd = np.maximum(0.0, es - ea)
    return rh.astype(np.float32), vpd.astype(np.float32)


def masked_local_mean(arr: np.ndarray, valid: np.ndarray, radius: int) -> np.ndarray:
    """Valid-only normalized box mean so raster edges do NOT create zero-padding bias."""
    size = 2 * radius + 1
    a = np.where(valid & np.isfinite(arr), arr, 0.0).astype(np.float64)
    w = (valid & np.isfinite(arr)).astype(np.float64)
    num = uniform_filter(a, size=size, mode="constant", cval=0.0)
    den = uniform_filter(w, size=size, mode="constant", cval=0.0)
    out = np.where(den > 1e-12, num / np.maximum(den, 1e-12), np.nan)
    return out.astype(np.float32)


def build_fuel_lookup_arrays() -> dict[str, np.ndarray]:
    """Vectorized lookup tables indexed by integer FBFM40 code in [0, 255]."""
    max_code = 256
    group_idx = {g: i for i, g in enumerate(FUEL_GROUPS)}
    out = {
        "is_burnable": np.zeros(max_code, dtype=np.float32),
        "is_known": np.zeros(max_code, dtype=np.float32),
        "is_dynamic": np.zeros(max_code, dtype=np.float32),
        "group_id": np.full(max_code, -1, dtype=np.int16),
        "load_1h_tac": np.zeros(max_code, dtype=np.float32),
        "load_10h_tac": np.zeros(max_code, dtype=np.float32),
        "load_100h_tac": np.zeros(max_code, dtype=np.float32),
        "load_lh_tac": np.zeros(max_code, dtype=np.float32),
        "load_lw_tac": np.zeros(max_code, dtype=np.float32),
        "sav_1h_ft": np.zeros(max_code, dtype=np.float32),
        "depth_ft": np.zeros(max_code, dtype=np.float32),
        "mx_dead_pct": np.zeros(max_code, dtype=np.float32),
        "waf_default": np.zeros(max_code, dtype=np.float32),
    }
    for code, p in FBFM40_TABLE.items():
        if 0 <= code < max_code:
            out["is_known"][code] = 1.0
            out["is_burnable"][code] = 1.0 if p.is_burnable else 0.0
            out["is_dynamic"][code] = 1.0 if p.is_dynamic else 0.0
            out["group_id"][code] = group_idx.get(p.group, -1)
            out["load_1h_tac"][code] = p.load_1h_tac
            out["load_10h_tac"][code] = p.load_10h_tac
            out["load_100h_tac"][code] = p.load_100h_tac
            out["load_lh_tac"][code] = p.load_lh_tac
            out["load_lw_tac"][code] = p.load_lw_tac
            out["sav_1h_ft"][code] = p.sav_1h_ft
            out["depth_ft"][code] = p.depth_ft
            out["mx_dead_pct"][code] = p.mx_dead_pct
            out["waf_default"][code] = p.waf_default
    return out


def compute_core_features(
    *,
    fuel_model_40: np.ndarray,
    elevation_m: np.ndarray,
    slope_deg: np.ndarray,
    aspect_deg: np.ndarray,
    wind_speed_ms: np.ndarray,
    wind_dir_from_deg: np.ndarray,
    dead_fm_1h_pct: np.ndarray,
    dead_fm_10h_pct: np.ndarray,
    dead_fm_100h_pct: np.ndarray,
    live_herb_fm_pct: np.ndarray,
    live_woody_fm_pct: np.ndarray,
    temperature_c: np.ndarray,
    dewpoint_c: np.ndarray | None = None,
    surface_pressure_hpa: np.ndarray | None = None,
    precip_24h_mm: np.ndarray | None = None,
    canopy_cover_pct: np.ndarray | None = None,
    day_of_year: int = 180,
    domain_valid_mask: np.ndarray | None = None,
    resolution_m: float = 300.0,
) -> tuple[dict[str, np.ndarray], np.ndarray, dict[str, np.ndarray]]:
    """Compute core issue-time environmental features and physical baselines.

    Returns `(feature_dict, burnable_valid_mask, baselines_dict)`.
    When `resolution_m == 100.0` (canonical Phase 6 grid), neighborhood radii are scaled
    to match the physical 300 m / 900 m / 1500 m footprints.
    """
    shape = np.asarray(elevation_m).shape
    elev = np.asarray(elevation_m, dtype=np.float32)
    slope = np.asarray(slope_deg, dtype=np.float32)
    asp = np.asarray(aspect_deg, dtype=np.float32)
    fuel = np.asarray(fuel_model_40, dtype=np.float32)
    ws = np.asarray(wind_speed_ms, dtype=np.float32)
    wd = np.asarray(wind_dir_from_deg, dtype=np.float32)
    m1 = np.asarray(dead_fm_1h_pct, dtype=np.float32)
    m10 = np.asarray(dead_fm_10h_pct, dtype=np.float32)
    m100 = np.asarray(dead_fm_100h_pct, dtype=np.float32)
    lh = np.asarray(live_herb_fm_pct, dtype=np.float32)
    lw = np.asarray(live_woody_fm_pct, dtype=np.float32)
    t2m = np.asarray(temperature_c, dtype=np.float32)
    d2m = np.full(shape, np.nan, dtype=np.float32) if dewpoint_c is None else np.asarray(dewpoint_c, dtype=np.float32)
    sp = (
        np.full(shape, np.nan, dtype=np.float32)
        if surface_pressure_hpa is None
        else np.asarray(surface_pressure_hpa, dtype=np.float32)
    )
    rain = (
        np.full(shape, np.nan, dtype=np.float32)
        if precip_24h_mm is None
        else np.asarray(precip_24h_mm, dtype=np.float32)
    )
    cc = (
        np.full(shape, np.nan, dtype=np.float32)
        if canopy_cover_pct is None
        else np.asarray(canopy_cover_pct, dtype=np.float32)
    )

    terrain_ok = (
        np.isfinite(elev)
        & np.isfinite(slope)
        & (slope >= 0.0)
        & (slope < 90.0)
        & np.isfinite(ws)
        & (ws >= 0.0)
        & np.isfinite(m1)
        & (m1 >= 0.0)
        & np.isfinite(t2m)
    )
    if domain_valid_mask is not None:
        terrain_ok &= np.asarray(domain_valid_mask, dtype=bool)

    fuel_params, burnable, _ = build_fuel_arrays(fuel, terrain_ok)
    valid = terrain_ok & burnable

    # Aspect & wind vectors
    asp_ok = np.isfinite(asp) & (asp >= 0.0) & (asp <= 360.0) & (slope > 0.0)
    asp_rad = np.deg2rad(np.where(asp_ok, asp, 0.0))
    asp_sin = np.where(asp_ok, np.sin(asp_rad), 0.0).astype(np.float32)
    asp_cos = np.where(asp_ok, np.cos(asp_rad), 0.0).astype(np.float32)
    slope_sin = np.sin(np.deg2rad(np.clip(np.nan_to_num(slope, nan=0.0), 0.0, 89.9))).astype(np.float32)

    u_east, v_north = wind_met_to_uv(np.nan_to_num(ws, nan=0.0), np.nan_to_num(wd, nan=0.0))
    u_unit = np.where(ws > 1e-4, u_east / np.maximum(ws, 1e-4), 0.0)
    v_unit = np.where(ws > 1e-4, v_north / np.maximum(ws, 1e-4), 0.0)
    # Uphill direction is opposite downslope aspect: (-sin(asp), -cos(asp))
    upslope_wind_align = np.where(
        asp_ok & (ws > 1e-4),
        (u_unit * (-asp_sin) + v_unit * (-asp_cos)) * slope_sin,
        0.0,
    ).astype(np.float32)

    # Fuel quantities
    l1 = fuel_params["load_1h_tac"]
    l10 = fuel_params["load_10h_tac"]
    l100 = fuel_params["load_100h_tac"]
    llh = fuel_params["load_lh_tac"]
    llw = fuel_params["load_lw_tac"]
    fine_load = (l1 + llh + llw).astype(np.float32)
    mx = fuel_params["mx_dead_pct"]
    waf = fuel_params["waf_default"]
    fcode = fuel_params["fuel_code"]

    # Moisture ratios & meteorology
    m1_over_mx = (m1 / np.maximum(mx, 1.0)).astype(np.float32)
    live_to_dead = (lh / np.maximum(m1, 1.0)).astype(np.float32)
    rh, vpd = magnus_rh_and_vpd(t2m, d2m)
    wind_mid = (ws * waf).astype(np.float32)
    burn_dry = (vpd * np.maximum(0.0, 1.0 - np.clip(m1_over_mx, 0.0, 2.0))).astype(np.float32)
    eff_wind_load = (wind_mid * np.log1p(np.maximum(fine_load, 0.0))).astype(np.float32)

    # Exact physical Rothermel ROS (zero calibration tuning — textbook Rothermel + Scott & Burgan)
    roth = compute_rothermel_field(
        fuel_arrays=fuel_params,
        burnable_mask=valid,
        slope_deg=slope,
        aspect_deg=asp,
        wind_speed_20ft_ms=ws,
        wind_dir_from_deg=wd,
        dead_fm_1h_pct=m1,
        dead_fm_10h_pct=m10,
        dead_fm_100h_pct=m100,
        live_herb_fm_pct=lh,
        live_woody_fm_pct=lw,
        canopy_cover_pct=cc if np.isfinite(cc).any() else None,
        params=RothermelParams(use_canopy_waf=np.isfinite(cc).any()),
    )

    # Scale-consistent local environmental neighborhood radii (matching 300 m & 600 m physical buffers)
    r1 = max(1, int(round(300.0 / resolution_m)))
    r2 = max(2, int(round(600.0 / resolution_m)))
    ctx_valid = terrain_ok
    elev_nb_r1 = masked_local_mean(elev, ctx_valid, r1)
    elev_nb_r2 = masked_local_mean(elev, ctx_valid, r2)
    tpi_r1 = (elev - elev_nb_r1).astype(np.float32)
    tpi_r2 = (elev - elev_nb_r2).astype(np.float32)
    slope_nb_r1 = masked_local_mean(slope, ctx_valid, r1)
    fl_nb_r1 = masked_local_mean(fine_load, valid, r1)
    fl_nb_r2 = masked_local_mean(fine_load, valid, r2)
    mx_nb_r1 = masked_local_mean(mx, valid, r1)
    cc_valid = np.isfinite(cc) & (cc >= 0.0) & (cc <= 100.0)
    cc_nb_r1 = masked_local_mean(cc, cc_valid, r1)

    # Seasonality (cyclical day of year)
    theta = 2.0 * np.pi * (float(day_of_year) / 365.25)
    doy_sin = np.full(shape, np.sin(theta), dtype=np.float32)
    doy_cos = np.full(shape, np.cos(theta), dtype=np.float32)

    feats: dict[str, np.ndarray] = {
        "elevation_m": elev,
        "slope_deg": slope,
        "slope_sin": slope_sin,
        "asp_sin": asp_sin,
        "asp_cos": asp_cos,
        "asp_valid": asp_ok.astype(np.float32),
        "load_1h_tac": l1,
        "load_10h_tac": l10,
        "load_100h_tac": l100,
        "load_lh_tac": llh,
        "load_lw_tac": llw,
        "fine_load_tac": fine_load,
        "depth_ft": fuel_params["depth_ft"],
        "mx_dead_pct": mx,
        "sav_1h_ft": fuel_params["sav_1h_ft"],
        "waf_default": waf,
        "is_dynamic": fuel_params["is_dynamic"],
        "is_GR": ((fcode >= 101) & (fcode <= 109)).astype(np.float32),
        "is_GS": ((fcode >= 121) & (fcode <= 124)).astype(np.float32),
        "is_SH": ((fcode >= 141) & (fcode <= 149)).astype(np.float32),
        "is_TU": ((fcode >= 161) & (fcode <= 165)).astype(np.float32),
        "is_TL": ((fcode >= 181) & (fcode <= 189)).astype(np.float32),
        "is_SB": ((fcode >= 201) & (fcode <= 204)).astype(np.float32),
        "canopy_cover_pct": np.where(cc_valid, cc, np.nan).astype(np.float32),
        "canopy_cover_valid": cc_valid.astype(np.float32),
        "dead_fm_1h_pct": m1,
        "dead_fm_10h_pct": m10,
        "dead_fm_100h_pct": m100,
        "live_herb_fm_pct": lh,
        "live_woody_fm_pct": lw,
        "m1_over_mx": m1_over_mx,
        "live_to_dead_ratio": live_to_dead,
        "temperature_c": t2m,
        "dewpoint_c": d2m,
        "surface_pressure_hpa": sp,
        "precip_24h_mm": rain,
        "rh_pct": rh,
        "vpd_kpa": vpd,
        "wind_speed_ms": ws,
        "wind_u_east": u_east,
        "wind_v_north": v_north,
        "wind_midflame_ms": wind_mid,
        "upslope_wind_align": upslope_wind_align,
        "rothermel_ros_head_log1p": np.log1p(np.maximum(roth.ros_head_ms * 60.0, 0.0)).astype(np.float32),
        "rothermel_r0_log1p": np.log1p(np.maximum(roth.ros_no_wind_no_slope_ms * 60.0, 0.0)).astype(np.float32),
        "rothermel_ir_log1p": np.log1p(np.maximum(roth.reaction_intensity, 0.0)).astype(np.float32),
        "burning_dryness_index": burn_dry,
        "effective_wind_load": eff_wind_load,
        "tpi_r1": tpi_r1,
        "tpi_r2": tpi_r2,
        "slope_nb_r1": slope_nb_r1,
        "fine_load_nb_r1": fl_nb_r1,
        "fine_load_nb_r2": fl_nb_r2,
        "mx_dead_nb_r1": mx_nb_r1,
        "canopy_nb_r1": cc_nb_r1,
        "doy_sin": doy_sin,
        "doy_cos": doy_cos,
    }

    # Exact Phase 3 baseline (`within_grid_rank_v1`) when precip is available (else 0-precip note)
    baselines: dict[str, np.ndarray] = {
        "rothermel_ros_head_ms": roth.ros_head_ms.astype(np.float32),
        "rothermel_ir": roth.reaction_intensity.astype(np.float32),
    }
    rain_for_base = np.where(np.isfinite(rain) & (rain >= 0.0), rain, np.nan)
    if (valid & np.isfinite(rain_for_base)).sum() >= 2:
        vuln = environmental_vulnerability(
            fuel_model_40=fuel,
            slope_deg=slope,
            dead_fm_1h_pct=m1,
            wind_speed_ms=ws,
            temperature_c=t2m,
            precipitation_24h_mm=rain_for_base,
            valid_mask=domain_valid_mask,
        )
        baselines["within_grid_rank_v1"] = vuln.relative_percentile.astype(np.float32)
        baselines["within_grid_rank_valid"] = vuln.valid.astype(bool)
    else:
        baselines["within_grid_rank_v1"] = np.full(shape, np.nan, dtype=np.float32)
        baselines["within_grid_rank_valid"] = np.zeros(shape, dtype=bool)

    return feats, valid, baselines
