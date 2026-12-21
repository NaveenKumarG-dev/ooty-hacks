## Reproduction and integration

Use the existing repository and Python 3.11 environment. Verify the archive against reports/phase_5_1/release.json before extraction. Extract releases/phase51_v3.zip into an empty directory. It contains the phase3_v1 and phase5_v2 inference weights and phase51_v3 heads, site parameters and model_selection.json. The repository supplies the Python runtime code. No training data, downloads, network access or CUDA are required for inference. Fail closed on corruption.

```python
from pathlib import Path
import json
from fireline.selection.offline import verify, load_model, dispatch, react_v1

root = Path("unpacked")
manifest = json.loads((root / "model_selection.json").read_text())
verify(root, manifest)
stable = load_model(root=root)
candidate = load_model("phase51_v3", root, "adaptive")
# Inputs come from the existing canonical adapter.
p = stable.predict(scenario, issue_weather, frp, hours=48)
wire = react_v1(matching_envelope, p, stable, measured_ms)
sim = dispatch(case, "both")
```

The envelope must describe the same issue, grid, footprint and horizons. Adapter fields preserve v1 including hourly_series for an accepted forecast. The 1.1 simulation response remains available in fireline.contain.contract. The legacy fixture uses the existing v1 synthetic schema. Examples under integration/mocks/phase51 include a stable and experimental forecast, simulated response, circle estimate and uncertainty metadata. Existing routes and consumers are unchanged.

**Offline reanalysis.** From the repository root with PYTHONPATH set to the root, run the following modules with python -m in order. Each writes its own Phase 5.1 outputs except the read-only audit. Use a separate research checkout to regenerate outputs. Preserve the freeze by comparing new hashes before replacing anything.

1. scripts.p51_verify reads cached Phase 3 and 5 artifacts, CPU controls and frozen checkpoints.
2. scripts.p51_dispatch and scripts.p51_edges require local compact development cubes, cached tensors, Phase 3/5 registry tables and original models.
3. scripts.p51_heads uses original 2019 out-of-fold logits and fold weights. scripts.p51_score reads frozen heads and development tensors. These are separate invocations.
4. scripts.p51_weather uses the included point extract. Optional scripts.p51_archive downloads only the documented NOAA subsets. Use scripts.p51_weather --extract to regenerate the points with rasterio. scripts.p51_odf requires the original calendar and the exact odf.txt URL saved as artifacts/phase5/odf51.csv. Fail on registry drift.
5. scripts.p51_stats, scripts.p51_figures and scripts.p51_release regenerate comparisons, visuals and weights. Run python -m pytest -v -o "addopts=" for regression. scripts.p51_report builds the reports from completed outputs using Markdown and tabulate for reporting only.

Runtime and optimization timing are machine dependent. Stable forecast selection and contracts are frozen. A locked-test runner is deliberately absent.
