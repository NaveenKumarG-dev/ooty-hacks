# Map Visualization Redesign — Phase 10.8.4

**Files:** `frontend/src/containVisuals.jsx`, `frontend/src/ContainMaps.jsx`, `frontend/src/windVectors.jsx`

## 1. Wind Visualization Redesign

- **Default:** Compact map-mounted wind pill (`data-testid="ct-wind-pill"`) summarizes `speed` and `Toward <cardinal>` from `scenario.wind_vectors_geojson`. Spatially varying wind fields explicitly display `min–max (avg)` and `(varies)`.
- **Optional Layer (`showWind` = `false` by default):** Clicking the wind pill or toggling `Sparse wind arrows (t0)` in **Layers** renders sparse (`stride: 2` → 8 arrows), screen-pixel-clamped (`minLengthPx: 14`, `maxLengthPx: 30`) directional arrows in `ctWindPane` (`zIndex: 520`, beneath agent markers).
- **Backward Compatibility:** `renderWindVectors` preserves existing behavior for REACT historical/satellite (16 verified arrows unchanged). Visual length clamping never modifies underlying wind values.

## 2. Semantic Color System (Client-Side Exact RGBA Remap)

Zero backend PNG generators were altered. `getSemanticOverlayUrl(srcUrl, kind)` remaps exact backend RGBA tuples from `fireline/contain_interactive/geospatial.py` via an LRU-cached offscreen canvas (`max 220` frames):

| State | Backend RGB | Phase 10.8.4 Semantic Color | Visual Treatment |
|---|---|---|---|
| Active fire | `(255, 62, 36)` | `#FF482D` | Translucent fill + crisp 1-px bright mask-edge rim |
| Previously burned | `(158, 72, 42)` | `#713F35` | Muted translucent core + subtle ember rim |
| Avoided (unc-only) | `(46, 230, 182)` | `#28D9A0` | Emerald fill + diagonal hatch in Avoided-area mode + bright rim |
| Additional (ctrl-only) | `(255, 86, 102)` | `#DB2777` | Magenta-rose fill + subtle hatch (never hidden!) |
| Both affected (diff) | `(180, 96, 56)` | `#713F35` | Muted translucent fill |
| Constructed fireline | `(56, 232, 198)` | `#31C9EA` | Crisp cyan |
| Water treatment | `(72, 186, 255)` | `#3995FF` | Blue |
| Retardant treatment | `(232, 92, 184)` | `#C084FC` | Violet |

All outlines are computed directly on actual mask cell edges — zero smoothing, dilation, or exaggeration. Uncontrolled and controlled maps share identical fire-state colors (controlled never uses green to represent burning cells).

## 3. Clean Default Layer Profile

- **ON by default:** Fire state, current agent positions, constructed fireline pixels (overlay mask), active-step intervention markers, 64×64 domain border.
- **OFF by default (accessible in Layers popover):** Sparse wind arrows, planned routes & targets, travelled trajectories, full historical intervention markers.
- **Selection focus:** Selecting any agent highlights its travelled path and planned route even when global toggles are off.
