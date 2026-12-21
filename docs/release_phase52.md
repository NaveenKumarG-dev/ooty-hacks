## Offline release and reproduction

Use the repository checkout and existing 64-bit Python 3.11 environment at its root. The model ZIP supplies 33 inference files plus the manifest. Source code and installed libraries come from the repository environment. Inference requires neither network access nor CUDA. Use a trusted release digest before reading weights. All commands below run locally. No test-year runner is provided.

### Minimal example with the archived weights

```python
from pathlib import Path
import hashlib, json, tempfile, zipfile
import torch
from fireline.selection.offline import verify, load_model, dispatch
from fireline.research.portfolio import allocate
from fireline.contain import build

torch.set_num_threads(2)
bundle = Path("releases/phase52_v4.zip")
expected = "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346"
if hashlib.sha256(bundle.read_bytes()).hexdigest() != expected:
    raise ValueError("Unexpected archive")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(root)
    spec = json.loads((root / "model_selection.json").read_text())
    verify(root, spec)
    stable = load_model(root=root)
    case = build("assets", stable)
    for sim in (dispatch(case), allocate(case, "constrained")):
        for _ in range(72):
            sim.step(case.weather[0])
        print(sim.metrics()["burned_km2"])
```

### Optional research requests

Run inside the temporary directory context above. This second example requires the cached 2019 Arkansas sample and Roseburg weather used for the published examples. For other scenarios, supply your own matching metadata and observed inputs. Never reuse coordinates or issue times from a different fire.

```python
    from scripts.p52_release import sample, example_weather
    from fireline.research.offline import forecast
    from fireline.research.calendar import record

    template, args = sample()
    regular = stable.predict(*args)
    alternative = forecast(template, *args, root=root, name="native", rule="rank")
    study = record("roseburg", *example_weather(), root=root)
```

### Exact development commands

Run in a separate research copy if regenerating results. Retain all earlier development caches. Regeneration replaces Phase 5.2 outputs and logs, including machine-dependent timing. Use the original archive for byte identity. To verify only, run pytest and scripts.p52_verify against unchanged files. The latter also needs the local development datasets.

```powershell
$py = 'C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe'
$env:PYTHONPATH = '.'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $py -m scripts.p51_verify
foreach ($stage in 'fit','score','control','stress','stats','constraints','calendar','release','verify') {
    & $py -u -m "scripts.p52_$stage" *> "reports/phase_5_2/$stage.txt"
    if ($LASTEXITCODE -ne 0) { throw "Stage failed $stage" }
}
& $py -m pytest -v -o "addopts=" *> reports/phase_5_2/regression.txt
if ($LASTEXITCODE -ne 0) { throw "Regression failure" }
& $py -m scripts.p52_figures
& $py -m scripts.p52_report
```

The historical 122-test transcript is fixed at the Phase 5.1 commit. Later runs include the new tests. Preserve reports/phase_5_2/baseline.txt. Required research caches include artifacts/processed/phase3_v1, artifacts/processed/compact_conus/historical, artifacts/benchmarks/phase3_v1, artifacts/phase5, prior model roots and earlier reports. Keep the same platform and line endings for byte-level checks. Use normal Python execution with assertions enabled. Training used CUDA. CPU fallback can differ numerically. Solver time limits and package versions can affect decisions.

**Tested versions.** Windows, Python 3.11.9, torch 2.5.1+cu121, numpy 2.4.4, pandas 3.0.1, scipy 1.17.0, scikit-learn 1.8.0, lightgbm 4.7.0, xgboost 3.2.0, numba 0.65.0, pyproj 3.7.2, jsonschema 4.26.0 and pytest 9.0.2. Figure and document generation used matplotlib 3.10.8, tabulate 0.9.0 and Markdown 3.10.2.
