"""Extend the verified v3 model bundle. No training or validation data in the archive."""

from pathlib import Path
import json, zipfile, tempfile, time
import jsonschema
import pandas as pd
import torch
from fireline.selection.offline import load_model, dispatch, react_v1, verify
from fireline.research.offline import forecast
from fireline.research.calendar import record
from fireline.research.portfolio import allocate
from fireline.contain import response, build
from fireline.predictive.forecast import from_canonical
from scripts.predict_phase3 import load_input
from scripts.p51_release import save, read, digest
from scripts.p52_data import OUT

EX = Path("integration/mocks/phase52")
ROOT = Path("artifacts/models")
BASE = Path("reports/phase_5_1")
ARCHIVE = Path("releases/phase52_v4.zip")
SPEC = "model_selection.json"


def package():
    previous = read(BASE / "release.json")
    prior = Path("releases/phase51_v3.zip")
    assert digest(prior.read_bytes()) == previous["sha256"]
    with zipfile.ZipFile(prior) as z:
        raw = z.read(SPEC)
        assert digest(raw) == previous["manifest_sha256"]
        manifest = json.loads(raw)
    assert manifest == read(BASE / SPEC)
    assert manifest["locked_test_authorized"] is False
    split = Path("reports/phase_1_1/split_manifest_v2.json").read_bytes()
    assert manifest["split_sha256"] == digest(split)
    new = read(OUT / "training.json")["freeze"]
    new["calendar.json"] = read(OUT / "calendar_fit.json")["calendar_sha256"]
    manifest["files"].update({"phase52_v4/" + k: sha for k, sha in new.items()})
    verify(ROOT, manifest)
    manifest.update(
        checkpoint="5.2",
        parent_sha256=previous["sha256"],
        recommended=dict(
            integration="Unchanged defaults from Phase 5.1",
            fixed_weather_simulation="constrained for deterministic 72-tick offline comparison only",
            recorded_start="site_weather only in the ten known ODF study circles",
            spread_research="native_rank remains experimental",
        ),
    )
    manifest["versions"]["phase52_v4"] = dict(
        progression=read(ROOT / "phase52_v4/spread.json"),
        occurrence=read(ROOT / "phase52_v4/calendar.json"),
        issue="first observation, persistent weather",
        context_missing="use native with same decision rule",
        rules=["fixed", "rank", "open"],
    )
    manifest["simulation"]["experimental"].extend(["wide", "timed", "line", "portfolio", "constrained"])
    manifest["limitations"].extend(
        [
            "Preview uses the same deterministic fire solver as scoring.",
            "Resource guardrails can fail after a weather update.",
            "ODF coefficients require known local history. No calibration outside the ten circles.",
        ]
    )
    save(OUT / SPEC, manifest)
    with zipfile.ZipFile(ARCHIVE, "w") as z:
        for name in [*sorted(manifest["files"]), SPEC]:
            source = OUT / SPEC if name == SPEC else ROOT / name
            z.writestr(zipfile.ZipInfo(name), source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    info = dict(
        sha256=digest(ARCHIVE.read_bytes()),
        manifest_sha256=digest((OUT / SPEC).read_bytes()),
        bytes=ARCHIVE.stat().st_size,
        files=len(manifest["files"]),
    )
    save(OUT / "release.json", info)
    print(info)


def sample():
    template = read("integration/mocks/model_generated/ar35846_2019_react_forecast.json")
    source = Path(
        "artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz"
    )
    return template, from_canonical(load_input(source), template["issue_time_utc"])


def example_weather():
    w = pd.read_csv("artifacts/phase5/roseburg.csv", skiprows=12)
    w.index = pd.to_datetime(w.YEAR * 1000 + w.DOY, format="%Y%j")
    day = pd.Timestamp("2023-07-15")
    return day, w.loc[day - pd.Timedelta(days=31) : day - pd.Timedelta(days=2)]


def examples(root):
    EX.mkdir(parents=True, exist_ok=True)
    template, args = sample()
    default = load_model(root=root)
    t = time.perf_counter()
    pred = default.predict(*args)
    base = react_v1(template, pred, default, 1000 * (time.perf_counter() - t))
    for tag, obj in [("react", base), ("native_rank", forecast(template, *args, root=root))]:
        jsonschema.validate(obj, read("tests/contracts/react_v1.json"))
        save(EX / (tag + ".json"), obj, False)
        print(tag, obj["inference_latency_ms"], [r["new_burned_cells"] for r in obj["horizons"]])
    save(EX / "recorded_start.json", record("roseburg", *example_weather(), root=root))
    case = build("assets", default)
    sim, none = allocate(case, "constrained"), dispatch(case, "none")
    for _ in range(72):
        for s in [sim, none]:
            s.step(case.weather[0])
    result = response(sim, none, "firefighting_intervention", legacy_synthetic=True)
    jsonschema.validate(json.loads(json.dumps(result)), read("tests/contracts/contain_v1.json"))
    save(EX / "contain.json", result)
    save(
        EX / "capabilities.json",
        dict(
            prevent="within_grid_rank_v1",
            ignition_probability=None,
            react="phase3_v1",
            optional_react="native_rank",
            uncertainty="Conditional pixel entropy in bits",
            simulation="Synthetic assets, 12 h, persistent weather, constrained research mode",
            selections=sim.choices,
            area_difference_km2=none.metrics()["burned_km2"] - sim.metrics()["burned_km2"],
            limitations="Simulated intervention only. ODF record incidence is a separate local study.",
        ),
    )
    print("Verified extracted files and generated v1 payloads", sim.choices)


if __name__ == "__main__":
    torch.set_num_threads(2)
    package()
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(tmp)
        verify(tmp, read(Path(tmp) / SPEC))
        examples(Path(tmp))
