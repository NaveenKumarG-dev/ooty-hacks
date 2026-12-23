# FIRELINE — Presentation Speaker Notes (Slides 1–12)

Target pacing: ~30 seconds/slide (~6 minutes total if paired with short Q&A, or adjust to match 3/5/10-minute live demo slots).

---

### Slide 1 — FIRELINE
*"Hi everyone — we built FIRELINE, an autonomous wildfire simulation and containment intelligence platform for Ooty Hacks 2026, including Bonus Mission PS 01: THE BLACKOUT. Everything runs offline on a laptop CPU, and our release candidate is frozen and verified with zero unresolved blockers."*

### Slide 2 — Problem & Motivation
*"Real wildfire response breaks down at the seams. Fire-weather maps, satellite hot-spot viewers, spread simulators, and crew dispatch live in separate tools. Even worse, during an active fire, smoke, delayed feeds, and failing sensors leave responders working with incomplete and conflicting data. We designed FIRELINE to close that entire loop honestly."*

### Slide 3 — Solution & Complete Workflow
*"FIRELINE connects four modules end-to-end: PREVENT scores fire weather, REACT detects active fire from real Sentinel-2 imagery and projects spread, CONTAIN evaluates autonomous multi-agent suppression on matched counterfactuals, and BLACKOUT reconstructs state and plans under sensor loss. Behind the UI are 330 passing Python regression tests, 5 Playwright E2E suites, and 159 verified manifest entries."*

### Slide 4 — Data Sources & Scientific Foundations
*"Every layer in FIRELINE comes from real audited data: 1,184 PyroStack incidents, 616 audited BurnMD shapefiles, live-streamed Element84 Sentinel-2 L2A COGs, Copernicus DEM, WorldCover, Open-Meteo weather, and the official BLACKOUT packet stream. We keep train, dev validation, independent 2014 D20, blind BLACKOUT, and the locked 2024 PyroStack holdout strictly separated."*

### Slide 5 — PREVENT
*"Starting in PREVENT on Mudumalai, we compute CFFDRS fire-weather indices and EFFIS absolute severity thresholds. Two intentional honesty choices stand out: first, we draw the coarse ~9–25 km native weather cells instead of smoothing them away; second, we leave ignition probability explicitly null — because in fire-only archives like PyroStack, a trivial crop-distance negative control gets 0.926 AUC."*

### Slide 6 — REACT Stage 1: Satellite Detection
*"Moving to REACT Stage 1 on Kelly Fire, 2023-08-15: we run genuine live CPU inference with SegFormerWildfire v1.1 — 3.72 million parameters, SHA-256 pinned — over authentic zero-baseline Sentinel-2 bands. It detects 34 active 20 m pixels, or 1.36 ha, with zero mask dilation. Equally important, when we feed it the cloud-obscured 2023-08-18 scene, it rejects it cleanly rather than hallucinating fire. For full transparency, this detector was trained by our author on August 2020 global scenes before the repo started, and we disclose that openly."*

### Slide 7 — REACT Stage 2: Hybrid Spread Forecasting
*"From that 20 m mask we form a conservative 100 m seed and check geographic compatibility. Because Kelly Fire lies in validated US FBFM40 terrain, our gate unlocks our frozen hybrid model: a 24-param logistic growth gate plus a 69.6k-param residual U-Net guided by three physics engines. Over 48 simulated hours it projects 0.07 to 4.62 km². Outside CONUS, we block the hybrid model instead of guessing over provisional fuels."*

### Slide 8 — CONTAIN: Multi-Agent Optimization
*"To bridge forecasting to response, REACT issues a ground-truth-free handover (`ho-*` or `sho-*`) into CONTAIN. Five canonical firefighting resource types obey strict slope limits, capacities, doses, cooldowns, and a full lifecycle FSM. Rolling-horizon optimization routes them across terrain without silent repositioning."*

### Slide 9 — Matched Containment Results
*"Here is the crucial scientific distinction: this is a matched 12-hour physics-based counterfactual from the exact T0 satellite seed, separate from the 48-hour hybrid forecast. Both uncontrolled and controlled branches share identical physics, weather persistence, and seed. Our standard fleet cuts simulated new growth by 56.5% — 0.30 down to 0.17 km² — with 18 clean interventions and zero violations. And we explicitly retain our strict warning: it is NOT declared contained, and simulated savings never prove real-world effectiveness."*

### Slide 10 — BLACKOUT
*"For Bonus Mission PS 01 — THE BLACKOUT — packets arrive late, drop out, and conflict. Our causal filter admits only `available_step <= cutoff_step` — verified to `1e-12` under perturbation tests. `F_full_uncertainty` fuses sensor reliability, delayed-packet replay, and robust vector wind into paired stochastic forecasts for the official +30 and +60 minute targets, distinct from our 120-minute strategic planner. The official U1–U6 fleet runs with zero replenishment, our 40,960-row submission CSV is intact, and blind views never display fake accuracy."*

### Slide 11 — Evaluation & Scientific Credibility
*"We never mix unrelated metrics. On strict independent 2014 D20 wildfires — zero retraining, 20.49 km spatial gap — our gated hybrid beats anisotropic physics by +0.166 Pixel AP and −0.049 Brier. On single-fire CAL01 LOCO, `F_full_uncertainty` reaches 0.9199 ROC-AUC and beats every ablation. And on the engineering side, offline rehearsal blocked 114 external requests with zero page errors."*

### Slide 12 — Limitations & Future Scope
*"To wrap up honestly: FIRELINE is a research prototype, not operational command software. Key gaps include constant t0 weather persistence, active-fire vs. burned-scar differences, L2A bright-surface false positives, missing road vectors, and regional Indian calibration data. Next steps are multi-sensor fusion, dynamic NWP wind forcing, real road routing, and persistent PostGIS storage. We'd love to take your questions — or jump straight into the live demo."*
