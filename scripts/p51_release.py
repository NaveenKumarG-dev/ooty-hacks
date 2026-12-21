"""Deterministic consolidated model archive plus generated API examples."""

import hashlib, json, time, zipfile
from pathlib import Path
from dataclasses import asdict
import pandas as pd, torch, numpy as np
import jsonschema
from fireline.selection.offline import load_model, dispatch, react_v1, verify
from fireline.selection.occurrence import local_recorded_start
from fireline.contain import response, build
from fireline.contain.scenarios import Settings, SPECS
from fireline.predictive.forecast import from_canonical
from fireline.predictive import environmental_vulnerability
from scripts.predict_phase3 import load_input
from scripts.p51_heads import OUT, BASE, ROOT

EX = Path("integration/mocks/phase51")
ARCHIVE = Path("releases/phase51_v3.zip")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj, pretty=True):
    path.write_text(
        json.dumps(
            obj,
            allow_nan=False,
            indent=2 if pretty else None,
            separators=(",", ":") if not pretty else None,
        ),
        encoding="utf8",
    )


def package():
    spec = read(BASE / "config.json")
    files = {}
    for v, p in [("phase3_v1", 3), ("phase5_v2", 5)]:
        original = read(f"reports/phase_{p}/release.json")
        assert digest(Path(f"releases/{v}.zip").read_bytes()) == original["sha256"]
        files.update({v + "/" + k: d for k, d in original["files"].items() if not k.startswith("folds/")})
    for f in ("heads.json", "sites.json"):
        files["phase51_v3/" + f] = digest((ROOT / f).read_bytes())
    assert files["phase51_v3/heads.json"] in (OUT / "fit.txt").read_text()
    physics = {
        name: {
            k: v for k, v in cfg.items() if k in ["wind", "rate", "waf", "grass", "woody"] and v is not None
        }
        for name, cfg in spec["physics"].items()
        if name != "global"
    }
    v2 = read(BASE.parent / "phase5_v2/spatial.json")
    manifest = dict(
        checkpoint="5.1",
        locked_test_authorized=False,
        split_sha256=digest(Path("reports/phase_1_1/split_manifest_v2.json").read_bytes()),
        files=files,
        defaults=dict(
            react="phase3_v1",
            model="logistic+guided_net",
            prevent="within_grid_rank_v1",
            ignition_probability=None,
            contain="both",
            physics="aniso",
            weather="issue_persistence",
        ),
        input=dict(
            grid=[64, 64],
            resolution_m=100,
            tick_minutes=10,
            first_issue_hours=[12, 24, 36, 48],
            second_issue_hours=[12, 24, 36],
            history_spacing_h=12,
            native_scoring_m=300,
        ),
        physics=physics,
        canopy_waf=True,
        burn_duration_min=120,
        versions=dict(
            phase3_v1=dict(
                parameters=spec["parameters"],
                mode="initial",
                optional_forcing="hourly_series with availability check",
            ),
            phase5_v2=dict(
                variant=v2["selected"],
                parameters=v2["variants"][v2["selected"]],
                mode="initial",
                odf=read(BASE.parent / "phase5_v2/odf.json")["lightgbm"],
            ),
            phase51_v3=dict(
                heads=read(ROOT / "heads.json"),
                initial=["adaptive", "fusion", "joint", "direct_cal"],
                second=["history", "single"],
                cut_order=["pixel", "event"],
                coefficient_order="design matrix columns then intercept",
                sites=read(ROOT / "sites.json"),
            ),
        ),
        simulation=dict(
            policy="rolling",
            signals="PREVENT plus REACT without entropy penalty",
            experimental=["linked", "sequence", "top64"],
            fallback="deterministic greedy on MILP failure",
            settings=asdict(Settings()),
            assumed_specs={k: asdict(v) for k, v in SPECS.items()},
            units="speed cells/tick, work and service ticks, stock litres or 100 m line cells",
            assumed_depot=dict(control_line=12, water=8000, retardant=4000),
            assumed_units_per_kind=1,
            assumed_half_life_min=dict(water=90, retardant=240),
            line="permanent",
            confirmation="3 consecutive settled ticks without boundary contact",
        ),
        limitations=[
            "Development evidence only",
            "No 100 m calibrated ignition probability",
            "Circle-day ODF coverage uncertain",
            "Pixel entropy excludes model uncertainty",
            "No historical suppression truth or safety guarantee",
            "Weather pilot only",
            "Do not score 2024 without separate authorization",
        ],
    )
    verify(BASE.parent, manifest)
    save(OUT / "model_selection.json", manifest)
    with zipfile.ZipFile(ARCHIVE, "w") as z:
        for f in sorted(files):
            z.writestr(
                zipfile.ZipInfo(f), (BASE.parent / f).read_bytes(), compress_type=zipfile.ZIP_DEFLATED
            )
        z.writestr(
            zipfile.ZipInfo("model_selection.json"),
            (OUT / "model_selection.json").read_bytes(),
            compress_type=zipfile.ZIP_DEFLATED,
        )
    save(
        OUT / "release.json",
        dict(
            sha256=digest(ARCHIVE.read_bytes()),
            manifest_sha256=digest((OUT / "model_selection.json").read_bytes()),
            bytes=ARCHIVE.stat().st_size,
        ),
    )
    print(read(OUT / "release.json"))


