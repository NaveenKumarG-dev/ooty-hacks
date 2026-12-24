# CONTAIN Interactive Resource Configuration

**Milestone 10.4.3**

## 1. Canonical Five Direct-Suppression Agent Types

Values match `fireline.contain.units.SPECS` verbatim (zero capacity inflation). Core CONTAIN fleets are strictly separate from BLACKOUT's fixed official U1–U6 mission constraints.

| Type | Action | Speed (cells / 10 min) | Equiv. Speed | Capacity | Dose / Task | Work (ticks) | Cooldown (ticks) | Refill (ticks) | Slope Limit | Strength |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `hand_crew` | `control_line` | 2.0 | 1.2 km/h | 6 cells | 1 cell | 3 | 1 | 2 | 42.0° | 1.0 (barrier) |
| `dozer` | `control_line` | 3.0 | 1.8 km/h | 10 cells | 1 cell | 2 | 1 | 2 | 25.0° | 1.0 (barrier) |
| `engine` | `water` | 4.0 | 2.4 km/h | 3,000 L | 1,000 L | 1 | 1 | 2 | 20.0° | +65% moisture |
| `helicopter` | `water` | 12.0 | 7.2 km/h | 1,600 L | 800 L | 1 | 2 | 2 | 90.0° (aerial) | +52% moisture |
| `air_tanker` | `retardant` | 20.0 | 12.0 km/h | 4,000 L | 2,000 L | 1 | 3 | 2 | 90.0° (aerial) | 0.91 damping |

> All figures are offline research simulation assumptions (`NWCG` labels are reference classes only, not validated operational specifications).

## 2. Resource Presets

| Preset | Hand Crew | Dozer | Engine | Helicopter | Air Tanker | Depot Line (cells) | Depot Water (L) | Depot Retardant (L) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `no_intervention` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `limited` | 1 | 0 | 1 | 0 | 0 | 4 | 2,000 | 0 |
| `standard` | 1 | 1 | 1 | 1 | 1 | 12 | 8,000 | 4,000 |
| `expanded` | 2 | 2 | 2 | 2 | 1 | 24 | 16,000 | 8,000 |
| `custom` | User | User | User | User | User | User | User | User |

## 3. Validation Rules (No Silent Repositioning)

`validate_fleet_on_terrain()` checks every unit against:
- Unique IDs and valid `Spec` bounds (`capacity >= dose`, positive speed/strength, `control_line dose == 1`, `retardant strength <= 1`).
- `64×64` grid boundaries.
- Valid-cell mask (`terrain.valid`).
- No overlap with `initial_fire_mask`.
- Ground units excluded from water cells, blocked cells, non-finite slopes, slopes exceeding `slope_limit`, and non-road cells when `roads_only=True`.
- Invalid manual placements stay at their requested coordinates, display inline red error diagnostics, and block run execution with HTTP `422`.
- Explicit opt-in `Auto-place` deterministically selects valid flank cells and marks every placed unit `auto_placed: true`.
