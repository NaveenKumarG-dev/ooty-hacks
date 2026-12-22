# Phase 8.3 Resource Capability Registry and Provenance

All resource parameters in FIRELINE remain **offline research simulation assumptions**. Zero legacy `SPECS` capacities, speeds, doses, or strengths were inflated to improve containment metrics. No generated plan represents validated live firefighting guidance.

## 1. Six-Category Capability Matrix (`fireline/contain/capabilities.py`)

| Kind | Category | Action / Pool | Direct Suppress? | Speed (cells/10m) [Bounds] | Payload [Bounds] | Dose | Work / Cool / Refill / Turnaround (ticks) | Endurance / Recovery (ticks) | Mob (ticks) | Slope Limit | Wind Limit (m/s) | Compatible Facilities | Strength [Bounds] |
|---|---|---|:---:|---|---|---|---|---|---:|---:|---:|---|---|
| `hand_crew` | ground | `control_line` / `control_line` | Yes | 2.0 [1.0–3.0] | 6 cells [4–8] | 1 cell | 3 / 1 / 2 / 0 | 24 / 3 | 1 | 42° | None | `staging` | 1.0 [0.7–1.0] |
| `dozer` | ground | `control_line` / `control_line` | Yes | 3.0 [2.0–4.0] | 10 cells [6–12] | 1 cell | 2 / 1 / 2 / 0 | 18 / 3 | 2 | 25° | None | `staging` | 1.0 [0.8–1.0] |
| `engine` | ground | `water` / `water` | Yes | 4.0 [2.5–5.5] | 3,000 L [1,890–3,800] | 1,000 L | 1 / 1 / 2 / 0 | 20 / 2 | 1 | 20° | None | `staging`, `water_source`, `tender` | 65.0 [35–95] |
| `water_tender` | support | `transfer_water` / `water` | **No** | 3.0 [2.0–4.0] | 12,000 L [7,500–15,000] | 2,000 L | 1 / 1 / 3 / 0 | 24 / 2 | 1 | 18° | None | `staging`, `water_source` | 0.0 [0–0] |
| `helicopter` | aerial | `water` / `water` | Yes | 12.0 [8.0–16.0] | 1,600 L [1,000–2,600] | 800 L | 1 / 2 / 2 / 2 | 18 / 3 | 1 | 90° | 22.0 | `helispot`, `water_source` | 52.0 [28–80] |
| `air_tanker` | aerial | `retardant` / `retardant` | Yes | 20.0 [14.0–26.0] | 4,000 L [3,000–6,000] | 2,000 L | 1 / 3 / 3 / 3 | 14 / 4 | 2 | 90° | 25.0 | `airtanker_base` **only** | 0.91 [0.60–0.95] |

## 2. Provenance & Agency Standards Distinction (R13)

- **NWCG Standards for Wildland Fire Resource Typing (PMS 200):** Official URL returned HTTP 403 during automated verification (consistent with Phase 8.2), so exact PMS 200 typing tables were **not** parsed or copied into code. Labels cite NWCG categories strictly as conceptual references.
- **USDA Forest Service Standards for Airtanker Operations (2024 summary):** Search summary verifies tank-volume tiers (`VLAT > 8,000 gal`, `Type 1/LAT 3,000–5,000 gal`, `Type 2 1,800–2,999 gal`, `Type 3 800–1,799 gal`). FIRELINE's legacy `air_tanker` payload (`4,000 L ≈ 1,057 gal`) is deliberately retained unmodified rather than inflated to LAT/VLAT scale.
- **Key Scientific Separation:** Nominal vehicle tank capacity ≠ empirically calibrated fireline extinguishing rate. Track D explicitly tests sensitivity over `[0.6×, 1.0×, 1.3×]` effectiveness multipliers.

## 3. Omitted Resource Type: Reconnaissance Drones

Reconnaissance drones were **deliberately omitted** (Section 8) because FIRELINE's current cellular automata state is fully observable inside the simulation loop; without a partial-observability sensor-uncertainty model whose state a drone reduces, adding a drone category would be cosmetic rather than functional.

## 4. Synthetic Logistics Infrastructure (`Facility`)

All facilities created by `build_synthetic_facilities()` carry `is_synthetic = True` and conserve the exact input depot totals across:
- `staging-1`: supports `hand_crew`, `dozer`, `engine`, `water_tender` (`control_line`, half of `water`), 2 parallel service bays.
- `water_source-1`: supports `engine`, `water_tender`, `helicopter` (remaining half of `water`), 1 parallel bay (FIFO `wait_queue`).
- `helispot-1`: helicopter staging point (`max_parallel_service = 1`), zero separate free water stock.
- `airtanker_base-1`: **exclusive** fixed-wing `air_tanker` retardant reload base (`retardant` pool), 1 parallel bay.

No real-world roads, bases, hydrants, or dip sites are fabricated or claimed.