def examples():
    EX.mkdir(exist_ok=True, parents=True)
    source = Path(
        "artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz"
    )
    template = read("integration/mocks/model_generated/ar35846_2019_react_forecast.json")
    sc, wx, frp = from_canonical(load_input(source), template["issue_time_utc"])
    default = load_model()
    for tag, m in [("react", default), ("adaptive", load_model("phase51_v3", mode="adaptive"))]:
        start = time.perf_counter()
        p = m.predict(sc, wx, frp)
        obj = react_v1(template, p, m, 1000 * (time.perf_counter() - start))
        jsonschema.validate(obj, read("tests/contracts/react_v1.json"))
        save(EX / (tag + ".json"), obj, False)
        print(tag, obj["inference_latency_ms"], [r["new_burned_cells"] for r in obj["horizons"]])
    w = pd.read_csv("artifacts/phase5/roseburg.csv", skiprows=12)
    w.index = pd.to_datetime(w.YEAR * 1000 + w.DOY, format="%Y%j")
    day = pd.Timestamp("2023-07-15")
    study = local_recorded_start(
        "roseburg", day, w.loc[day - pd.Timedelta(days=31) : day - pd.Timedelta(days=2)]
    )
    save(EX / "recorded_start.json", study)
    case = build("assets", default)
    sim = dispatch(case)
    none = dispatch(case, "none")
    for _ in range(72):
        for s in (sim, none):
            s.step(case.weather[0])
    obj = response(sim, none, "firefighting_intervention", legacy_synthetic=True)
    jsonschema.validate(json.loads(json.dumps(obj)), read("tests/contracts/contain_v1.json"))
    save(EX / "contain.json", obj)
    save(
        EX / "capabilities.json",
        dict(
            model_id="within_grid_rank_v1",
            scenario="synthetic assets",
            relative_vulnerability_mean=float(np.nanmean(case.prevent)),
            ignition_probability=None,
            recorded_start="Separate study of ODF estimated recorded starts within a fixed 40 km circle",
            forecast_uncertainty="Bernoulli entropy in bits. Conditional on inputs and fitted model.",
            simulation_uncertainty="Single deterministic counterfactual. Assumed strengths and staging. No operational validation.",
            scenario_effect_km2=none.metrics()["burned_km2"] - sim.metrics()["burned_km2"],
        ),
    )


if __name__ == "__main__":
    torch.set_num_threads(2)
    package()
    examples()
