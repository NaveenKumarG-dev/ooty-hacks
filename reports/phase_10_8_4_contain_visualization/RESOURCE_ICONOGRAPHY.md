# Professional Resource Iconography — Phase 10.8.4

**Implementation:** `RESOURCE_META`, `ICON_PATHS`, `renderAgentBadgeSvg`, and `<ResourceIcon />` in `frontend/src/containVisuals.jsx`.

## 1. Five Canonical Resource Badges

Consistent `24×24` vector silhouettes rendered on high-contrast dark circular badges (`#09111cee`) with type-specific rim accents, zero emoji or cartoons, and zero external icon asset licensing issues:

| Resource Type | Accent | Vector Silhouette | Orientation |
|---|---|---|---|
| **Hand crew** (`hand_crew`) | `#28D9A0` | Firefighter helmet/shoulders + Pulaski tool | Fixed upright |
| **Dozer** (`dozer`) | `#F5B041` | Tracked crawler + cab + curved front blade | Fixed upright |
| **Fire engine** (`engine`) | `#3995FF` | Pumper/tanker truck body, cab, beacon, wheels | Fixed upright |
| **Helicopter** (`helicopter`) | `#C084FC` | Main rotor, fuselage, tail boom, skids | Fixed upright |
| **Air tanker** (`air_tanker`) | `#FF7B9C` | Top-down fixed-wing aircraft | Rotates to heading along planned route |

## 2. States & Selection

- **Default size:** `26 px`; **Selected:** `32 px` with white outer ring + floating monospace ID badge (`.ct-agent-id-tag`).
- **Invalid pre-run deployment:** Dashed `#FF482D` warning ring + red rim.
- **Depleted / out-of-service:** Dimmed opacity (`0.72` exhausted, `0.48` + grayscale out of service).
- **Consistency:** Exact same `<ResourceIcon />` renders on the map, in the **Resources** unit list, in the **Agents** list, and in the selected-agent telemetry card.
