# PREVENT State Isolation Verification — Phase 10.8.2

**Implementation:** `frontend/src/PreventRegion.jsx`

## 1. Per-Mode Isolated State Architecture

Each PREVENT mode stores an independent state object inside `modeStates = { current, historical }`, initialized via `makeInitialModeState(mode)`:

- `bbox`, `bboxDraft`, `geomInfo`, `cacheInfo`, `validationError`
- `layerKey`, `horizonHours`, `analysisDate`, `offlineOnly`
- `busy`, `stage`, `error`
- `result`, `layers`, `staleNotice`, `selectedCell`

Switching between `Current conditions` and `Historical replay` only toggles the active `mode` selector and refits the Leaflet map with `{ animate: false }` (preventing transition races on unmount/switch).

## 2. Asynchronous Race Guards

- **`reqGenRef = useRef({ current: 0, historical: 0 })`:** every analysis request increments only its target mode's token. Polling loops and result fetches discard stale responses if `reqGenRef.current[targetMode] !== gen`.
- **`valGenRef = useRef({ current: 0, historical: 0 })`:** BBOX validation responses are scoped to `targetMode` and discarded if superseded.
- **`modeRef` & `statesRef`:** async handlers always read and write `targetMode` captured at dispatch time — an in-flight `Current conditions` request cannot overwrite `Historical replay` metrics, overlays, or timestamps (and vice versa).
- **External launch safety:** Mission Control's `Start current assessment` and `Launch Kelly Fire replay` set `requestedMode`, which `PreventRegion` consumes once and clears via `onModeConsumed()`.

## 3. E2E Isolation Check Result

Verified in `frontend/test/e2e_phase10_8_2_workspace.mjs` (`prevent_mode_isolation`):

1. Ran `Current conditions` (Mudumalai) → returned `24.74 High` (`+24h` available).
2. Switched to `Historical replay` → heading immediately switched to `Kelly Fire · 2023-08-14`; KPI showed `—` (did **not** inherit Mudumalai's FWI).
3. Ran `Historical replay` → returned `57.82 Extreme`.
4. Switched back to `Current conditions` → heading restored `Mudumalai`; KPI preserved Mudumalai's result and did **not** contain `57.82`.
5. Document title updates dynamically: `FIRELINE — Risk analysis (PREVENT) · Current conditions` vs `· Historical replay`.

**Verdict:** **PASS** — Zero BBOX, date, overlay, or FWI bleed across mode switches.
