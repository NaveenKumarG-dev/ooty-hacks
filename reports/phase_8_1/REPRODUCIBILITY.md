# Phase 8.1 Reproducibility Guide

## Environment
- OS: Windows
- Python: `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe` (Python 3.11.9)
- Device: CPU-only offline evaluation (`torch.set_num_threads(2)`); zero internet required after install.
- Environment variable: `$env:PYTHONPATH = "D:\ooty-hacks"`

## Frozen Inputs & SHA-256
- `releases/phase52_v4.zip`: `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`
- `artifacts/phase5/2014.zip`: `484cffd1d1a9585f4b9e3104bd758505ee90026e4b963c3e5a28ee7885826711`
- `datasets/PyroStack/manifest.csv`: `f981915521cf9f6114248fff2f2a855d113bad9b9ea43a86e35e9570a3c2a5d8`

## Exact Execution Commands (Zero Retraining)
```powershell
$env:PYTHONPATH = "D:\ooty-hacks"
$PY = "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe"

# 1. Prior-use & geographic separation audit
& $PY -u -m scripts.p81_audit_prior_use

# 2. Extract canonical 64x64@100m windows + native 300m grids (gitignored artifacts/phase81/)
& $PY -u -m scripts.p81_build_2014_windows

# 3. Frozen PREVENT, REACT, Physics, and Physical Invariant evaluation
& $PY -u -m scripts.p81_eval_prevent_react_physics

# 4. Matched counterfactual CONTAIN evaluation (24 D20 WF + 6 sensitivity)
& $PY -u -m scripts.p81_eval_contain

# 5. Statistics, subgroups, failure cases, and 10 publication figures
& $PY -u -m scripts.p81_analyze_stats_and_figures

# 6. Phase 7.1 FastAPI backend-to-pipeline consistency check
& $PY -u -m scripts.p81_verify_backend_consistency

# 7. Independent skeptical self-verification audit
& $PY -u -m scripts.p81_self_verify

# 8. Assemble consolidated reports (MD, standalone HTML, 1-page judge summary, JSON)
& $PY -u -m scripts.p81_build_reports

# 9. Full regression suite (218 tests)
& $PY -m pytest -q
```
