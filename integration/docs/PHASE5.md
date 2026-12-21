# Phase 5 offline model selection

Restore the [v2 model bundle](../../releases/phase5_v2.zip) under `artifacts/models`. Verify hashes against [the release ledger](../../reports/phase_5/release.json). The existing Phase 3 archive remains separate. Run from the project root with the existing Python ML environment. Neither inference path needs a network.

~~~powershell
python -m scripts.predict_phase3 artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz artifacts/phase5/demo.npz --issue 2019-04-22T19:00:00Z --hours 24 --version phase5_v2
~~~

The destination must be new. Both versions accept canonical standard and compact NPZ plus JSON sidecars. The compact adapter decodes both native weather stacks and associates their actual channel names. Missing issue weather or unsupported domains fail closed. Run the CLI with the version omitted to retain phase3_v1.

~~~python
from pathlib import Path
from scripts.predict_phase3 import load_input
from fireline.refinement.spatial import predictor, Refined
from fireline.refinement.ignition import recorded_start

sample = load_input(Path("artifacts/processed/compact_conus/historical/pyrostack_AR3584609352320190422_g64x64_100m.npz"))
issue = sample.metadata.fire_timestamps_utc[0]
forecast = predictor("phase5_v2").predict_canonical(sample, issue, hours=24)
temporal_study = Refined(variant="hazard")
~~~

For genuine archived forecasts pass `issued` and `forecast` to v2 predict_canonical. The first is a timezone-aware issuance timestamp at or before the issue time. The second maps every hourly pandas Timestamp from issue inclusive to end exclusive to a WeatherState on the same grid with grid-relative wind. The sequence changes simulated physics inputs. The direct channels retain issue weather. Caller must verify the source is an actual forecast available at issuance. A timestamp cannot prove that. The offline example uses issue persistence. No simulated time step is an observational label.

The v2 wire example uses initial and spatial metadata from the archived Arkansas fixture and recomputes predictions on the corresponding compact sample. Optional arrival and perimeter fields are null. No binary growth rejection is applied on top of the soft gate. The original REACT response schema is under tests/contracts.

For the Oregon-only study, call `recorded_start("roseburg", "2023-07-15", weather)`. Weather is indexed by 30 consecutive naive local dates ending 13 July, with NASA POWER T2M_MAX (°C), RH2M (%), WS10M (m/s) and PRECTOTCORR (mm/day). Supply only fields available at issue. Listed sites and point coordinates are in fireline/refinement/ignition.py. The output describes the probability of one or more ODF recorded estimated starts during a day inside a 40 km circle. No individual incident, sub-cell ignition or catchment-wide reporting completeness is implied. Do not feed this score into the existing vulnerability percentile.

The guarded controller and alternate neural variants are development experiments. Production teams should retain the pre-existing defaults. The API, frontend, WebSocket and CONTAIN v1.1 schemas have no mandatory changes.
