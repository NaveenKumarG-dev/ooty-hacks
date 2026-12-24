# CONTAIN Map Colour, Crisp Rendering, Playback Labels & Agent Trajectory Refinement

**Branch:** `feat/phase-10.8.4-contain-visualization-polish` (builds on `aff9f6f`)  
**Verdict:** **GO** — Presentation-only refinement; zero backend/scientific changes, `EQUIVALENCE_MISMATCHES: 0`, `8/8` protected SHA-256 matches.

## 1. Changes Implemented

1. **Neutral Ash-Grey Burned Palette (`frontend/src/containVisuals.jsx`):**
   - Previously burned `#717780` with `#A1A1AA` boundary; active fire `#FF482D`; fireline `#31C9EA`; water `#3995FF`; retardant `#C084FC`; avoided `#28D9A0`; controlled-only worse `#DB2777`.
   - Both-affected cells in Difference mode use ash-grey `#717780` with `#A1A1AA` edge.
2. **Blur Root Cause Fixed (`frontend/src/ContainMaps.jsx`, `containVisuals.jsx`, `style.css`):**
   - **Root cause:** `ContainMaps.jsx` applied `className: "rf-crisp-img"` which did not exist in `style.css` (only `.rf-crisp-overlay` defined `image-rendering: pixelated;`), causing bilinear browser blurring of the 64×64 categorical PNG overlays.
   - **Fix:** Switched all `L.imageOverlay` calls to `rf-crisp-overlay`, added `.rf-crisp-img` fallback rule, and set `ctx.imageSmoothingEnabled = false` on offscreen canvases. True 100 m cell edges verified via `getComputedStyle(...).imageRendering === "pixelated"`.
3. **Fireline & Legend Tooltips (`ContainMaps.jsx`, `containVisuals.jsx`):**
   - Retained exact cell-based fireline masks with bright cyan boundary edges (never inventing connecting lines between unrelated cells).
   - Added concise `title` tooltips on every legend item covering active/burned/fireline/water/retardant/avoided/worse/both-affected semantics (noting water/retardant are cumulative footprints whose effect decays).
4. **Frame-Dependent KPI Labels (`ContainWorkspace.jsx`):**
   - Intermediate frames (`currentStep < maxStep`) display **`Net area avoided at this frame`**, **`New-growth reduction at this frame`**, **`Uncontrolled affected area`**, **`Controlled affected area`**, elapsed time (`+7.2h · Step 43/72`), and cumulative-to-frame resource/intervention labels (`≤ +7.2h`).
   - Final frame (`72/72`) displays `Simulated area avoided`, `New-growth reduction`, `Uncontrolled final`, `Controlled final`, and `Violations (run)`.
5. **Frame-Synced Individual Agent Trajectories (`ContainMaps.jsx`, `containVisuals.jsx`):**
   - Exact icon & path colors: Hand crew `#34D399`, Dozer `#FBBF24`, Fire engine `#60A5FA`, Helicopter `#A78BFA`, Air tanker `#F472B6`.
   - Solid `2 px` travelled trajectory (with subtle dark halo) built **strictly from `timelineAgents[0..currentStep]`** — zero future path leaked when scrubbing backward, zero JSON API calls during playback.
   - Dashed planned route + small destination target marker, all rendered below agent icons (`ctPathPane < ctAgentPane`).
   - Compact **`Agent paths`** control (`Off` | `Selected` | `All`, default **`Selected`**) + independent **Layers** toggles (`Travelled paths (solid)`, `Planned routes (dashed)`, `Assignment targets`).
   - Clicking an empty map area deselects the active agent.

## 2. Verified Kelly Fire `T0` Values

| Frame | Elapsed | Uncontrolled | Controlled | Net Avoided | Growth Red. | Interventions | Violations |
|---|---|---|---|---|---|---|---|
| Step `43/72` | `+7.2h` | `0.18 km²` | `0.09 km²` | `+0.09 km²` (`9 ha`) | `81.8%` | `12 / 18` (`≤+7.2h`) | `0` (run) |
| Step `72/72` | `+12.0h` | `0.30 km²` | `0.17 km²` | `+0.13 km²` (`13 ha`) | `56.5%` | `18 / 18` (run) | `0` (run) |

## 3. Verification Summary

- **`vite build`:** Pass (`5.16s`, `0` errors)
- **Playwright E2E:** `e2e_phase10_8_5_contain_polish`, `e2e_phase10_8_4_contain`, `e2e_phase10_8_1_handover`, `e2e_phase10_8_2_workspace` — all passed (`0` page/console/API errors, `0` JSON calls during playback/scrub).
- **Deterministic equivalence:** `EQUIVALENCE_MISMATCHES: 0`
- **Protected SHA-256:** `8 / 8` exact matches
- **Screenshots:** `reports/phase_10_8_5_contain_color_paths/screenshots/` (7 captures covering Kelly `T0` step 72/43, selected agent, difference, avoided, topo, and synthetic high-wind all-paths).
