# FIRELINE — Architecture Diagrams Index (Phase 10.7)

All diagrams are editable Mermaid (`.mmd`) source files representing the exact verified implementation on branch `release/phase-10.6.3-final-verification` (commit `23bf740`). No fictitious services, models, or data sources are included.

| # | File | Description |
|---:|---|---|
| 1 | [`01_overall_fireline_architecture.mmd`](01_overall_fireline_architecture.mmd) | End-to-end FIRELINE system architecture across data sources, Python core, FastAPI, and React/Vite. |
| 2 | [`02_prevent_workflow.mmd`](02_prevent_workflow.mmd) | PREVENT geospatial BBOX validation, CFFDRS/FWI v3 calculation, EFFIS/GWIS thresholds, and honest `ignition_probability = null`. |
| 3 | [`03_satellite_acquisition_detection_pipeline.mmd`](03_satellite_acquisition_detection_pipeline.mmd) | Element84 STAC Sentinel-2 L2A acquisition, `rad=zbo1` zero-baseline fix, SCL cloud gating, SegFormerWildfire v1.1 inference, and RGB comparison. |
| 4 | [`04_hybrid_spread_forecasting.mmd`](04_hybrid_spread_forecasting.mmd) | 20 m → 100 m seed aggregation, compatibility gate, 3 physics engines, `logistic+guided_net` residual hybrid, and monotonic fusion. |
| 5 | [`05_react_to_contain_handover.mmd`](05_react_to_contain_handover.mmd) | Sequence diagram of `ho-*` and `sho-*` ground-truth-free handover transfer into `contain_interactive`. |
| 6 | [`06_multi_agent_containment_optimization.mmd`](06_multi_agent_containment_optimization.mmd) | 5 canonical agent types, strict terrain validation, navigation, rolling-horizon planning, FSM, interventions, and constraints. |
| 7 | [`07_matched_controlled_vs_uncontrolled.mmd`](07_matched_controlled_vs_uncontrolled.mmd) | Matched uncontrolled vs controlled branch evaluation with identical physics, weather, seed, and strict 3-tick containment status. |
| 8 | [`08_blackout_partial_observability.mmd`](08_blackout_partial_observability.mmd) | Causal packet store, QC, empirical sensor reliability, Bayesian `F_full_uncertainty` assimilation, `M=256` forecast, and `U1–U6` planning. |
| 9 | [`09_frontend_backend_communication.mmd`](09_frontend_backend_communication.mmd) | Chrome React/Vite client, FastAPI core and mounted routers, WebSocket, background jobs, model loader, and local disk caches. |
| 10 | [`10_data_provenance_causal_flow.mmd`](10_data_provenance_causal_flow.mmd) | Train/val/independent/blind/locked-2024 data separation and runtime causal leakage guards. |

*(All 10 diagrams are also embedded inline in [`../FINAL_SYSTEM_ARCHITECTURE.md`](../FINAL_SYSTEM_ARCHITECTURE.md).)*
