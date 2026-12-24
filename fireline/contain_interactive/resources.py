"""Canonical 5-type firefighting resource metadata, presets, validation, and placement.

All default specs come verbatim from `fireline.contain.units.SPECS` (zero capacity inflation).
Completely separate from BLACKOUT's fixed official U1–U6 mission constraints.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from fireline.contain.capabilities import EXTENDED_PROFILES
from fireline.contain.navigation import Terrain
from fireline.contain.units import Agent, LINE, RET, SPECS, Spec, WATER

from .schemas import AgentKind, DepotReservesConfig, FleetConfig, PresetId, UnitConfig

AGENT_LABELS: dict[str, str] = {
    "hand_crew": "Hand Crew",
    "dozer": "Dozer",
    "engine": "Wildland Engine",
    "helicopter": "Helicopter",
    "air_tanker": "Air Tanker",
}

AGENT_COLORS: dict[str, str] = {
    "hand_crew": "#38e8c6",
    "dozer": "#f5b041",
    "engine": "#58a6ff",
    "helicopter": "#b78bff",
    "air_tanker": "#ff6bb5",
}

PRESET_COUNTS: dict[str, dict[str, int]] = {
    "no_intervention": {
        "hand_crew": 0, "dozer": 0, "engine": 0, "helicopter": 0, "air_tanker": 0,
    },
    "limited": {
        "hand_crew": 1, "dozer": 0, "engine": 1, "helicopter": 0, "air_tanker": 0,
    },
    "standard": {
        "hand_crew": 1, "dozer": 1, "engine": 1, "helicopter": 1, "air_tanker": 1,
    },
    "expanded": {
        "hand_crew": 2, "dozer": 2, "engine": 2, "helicopter": 2, "air_tanker": 1,
    },
}

PRESET_DEPOTS: dict[str, DepotReservesConfig] = {
    "no_intervention": DepotReservesConfig(control_line=0, water=0, retardant=0),
    "limited": DepotReservesConfig(control_line=4, water=2000, retardant=0),
    "standard": DepotReservesConfig(control_line=12, water=8000, retardant=4000),
    "expanded": DepotReservesConfig(control_line=24, water=16000, retardant=8000),
}

PRESET_DESCRIPTIONS: dict[str, str] = {
    "no_intervention": "Zero firefighting units (uncontrolled baseline only).",
    "limited": "Minimal initial response: 1 hand crew + 1 engine, constrained depot reserves.",
    "standard": "Canonical Phase 4 default fleet: 1 unit of each of the 5 agent types + standard depot reserves.",
    "expanded": "Reinforced simulated fleet: 9 total units (2× ground/heli, 1× air tanker) + doubled depot reserves.",
    "custom": "User-configured unit roster, deployment coordinates, parameters, and depot reserves.",
}


def build_agent_capability_catalog() -> list[dict[str, Any]]:
    """Expose canonical 5 direct-suppression types with exact scientific parameters & provenance."""
    out: list[dict[str, Any]] = []
    for kind, spec in SPECS.items():
        prof = EXTENDED_PROFILES[kind]
        out.append(
            {
                "kind": kind,
                "label": AGENT_LABELS[kind],
                "color": AGENT_COLORS[kind],
                "category": prof.category,
                "action": spec.action,
                "payload_unit": prof.payload_unit,
                "aerial": spec.aerial,
                "roads_only": spec.roads_only,
                "defaults": {
                    "speed": float(spec.speed),
                    "capacity": int(spec.capacity),
                    "dose": int(spec.dose),
                    "work": int(spec.work),
                    "cooldown": int(spec.cooldown),
                    "refill": int(spec.refill),
                    "slope_limit": float(spec.slope_limit),
                    "strength": float(spec.strength),
                    "roads_only": bool(spec.roads_only),
                },
                "editable_bounds": {
                    "speed": [0.5, 30.0],
                    "capacity": [int(spec.dose), 20000 if spec.action != LINE else 100],
                    "dose": [1, 1] if spec.action == LINE else [100, 10000],
                    "work": [1, 10],
                    "cooldown": [0, 10],
                    "refill": [1, 10],
                    "slope_limit": [0.0, 90.0],
                    "strength": [0.1, 1.0] if spec.action == RET else ([1.0, 1.0] if spec.action == LINE else [5.0, 150.0]),
                },
                "provenance": prof.provenance,
                "notes": prof.notes,
                "nwcg_reference_class": prof.nwcg_reference_class,
                "speed_kmh_equiv": round(float(spec.speed) * 0.6, 2),  # 1 cell=0.1km per 10min = 0.6 km/h
            }
        )
    return out


def resolve_spec(kind: str, overrides: Any | None = None) -> Spec:
    """Apply strictly validated optional overrides onto canonical `SPECS[kind]`."""
    base = SPECS[kind]
    if overrides is None:
        return base
    kwargs = dict(
        action=base.action,
        speed=base.speed if overrides.speed is None else float(overrides.speed),
        capacity=base.capacity if overrides.capacity is None else int(overrides.capacity),
        dose=base.dose if overrides.dose is None else int(overrides.dose),
        work=base.work if overrides.work is None else int(overrides.work),
        cooldown=base.cooldown if overrides.cooldown is None else int(overrides.cooldown),
        slope_limit=base.slope_limit if overrides.slope_limit is None else float(overrides.slope_limit),
        strength=base.strength if overrides.strength is None else float(overrides.strength),
        aerial=base.aerial,
        refill=base.refill if overrides.refill is None else int(overrides.refill),
        roads_only=base.roads_only if overrides.roads_only is None else bool(overrides.roads_only),
    )
    if kwargs["action"] == LINE:
        kwargs["dose"] = 1
        kwargs["strength"] = 1.0
    if kwargs["action"] == RET:
        kwargs["strength"] = min(1.0, kwargs["strength"])
    return Spec(**kwargs)


def auto_place_fleet(
    terrain: Terrain,
    initial_fire_mask: np.ndarray,
    *,
    preset: PresetId = "standard",
    counts: dict[str, int] | None = None,
    depot: DepotReservesConfig | None = None,
    preferred_anchor: tuple[int, int] | None = None,
) -> FleetConfig:
    """Deterministically place valid terrain-accessible units near the fire staging flank.

    Explicitly marks every placed unit with `auto_placed=True` so provenance is transparent.
    Never overwrites invalid manual placements silently; called only when creating defaults
    or when the user clicks "Auto-place valid fleet".
    """
    use_counts = dict(PRESET_COUNTS.get(preset, PRESET_COUNTS["standard"]))
    if counts:
        for k, v in counts.items():
            if k in SPECS:
                use_counts[k] = max(0, min(6, int(v)))
    use_depot = depot or PRESET_DEPOTS.get(preset, PRESET_DEPOTS["standard"])
    fire_bool = initial_fire_mask.astype(bool)

    rr, cc = np.indices((64, 64))
    if preferred_anchor is not None:
        anchor_r, anchor_c = preferred_anchor
    elif fire_bool.any():
        fr, fc = np.where(fire_bool)
        # Stage slightly southwest/west of fire centroid (offset ~5 cells outside burn)
        anchor_r = int(np.clip(round(float(fr.mean())) + 5, 4, 59))
        anchor_c = int(np.clip(round(float(fc.mean())) - 5, 4, 59))
    else:
        anchor_r, anchor_c = 36, 28

    units: list[UnitConfig] = []
    occupied: set[tuple[int, int]] = set()
    serial_offset = 0
    for kind in SPECS:
        n = int(use_counts.get(kind, 0))
        if n <= 0:
            continue
        spec = SPECS[kind]
        cost_grid = terrain.cost(spec, fire_bool)
        ok = np.isfinite(cost_grid)
        if not ok.any():
            continue
        dist2 = np.where(ok, (rr - anchor_r) ** 2 + (cc - (anchor_c - serial_offset)) ** 2, np.inf)
        # Prefer road cells slightly if available near anchor
        if not spec.aerial and terrain.roads.any():
            dist2 = np.where(terrain.roads & ok, dist2 - 2.0, dist2)
        order = np.argsort(dist2.ravel(), kind="stable")
        placed = 0
        for idx in order:
            if placed >= n:
                break
            r, c = divmod(int(idx), 64)
            if not np.isfinite(dist2[r, c]):
                break
            if (r, c) in occupied and len(order) > 1:
                continue
            occupied.add((r, c))
            placed += 1
            units.append(
                UnitConfig(
                    id=f"{kind}-{placed}",
                    kind=kind,  # type: ignore[arg-type]
                    row=r,
                    col=c,
                    auto_placed=True,
                )
            )
        serial_offset += 1

    resolved_preset: PresetId = preset if not counts else "custom"
    return FleetConfig(preset=resolved_preset, units=units, depot=use_depot)


def validate_fleet_on_terrain(
    fleet: FleetConfig,
    terrain: Terrain,
    initial_fire_mask: np.ndarray,
    *,
    geo: Any | None = None,
) -> dict[str, Any]:
    """Validate every unit's spec, bounds, terrain passability, and fire-overlap WITHOUT silently moving it."""
    fire_bool = initial_fire_mask.astype(bool)
    seen_ids: set[str] = set()
    unit_results: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    agents: list[Agent] = []

    counts_by_kind = {k: 0 for k in SPECS}
    onboard_totals = {LINE: 0, WATER: 0, RET: 0}

    for u in fleet.units:
        issues: list[str] = []
        if u.id in seen_ids:
            issues.append(f"Duplicate unit ID '{u.id}'.")
        seen_ids.add(u.id)

        try:
            spec = resolve_spec(u.kind, u.overrides)
        except Exception as exc:
            issues.append(f"Invalid unit specification: {exc}")
            spec = SPECS[u.kind]

        r, c = int(u.row), int(u.col)
        if not (0 <= r < 64 and 0 <= c < 64):
            issues.append(f"Position ({r}, {c}) is outside the 64×64 computation grid.")
        else:
            if not bool(terrain.valid[r, c]):
                issues.append(f"Cell ({r}, {c}) is outside the valid terrain domain.")
            if bool(fire_bool[r, c]):
                issues.append(f"Cell ({r}, {c}) overlaps the initial active fire / affected mask; deploy outside burn.")
            if not spec.aerial:
                if bool(terrain.water[r, c]):
                    issues.append(f"Ground unit '{u.kind}' cannot deploy on water cell ({r}, {c}).")
                if bool(terrain.blocked[r, c]):
                    issues.append(f"Cell ({r}, {c}) is marked impassable/blocked.")
                slope = float(terrain.slope[r, c])
                if not np.isfinite(slope):
                    issues.append(f"Cell ({r}, {c}) has non-finite slope.")
                elif slope > spec.slope_limit:
                    issues.append(
                        f"Slope at ({r}, {c}) is {slope:.1f}°, exceeding '{u.kind}' limit ({spec.slope_limit:.1f}°)."
                    )
                if spec.roads_only and not bool(terrain.roads[r, c]):
                    issues.append(f"Unit '{u.kind}' has roads_only=True, but ({r}, {c}) is not a road cell.")
            cost_val = float(terrain.cost(spec, fire_bool)[r, c])
            if not np.isfinite(cost_val) and not issues:
                issues.append(f"Cell ({r}, {c}) is not traversable by '{u.kind}'.")

        lat, lon = geo.rc_to_latlon(r, c) if geo is not None else (None, None)
        slope_here = float(terrain.slope[r, c]) if (0 <= r < 64 and 0 <= c < 64 and np.isfinite(terrain.slope[r, c])) else None
        is_valid = len(issues) == 0
        if is_valid:
            agents.append(Agent(u.id, u.kind, (r, c), spec))
            counts_by_kind[u.kind] += 1
            onboard_totals[spec.action] += spec.capacity
        else:
            errors.extend([f"{u.id}: {msg}" for msg in issues])

        unit_results.append(
            {
                "id": u.id,
                "kind": u.kind,
                "label": AGENT_LABELS[u.kind],
                "action": spec.action,
                "row": r,
                "col": c,
                "lat": lat,
                "lon": lon,
                "slope_deg": round(slope_here, 1) if slope_here is not None else None,
                "auto_placed": u.auto_placed,
                "valid": is_valid,
                "issues": issues,
                "spec": {
                    "speed": float(spec.speed),
                    "capacity": int(spec.capacity),
                    "dose": int(spec.dose),
                    "work": int(spec.work),
                    "cooldown": int(spec.cooldown),
                    "refill": int(spec.refill),
                    "slope_limit": float(spec.slope_limit),
                    "strength": float(spec.strength),
                    "aerial": bool(spec.aerial),
                    "roads_only": bool(spec.roads_only),
                },
            }
        )

    depot_dict = {
        LINE: int(fleet.depot.control_line),
        WATER: int(fleet.depot.water),
        RET: int(fleet.depot.retardant),
    }
    if not fleet.units:
        warnings.append("No firefighting units configured — run will evaluate the uncontrolled baseline only.")
    elif counts_by_kind["hand_crew"] + counts_by_kind["dozer"] == 0:
        warnings.append("No permanent control-line units (hand_crew/dozer) configured; water and retardant decay over time (90/240 min half-lives).")
    if depot_dict[LINE] == 0 and depot_dict[WATER] == 0 and depot_dict[RET] == 0 and fleet.units:
        warnings.append("Depot reserves are zero — units cannot refill after exhausting onboard payloads.")

    return {
        "valid": len(errors) == 0,
        "preset": fleet.preset,
        "total_units": len(fleet.units),
        "valid_units": len(agents),
        "invalid_units": len(fleet.units) - len(agents),
        "counts_by_kind": counts_by_kind,
        "onboard_capacity": {
            "control_line_cells": onboard_totals[LINE],
            "water_l": onboard_totals[WATER],
            "retardant_l": onboard_totals[RET],
        },
        "depot_reserves": {
            "control_line_cells": depot_dict[LINE],
            "water_l": depot_dict[WATER],
            "retardant_l": depot_dict[RET],
        },
        "total_available_capacity": {
            "control_line_cells": onboard_totals[LINE] + depot_dict[LINE],
            "water_l": onboard_totals[WATER] + depot_dict[WATER],
            "retardant_l": onboard_totals[RET] + depot_dict[RET],
        },
        "units": unit_results,
        "errors": errors,
        "warnings": warnings,
        "blackout_separation_note": (
            "Core CONTAIN uses a configurable research fleet (not real-world resources) "
            "and is separate from BLACKOUT's fixed official U1–U6 mission constraints."
        ),
        "_agents": agents,
        "_depot": depot_dict,
    }
