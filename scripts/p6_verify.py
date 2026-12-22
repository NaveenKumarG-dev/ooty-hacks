"""Check the distributed responses independently. Requires only the kit, never the raw registry."""

from pathlib import Path
import json
from datetime import datetime, timedelta
import jsonschema
from jsonschema import Draft202012Validator
from hashlib import sha256
import zipfile
from io import BytesIO

D = Path("integration/phase6")
R = D / "examples"
names = dict(
    health="Health",
    capabilities="Capabilities",
    catalog="Catalog",
    compare="Compare",
    react="ForecastResult",
    prevent="PreventResult",
    layers="Layers",
    contain="Contain",
    history="History",
    snapshot="Snapshot",
    delta="Frame",
    state="State",
    action="Action",
    first_plan="Contain",
    initial="Snapshot",
    timeline="Timeline",
    forecast_layers="ForecastLayers",
)


def read(p):
    return json.loads(p.read_bytes(), parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def main():
    validators = {}
    for p in (D / "contracts").glob("*.json"):
        s = read(p)
        Draft202012Validator.check_schema(s)
        validators[p.stem] = Draft202012Validator(s, format_checker=jsonschema.FormatChecker())
    assert len(validators) == 40
    n = 0

    def check(key, obj):
        nonlocal n
        error = next(validators[key].iter_errors(obj), None)
        if error:
            raise ValueError((key, error.json_path, error.message[:200]))
        n += 1

    for p in (D / "inputs").glob("*.json"):
        env = read(p)
        assert (
            env["year"] in (2019, 2023)
            and len(env["weather_sequence"]) == 1
            and env["domain_integrity"] is None
        )
        check("Environment", env)
    for p in sorted(R.rglob("*.json")):
        if p.stem == "benchmark":
            continue
        d = read(p)
        if p.stem == "inputs":
            for k, v in d.items():
                check("Transition" if k == "start" else "Advance" if k == "step" else k.title(), v)
            continue
        key = "Error" if p.parent.name == "errors" else names[p.stem]
        if key == "Contain" and p.parent.name == "synthetic_mock":
            key = "LegacyContain"
        check(key, d)
    print(len(validators), "schema definitions and", n, "payloads passed")
    for case in ["firefighting_intervention", "model_ar35846_2019"]:
        folder = R / case
        initial = read(folder / "initial.json")
        issue = datetime.fromisoformat(initial["simulation_timestamp_utc"])
        a = initial["state"]["state_grid"]
        times = initial["state"]["arrival_time_min"]
        d = read(folder / "history.json")
        for i, row in enumerate(d["points"]):
            assert row["step_index"] == i
            assert datetime.fromisoformat(row["simulation_timestamp_utc"]) == issue + timedelta(
                minutes=10 * i
            )
            if i:
                for r, c, b, eta in row["delta"]["changed_cells"]:
                    a[r][c], times[r][c] = b, eta
            assert sum(v in (1, 2) for line in a for v in line) == row["burned_cells"]
        final = read(folder / "snapshot.json")
        assert final["state"]["state_grid"] == a and final["state"]["arrival_time_min"] == times
        assert final["status"] == "completed" and final["current_step"] == 72
        assert read(folder / "compare.json")["metrics"] == read(folder / "contain.json")["metrics"]
        assert all(
            datetime.fromisoformat(t["timestamp_utc"]) == issue + timedelta(minutes=10 * t["step_index"])
            for t in final["interventions_applied"]
        )
        print(case, "72 matching deltas, arrivals, totals and timestamps")
    archive = Path("releases/phase52_v4.zip")
    assert sha256(archive.read_bytes()).hexdigest() == read(R / "benchmark.json")["release"]
    with zipfile.ZipFile(archive) as z:
        meta = json.loads(z.read("model_selection.json"))
        assert meta["locked_test_authorized"] is False
        assert all(sha256(z.read(k)).hexdigest() == v for k, v in meta["files"].items())
    print("Frozen archive verified", len(meta["files"]), "files")


if __name__ == "__main__":
    main()
