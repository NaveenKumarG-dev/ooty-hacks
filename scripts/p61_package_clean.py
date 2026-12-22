"""Package clean experimental Phase 6.1 PREVENT release (releases/phase61_prevent_v1.zip).

Preserves releases/fireline_phase6_integration.zip and releases/phase52_v4.zip untouched.
Verifies SHA-256 checksums, extracted CPU offline determinism, latency/memory, and emits
real Phase-6-compatible JSON inference examples in integration/mocks/phase61/.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
import tracemalloc
import zipfile
from pathlib import Path

import numpy as np

from fireline.prevent.model import LearnedPreventModel, select_prevent_model

SRC_MODELS = Path("artifacts/prevent_p61/models_clean")
OUT_ZIP = Path("releases/phase61_prevent_v1.zip")
OUT_DIR = Path("reports/phase_6_1")
MOCK_DIR = Path("integration/mocks/phase61")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MOCK_DIR.mkdir(parents=True, exist_ok=True)

    include_models = [
        "unet_core_sp",
        "dilated_net_core_sp",
        "lgbm_core_sp_wf",
        "logistic_core_sp",
        "unet_ext_sp",
    ]
    include_models = [m for m in include_models if (SRC_MODELS / m / "model_spec.json").is_file()]

    files_meta: dict[str, dict[str, object]] = {}
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for m in sorted(include_models):
            for f in sorted((SRC_MODELS / m).iterdir()):
                if not f.is_file():
                    continue
                arc = f"{m}/{f.name}"
                raw = f.read_bytes()
                zi = zipfile.ZipInfo(arc, date_time=(2026, 12, 22, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zi, raw)
                files_meta[arc] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        manifest = {
            "release": "phase61_prevent_v1",
            "status": "experimental_opt_in",
            "replaces_default": False,
            "default_prevent_preserved": "within_grid_rank_v1",
            "locked_test_authorized": False,
            "locked_2024_accessed": False,
            "primary_deployable_core_model": "unet_core_sp",
            "companion_tabular_interpretable_model": "lgbm_core_sp_wf",
            "companion_shift_invariant_cnn": "dilated_net_core_sp",
            "primary_native300m_research_model": "unet_ext_sp",
            "score_semantics": (
                "Conditional burn susceptibility inside active-fire event cubes "
                "(NOT unconditional ignition probability)."
            ),
            "files": files_meta,
        }
        zi = zipfile.ZipInfo("release_manifest.json", date_time=(2026, 12, 22, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(zi, json.dumps(manifest, indent=2).encode("utf-8"))

    p6_case = json.loads(Path("integration/phase6/inputs/firefighting_intervention.json").read_text(encoding="utf-8"))
    wx0 = p6_case["weather_sequence"][0]
    _arr = lambda x, fill=np.nan: None if x is None else np.array([[fill if v is None else float(v) for v in row] for row in x], dtype=np.float32)

    kwargs = dict(
        fuel_model_40=_arr(p6_case["fuel_model_40"], 99.0),
        elevation_m=_arr(p6_case["elevation_m"]),
        slope_deg=_arr(p6_case["slope_deg"]),
        aspect_deg=_arr(p6_case["aspect_deg"]),
        canopy_cover_pct=_arr(p6_case.get("canopy_cover_pct")),
        wind_speed_ms=_arr(wx0["wind_speed_ms"]),
        wind_dir_from_deg=_arr(wx0["wind_dir_from_deg"]),
        dead_fm_1h_pct=_arr(wx0["dead_fm_1h_pct"]),
        dead_fm_10h_pct=_arr(wx0["dead_fm_10h_pct"]),
        dead_fm_100h_pct=_arr(wx0["dead_fm_100h_pct"]),
        live_herb_fm_pct=_arr(wx0["live_herb_fm_pct"]),
        live_woody_fm_pct=_arr(wx0["live_woody_fm_pct"]),
        temperature_c=_arr(wx0["temperature_c"]),
        dewpoint_c=_arr(wx0.get("dewpoint_c")),
        surface_pressure_hpa=_arr(wx0.get("surface_pressure_hpa")),
        precip_24h_mm=_arr(wx0.get("precipitation_24h_mm")),
        valid_mask=np.array(p6_case["valid_domain_mask"], dtype=bool),
        day_of_year=196,
        resolution_m=100.0,
    )

    benchmarks = {}
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(OUT_ZIP, "r") as zf:
            zf.extractall(tmp)
        ext_m = json.loads((Path(tmp) / "release_manifest.json").read_text(encoding="utf-8"))
        for rp, info in ext_m["files"].items():
            assert sha256_file(Path(tmp) / rp) == info["sha256"], f"Hash mismatch {rp}"

        _ = select_prevent_model(model_id="within_grid_rank_v1", **kwargs)
        baseline_times = []
        for _ in range(10):
            t0 = time.perf_counter()
            _ = select_prevent_model(model_id="within_grid_rank_v1", **kwargs)
            baseline_times.append((time.perf_counter() - t0) * 1000.0)
        benchmarks["within_grid_rank_v1"] = {
            "latency_ms_median": round(float(np.median(baseline_times)), 2),
            "latency_ms_p95": round(float(np.percentile(baseline_times, 95)), 2),
        }

        for m in ("unet_core_sp", "dilated_net_core_sp", "lgbm_core_sp_wf", "logistic_core_sp"):
            mdir = Path(tmp) / m
            if not mdir.is_dir():
                continue
            tl = time.perf_counter()
            mdl = LearnedPreventModel(mdir)
            load_ms = (time.perf_counter() - tl) * 1000.0
            _ = mdl.predict_grid(**kwargs)

            tracemalloc.start()
            ts = []
            for _ in range(10):
                ti = time.perf_counter()
                o1 = mdl.predict_grid(**kwargs)
                ts.append((time.perf_counter() - ti) * 1000.0)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            o2 = mdl.predict_grid(**kwargs)
            np.testing.assert_allclose(o1.conditional_score, o2.conditional_score, atol=0.0, equal_nan=True)
            assert o1.ignition_probability is None
            benchmarks[m] = {
                "load_ms": round(load_ms, 2),
                "latency_ms_median": round(float(np.median(ts)), 2),
                "latency_ms_p95": round(float(np.percentile(ts, 95)), 2),
                "peak_py_kb": round(peak / 1024.0, 1),
                "deterministic": True,
                "valid_cells": int(o1.valid.sum()),
                "ood_flagged_cells": int(o1.ood_flag.sum()),
                "mean_conditional_score": round(float(np.nanmean(o1.conditional_score)), 4),
            }
            if m == "unet_core_sp":
                _layer = lambda arr: [[None if not np.isfinite(v) else round(float(v), 4) for v in row] for row in arr]
                bands = o1.risk_class
                names = ["invalid", "low", "moderate", "high", "very_high", "extreme"]
                ex = {
                    "contract_version": "1.0.0",
                    "extension_version": "phase61_prevent_v1",
                    "scenario_id": p6_case["scenario_id"],
                    "data_origin": "model_generated",
                    "model": o1.model_id,
                    "model_availability": "available_experimental_opt_in",
                    "timestamp_utc": p6_case["forecast_issue_time_utc"],
                    "spatial": p6_case["spatial"],
                    "relative_percentile": _layer(o1.relative_percentile),
                    "valid_mask": o1.valid.tolist(),
                    "conditional_susceptibility_score": _layer(o1.conditional_score),
                    "ood_feature_fraction": _layer(o1.ood_feature_fraction),
                    "ood_flag": o1.ood_flag.tolist(),
                    "risk_class": bands.tolist(),
                    "risk_class_method": "within_grid_percentile_bands_v1",
                    "risk_class_counts": dict(zip(names, np.bincount(bands.ravel(), minlength=6).tolist())),
                    "valid_cell_count": int(o1.valid.sum()),
                    "mean_relative_percentile": float(np.nanmean(o1.relative_percentile)),
                    "max_relative_percentile": float(np.nanmax(o1.relative_percentile)),
                    "ignition_probability": None,
                    "ignition_probability_availability": "unavailable",
                    "ignition_probability_blocker": "No validated unconditional cell ignition target in PyroStack.",
                    "score_semantics": o1.score_semantics,
                    "uncertainty_note": o1.uncertainty_note,
                    "limitations": [
                        "Experimental opt-in model; within_grid_rank_v1 remains the frozen Phase 6 default.",
                        "Conditional burn susceptibility inside active-fire event cubes (NOT unconditional ignition risk).",
                    ],
                }
                (MOCK_DIR / "prevent_unet_core_sp_example.json").write_text(json.dumps(ex, allow_nan=False), encoding="utf-8")

    rel = {
        "archive": str(OUT_ZIP),
        "bytes": OUT_ZIP.stat().st_size,
        "sha256": sha256_file(OUT_ZIP),
        "models_included": include_models,
        "n_files": len(files_meta),
        "extracted_verified": True,
        "benchmarks_cpu_64x64_100m": benchmarks,
        "python": sys.version.split()[0],
        "preserved_phase6_sha256": sha256_file(Path("releases/fireline_phase6_integration.zip")),
        "preserved_phase52_sha256": sha256_file(Path("releases/phase52_v4.zip")),
    }
    (OUT_DIR / "release_verification.json").write_text(json.dumps(rel, indent=2), encoding="utf-8")
    print(json.dumps(rel, indent=2))


if __name__ == "__main__":
    main()
