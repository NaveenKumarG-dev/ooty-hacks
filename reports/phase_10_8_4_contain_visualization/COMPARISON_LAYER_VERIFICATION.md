# Comparison Modes & Layer Verification — Phase 10.8.4

## 1. Comparison Modes

1. **Side-by-side (`split`):** Two synchronized Leaflet maps (`Uncontrolled baseline` and `Controlled simulation`) sharing identical zoom, center, EPSG:3857 projection, geographic extent, basemap, playback frame, and fire-state semantic colors.
2. **Difference (`diff`):** Cellwise comparison distinguishing both-affected (`#713F35`), uncontrolled-only avoided (`#28D9A0`), controlled-only worse (`#DB2777`, hatched, never hidden), and unaffected cells.
3. **Avoided area (`avoided`):** Prominent diagonal-hatched emerald fill (`#28D9A0`), exact-mask toggleable **`Unc. outline`** (dashed `#FF482D`) and **`Ctrl. outline`** (solid slate), plus bottom-left numeric strip showing **Gross avoided**, **Additional (ctrl-only)**, and **Net avoided** in both `km²` and `ha` derived directly from `frames_metrics[currentStep]`.

## 2. Verified Invariants (`e2e_phase10_8_4_contain.mjs`)

- Toggling wind arrows preserves `currentStep` (`ct-time-readout` identical before & after).
- Switching `Side-by-side` → `Difference` → `Avoided area` preserves `currentStep` (`ct-time-readout` identical).
- Scrubbing and playing `20 →` frames triggered **`0` JSON API calls** (`playback_zero_json_api: "passed"`).
- Avoided-area strip matched backend `comparison_summary` exactly (`0.65 km²` / `65 ha` on synthetic high-wind; `0.13 km²` / `13 ha` on Kelly T0).
- Negative/delayed outcomes remain prominently visible (`Kelly +12h`: `3.56 vs 3.52 km²`, `+0.04 km²`, `3.0%`, **`Violations 1`**).
