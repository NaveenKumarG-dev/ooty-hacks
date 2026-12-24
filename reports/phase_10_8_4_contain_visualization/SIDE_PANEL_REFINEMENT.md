# Side-Panel & Header Refinement — Phase 10.8.4

## 1. Structured 2-Row Header (`ct-header-v2`)

- **Row 1 — Scenario Source:** Single segmented selector (`REACT handover` | `Historical incident` | `Synthetic scenario`) displaying **only** the control relevant to the chosen source, plus one concise metadata chip (e.g., `Observed T0 proxy · 2023-08-15 19:13 UTC · 0.07 km² (7 cells)` or `Synthetic research scenario · 0.01 km²`).
- **Row 2 — Simulation Configuration:** Aligned labeled controls for `Physics engine` (`Anisotropic CA`, `Grouped Rothermel`), `Planning strategy` (`Rolling-horizon MILP`, ...), `Resource preset` (`Limited`, `Standard`, `Expanded`, `None`, `Custom`), `Duration` (`6–24 h`), compact `Advanced` settings drawer (interval, preview, margin, candidates, budget, seed), and right-aligned prominent **`Run simulation`** action.
- **Page Heading (`main.jsx`):** `Containment planning` / `Compare autonomous firefighting strategies against an uncontrolled baseline.`

## 2. Side-Panel Information Hierarchy

- **Overview tab:**
  - Two dominant hero KPIs: **Simulated area avoided** (`km²` + `ha`) and **New-growth reduction** (`%`).
  - Two secondary KPIs: **Uncontrolled final** (`#FF482D`) and **Controlled final** (`#28D9A0`).
  - Compact status line: **Interventions** (`x / y`) and **Violations** (red if `> 0`).
  - **One** primary progression chart (`Uncontrolled` vs `Controlled`).
  - Compact resource summary (`Fireline`, `Water`, `Retardant`) + persistent strict-containment warning.
- **Effectiveness tab:** **Net simulated avoided area** chart moved here, plus Gross/Additional/Net (`km²` & `ha`), Total area reduction, Assignment changes, Refills/unreachable, Travel distance, Budget used, Optimizer runtime, and Conservation verification table.
- **Resources tab:** `<ResourceIcon />` badges on all unit cards, fleet presets, validation status, capacities, map click-to-deploy, and expandable depot reserves.
- **Agents tab:** `<ResourceIcon />` badges, clear selected-agent telemetry card (ID, type, status, cell, task, supplies, travel distance, cooldown, intervention count, tasks ok/aborted, warnings), click toggles selection and map path highlight.
- **Assignments tab:** Readable card list with status filter chips (`all`, `completed`, `aborted`, `expired`) and replanning cycles.
- **Feasibility tab:** Capacity ratio, perimeter/line capacity, constraint violations, reachability, boundary contact, strict containment status, and honest limitations.
