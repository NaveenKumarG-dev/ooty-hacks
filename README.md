# FIRELINE — Autonomous Wildfire Simulation & Containment Intelligence

Ooty Hacks 2026 | Offline-capable geospatial wildfire intelligence platform built around three core modules:

- **PREVENT:** Environmental susceptibility, ignition probability, and vulnerable region prediction.
- **REACT:** Physics-based wildfire propagation (`64 × 64`, `100 m`, `Δt = 10 min`) and predictive AI.
- **CONTAIN:** Multi-agent firefighting coordination, resource optimization, and adaptive containment.

> **Status:** **Phase 1 Complete** (repository foundation, full PyroStack & BurnMD dataset audits, EDA & visualisations, versioned canonical schema, hidden-dataset-ready adapter architecture, leakage-safe splits, representative processed subset, tests, and engineering report). Backend (`backend/`), frontend (`frontend/`), propagation engine, and model training are scheduled for Phase 2+.

---

## Repository Structure

```text
ooty-hacks/
├── datasets/                  # Raw datasets (gitignored; read-only, never modified)
│   ├── BurnMD/
│   └── PyroStack/
├── backend/                   # Reserved for FastAPI server (Phase 3)
├── frontend/                  # Reserved for web UI (Phase 3)
├── fireline/
│   ├── core/                  # Constants, config loader, PROJ env fix, structured logging
│   ├── data/                  # Discovery, audits, EDA, schema, registry, adapters, preprocess, splits, CLI
│   ├── prevent/               # Phase 2+
│   ├── react/                 # Phase 2+
│   ├── contain/               # Phase 2+
│   └── evaluation/            # Phase 2+
├── configs/
│   ├── default.yaml           # Main relative-path pipeline configuration
│   ├── feature_registry.yaml  # Canonical variable definitions, units, valid ranges
│   └── adapters/
│       ├── pyrostack.yaml
│       └── organizer_template.yaml
├── scripts/
│   └── run_audit.py
├── tests/                     # Automated pytest suite
├── experiments/
│   ├── eda/                   # EDA summary JSON & 6 scientific figures
│   ├── prevent/
│   ├── react/
│   └── contain/
├── artifacts/
│   ├── processed/             # Gitignored canonical NPZ/JSON samples (historical/ vs simulated/)
│   ├── models/                # Gitignored model weights
│   └── benchmarks/            # Gitignored benchmark runs
├── reports/                   # Audit manifests, split manifests, quality & Phase 1 reports
└── docs/                      # Canonical schema, hidden dataset guide, dataset cards
```

---

## Environment Setup

Verified local runtime on Windows:

- **Python:** `3.11.9` (hosts pre-installed CUDA PyTorch + geospatial stack; `pyproject.toml` supports `>=3.11,<3.14`)
- **GPU:** NVIDIA GeForce RTX 4050 Laptop GPU (`torch 2.5.1+cu121`, CUDA verified)
- **Key libraries:** `rasterio 1.4.4`, `geopandas 1.1.2`, `pyproj 3.7.2`, `shapely 2.1.2`, `numpy 2.4.4`, `pandas 3.0.1`, `scipy 1.17.0`, `pydantic 2.12.5`, `matplotlib 3.10.8`, `pytest 9.0.2`

> **Windows PROJ note:** `fireline.data` automatically calls `configure_proj_env()` so GDAL/`rasterio` uses its bundled `proj_data` directory, preventing `PROJ_LIB` version mismatch errors.

---

## Reproducing Phase 1

Run from the repository root (`D:\ooty-hacks`):

```powershell
$env:PYTHONPATH = "."
$PY = "C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe"

# 1. Run unit tests
& $PY -m pytest -v

# 2. Full PyroStack + BurnMD dataset audit (read-only)
& $PY scripts/run_audit.py

# 3. Leakage-safe chronological + geographic splits
& $PY -c "from fireline.data.cli import split_main; split_main([])"

# 4. Scientific EDA and figures (experiments/eda/)
& $PY -c "from fireline.data.cli import eda_main; eda_main([])"

# 5. Representative 24-incident preprocessing subset (64x64 @ 100m)
& $PY -c "from fireline.data.cli import preprocess_main; preprocess_main([])"
```

---

## Key Phase 1 Findings & Documentation

- **[Phase 1 Engineering Report](reports/phase1_engineering_report.md)** — verified findings, assumptions, limitations, and Phase 2 plan.
- **[Data Quality Report](reports/data_quality_report.md)** — critical defects uncovered (Alaska RTMA 100% NaN, ERA5-Land sentinel anomalies, `fuel_structure` `-10000` sentinels, BurnMD 125 missing `.prj` files, prescribed fire mix, 2024 shift).
- **[Canonical Schema (`v1.0.0`)](docs/canonical_schema.md)** — array layouts, provenance flags, resolution/temporal honesty, and `CONTAIN` intervention slots.
- **[Hidden Organizer Dataset Guide](docs/hidden_dataset_ingestion.md)** — onboarding unseen datasets via declarative YAML adapter configs.
- **[PyroStack Dataset Card](docs/dataset_card_pyrostack.md)** & **[BurnMD Dataset Card](docs/dataset_card_burnmd.md)**.
