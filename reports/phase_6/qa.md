## Verification and distribution

**Regression.** The pre-change rerun passed 153 tests. The complete post-change run passed **195 tests in 33.90 seconds**. Matching exact test node IDs confirmed all 153 existing tests plus 42 new integration cases. The standalone archive repeated the 42 integration cases using only packaged files and installed libraries. The brief redirected test log on this Windows host also shows an ignored pyreadline3 console-handle exception after pytest exited successfully. The full suite and extracted-kit tests ended cleanly.

**Checks.** The new tests cover archive corruption and shutdown, required inputs, coordinate limits, malformed or missing grids, future times, forbidden identifiers, nullability, historical forecast parity, explicit models, late forecast availability, simultaneous session requests, weather rotation, resource bounds, manual work and outages. They also cover seeded substeps on all three engines, consistent time labels, invalid transitions, strict JSON, checkpoint limits, restored inventory and deterministic outcomes. Arkansas masks matched the Phase 5.2 release example at all four leads and probability arrays matched at 1e−6 absolute tolerance. WGS84 agent positions round-trip to the projected cell centers within 0.05 m. Tests of the proxy and recorded-start routes use independent synthetic inputs.

**Payload audit.** Reconstructing both complete histories from sparse updates reproduced the final fire states and arrival grids. Coordinates in the no-action maps rasterized back to the same burned counts as the comparison. Control arms matched the treated clock in every replay. The benchmark and model assertions are recorded below.

```text
40 schema definitions and 53 payloads passed
firefighting_intervention 72 matching deltas, arrivals, totals and timestamps
model_ar35846_2019 72 matching deltas, arrivals, totals and timestamps
Frozen archive verified 33 files
```

**Release artifact.** Calculate the outer hash before extracting the kit. SHA256SUMS.json then covers every other file inside, including the source and model ZIP. The handover and API reference are under integration/phase6. The full repository has the consolidated report, earlier history, benchmark scripts and release verification logs. The portable kit is a runtime and integration-test subset. It carries no raw data archive, credential, production application or locked evaluation runner.

```json
{
  "archive": "releases/fireline_phase6_integration.zip",
  "sha256": "50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8",
  "bytes": 6142704,
  "files_excluding_index": 183,
  "index_sha256": "82c6e866b3d057d344629a6e16cd921e52f2f74166ec69c55db58a2dba7ab397",
  "source_commit": "47108964074b8b5fb2ebc00d98648ce37c711dac",
  "model_sha256": "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346"
}
```

The first offline wheel build was blocked when pip tried to rename a file in its Windows cache. Retrying with --no-cache-dir and a temporary installation target succeeded. We checked the imported module's installed path, executed the handover code, verified the kit schemas and weights, ran the 42 tests and repeated all four scenarios. All recorded per-arm metrics other than runtime and every comparison metric matched. The source package was installed using the local interpreter's existing dependencies. No fresh network installation of a CPU-only PyTorch wheel was performed.

```text
{'archive': 'releases/fireline_phase6_integration.zip', 'sha256': '50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8', 'bytes': 6142704, 'files_excluding_index': 183, 'index_sha256': '82c6e866b3d057d344629a6e16cd921e52f2f74166ec69c55db58a2dba7ab397', 'source_commit': '47108964074b8b5fb2ebc00d98648ce37c711dac', 'model_sha256': '5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346'}
All kit checksums verified 183
('-m', 'pip')
Installed handover example
sim-2b1df91a226c4245b9514ce6de91b56f {'horizon_steps': 72, 'horizon_hours': 12.0, 'baseline_burned_cells': 85, 'baseline_burned_area_km2': 0.85, 'intervention_burned_cells': 50, 'intervention_burned_area_km2': 0.5, 'burned_area_avoided_km2': 0.35000000000000003, 'burned_area_avoided_pct': 41.1764705882353, 'containment_progress_pct': 0.0, 'water_utilization_pct': 85.71428571428571, 'retardant_utilization_pct': 100.0, 'line_utilization_pct': 53.57142857142857, 'resource_exhausted': True} 1
('-m', 'scripts.p6_verify')
40 schema definitions and 53 payloads passed
firefighting_intervention 72 matching deltas, arrivals, totals and timestamps
model_ar35846_2019 72 matching deltas, arrivals, totals and timestamps
Frozen archive verified 33 files
('-m', 'pytest')
..........................................                               [100%]
42 passed in 16.43s
('-m', 'scripts.p6_demo')
Running model_ar35846_2019
Running active_slow_fire
Running rapid_propagation
Running firefighting_intervention
Offline workflows passed 4 663.1
Matched outcome model_ar35846_2019
Matched outcome active_slow_fire
Matched outcome rapid_propagation
Matched outcome firefighting_intervention
Verified standalone kit
```

**Reproduction from the full source tree.** Use the same Python environment and working directory as the handover. For a non-destructive check use scripts.p6_verify, pytest and a fresh demo output folder. The following commands are for maintainers in a separate copy. Regeneration can change timestamps, session IDs, timings and file digests. The input conversion step requires the original unlocked 2019 sample. It is unnecessary in the portable kit.

```powershell
& $py -m scripts.p6_inputs
& $py -m scripts.p6_contracts
& $py -m scripts.p6_demo --output new-demo
& $py -m scripts.p6_verify
& $py -m pytest -v -o "addopts="
& $py -m scripts.p6_preview
& $py -m scripts.p6_package
& $py -m scripts.p6_report
```

The versioned examples are the recorded benchmark input to verification and reporting. The fresh new-demo directory allows a separate replay. The package builder requires all included files to be tracked and emits its own release record. Re-run reporting after package verification only with the matching evidence logs.
