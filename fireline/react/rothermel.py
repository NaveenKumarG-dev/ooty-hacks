"""Documented Rothermel (1972) + Albini (1976) surface fire rate-of-spread model.

Strictly separates the **physical ROS formulation** from the **numerical wavefront
propagation solver** (implemented in `fireline.react.models`).

Authoritative References:
- Rothermel, R. C. (1972). A mathematical model for predicting fire spread in
  wildland fuels. USDA Forest Service, Research Paper INT-115.
- Albini, F. A. (1976). Estimating wildfire behavior and effects. USDA Forest
  Service, Gen. Tech. Rep. INT-30.
- Anderson, H. E. (1983). Predicting wind-driven wildland fire size and shape.
  USDA Forest Service, Research Paper INT-305 (as modified in Finney 1998, FARSITE).
- Scott, J. H., & Burgan, R. E. (2005). Standard fire behavior fuel models.
  USDA Forest Service, Gen. Tech. Rep. RMRS-GTR-153.
- Andrews, P. L., Cruz, M. G., & Rothermel, R. C. (2013). Examination of the
  wind speed limit function in the Rothermel surface fire spread model.

Documented Simplifications vs. Full BEHAVE / FARSITE:
- Uses constant standard particle density (32 lb/ft^3), total mineral content
  (0.0555), and effective mineral content (0.010).
- Surface fire only (crown-fire initiation, spotting, and plume feedback not modeled).
- Uses fuel-group representative 20-ft -> midflame WAF unless `use_canopy_waf=True`
  (simple Albini & Baughman 1979 canopy-sheltered scaling approximation).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# Exact unit conversion constants
TAC_TO_LB_FT2 = 2000.0 / 43560.0  # short ton/acre -> lb/ft^2 (0.04591368...)
FT_MIN_TO_M_S = 0.3048 / 60.0  # ft/min -> m/s (0.00508 exact)
M_S_TO_FT_MIN = 1.0 / FT_MIN_TO_M_S  # m/s -> ft/min (196.8503937...)

# Standard Rothermel (1972) wood fuel particle constants
RHO_P_LB_FT3 = 32.0
S_T = 0.0555
S_E = 0.010
ETA_S_CONST = float(min(1.0, 0.174 * (S_E ** -0.19)))  # ~1.0 (capped)


@dataclass(frozen=True)
class RothermelParams:
    """Calibratable physical scaling knobs (defaults = uncalibrated textbook Rothermel)."""

    ros_scale: float = 1.0  # Multiplicative calibration factor (1.0 = raw Rothermel)
    waf_scale: float = 1.0  # Scales 20-ft -> midflame wind adjustment factor
    wind_factor_scale: float = 1.0  # Optional scaling on phi_w
    slope_factor_scale: float = 1.0  # Optional scaling on phi_s
    moisture_scale: float = 1.0  # Optional scaling on dead fuel moisture
    max_ros_ms: float = 3.0  # Physical sanity ceiling (3.0 m/s = 10.8 km/h = 1800 m/10min)
    max_lb_ratio: float = 8.0  # Anderson (1983) / FARSITE numerical cap
    use_canopy_waf: bool = False
    apply_wind_limit: bool = True


@dataclass(slots=True)
class RothermelFieldResult:
    """Per-cell elliptical fire spread field `(H, W)` at one simulation step."""

    ros_head_ms: np.ndarray  # Head-fire rate of spread (m/s)
    ros_backing_ms: np.ndarray  # Backing-fire rate of spread (m/s)
    ros_no_wind_no_slope_ms: np.ndarray  # Base R0 (m/s)
    head_dir_u: np.ndarray  # Unit vector East component (direction fire spreads TO)
    head_dir_v: np.ndarray  # Unit vector North component (direction fire spreads TO)
    eccentricity: np.ndarray  # Ellipse eccentricity e in [0, 1)
    lb_ratio: np.ndarray  # Length-to-breadth ratio LB >= 1.0
    reaction_intensity: np.ndarray  # I_R (Btu/(ft^2*min))
    burnable_mask: np.ndarray  # True where surface fire can propagate


def compute_rothermel_field(
    fuel_arrays: dict[str, np.ndarray],
    burnable_mask: np.ndarray,
    slope_deg: np.ndarray,
    aspect_deg: np.ndarray,
    wind_speed_20ft_ms: np.ndarray,
    wind_dir_from_deg: np.ndarray,
    dead_fm_1h_pct: np.ndarray,
    dead_fm_10h_pct: np.ndarray,
    dead_fm_100h_pct: np.ndarray,
    live_herb_fm_pct: np.ndarray,
    live_woody_fm_pct: np.ndarray,
    canopy_cover_pct: np.ndarray | None = None,
    water_moisture_bonus_pct: np.ndarray | None = None,
    retardant_damping: np.ndarray | None = None,
    params: RothermelParams | None = None,
) -> RothermelFieldResult:
    """Compute vectorized Rothermel (1972) elliptical spread field on `(H, W)`."""
    p = params or RothermelParams()
    h, w = burnable_mask.shape
    eps = np.float32(1e-8)

    # Convert fuel loads from short tons/acre -> lb/ft^2 (float64 for numerical fidelity)
    w1 = fuel_arrays["load_1h_tac"].astype(np.float64) * TAC_TO_LB_FT2
    w10 = fuel_arrays["load_10h_tac"].astype(np.float64) * TAC_TO_LB_FT2
    w100 = fuel_arrays["load_100h_tac"].astype(np.float64) * TAC_TO_LB_FT2
    wlh = fuel_arrays["load_lh_tac"].astype(np.float64) * TAC_TO_LB_FT2
    wlw = fuel_arrays["load_lw_tac"].astype(np.float64) * TAC_TO_LB_FT2
    is_dyn = fuel_arrays["is_dynamic"] > 0.5

    s1 = fuel_arrays["sav_1h_ft"].astype(np.float64)
    s10 = np.where(w10 > 0, 109.0, 0.0)
    s100 = np.where(w100 > 0, 30.0, 0.0)
    slh = fuel_arrays["sav_lh_ft"].astype(np.float64)
    slw = fuel_arrays["sav_lw_ft"].astype(np.float64)
    depth = np.maximum(fuel_arrays["depth_ft"].astype(np.float64), 1e-4)
    mx_d = np.maximum(fuel_arrays["mx_dead_pct"].astype(np.float64) / 100.0, 0.05)
    hc = fuel_arrays["heat_content_btu_lb"].astype(np.float64)

    # Clean moisture inputs (fractions) and apply optional water intervention bonus
    bonus = (
        water_moisture_bonus_pct.astype(np.float64)
        if water_moisture_bonus_pct is not None
        else 0.0
    )
    m1 = (np.clip(np.nan_to_num(dead_fm_1h_pct, nan=10.0), 1.0, 300.0) * p.moisture_scale + bonus) / 100.0
    m10 = (np.clip(np.nan_to_num(dead_fm_10h_pct, nan=12.0), 1.0, 300.0) * p.moisture_scale + 0.5 * bonus) / 100.0
    m100 = (np.clip(np.nan_to_num(dead_fm_100h_pct, nan=14.0), 1.0, 300.0) * p.moisture_scale + 0.25 * bonus) / 100.0
    mlh = np.clip(np.nan_to_num(live_herb_fm_pct, nan=120.0), 30.0, 400.0) / 100.0
    mlw = np.clip(np.nan_to_num(live_woody_fm_pct, nan=120.0), 60.0, 400.0) / 100.0

    # Scott & Burgan (2005) dynamic herbaceous curing transfer (120% -> 0% cured; 30% -> 100% cured)
    c_frac = np.where(is_dyn, np.clip((1.20 - mlh) / 0.90, 0.0, 1.0), 0.0)
    w_cured = wlh * c_frac
    wlh_live = wlh * (1.0 - c_frac)
    w1_tot = w1 + w_cured
    s1_eff = np.where(w1_tot > 0, (w1 * s1 + w_cured * slh) / np.maximum(w1_tot, eps), s1)

    # Net fuel loads: wn = w0 * (1 - S_T)
    wn1 = w1_tot * (1.0 - S_T)
    wn10 = w10 * (1.0 - S_T)
    wn100 = w100 * (1.0 - S_T)
    wnlh = wlh_live * (1.0 - S_T)
    wnlw = wlw * (1.0 - S_T)

    # Surface areas per class (A_ij = w_ij * sigma_ij / rho_p)
    a1 = w1_tot * s1_eff / RHO_P_LB_FT3
    a10 = w10 * s10 / RHO_P_LB_FT3
    a100 = w100 * s100 / RHO_P_LB_FT3
    alh = wlh_live * slh / RHO_P_LB_FT3
    alw = wlw * slw / RHO_P_LB_FT3

    a_dead = a1 + a10 + a100
    a_live = alh + alw
    a_tot = np.maximum(a_dead + a_live, eps)

    f_dead = a_dead / a_tot
    f_live = a_live / a_tot

    # Characteristic dead/live SAV and overall fuel bed SAV (sigma)
    s_dead = np.where(a_dead > eps, (a1 * s1_eff + a10 * s10 + a100 * s100) / np.maximum(a_dead, eps), 0.0)
    s_live = np.where(a_live > eps, (alh * slh + alw * slw) / np.maximum(a_live, eps), 0.0)
    sigma = np.maximum(f_dead * s_dead + f_live * s_live, 1.0)

    # Bulk density, packing ratio, optimum packing ratio
    w_tot = w1_tot + w10 + w100 + wlh_live + wlw
    rho_b = w_tot / depth
    beta = np.maximum(rho_b / RHO_P_LB_FT3, 1e-6)
    beta_op = 3.348 * (sigma ** -0.8189)
    beta_ratio = np.clip(beta / np.maximum(beta_op, 1e-6), 1e-4, 1e4)

    # Reaction velocity (Albini 1976 Eq. 27-29)
    gamma_max = (sigma ** 1.5) / (495.0 + 0.0594 * (sigma ** 1.5))
    a_exp = 133.0 * (sigma ** -0.7913)
    gamma = gamma_max * (beta_ratio ** a_exp) * np.exp(a_exp * (1.0 - beta_ratio))

    # Weighted dead/live moisture and net loads
    mf_dead = np.where(a_dead > eps, (a1 * m1 + a10 * m10 + a100 * m100) / np.maximum(a_dead, eps), m1)
    mf_live = np.where(a_live > eps, (alh * mlh + alw * mlw) / np.maximum(a_live, eps), 0.0)

    # Live fuel moisture of extinction (Rothermel 1972 / Albini 1976 Eq. 88)
    w_dead_fine = w1_tot * np.exp(-138.0 / np.maximum(s1_eff, 1.0)) + w10 * np.exp(-138.0 / 109.0) + w100 * np.exp(-138.0 / 30.0)
    w_live_fine = wlh_live * np.exp(-500.0 / np.maximum(slh, 1.0)) + wlw * np.exp(-500.0 / np.maximum(slw, 1.0))
    w_ratio = w_dead_fine / np.maximum(w_live_fine, eps)
    mf_dead_ext = np.where(
        w_dead_fine > eps,
        (
            w1_tot * np.exp(-138.0 / np.maximum(s1_eff, 1.0)) * m1
            + w10 * np.exp(-138.0 / 109.0) * m10
            + w100 * np.exp(-138.0 / 30.0) * m100
        ) / np.maximum(w_dead_fine, eps),
        m1,
    )
    mx_live = np.where(
        a_live > eps,
        np.maximum(mx_d, 2.9 * w_ratio * (1.0 - mf_dead_ext / mx_d) - 0.226),
        mx_d,
    )

    # Moisture damping coefficients (eta_M)
    r_md = np.clip(mf_dead / mx_d, 0.0, 1.0)
    eta_md = np.clip(1.0 - 2.59 * r_md + 5.11 * (r_md ** 2) - 3.52 * (r_md ** 3), 0.0, 1.0)
    eta_md = np.where(mf_dead >= mx_d, 0.0, eta_md)

    r_ml = np.clip(mf_live / np.maximum(mx_live, 0.05), 0.0, 1.0)
    eta_ml = np.clip(1.0 - 2.59 * r_ml + 5.11 * (r_ml ** 2) - 3.52 * (r_ml ** 3), 0.0, 1.0)
    eta_ml = np.where(mf_live >= mx_live, 0.0, eta_ml)

    wn_dead = (wn1 * (a1 / np.maximum(a_dead, eps)) + wn10 * (a10 / np.maximum(a_dead, eps)) + wn100 * (a100 / np.maximum(a_dead, eps)))
    wn_live = (wnlh * (alh / np.maximum(a_live, eps)) + wnlw * (alw / np.maximum(a_live, eps)))

    # Reaction intensity I_R (Btu / (ft^2 * min))
    i_r = gamma * (
        f_dead * wn_dead * hc * eta_md * ETA_S_CONST
        + f_live * wn_live * hc * eta_ml * ETA_S_CONST
    )
    i_r = np.where(burnable_mask, np.maximum(i_r, 0.0), 0.0)

    # Propagating flux ratio (xi)
    xi = np.exp((0.792 + 0.681 * np.sqrt(sigma)) * (beta + 0.1)) / (192.0 + 0.2595 * sigma)

    # Heat sink denominator: rho_b * sum(f_i * sum(f_ij * eps_ij * Q_ig_ij))
    def _sink_term(sig_ij: np.ndarray, mf_ij: np.ndarray) -> np.ndarray:
        eps_ij = np.exp(-138.0 / np.maximum(sig_ij, 1.0))
        q_ig = 250.0 + 1116.0 * mf_ij
        return eps_ij * q_ig

    sink_dead = np.where(
        a_dead > eps,
        (a1 * _sink_term(s1_eff, m1) + a10 * _sink_term(s10, m10) + a100 * _sink_term(s100, m100))
        / np.maximum(a_dead, eps),
        0.0,
    )
    sink_live = np.where(
        a_live > eps,
        (alh * _sink_term(slh, mlh) + alw * _sink_term(slw, mlw)) / np.maximum(a_live, eps),
        0.0,
    )
    heat_sink = np.maximum(rho_b * (f_dead * sink_dead + f_live * sink_live), eps)

    # Base no-wind, no-slope rate of spread R0 (ft/min)
    r0_ftmin = np.where(burnable_mask, (i_r * xi) / heat_sink, 0.0)

    # Midflame wind adjustment factor (WAF)
    waf = fuel_arrays["waf_default"].astype(np.float64) * p.waf_scale
    if p.use_canopy_waf and canopy_cover_pct is not None:
        cc = np.clip(np.nan_to_num(canopy_cover_pct, nan=0.0) / 100.0, 0.0, 1.0)
        # Sheltered WAF approximation decreasing linearly with canopy cover when cc >= 0.2
        waf_cc = np.where(cc >= 0.2, np.clip(0.35 * (1.0 - 0.65 * cc), 0.10, 0.40), waf)
        waf = waf_cc * p.waf_scale
    waf = np.clip(waf, 0.05, 1.0)

    u_20_ms = np.clip(np.nan_to_num(wind_speed_20ft_ms, nan=0.0), 0.0, 80.0)
    u_mid_ftmin = u_20_ms * waf * M_S_TO_FT_MIN
    if p.apply_wind_limit:
        # Rothermel (1972) / Andrews et al. (2013) effective wind speed limit: U <= 0.9 * I_R
        u_lim = np.maximum(0.9 * i_r, 0.0)
        u_mid_ftmin = np.minimum(u_mid_ftmin, u_lim)

    # Wind factor (phi_w)
    c_w = 7.47 * np.exp(-0.133 * (sigma ** 0.55))
    b_w = 0.02526 * (sigma ** 0.54)
    e_w = 0.715 * np.exp(-0.000359 * sigma)
    phi_w = c_w * (u_mid_ftmin ** b_w) * (beta_ratio ** -e_w) * p.wind_factor_scale

    # Slope factor (phi_s)
    slp = np.clip(np.nan_to_num(slope_deg, nan=0.0), 0.0, 75.0)
    tan_slope = np.tan(np.deg2rad(slp))
    phi_s = 5.275 * (beta ** -0.3) * (tan_slope ** 2) * p.slope_factor_scale

    # Vector combination of wind (blowing TO = wd_from + 180) and upslope (aspect + 180)
    wd_from = np.deg2rad(np.nan_to_num(wind_dir_from_deg, nan=0.0))
    # Meteorological FROM -> vector blowing TO (u=East, v=North)
    w_u = -phi_w * np.sin(wd_from)
    w_v = -phi_w * np.cos(wd_from)

    # Aspect points DOWNSLOPE; fire spreads UPSLOPE (opposite direction)
    asp_valid = np.isfinite(aspect_deg) & (slp > 0.1)
    asp_rad = np.deg2rad(np.where(asp_valid, aspect_deg, 0.0))
    s_u = np.where(asp_valid, -phi_s * np.sin(asp_rad), 0.0)
    s_v = np.where(asp_valid, -phi_s * np.cos(asp_rad), 0.0)

    comb_u = w_u + s_u
    comb_v = w_v + s_v
    phi_eff = np.hypot(comb_u, comb_v)

    head_u = np.where(phi_eff > 1e-8, comb_u / np.maximum(phi_eff, 1e-8), 0.0)
    head_v = np.where(phi_eff > 1e-8, comb_v / np.maximum(phi_eff, 1e-8), 1.0)

    # Head-fire rate of spread (m/s)
    ros_head_ms = r0_ftmin * (1.0 + phi_eff) * FT_MIN_TO_M_S * p.ros_scale
    if retardant_damping is not None:
        ros_head_ms = ros_head_ms * np.clip(retardant_damping.astype(np.float64), 0.0, 1.0)
    ros_head_ms = np.where(burnable_mask, np.clip(ros_head_ms, 0.0, p.max_ros_ms), 0.0)

    # Effective wind speed for Anderson (1983) / Finney (1998) length-to-breadth ratio (m/s)
    u_eff_ftmin = np.where(
        phi_eff > 1e-8,
        (phi_eff / np.maximum(c_w * (beta_ratio ** -e_w), 1e-8)) ** (1.0 / np.maximum(b_w, 0.05)),
        0.0,
    )
    u_eff_ms = np.clip(u_eff_ftmin * FT_MIN_TO_M_S, 0.0, 25.0)
    lb = 0.936 * np.exp(0.2566 * u_eff_ms) + 0.461 * np.exp(-0.1548 * u_eff_ms) - 0.397
    lb = np.clip(lb, 1.0, p.max_lb_ratio)
    ecc = np.sqrt(np.clip(1.0 - 1.0 / (lb * lb), 0.0, 0.999))
    ros_back_ms = ros_head_ms * (1.0 - ecc) / (1.0 + ecc)

    return RothermelFieldResult(
        ros_head_ms=ros_head_ms.astype(np.float32),
        ros_backing_ms=ros_back_ms.astype(np.float32),
        ros_no_wind_no_slope_ms=(r0_ftmin * FT_MIN_TO_M_S * p.ros_scale).astype(np.float32),
        head_dir_u=head_u.astype(np.float32),
        head_dir_v=head_v.astype(np.float32),
        eccentricity=ecc.astype(np.float32),
        lb_ratio=lb.astype(np.float32),
        reaction_intensity=i_r.astype(np.float32),
        burnable_mask=burnable_mask,
    )
