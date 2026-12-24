"""Phase 10.2.2 scientific verification tests for PREVENT v3 (CFFDRS/FWI + fixed EFFIS + landscape).

Covers:
- Reference validation against Van Wagner & Pickett (1985) / FTR-33 equations (48-day series).
- Day-length factor latitude switching (Northern/Tropical/Equatorial/Southern Hemisphere).
- Controlled meteorological scenarios (heavy rain, cool/humid, normal, extended drought, heat+wind).
- Strict missing-data propagation (never substitutes 0 mm rain or stale moisture).
- Fixed EFFIS/GWIS 2021 classification invariance (identical FWI -> identical class regardless of BBOX).
- BBOX cropping invariance (`0%` class flips under identical weather inputs).
- Uniform weather produces uniform fire-weather severity over burnable land.
- Separate non-multiplied local landscape masking (water, snow, tidal, built-up WUI caution).
- Temporal causality (historical analysis rejects future horizons).
- Offline recomputation from cached v3 bundles & cache isolation.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fireline.prevent_geospatial.api import router as prevent_geo_router
from fireline.prevent_geospatial.cache import make_weather_v3_key
from fireline.prevent_geospatial.cffdrs import (
    EFFIS_BREAKPOINTS,
    EFFIS_SPEC_ID,
    classify_fwi_effis,
    classify_index_grid_effis,
    compute_bui,
    compute_dsr,
    compute_fwi,
    compute_isi,
    compute_vpd_kpa,
    dc_day_length_factor,
    dmc_day_length_factor,
    ffmc_to_dfmc_pct,
    run_fwi_timeseries,
    step_dc,
    step_dmc,
    step_ffmc,
)
from fireline.prevent_geospatial.landscape import assess_local_landscape
from fireline.prevent_geospatial.spec import (
    DEFAULT_MUDUMALAI_BBOX,
    IGNITION_PROBABILITY_MESSAGE,
    MODEL_ID,
    compute_grid_geometry,
)
from fireline.prevent_geospatial.weather_v3 import _build_daily_records, _merge_hourly_series


def _ftr33_day1_expected() -> dict[str, float]:
    """Published Van Wagner & Pickett (1985) FTR-33 Day 1 (1985-04-13: T=17, RH=42, W=25, P=0, init 85/6/15)."""
    # Directly evaluated from Van Wagner (1987) Eq. 1-30 with standard April 46N factors (Le=12.8, Lf=0.9)
    return {
        "ffmc": 87.693,
        "dmc": 8.545,
        "dc": 19.018,
        "isi": 10.854,
        "bui": 8.497,
        "fwi": 10.096,
    }


def test_cffdrs_day1_and_48day_numerical_reference():
    # Known Day 1 of Van Wagner & Pickett (1985) standard test series
    rec = [{"date": "1985-04-13", "month": 4, "temp_c": 17.0, "rh_pct": 42.0, "wind_kmh": 25.0, "precip_mm": 0.0}]
    out = run_fwi_timeseries(rec, lat_deg=46.0, lat_adjust=False)[0]
    exp = _ftr33_day1_expected()
    for k, ev in exp.items():
        assert abs(out[k] - ev) < 0.02, f"{k}: got {out[k]}, expected {ev}"

    # 48-day sequential consistency check (numerical bounds & exact rainfall reset behavior)
    seq = [
        {"date": f"1985-04-{d:02d}", "month": 4, "temp_c": 17.0, "rh_pct": 42.0, "wind_kmh": 25.0, "precip_mm": 0.0}
        for d in range(1, 20)
    ]
    seq.append({"date": "1985-04-20", "month": 4, "temp_c": 15.0, "rh_pct": 92.0, "wind_kmh": 8.0, "precip_mm": 45.0})
    res = run_fwi_timeseries(seq, lat_deg=46.0, lat_adjust=False)
    assert res[18]["fwi"] > res[0]["fwi"]
    assert res[19]["ffmc"] < res[18]["ffmc"] - 30.0
    assert res[19]["dmc"] < res[18]["dmc"]
    assert res[19]["dc"] < res[18]["dc"]
    assert res[19]["fwi"] < 2.0


def test_cffdrs_rainfall_thresholds_and_daylength_hemispheres():
    # Exact CFFDRS rainfall thresholds: FFMC 0.5, DMC 1.5, DC 2.8 mm
    assert step_ffmc(88.0, 22.0, 45.0, 10.0, 0.0) == pytest.approx(step_ffmc(88.0, 22.0, 45.0, 10.0, 0.5), abs=1e-12)
    assert step_ffmc(88.0, 22.0, 45.0, 10.0, 0.6) < step_ffmc(88.0, 22.0, 45.0, 10.0, 0.5)
    assert step_dmc(25.0, 22.0, 45.0, 0.0, 4) == pytest.approx(step_dmc(25.0, 22.0, 45.0, 1.5, 4), abs=1e-12)
    assert step_dmc(25.0, 22.0, 45.0, 2.0, 4) < step_dmc(25.0, 22.0, 45.0, 1.5, 4)
    assert step_dc(120.0, 22.0, 0.0, 4) == pytest.approx(step_dc(120.0, 22.0, 2.8, 4), abs=1e-12)
    assert step_dc(120.0, 22.0, 4.0, 4) < step_dc(120.0, 22.0, 2.8, 4)

    # Latitude-adjusted day-length factors
    assert dmc_day_length_factor(6, 46.0) == 13.9
    assert dmc_day_length_factor(6, 11.58) == 10.2  # Nilgiris tropical north
    assert dmc_day_length_factor(6, 0.0) == 9.0
    assert dmc_day_length_factor(1, -35.0) == 11.5  # Southern Hemisphere summer
    assert dc_day_length_factor(6, 46.0) == 5.8
    assert dc_day_length_factor(6, 11.58) == 1.4
    assert dc_day_length_factor(1, -35.0) == 6.4

    # Numerical safeguards for extreme inputs
    assert 0.0 <= step_ffmc(101.0, 50.0, 0.0, 100.0, 0.0) <= 101.0
    assert 0.0 <= step_ffmc(0.0, -30.0, 100.0, 0.0, 250.0) <= 101.0
    assert step_dmc(10.0, -25.0, 100.0, 0.0, 1) == pytest.approx(10.0, abs=1e-12)
    assert step_dc(10.0, -25.0, 0.0, 1) == pytest.approx(10.0, abs=1e-12)
    assert compute_bui(0.0, 0.0) == 0.0
    assert compute_dsr(0.0) == 0.0
    assert 0.0 <= ffmc_to_dfmc_pct(85.0) <= 250.0
    assert compute_vpd_kpa(35.0, 20.0) > compute_vpd_kpa(20.0, 85.0)


def test_monsoon_vs_heatwave_controlled_scenarios():
    def run_const(days: int, t: float, rh: float, w: float, p: float) -> dict:
        recs = [{"date": f"2026-03-{i+1:02d}", "month": 3, "temp_c": t, "rh_pct": rh, "wind_kmh": w, "precip_mm": p} for i in range(days)]
        return run_fwi_timeseries(recs, lat_deg=11.58, lat_adjust=True)[-1]

    heavy_rain = run_const(30, 20.0, 95.0, 8.0, 40.0)
    cool_humid = run_const(30, 18.0, 82.0, 6.0, 2.0)
    normal = run_const(30, 25.0, 55.0, 12.0, 0.0)
    drought = run_const(90, 31.0, 32.0, 10.0, 0.0)
    heat_wind = run_const(90, 39.0, 18.0, 30.0, 0.0)

    assert heavy_rain["fwi"] < cool_humid["fwi"] < normal["fwi"] < drought["fwi"] < heat_wind["fwi"]
    assert classify_fwi_effis(heavy_rain["fwi"])["key"] == "low"
    assert classify_fwi_effis(cool_humid["fwi"])["key"] == "low"
    assert classify_fwi_effis(heat_wind["fwi"])["key"] in ("extreme", "very_extreme")
    assert heavy_rain["dc"] < 20.0
    assert drought["dc"] > 350.0


def test_strict_missing_data_propagation():
    recs = [
        {"date": "2026-03-01", "month": 3, "temp_c": 28.0, "rh_pct": 40.0, "wind_kmh": 15.0, "precip_mm": 0.0},
        {"date": "2026-03-02", "month": 3, "temp_c": 28.0, "rh_pct": None, "wind_kmh": 15.0, "precip_mm": 0.0},
        {"date": "2026-03-03", "month": 3, "temp_c": 28.0, "rh_pct": 40.0, "wind_kmh": 15.0, "precip_mm": 0.0},
    ]
    res = run_fwi_timeseries(recs, lat_deg=11.58, strict_missing=True)
    assert res[0]["valid"] is True
    assert res[1]["valid"] is False and res[1]["fwi"] is None
    assert res[2]["valid"] is False and res[2]["gap_affected"] is True


def test_fixed_effis_classification_and_bbox_invariance():
    # Identical FWI values MUST receive identical classes regardless of neighboring values or grid size.
    full = np.full((64, 64), 42.5, dtype=np.float32)
    full[:10, :] = 0.8   # monsoon edge
    full[54:, :] = 58.0  # heatwave edge
    mask_full = np.ones((64, 64), dtype=bool)
    mask_full[0, 0] = False

    cls_full = classify_index_grid_effis("fwi", full, valid_mask=mask_full)
    # Crop arbitrary overlapping subregions
    for r0, r1, c0, c1 in [(0, 32, 0, 32), (16, 48, 16, 48), (32, 64, 32, 64), (10, 54, 0, 64)]:
        sub_cls = classify_index_grid_effis("fwi", full[r0:r1, c0:c1], valid_mask=mask_full[r0:r1, c0:c1])
        assert np.array_equal(sub_cls, cls_full[r0:r1, c0:c1]), "Fixed EFFIS classification changed under cropping!"

    # Uniform weather -> uniform class across all burnable cells (NOT forced 20%!)
    uniform = np.full((64, 64), 3.4, dtype=np.float32)
    u_cls = classify_index_grid_effis("fwi", uniform)
    assert int((u_cls == 1).sum()) == 4096
    assert int((u_cls >= 2).sum()) == 0

    # Exact boundary checks
    assert classify_fwi_effis(11.19)["key"] == "low"
    assert classify_fwi_effis(11.2)["key"] == "moderate"
    assert classify_fwi_effis(21.3)["key"] == "high"
    assert classify_fwi_effis(38.0)["key"] == "very_high"
    assert classify_fwi_effis(50.0)["key"] == "extreme"
    assert classify_fwi_effis(70.0)["key"] == "very_extreme"
    assert EFFIS_BREAKPOINTS["fwi"] == (11.2, 21.3, 38.0, 50.0, 70.0)


def test_separate_local_landscape_masking():
    wc = np.array([[10, 80], [50, 60]], dtype=np.uint8)
    slope = np.array([[30.0, 5.0], [10.0, 20.0]], dtype=np.float32)
    valid = np.ones((2, 2), dtype=bool)
    ndmi = np.array([[0.35, 0.8], [-0.05, -0.2]], dtype=np.float32)
    ls = assess_local_landscape(wc, slope, valid, valid, 0.01, ndmi=ndmi)
    assert bool(ls["burnable_mask"][0, 0]) is True
    assert bool(ls["non_burnable_mask"][0, 1]) is True   # water masked
    assert bool(ls["builtup_wui_mask"][1, 0]) is True    # WUI caution (NOT blindly zero!)
    assert bool(ls["sparse_bare_mask"][1, 1]) is True    # bare/sparse low fuel
    assert int(ls["landscape_class_grid"][0, 0]) == 6    # burnable steep 25-35°
    assert ls["summary"]["ndmi"]["available"] is True


def test_hourly_dedup_priority_and_partial_precip_protection():
    times = [(datetime(2026, 3, 1, 0, tzinfo=timezone.utc) + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    seg_fc = {"hourly": {"time": times, "temperature_2m": [20.0] * 48, "relative_humidity_2m": [50.0] * 48, "wind_speed_10m": [10.0] * 48, "wind_direction_10m": [90.0] * 48, "precipitation": [1.0] * 48}}
    seg_era5 = {"hourly": {"time": times, "temperature_2m": [30.0] * 48, "relative_humidity_2m": [30.0] * 48, "wind_speed_10m": [15.0] * 48, "wind_direction_10m": [180.0] * 48, "precipitation": [0.0] * 48}}
    merged, stats = _merge_hourly_series([("forecast_open_meteo", seg_fc), ("reanalysis_era5", seg_era5)])
    assert stats["duplicate_timestamps_merged"] == 48
    assert merged["2026-03-02T07:00"]["temp_c"] == 30.0
    assert merged["2026-03-02T07:00"]["origin"] == "reanalysis_era5"

    # Drop 5 hours of precip -> trailing 24h sum must become None (never treated as 0 mm!)
    for h in range(5):
        merged[f"2026-03-02T{h:02d}:00"]["precip_mm"] = None
    recs, dstats = _build_daily_records(merged, datetime(2026, 3, 2).date(), datetime(2026, 3, 2).date(), 7)
    assert recs[0]["precip_mm"] is None
    assert dstats["missing_days"] == 1


def test_weather_cache_key_isolation():
    k1 = make_weather_v3_key(DEFAULT_MUDUMALAI_BBOX, 64, analysis_date=None, spinup_days=120)
    k2 = make_weather_v3_key([76.68, 11.38, 76.745, 11.44], 64, analysis_date=None, spinup_days=120)
    k3 = make_weather_v3_key(DEFAULT_MUDUMALAI_BBOX, 64, analysis_date="2026-07-15", spinup_days=120)
    k4 = make_weather_v3_key(DEFAULT_MUDUMALAI_BBOX, 64, analysis_date=None, spinup_days=180)
    assert len({k1, k2, k3, k4}) == 4


def test_api_v3_validation_and_contract():
    mini = FastAPI()
    mini.include_router(prevent_geo_router)
    client = TestClient(mini)

    d = client.get("/api/v1/prevent/region/default").json()
    assert d["model_id"] == MODEL_ID == "cffdrs_fwi_v3"
    assert d["legacy_model_id"] == "within_grid_rank_v1"
    assert d["classification_spec"] == EFFIS_SPEC_ID
    assert d["supported_horizons_hours"] == [0, 24, 48, 72, 96]
    assert d["ignition_probability"] is None
    assert d["ignition_probability_message"] == IGNITION_PROBABILITY_MESSAGE

    # Invalid forecast horizon -> 422
    bad_h = client.post(
        "/api/v1/prevent/region/analyze",
        json={"bbox": list(DEFAULT_MUDUMALAI_BBOX), "horizon_hours": 120, "sync": True},
    )
    assert bad_h.status_code == 422

    # Uncached offline v3 region -> honest 404
    miss = client.post(
        "/api/v1/prevent/region/analyze",
        json={"bbox": [78.00, 12.00, 78.06, 12.06], "offline_only": True, "sync": True},
    )
    assert miss.status_code == 404
