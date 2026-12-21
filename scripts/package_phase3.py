"""Build an offline archive without embedding source observations."""

from pathlib import Path
import hashlib, json, zipfile

OUT = Path("reports/phase_3")
MODELS = Path("artifacts/models/phase3_v1")
CACHE = Path("artifacts/benchmarks/phase3_v1")


def package():
    expected = json.loads((OUT / "react_freeze.json").read_text())
    files = {
        k: MODELS / k for k in [*expected, "prevent.json", "prevent_lightgbm.txt", "prevent_xgboost.ubj"]
    }
    for name in ("direct_net", "guided_net"):
        for i in range(3):
            fname = f"{name}_fold{i}.pt"
            files["folds/" + fname] = CACHE / fname
    hashes = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}
    if any(hashes[k] != v for k, v in expected.items()):
        raise ValueError("Changed REACT checkpoint")
    dest = Path("releases/phase3_v1.zip")
    dest.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dest, "w") as z:
        for k, p in sorted(files.items()):
            z.writestr(
                zipfile.ZipInfo("phase3_v1/" + k), p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED
            )
    manifest = dict(
        sha256=hashlib.sha256(dest.read_bytes()).hexdigest(), bytes=dest.stat().st_size, files=hashes
    )
    (OUT / "release.json").write_text(json.dumps(manifest, indent=2))
    print(dest, manifest["bytes"], manifest["sha256"])


if __name__ == "__main__":
    package()
