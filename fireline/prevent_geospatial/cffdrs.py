"""Independent implementation of the Canadian Forest Fire Weather Index System (CFFDRS/FWI).

Authoritative public references:
- Van Wagner, C.E. (1987). Development and structure of the Canadian Forest Fire Weather Index
  System. Forestry Technical Report 35, Canadian Forestry Service, Ottawa.
- Van Wagner, C.E., & Pickett, T.L. (1985). Equations and FORTRAN program for the Canadian
  Forest Fire Weather Index System. Forestry Technical Report 33, Canadian Forestry Service.
- Lawson, B.D., & Armitage, O.B. (2008). Weather Guide for the Canadian Forest Fire Danger
  Rating System. Appendix 3 (day-length adjustment factors by latitude). Natural Resources Canada.
- EFFIS / GWIS Harmonized FWI System Fire Danger Classes (Copernicus Emergency Management
  Service, 2021 6-class specification: Low, Moderate, High, Very High, Extreme, Very Extreme).

Notes:
- This module is 100% independently implemented from public literature.
- All standard calculations expect 12:00 Local Solar Time (LST) temperature (°C), relative
  humidity (%), 10 m wind speed (km/h), and trailing 24-hour precipitation (mm) ending at 12:00 LST.
- Fixed EFFIS/GWIS thresholds are externally established and have NOT been locally calibrated
  for Indian vegetation and climate. FWI is a fire-weather severity index, NOT an ignition probability.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

# Default startup codes (Van Wagner 1987, spring / post-wet reset)
DEFAULT_INIT_FFMC = 85.0
DEFAULT_INIT_DMC = 6.0
DEFAULT_INIT_DC = 15.0

# Lawson & Armitage (2008) Appendix 3 / Van Wagner (1987) monthly day-length factors Le (DMC), Jan..Dec
_DMC_LE_NORTH_HIGH: tuple[float, ...] = (6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0)
_DMC_LE_NORTH_TROP: tuple[float, ...] = (7.9, 8.4, 8.9, 9.5, 9.9, 10.2, 10.1, 9.7, 9.1, 8.6, 8.1, 7.8)
_DMC_LE_EQUATORIAL: tuple[float, ...] = (9.0,) * 12
_DMC_LE_SOUTH_TROP: tuple[float, ...] = (10.1, 9.6, 9.1, 8.5, 8.1, 7.8, 7.9, 8.3, 8.9, 9.4, 9.9, 10.2)
_DMC_LE_SOUTH_HIGH: tuple[float, ...] = (11.5, 10.5, 9.2, 7.9, 6.8, 6.2, 6.5, 7.4, 8.7, 10.0, 11.2, 11.8)

# Van Wagner (1987) & Lawson & Armitage (2008) monthly day-length factors Lf (DC), Jan..Dec
_DC_LF_NORTH: tuple[float, ...] = (-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, -1.6, -1.6)
_DC_LF_EQUATORIAL: tuple[float, ...] = (1.4,) * 12
_DC_LF_SOUTH: tuple[float, ...] = (6.4, 5.0, 2.4, 0.4, -1.6, -1.6, -1.6, -1.6, -1.6, 0.9, 3.8, 5.8)

# Single consistent threshold specification: EFFIS / GWIS 2021 Harmonized 6-Class Table.
# Upper bounds are exclusive except the final class (`very_extreme`).
EFFIS_SPEC_ID = "effis_gwis_harmonized_2021_6class"
EFFIS_CLASS_META: tuple[dict[str, Any], ...] = (
    {"id": 1, "key": "low", "label": "Low", "color": "#2cb99b", "rgba": (44, 185, 155, 200)},
    {"id": 2, "key": "moderate", "label": "Moderate", "color": "#a8cc60", "rgba": (168, 204, 96, 205)},
    {"id": 3, "key": "high", "label": "High", "color": "#ffca45", "rgba": (255, 202, 69, 210)},
    {"id": 4, "key": "very_high", "label": "Very High", "color": "#fa7926", "rgba": (250, 121, 38, 215)},
    {"id": 5, "key": "extreme", "label": "Extreme", "color": "#e43822", "rgba": (228, 56, 34, 220)},
    {"id": 6, "key": "very_extreme", "label": "Very Extreme", "color": "#8f1d5e", "rgba": (143, 29, 94, 225)},
)
EFFIS_NODATA_META: dict[str, Any] = {
    "id": 0,
    "key": "nodata",
    "label": "Non-burnable / nodata",
    "color": "#5a6676",
    "rgba": (90, 102, 118, 125),
}

# Breakpoints [low|mod, mod|high, high|vhigh, vhigh|ext, ext|vext] from EFFIS/GWIS documentation.
EFFIS_BREAKPOINTS: dict[str, tuple[float, float, float, float, float]] = {
    "fwi": (11.2, 21.3, 38.0, 50.0, 70.0),
    "ffmc": (82.7, 86.1, 89.2, 93.0, 96.0),
    "dmc": (15.7, 27.9, 53.1, 83.6, 160.7),
    "dc": (256.1, 334.1, 450.6, 600.0, 749.4),
    "isi": (3.2, 5.0, 7.5, 13.4, 26.8),
    "bui": (24.2, 40.7, 73.3, 133.1, 193.1),
}


def dmc_day_length_factor(month: int, lat_deg: float = 46.0, lat_adjust: bool = True) -> float:
    """Return DMC effective day-length factor Le for calendar month (1..12) and latitude."""
    if not (1 <= int(month) <= 12):
        raise ValueError(f"Month must be in 1..12, got {month}")
    m = int(month) - 1
    if not lat_adjust or lat_deg > 30.0:
        return _DMC_LE_NORTH_HIGH[m]
    if 10.0 < lat_deg <= 30.0:
        return _DMC_LE_NORTH_TROP[m]
    if -10.0 <= lat_deg <= 10.0:
        return _DMC_LE_EQUATORIAL[m]
    if -30.0 <= lat_deg < -10.0:
        return _DMC_LE_SOUTH_TROP[m]
    return _DMC_LE_SOUTH_HIGH[m]


def dc_day_length_factor(month: int, lat_deg: float = 46.0, lat_adjust: bool = True) -> float:
    """Return DC seasonal day-length factor Lf for calendar month (1..12) and latitude."""
    if not (1 <= int(month) <= 12):
        raise ValueError(f"Month must be in 1..12, got {month}")
    m = int(month) - 1
    if not lat_adjust or lat_deg > 20.0:
        return _DC_LF_NORTH[m]
    if -20.0 <= lat_deg <= 20.0:
        return _DC_LF_EQUATORIAL[m]
    return _DC_LF_SOUTH[m]


def step_ffmc(
    ffmc_prev: float,
    temp_c: float,
    rh_pct: float,
    wind_kmh: float,
    precip_mm: float,
) -> float:
    """Compute one daily step of Fine Fuel Moisture Code (Van Wagner 1987 Eq. 1–10)."""
    f0 = max(0.0, min(101.0, float(ffmc_prev)))
    t = float(temp_c)
    rh = max(0.0, min(100.0, float(rh_pct)))
    w = max(0.0, float(wind_kmh))
    r0 = max(0.0, float(precip_mm))

    mo = 147.2 * (101.0 - f0) / (59.5 + f0)

    if r0 > 0.5:
        rf = r0 - 0.5
        denom = max(1e-6, 251.0 - mo)
        mr = mo + 42.5 * rf * math.exp(-100.0 / denom) * (1.0 - math.exp(-6.93 / rf))
        if mo > 150.0:
            mr += 0.0015 * ((mo - 150.0) ** 2) * math.sqrt(rf)
        mo = min(250.0, mr)

    ed = (
        0.942 * (rh ** 0.679)
        + 11.0 * math.exp((rh - 100.0) / 10.0)
        + 0.18 * (21.1 - t) * (1.0 - math.exp(-0.115 * rh))
    )

    if mo > ed:
        k0 = (
            0.424 * (1.0 - (rh / 100.0) ** 1.7)
            + 0.0694 * math.sqrt(w) * (1.0 - (rh / 100.0) ** 8)
        )
        kd = k0 * 0.581 * math.exp(0.0365 * t)
        m = ed + (mo - ed) * (10.0 ** (-kd))
    else:
        ew = (
            0.618 * (rh ** 0.753)
            + 10.0 * math.exp((rh - 100.0) / 10.0)
            + 0.18 * (21.1 - t) * (1.0 - math.exp(-0.115 * rh))
        )
        if mo < ew:
            k1 = (
                0.424 * (1.0 - ((100.0 - rh) / 100.0) ** 1.7)
                + 0.0694 * math.sqrt(w) * (1.0 - ((100.0 - rh) / 100.0) ** 8)
            )
            kw = k1 * 0.581 * math.exp(0.0365 * t)
            m = ew - (ew - mo) * (10.0 ** (-kw))
        else:
            m = mo

    m = max(0.0, min(250.0, m))
    ffmc = 59.5 * (250.0 - m) / (147.2 + m)
    return max(0.0, min(101.0, ffmc))


def step_dmc(
    dmc_prev: float,
    temp_c: float,
    rh_pct: float,
    precip_mm: float,
    month: int,
    *,
    lat_deg: float = 46.0,
    lat_adjust: bool = True,
) -> float:
    """Compute one daily step of Duff Moisture Code (Van Wagner 1987 Eq. 11–16)."""
    p0 = max(0.0, float(dmc_prev))
    t_eff = max(-1.1, float(temp_c))
    rh = max(0.0, min(100.0, float(rh_pct)))
    r0 = max(0.0, float(precip_mm))

    if r0 > 1.5:
        re = 0.92 * r0 - 1.27
        mo = 20.0 + math.exp(5.6348 - p0 / 43.43)
        if p0 <= 33.0:
            b = 100.0 / (0.5 + 0.3 * p0)
        elif p0 <= 65.0:
            b = 14.0 - 1.3 * math.log(p0)
        else:
            b = 6.2 * math.log(p0) - 17.2
        mr = mo + (1000.0 * re) / max(1e-6, 48.77 + b * re)
        pr = max(0.0, 244.72 - 43.43 * math.log(max(1e-12, mr - 20.0)))
    else:
        pr = p0

    le = dmc_day_length_factor(month, lat_deg=lat_deg, lat_adjust=lat_adjust)
    k = 1.894 * (t_eff + 1.1) * (100.0 - rh) * le * 1e-6
    return max(0.0, pr + 100.0 * k)


def step_dc(
    dc_prev: float,
    temp_c: float,
    precip_mm: float,
    month: int,
    *,
    lat_deg: float = 46.0,
    lat_adjust: bool = True,
) -> float:
    """Compute one daily step of Drought Code (Van Wagner 1987 Eq. 17–22)."""
    d0 = max(0.0, float(dc_prev))
    t_eff = max(-2.8, float(temp_c))
    r0 = max(0.0, float(precip_mm))

    if r0 > 2.8:
        rd = 0.83 * r0 - 1.27
        qo = 800.0 * math.exp(-d0 / 400.0)
        qr = qo + 3.937 * rd
        dr = max(0.0, 400.0 * math.log(800.0 / max(1e-12, qr)))
    else:
        dr = d0

    lf = dc_day_length_factor(month, lat_deg=lat_deg, lat_adjust=lat_adjust)
    v = max(0.0, 0.36 * (t_eff + 2.8) + lf)
    return max(0.0, dr + 0.5 * v)


def compute_isi(ffmc: float, wind_kmh: float) -> float:
    """Compute Initial Spread Index (Van Wagner 1987 Eq. 24–26)."""
    f = max(0.0, min(101.0, float(ffmc)))
    w = max(0.0, float(wind_kmh))
    fm = 147.2 * (101.0 - f) / (59.5 + f)
    fw = math.exp(0.05039 * w)
    ff = 91.9 * math.exp(-0.1386 * fm) * (1.0 + (fm ** 5.31) / 4.93e7)
    return max(0.0, 0.208 * fw * ff)


def compute_bui(dmc: float, dc: float) -> float:
    """Compute Buildup Index (Van Wagner 1987 Eq. 27a–27b)."""
    p = max(0.0, float(dmc))
    d = max(0.0, float(dc))
    if p == 0.0 and d == 0.0:
        return 0.0
    if p <= 0.4 * d:
        return max(0.0, (0.8 * p * d) / max(1e-12, p + 0.4 * d))
    return max(0.0, p - (1.0 - (0.8 * d) / max(1e-12, p + 0.4 * d)) * (0.92 + ((0.0114 * p) ** 1.7)))


def compute_fwi(isi: float, bui: float) -> float:
    """Compute Fire Weather Index (Van Wagner 1987 Eq. 28–30)."""
    r = max(0.0, float(isi))
    u = max(0.0, float(bui))
    if u <= 80.0:
        fd = 0.626 * (u ** 0.809) + 2.0
    else:
        fd = 1000.0 / (25.0 + 108.64 * math.exp(-0.023 * u))
    bb = 0.1 * r * fd
    if bb > 1.0:
        return max(0.0, math.exp(2.72 * ((0.434 * math.log(bb)) ** 0.647)))
    return max(0.0, bb)


def compute_dsr(fwi: float) -> float:
    """Daily Severity Rating (Van Wagner 1987): DSR = 0.0272 * FWI^1.77."""
    return max(0.0, 0.0272 * (max(0.0, float(fwi)) ** 1.77))


def ffmc_to_dfmc_pct(ffmc: float | np.ndarray) -> float | np.ndarray:
    """Convert FFMC to fine dead fuel moisture content (% dry weight, Van Wagner & Pickett 1985)."""
    arr = np.clip(np.asarray(ffmc, dtype=np.float64), 0.0, 101.0)
    out = 147.2 * (101.0 - arr) / (59.5 + arr)
    return float(out) if np.ndim(ffmc) == 0 else out


def compute_vpd_kpa(temp_c: float, rh_pct: float) -> float:
    """Vapor pressure deficit (kPa) via Tetens saturation vapor pressure formula."""
    t = float(temp_c)
    rh = max(0.0, min(100.0, float(rh_pct)))
    es = 0.61078 * math.exp((17.27 * t) / (t + 237.3))
    return max(0.0, es * (1.0 - rh / 100.0))


def _is_finite_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def run_fwi_timeseries(
    records: list[dict[str, Any]],
    *,
    lat_deg: float = 46.0,
    init_ffmc: float = DEFAULT_INIT_FFMC,
    init_dmc: float = DEFAULT_INIT_DMC,
    init_dc: float = DEFAULT_INIT_DC,
    lat_adjust: bool = True,
    strict_missing: bool = True,
) -> list[dict[str, Any]]:
    """Run sequential daily CFFDRS state transitions with explicit missing-data handling.

    When `strict_missing=True`, any day missing a required input (`temp_c`, `rh_pct`, `wind_kmh`,
    `precip_mm`) marks that day and subsequent state-dependent outputs as invalid (`None`) rather
    than silently substituting zero precipitation or stale moisture.
    """
    ffmc_prev: float | None = float(init_ffmc)
    dmc_prev: float | None = float(init_dmc)
    dc_prev: float | None = float(init_dc)
    gap_encountered = False
    out: list[dict[str, Any]] = []

    for rec in records:
        t = rec.get("temp_c")
        rh = rec.get("rh_pct")
        ws = rec.get("wind_kmh")
        pr = rec.get("precip_mm")
        mon = int(rec["month"])
        missing_fields = [
            name for name, val in (("temp_c", t), ("rh_pct", rh), ("wind_kmh", ws), ("precip_mm", pr))
            if not _is_finite_num(val)
        ]

        if missing_fields or (strict_missing and (ffmc_prev is None or dmc_prev is None or dc_prev is None)):
            if strict_missing:
                gap_encountered = True
                ffmc_prev = None
                dmc_prev = None
                dc_prev = None
            out.append({
                "date": rec.get("date"),
                "month": mon,
                "data_origin": rec.get("data_origin", "unknown"),
                "valid": False,
                "issue": (
                    f"Missing meteorological input(s): {', '.join(missing_fields)}"
                    if missing_fields
                    else "State invalidated by earlier missing-data gap (strict_missing=True)."
                ),
                "gap_affected": gap_encountered,
                "ffmc": None,
                "dmc": None,
                "dc": None,
                "isi": None,
                "bui": None,
                "fwi": None,
                "dsr": None,
                "dfmc_pct": None,
            })
            continue

        ffmc = step_ffmc(ffmc_prev, float(t), float(rh), float(ws), float(pr))  # type: ignore[arg-type]
        dmc = step_dmc(dmc_prev, float(t), float(rh), float(pr), mon, lat_deg=lat_deg, lat_adjust=lat_adjust)  # type: ignore[arg-type]
        dc = step_dc(dc_prev, float(t), float(pr), mon, lat_deg=lat_deg, lat_adjust=lat_adjust)  # type: ignore[arg-type]
        isi = compute_isi(ffmc, float(ws))
        bui = compute_bui(dmc, dc)
        fwi = compute_fwi(isi, bui)
        dsr = compute_dsr(fwi)
        dfmc = float(ffmc_to_dfmc_pct(ffmc))

        ffmc_prev, dmc_prev, dc_prev = ffmc, dmc, dc
        out.append({
            "date": rec.get("date"),
            "month": mon,
            "data_origin": rec.get("data_origin", "unknown"),
            "valid": True,
            "issue": None,
            "gap_affected": False,
            "ffmc": round(ffmc, 3),
            "dmc": round(dmc, 3),
            "dc": round(dc, 3),
            "isi": round(isi, 3),
            "bui": round(bui, 3),
            "fwi": round(fwi, 3),
            "dsr": round(dsr, 3),
            "dfmc_pct": round(dfmc, 2),
        })
    return out


def classify_index_effis(index_name: str, value: float | None) -> dict[str, Any]:
    """Classify a scalar CFFDRS index value using fixed EFFIS/GWIS 2021 thresholds (never percentile!)."""
    key = index_name.lower()
    if key not in EFFIS_BREAKPOINTS:
        raise ValueError(f"Unsupported EFFIS index '{index_name}'. Allowed: {sorted(EFFIS_BREAKPOINTS)}")
    if value is None or not _is_finite_num(value):
        return dict(EFFIS_NODATA_META)
    v = float(value)
    bp = EFFIS_BREAKPOINTS[key]
    idx = 0
    for edge in bp:
        if v >= edge:
            idx += 1
        else:
            break
    return dict(EFFIS_CLASS_META[idx])


def classify_fwi_effis(fwi: float | None) -> dict[str, Any]:
    """Classify scalar FWI using fixed EFFIS/GWIS 2021 6-class thresholds."""
    return classify_index_effis("fwi", fwi)


def classify_index_grid_effis(index_name: str, grid: np.ndarray, valid_mask: np.ndarray | None = None) -> np.ndarray:
    """Vectorized fixed EFFIS/GWIS 2021 classification returning uint8 codes (0=nodata, 1..6=Low..Very Extreme)."""
    key = index_name.lower()
    if key not in EFFIS_BREAKPOINTS:
        raise ValueError(f"Unsupported EFFIS index '{index_name}'.")
    arr = np.asarray(grid, dtype=np.float64)
    ok = np.isfinite(arr)
    if valid_mask is not None:
        ok &= valid_mask.astype(bool)
    bp = EFFIS_BREAKPOINTS[key]
    cls = np.digitize(np.where(ok, arr, 0.0), bp, right=False).astype(np.uint8) + 1
    return np.where(ok, cls, 0).astype(np.uint8)


def effis_legend(index_name: str = "fwi") -> list[dict[str, Any]]:
    """Return UI legend entries with exact numeric breakpoint ranges."""
    bp = EFFIS_BREAKPOINTS[index_name.lower()]
    ranges = [
        f"< {bp[0]}",
        f"{bp[0]}–{bp[1]}",
        f"{bp[1]}–{bp[2]}",
        f"{bp[2]}–{bp[3]}",
        f"{bp[3]}–{bp[4]}",
        f"≥ {bp[4]}",
    ]
    out = []
    for meta, rng in zip(EFFIS_CLASS_META, ranges):
        out.append({
            "id": meta["id"],
            "band": meta["key"],
            "label": f"{meta['label']} ({rng})",
            "short_label": meta["label"],
            "range": rng,
            "color": meta["color"],
        })
    out.append({
        "id": 0,
        "band": "nodata",
        "label": EFFIS_NODATA_META["label"],
        "short_label": "Non-burnable / nodata",
        "range": "masked",
        "color": EFFIS_NODATA_META["color"],
    })
    return list(reversed(out[:-1])) + [out[-1]]


def effis_colors_rgba() -> dict[int, tuple[int, int, int, int]]:
    out = {0: EFFIS_NODATA_META["rgba"]}
    for m in EFFIS_CLASS_META:
        out[int(m["id"])] = m["rgba"]
    return out
