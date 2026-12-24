# REACT → CONTAIN Handover Root-Cause Analysis (Phase 10.8.1)

**Branch:** `feat/phase-10.8.1-contain-handover-audit` (from `a4a214d`)  
**Incident Observed:** User viewed Kelly Fire `+12h` on REACT playback (`2.24 km²`), saw the `T0 observed` handover radio selected, clicked `Open in CONTAIN`, and saw `Simulated REACT forecast state (+12h, NOT observed)`, `2.24 km²`, `3.56 vs 3.52 km²`, `+0.04 km²`, `3.0%`, `11/11`, `Violations: 1`, with `t0: 2023-08-15 19:13 UTC`.

---

## 1. End-to-End Trace & Evidence

```text
REACT Frontend (SatelliteReact.jsx)
  → POST /api/v1/react/satellite/forecasts/{fid}/contain-handover { frame_index }
  → SatelliteReactService.create_contain_handover(fid, owner, frame_index=...)
  → In-memory dict self._handovers["sho-..."] = SatelliteContainHandoverContext
  → sessionStorage["fireline_react_handover"] = JSON(handover metadata)
  → Navigate to #contain (ContainWorkspace.jsx)
  → POST /api/v1/contain/interactive/scenarios/import-handover { handover_id }
  → load_from_satellite_handover() → InteractiveScenario (fresh scenario_ref "cs-...")
  → POST /api/v1/contain/interactive/runs → InteractiveContainService._execute_run()
  → Fresh WildfireSimEnv (uncontrolled + controlled branches, ZERO result caching)
```

### Confirmed Defects Found During Audit

| # | Defect | Exact Source Reference | Root Cause & Impact |
|---|---|---|---|
| **1** | **Playback-coupled handover in pre-Phase-10.8 code & Historical REACT** | `frontend/src/ReactForecast.jsx` (prior `L718`: `{ frame_index: frameIndex }`); `frontend/src/SatelliteReact.jsx` prior to `0bb1ac7` (`{ frame_index: frameIndex }`) | Prior to Phase 10.8, **both** Historical and Satellite REACT silently sent the playback cursor `frameIndex` as the CONTAIN handover checkpoint. In Phase 10.8 (`0bb1ac7`), Satellite REACT added a `hoFrameMode` radio (`"t0"` \| `"selected"`), which still depended on `frameIndex` when `"selected"` was chosen, and **Historical REACT remained coupled**. |
| **2** | **Misleading timestamp on delayed handovers in CONTAIN** | `fireline/contain_interactive/scenario_loader.py` (`L265`, `L346` prior to fix) | Mapped `origin_timestamp_utc = meta.get("forecast_origin_utc")` instead of `meta.get("selected_frame_timestamp_utc")`. So a `+12h` handover (`2.24 km²`) displayed **`t0: 2023-08-15 19:13 UTC`** instead of its true effective start **`2023-08-16 07:13 UTC`**. |
| **3** | **Opaque initial state in CONTAIN header** | `frontend/src/ContainWorkspace.jsx` (`L617` prior to fix) | Displayed only the observation timestamp (`t0:`) without showing `obs:` vs `start (+12h):`, `init: X km² (N cells)`, or active `engine · strategy · preset · horizon`. |
| **4** | **Stale server / tab state risk** | `sessionStorage["fireline_react_handover"]` + prior stale `uvicorn` PID `6364` | Whenever an existing browser tab or backend process predates a frontend edit, old `frame_index` handovers persist in `sessionStorage` and re-import automatically upon visiting `#contain`. |

### What Was **NOT** the Cause
- **NOT backend simulation caching:** `InteractiveContainService` has **zero** simulation-result cache. Every `POST /api/v1/contain/interactive/runs` executes both `WildfireSimEnv` branches fresh from scratch.
- **NOT backend ignoring `frame_index`:** `SatelliteReactService.create_contain_handover(fid, owner, frame_index=...)` strictly slices `rec["frame_masks"][frame_index]` (`frame 0 = 7 cells / 0.07 km²`, `frame 1 = 224 cells / 2.24 km²`, `frame 2 = 286 cells / 2.86 km²`).
- **NOT stale handover ID collision:** Every call mints a unique UUID `sho-<16 hex>` and fresh `cs-<16 hex>`.

---

## 2. Minimal Fixes Applied (Phase 10.8.1)

1. **`frontend/src/SatelliteReact.jsx` & `frontend/src/ReactForecast.jsx`:** Replaced playback-coupled logic with an **explicit independent `handoverFrameIndex` state** (default **`0` = T0 observed**), bound to a dedicated `<select data-testid="sr-handover-checkpoint">` dropdown listing exact area and cell count for every frame (e.g., `T0 observed — early intervention (0.07 km², 7 cells)` vs `+12h simulated — delayed (2.24 km², 224 cells)`). Scrubbing the playback timeline never alters the selected initialization checkpoint.
2. **`fireline/contain_interactive/scenario_loader.py`:** Added `observation_timestamp_utc` and `effective_start_timestamp_utc` fields to `InteractiveScenario.public_summary()`, mapping `origin_timestamp_utc` to `selected_frame_timestamp_utc` (`2023-08-16T07:13:02.783000Z` for `+12h`, `2023-08-15T19:13:02.783000Z` for `T0`).
3. **`frontend/src/ContainWorkspace.jsx`:** Header now explicitly renders `start (+12h): 2023-08-16 07:13 UTC`, `obs: 2023-08-15 19:13 UTC`, `init: 2.24 km² (224 cells)` (or `0.07 km² (7 cells)` for T0), and `engine · strategy · preset · horizon`.

---

## 3. Direct Answer: Why Did the Delayed Run Show `3.0%` Effectiveness?

The low effectiveness (**`+0.04 km²`, `3.0%`, `11/11` interventions, `1` violation**) was **NOT** caused by backend caching, stale simulation predictions, or physics engine bugs. It is the **exact deterministic consequence of delayed initialization (`+12h`, `2.24 km²` / `224` cells vs `0.07 km²` / `7` cells — 32× larger initial perimeter)** combined with **severe resource scarcity (`capacity_ratio = 0.43` vs `1.60`)** and **`1` fire-contact unit loss**, compounded by the large gap between REACT's learned `logistic+guided_net` `+12h` forecast (`2.24 km²`) and the physical `aniso` engine's `+12h` forecast (`0.30 km²`).
