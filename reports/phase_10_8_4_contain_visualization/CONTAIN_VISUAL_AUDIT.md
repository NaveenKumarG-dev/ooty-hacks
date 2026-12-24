# CONTAIN Visual Audit (Before vs After) — Phase 10.8.4

## 1. Visual Defects Identified in Before Captures

Inspected `screenshots/before/` (`1920×1080`, `1440×900`, `1366×768`):

1. **Oversized Wind Arrows (`01_wind_split_1920x1080.png`):** Under `21 m/s` synthetic wind, 16 long cyan arrows dominated both maps and obscured terrain and perimeter context.
2. **Intervention & Trajectory Pile-Up (`01_wind_split`, `04_wind_diff`, `06_kelly_T0`):** Rendering all 34 historical intervention icons + all travelled paths + all planned routes + geometric agent markers created an unreadable rainbow cluster over the active front.
3. **Childish Primitive Agent Markers:** Triangles, hexagons, diamonds, circles, and squares were indistinguishable from intervention dots at operational zoom levels.
4. **Weak Fire-State Contrast:** Flat vermilion/rust overlays lacked crisp active-fire outer boundaries, making subtle differences between uncontrolled and controlled runs hard to scan quickly.
5. **Cluttered 3-Row Configuration Header (`03_wind_split_1366x768.png`):** Duplicate metadata pills (`aniso · rolling · standard · 12h`), competing importers (`Kelly Fire`, `Historical incident`, `Synthetic controls…`), and awkward wrapping at `1366×768`.
6. **Congested Side Panel:** Eight equal-weight mini KPI cards + two squeezed charts + optimizer runtime crowded above the fold.

## 2. Verified Improvements in After Captures

Inspected `screenshots/after/` across `1920×1080`, `1440×900`, and `1366×768`:

- **Clean Wind Pill + Optional Clamped Arrows:** Default displays `Wind · 21.0 m/s · Toward E` (`Wind · 2.8 m/s · Toward SE` on Kelly); clicking toggles **8 sparse arrows clamped ≤ 30 px** preserving true-north geodesic direction.
- **Crisp Semantic Fire Masks & Outlines:** Active fire `#FF482D` with bright rim, muted `#713F35` previously burned core, emerald `#28D9A0` hatched avoided area with `Unc. outline` / `Ctrl. outline` toggles.
- **Instant Resource Recognition (`08_kelly_T0_split_1920x1080.png`):** Hand crew, dozer, fire engine, helicopter, and air tanker are immediately distinguishable on dark circular badges both on map and in side-panel lists.
- **Structured 2-Row Header:** Single `Source` selector + relevant control on Row 1; aligned `Physics engine`, `Planning strategy`, `Resource preset`, `Duration`, `Advanced`, and `Run simulation` on Row 2.
- **High-Hierarchy Side Panel (`01`, `07`, `08`, `09`):** Hero `Simulated area avoided` and `New-growth reduction` communicate both strong (`+0.65 km²`, `86.7%`) and weak (`+0.04 km²`, `3.0%`, `Violations 1`) outcomes instantaneously.
