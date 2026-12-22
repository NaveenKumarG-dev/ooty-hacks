# FIRELINE • FastAPI and React handover

**Use the verified Phase 6 source and phase52_v4.zip together.** The API team owns HTTP, WebSocket transport and session routing. The Python package runs the actual offline models and paired simulations. No server is started by importing it.

## Run from the extracted kit root

On the existing FIRELINE machine use the configured Python 3.11 environment. For a new Windows machine, prepare dependencies while connected. The [PyTorch CPU installation instructions](https://pytorch.org/get-started/previous-versions/) provide the CPU index. The kit contains code, inputs and weights. It excludes Python and wheel files. The older project ML extra pins a CUDA build, so use the dedicated requirements below.

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
& $py -m pip install -r integration/phase6/requirements.txt
& $py -m pip install --no-deps .
```

Once dependencies are installed, use the following commands without a network connection. The output folder must be new. On the original laptop the existing interpreter is C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe.

```powershell
& $py -m scripts.p6_verify
& $py -m pytest -q tests/test_phase6.py
& $py -m scripts.p6_demo --output demo-run
```

## FastAPI owner

Initialize once per worker in lifespan startup, close on shutdown, and use server-owned scenario files. Keep each Session with its creating worker. Run blocking calls in a bounded worker pool. Return dictionaries directly. Map IntegrationError.status and IntegrationError.body to JSONResponse. Preserve the existing request ID when available. Bind IDs to authenticated owners before permitting mutation.

```python
import json
from pathlib import Path
import torch
from fireline.integration import Pipeline, IntegrationError

torch.set_num_threads(2)
api = Pipeline("releases/phase52_v4.zip")
for path in sorted(Path("integration/phase6/inputs").glob("*.json")):
    api.register(json.loads(path.read_bytes()))
request = {"scenario_id": "firefighting_intervention"}
rank = api.prevent(request)
forecast = api.forecast({**request, "include_geojson_perimeters": True})
run = api.simulation({**request, "max_steps": 72})
created = run.snapshot()
run.transition({"action": "start"})
state = run.step()
event = run.frame()
saved = run.checkpoint()
run.step({"steps": 71})
comparison = run.compare()
restored = run.restore({"checkpoint_id": saved["checkpoint_id"]})
plan = run.contain()
print(created["session_id"], comparison["metrics"], restored["current_step"])
api.close()  # lifespan shutdown
```

## Vite and React owner

Start from integration/phase6/examples/firefighting_intervention and model_ar35846_2019. Read initial.json, delta.json, history.json, timeline.json, layers.json and forecast_layers.json. Use compare.json for the same-tick no-action comparison. The inputs folder supplies issue-only terrain and weather. The synthetic_mock directory is explicitly illustrative. Generated predictions and simulation outputs have their own provenance.

Use row-major [row][column] grids with row zero at the north edge. GeoJSON positions are [longitude, latitude]. Draw null as unavailable. Distinguish the 10-minute simulation clock from the 12/24/36/48-hour forecast tabs. Apply changed_cells to state and arrival grids. Fetch a full snapshot on sequence gaps, restore, reset or reconnect. Read inventory and treatment fields separately when needed.

**Display limits.** PREVENT is a within-grid percentile. Cell ignition probability is unavailable. Fire response and avoided area are simulated outcomes with assumed resources. A planning recommendation can be rejected, delayed or aborted. Never count a proposed action as executed.

See INTERFACE.md for method and endpoint mappings and contracts/*.json for the 40 machine-readable schemas. Use the default configuration for the demonstration. Any experimental selection must be explicit.
