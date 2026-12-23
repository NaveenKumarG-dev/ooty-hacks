# BLACKOUT UI Refinement Verification

**Phase 10.5 · Milestone 4**

## 1. Visual & Semantic Refinements

- **Profile & constraint badges:** Prominent header pills show `mission_calibrated_blackout`, `phase1_F_full_uncertainty`, scenario type (`Calibration (dev)` vs `Blind (hidden labels)`), and `fixed_official_U1_U6_no_replenishment`.
- **Causal checkpoint playback:** Added `Restart`, `Previous`, `Play/Pause`, and `Next` controls stepping strictly across real checkpoints `[18, 30, 42, 54, 66]`.
- **Map overlays & directional wind arrows:**
  - Retained `Inferred affected`, `Inferred burning`, `New spread +30m`, `New spread +60m`, `Uncertainty (std)`, `Observed hits`, `Conflicts`.
  - Added `Entropy (bits)` (`entropy_new6`) and `Unobserved / stale` (`time_since_last_obs_steps` — visually distinguishes fresh green, stale amber, and never-observed slate without implying unobserved cells are safe).
  - Added `16` directional cyan wind arrows (`+u` East = `+x`, `+v` North = `-y`) with `<WindArrowLegendIcon />` in the legend and `Hide wind / Show wind` toggle.
- **Coordinate orientation:** Confirmed `row 0 = SOUTH` (`dy = 63 - row`), compass `N · row 0 = S`, `C0000` at bottom-left (`U1`), `C0063` at bottom-right (`U2`), `C4032` at top-left (`U3`), `C4095` at top-right (`U4`). Zero vertical inversion. Local Cartesian grid is never mislabeled as geographic coordinates.
- **Route fix:** Dashed cyan route lines now originate at `baseUnits` start cells (`U1–U6`) instead of collapsing onto `unit_states_after`.
- **Side panels & tables:** Honest `Evaluation status` card (`CAL01` benchmark vs `BLIND01/02` hidden-label notice), compact `Sensor reliability & packet quality` table, `Official fleet U1–U6 (0 replenishment)` table with `Feasible / Late` diagnostics, and `Release profile registry` table.
- **CSS isolation:** Added `isolation: isolate; z-index: 1` on `.bo-map-card` and tightened `.bo-tables-row` cell padding so `Feasible / Late` displays without clipping.
