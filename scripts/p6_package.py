"""Build a deterministic source and evidence kit and exercise an isolated extraction."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ARCHIVE = Path("releases/fireline_phase6_integration.zip")
OUT = Path("reports/phase_6")


def digest(b):
    return sha256(b).hexdigest()


def build():
    paths = [
        Path(name)
        for name in [
            "pyproject.toml",
            "README.md",
            "releases/phase52_v4.zip",
            "tests/test_phase6.py",
            "integration/contracts/contain_v1_1.schema.json",
            "integration/mocks/phase52/react.json",
            "integration/mocks/scenarios/firefighting_intervention/environment.json",
            "reports/phase_5_2/release.json",
            "reports/phase_5_2/model_selection.json",
            "docs/release_phase52.md",
            "docs/model_card_phase52.md",
            "docs/dataset_card_phase52.md",
            "scripts/p6_demo.py",
            "scripts/p6_verify.py",
            "scripts/p6_contracts.py",
            "scripts/p6_preview.py",
            "reports/phase_6/workflow.png",
            "reports/phase_6/regression.txt",
            "reports/phase_6/verification.txt",
        ]
    ]
    for folder, pattern in [
        ("fireline", "**/*.py"),
        ("integration/phase6", "**/*.json"),
        ("integration/phase6", "*.md"),
        ("integration/phase6", "requirements.txt"),
        ("tests/contracts", "*.json"),
        ("integration/mocks/requests", "*.json"),
    ]:
        paths.extend(Path(folder).glob(pattern))
    # No untracked Python, local configuration, raw acquisition, cache or secrets.
    tracked = set(subprocess.check_output(["git", "ls-files"], text=True).splitlines())
    files = {}
    for p in sorted(paths):
        name = p.as_posix()
        if name not in tracked or p.is_symlink() or name in files:
            raise ValueError(name)
        files[name] = p.read_bytes()
    index = {k: digest(v) for k, v in sorted(files.items())}
    files["SHA256SUMS.json"] = json.dumps(index, indent=2).encode()
    with zipfile.ZipFile(ARCHIVE, "w") as z:
        for k, b in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(k), b, compress_type=zipfile.ZIP_DEFLATED)
    return dict(
        archive=ARCHIVE.as_posix(),
        sha256=digest(ARCHIVE.read_bytes()),
        bytes=ARCHIVE.stat().st_size,
        files_excluding_index=len(index),
        index_sha256=digest(files["SHA256SUMS.json"]),
        source_commit=subprocess.check_output(
            ["git", "log", "-1", "--format=%H", "--", "fireline"], text=True
        ).strip(),
        model_sha256=index["releases/phase52_v4.zip"],
    )


def check():
    with tempfile.TemporaryDirectory(prefix="fireline-verify-") as work:
        root = Path(work)
        with zipfile.ZipFile(ARCHIVE) as z:
            expected = json.loads(z.read("SHA256SUMS.json"))
            assert set(z.namelist()) == set(expected) | {"SHA256SUMS.json"}
            z.extractall(root)
        for name, h in expected.items():
            assert digest((root / name).read_bytes()) == h
        print("All kit checksums verified", len(expected), flush=True)
        target = root / "installed"
        env = dict(
            os.environ,
            PYTHONPATH=str(target),
            CUDA_VISIBLE_DEVICES="-1",
            PROJ_NETWORK="OFF",
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            PIP_DISABLE_PIP_VERSION_CHECK="1",
        )
        env.pop("FIRELINE_ROOT", None)
        env.pop("FIRELINE_CONFIG", None)

        def call(*args):
            print(args[:2] if args[0] != "-P" else "Installed handover example", flush=True)
            subprocess.run([sys.executable, *args], cwd=root, env=env, check=True)

        call(
            "-m",
            "pip",
            "install",
            "--no-cache-dir",
            "--no-index",
            "--no-deps",
            "--no-build-isolation",
            "--target",
            str(target),
            ".",
            "-q",
        )
        # Check that an installed import works without using the source package in cwd.
        code = (
            (root / "integration/phase6/HANDOVER.md")
            .read_text(encoding="utf8")
            .split("```python\n")[1]
            .split("```")[0]
        )
        call(
            "-P",
            "-c",
            "import fireline, pathlib\nassert pathlib.Path(fireline.__file__).resolve().is_relative_to(pathlib.Path('installed').resolve())\n"
            + code,
        )
        call("-m", "scripts.p6_verify")
        call("-m", "pytest", "-o", "addopts=", "-q", "tests/test_phase6.py")
        call("-m", "scripts.p6_demo", "--output", "replayed")
        base = root / "integration/phase6/examples"
        for row in json.loads((base / "benchmark.json").read_bytes())["scenarios"]:
            name = row["scenario"]
            ref = json.loads((base / name / "compare.json").read_bytes())
            replay = json.loads((root / "replayed" / name / "compare.json").read_bytes())
            assert replay["metrics"] == ref["metrics"]
            for arm in ("treated", "baseline"):
                assert all(
                    v == ref[arm][k] for k, v in replay[arm].items() if k not in ("total_s", "planner_s")
                )
            print("Matched outcome", name, flush=True)
        print("Verified standalone kit", flush=True)


if __name__ == "__main__":
    info = build()
    print(info, flush=True)
    check()
    (OUT / "release.json").write_text(json.dumps(info, indent=2), encoding="utf8")
