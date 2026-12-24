# PYROSENTINEL

**Autonomous Wildfire Intelligence & Containment System** · Ooty Hacks 2026

*Predict the risk. Detect the fire. Optimize the response.*

How much fire spread could a limited fleet prevent? PYROSENTINEL uses weather and satellite imagery to assess fire danger, locate active fire and forecast spread. It then runs two simulations from the same starting conditions, with and without intervention, so users can measure what a deployment changes.

[Kelly Fire replay](#kelly-fire-replay) · [Evaluation](#evaluation) · [BLACKOUT](#blackout) · [Local setup](#local-setup)

![Kelly Fire simulation with an uncontrolled baseline on the left and coordinated firefighting units on the right](reports/phase_10_8_4_contain_visualization/screenshots/after/08_kelly_T0_split_1920x1080.png)

*Kelly Fire, California · In this 12-hour simulation, the standard fleet reduced new growth by **56.5%**. The fire did not meet the simulator’s strict containment criterion.*

## Kelly Fire replay

The replay follows one area in California from the weather assessment on August 14, 2023, through the Sentinel-2 observation on August 15. Kelly belongs to the 2023 development validation set. The [independent evaluation](#evaluation) uses different incidents.

| Stage | What happened in the replay |
| --- | --- |
| **PREVENT** · Risk | Retrospective ERA5 weather yielded a Fire Weather Index of **57.82 (Extreme)** on August 14. The index measures conditions favourable to fire spread. It does not estimate ignition probability. |
| **REACT** · Detection | At 19:13 UTC on August 15, the detector identified **34 active-fire pixels (1.36 ha)** in Sentinel-2 scene `S2B_10TDM_20230815_0_L2A`. Cooled burn scars can be absent from this footprint. |
| **REACT** · Forecast | The hybrid projected **2.24 km²** affected at 12 hours and **4.62 km²** at 48 hours with weather held at observation-time values. |
| **CONTAIN** · Planning | Starting at the satellite observation, the planner assigned a hand crew, dozer, fire engine, helicopter and air tanker. The simulation recorded **18 interventions** and **0 constraint violations**. |

![Sentinel-2 natural-colour imagery beside the same image with detected active-fire pixels marked](reports/phase_10_7_final_submission/screenshots/15_react_sat_rgb_close_1920x1080.png)

### How the comparison works

The 20 m detections intersected seven 100 m grid cells. The simulator marks each intersected cell as affected, giving a **0.07 km² starting footprint**. Only part of each cell needs to contain a detection.

Both runs use the same anisotropic cellular automaton, terrain, weather and starting footprint. The planner can change the controlled run through interventions. The separate hybrid forecast above uses a different spread model.

| After 12 hours | Without intervention | With intervention |
| --- | ---: | ---: |
| Total affected area | 0.30 km² | 0.17 km² |
| New growth beyond the initial 0.07 km² | 0.23 km² | 0.10 km² |

The difference is **0.13 km² (13 ha)**. Dividing by the 0.23 km² of uncontrolled growth gives **56.5% less new growth**.

[Replay inputs and results](reports/phase_10_8_unified_demo/PHASE_10_8_CONSOLIDATED_REPORT.md) · [Starting conditions and simulation checks](reports/phase_10_8_1_contain_verification/PHASE_10_8_1_CONSOLIDATED_REPORT.md)

## Evaluation

We evaluated the frozen forecasting pipeline on **53 wildfires from 2014**. Each incident was at least 20.49 km from the 2019 and 2023 incident footprints used for comparison. The hybrid ranked newly affected cells more accurately and reduced probability error. The physics baseline had higher average overlap with the observed footprint.

| Spread metric | Wildfires scored | Physics baseline | Hybrid |
| --- | ---: | ---: | ---: |
| Pixel average precision (higher is better) | 48 | 0.328 | **0.494** |
| Brier score (lower is better) | 53 | 0.172 | **0.123** |
| Cumulative intersection over union (higher is better) | 53 | **0.557** | 0.530 |

In **24 matched simulations** using historical starting conditions, the planner reduced total affected area by **4.79%** on average across incidents. No run met the strict containment criterion. This measure uses total area, while the Kelly replay above measures new growth.

[Evaluation protocol](reports/phase_8_1/FROZEN_EVALUATION_PROTOCOL.md) · [Paired forecast results](reports/phase_8_1/react_pairs_2014.csv) · [Intervention comparisons](reports/phase_8_1/contain_paired_2014.csv)

## BLACKOUT

**Bonus mission PS 01** asks how to forecast a fire when sensors disagree or report late. On a synthetic 64 × 64 grid, PYROSENTINEL combines drone, satellite and ground reports using Bayesian updates. Each checkpoint uses only reports that had arrived by that time.

The system estimates which cells are burning, predicts new spread over **30 and 60 minutes**, and evaluates assignments for six fixed units with no replenishment.

![BLACKOUT map showing the estimated fire footprint under partial sensor coverage](reports/phase_10_7_final_submission/screenshots/27_blackout_cal01_1920x1080.png)

On the single calibration scenario `CAL01`, cross-checkpoint evaluation yielded **0.9199 ROC-AUC** and a **0.0512 Brier score**. Labels for `BLIND01` and `BLIND02` are hidden. The submission contains 40,960 predictions across both scenarios and five checkpoints.

[Prediction CSV](outputs/blackout/blackout_submission.csv) · [Submission checks](outputs/blackout/submission_validation.json) · [Benchmark details](reports/phase_10_7_final_submission/CONSOLIDATED_SCIENTIFIC_RESULTS.md)

## Architecture

The [React and Leaflet interface](frontend/src/) calls a [FastAPI backend](backend/README.md). The scientific code lives in the `fireline` Python package.

```mermaid
flowchart TD
    W["Weather and landscape data"] --> P["PREVENT · Fire danger"]
    P -->|Selected region| D["REACT · Active-fire detection"]
    S["Sentinel-2 imagery"] --> D
    D -->|Initial fire grid| F["REACT · Spread forecast"]
    H["Historical incident grid"] --> F
    T["Terrain, fuels and weather"] --> F
    F -->|Observed or simulated checkpoint| C["CONTAIN · Matched simulations"]
    C --> A["Affected area, resource use and violations"]
    B["Sensor reports available by cutoff"] --> U["BLACKOUT · State estimation"]
    U --> V["Spread probabilities and six-unit plan"]
```

| Workspace | Implementation |
| --- | --- |
| PREVENT | [Weather and landscape inputs](fireline/prevent_geospatial/) · [Fire Weather Index calculations](fireline/prevent_geospatial/cffdrs.py) |
| REACT | [Satellite acquisition](fireline/react_satellite/) · [Detection](fireline/detection/) · [Physics](fireline/react/) · [Hybrid forecasting](fireline/predictive/) |
| CONTAIN | [Agent navigation and planning](fireline/contain/) · [Interactive simulations](fireline/contain_interactive/) |
| BLACKOUT | [Sensor fusion, forecasting and planning](fireline/blackout/) |

The satellite workflow screens Sentinel-2 scenes for clouds, then processes six spectral bands on the CPU. Where US fuel data cover the full simulation window, the hybrid pairs a logistic growth classifier with a neural network that estimates where the fire may spread. CONTAIN uses rolling-horizon mixed-integer linear programming to update assignments as the simulation advances.

## Local setup

Use Python 3.11 and Node.js with npm. The commands adapt the [backend setup guide](backend/README.md) for CPU inference and add Transformers for satellite detection. Run them from the repository root in PowerShell.

The repository includes the [backend release archive](releases/phase52_v4.zip) and [sample scenarios](integration/phase6/inputs/). A fresh clone alone cannot run every workflow.

| Workflow | Additional local inputs |
| --- | --- |
| Current risk analysis | Internet access for fresh weather and uncached geographic inputs |
| Satellite detection | `best_checkpoint.pt` and `norm_stats.json` under `artifacts/models/detection/pyro_guard_react_stage1_v1_1/` |
| Historical incidents and Kelly hybrid forecast | Relevant [PyroStack](docs/dataset_card_pyrostack.md) data under `datasets/PyroStack/` and compatible terrain and fuel coverage |
| Offline replay | Previously downloaded imagery, weather and geographic inputs in the corresponding `artifacts/` cache directories |
| BLACKOUT interactive mission | Organizer-provided scenario files under `datasets/blackout/raw/` |

**Terminal 1 — install dependencies and start the API**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pip install transformers==5.5.4
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — start the frontend**

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open [PYROSENTINEL](http://127.0.0.1:5173/) and check [API health](http://127.0.0.1:8000/api/v1/health). The [API reference](http://127.0.0.1:8000/docs) lists available endpoints.

1. **Current conditions** opens on Mudumalai, India. Draw a region or use the preset, then select **Run risk analysis**.
2. For the California example, switch to **Historical replay**, select **Kelly Fire** on August 14 and continue to satellite detection. Run detection and the 48-hour hybrid forecast.
3. Select **T0 observed** before opening CONTAIN. Choose **Anisotropic CA**, **Rolling-horizon MILP**, **Standard** resources and **12 h**. Run the simulation and move to the final frame.
4. For the independent bonus mission, open **BLACKOUT** and compare **Observed**, **Affected** and **New +60m** at the same checkpoint.

If external map tiles are unavailable, switch to **Grid**. Offline replay still requires local inputs. The application computes predictions and simulations when you run them.

## Technical Documentation

- [Backend Architecture & API](backend/README.md)
- [Scientific Evaluation and Results](reports/phase_10_7_final_submission/CONSOLIDATED_SCIENTIFIC_RESULTS.md)

## Research Scope

PYROSENTINEL is a research-oriented wildfire intelligence and
decision-support prototype. Its forecasts and containment simulations
support risk assessment, scenario analysis and resource optimization.

Fire-weather danger does not directly represent ignition probability,
and simulated containment outcomes require further real-world validation.
