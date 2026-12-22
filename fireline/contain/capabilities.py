"""Heterogeneous wildfire resource capability registry, lifecycle FSM, and synthetic facilities.

All numeric values are offline research simulation parameters, NOT validated operational
firefighting specifications or empirical suppression-effectiveness calibrations.
Legacy `fireline.contain.units.SPECS` values are preserved without inflation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite
from typing import Any

import numpy as np

from .navigation import Terrain
from .units import Cell, LINE, RET, SPECS, Spec, State, WATER

TRANSFER = "transfer_water"
SUPPORT_FACILITY_TYPES = ("staging", "water_source", "helispot", "airtanker_base", "tender")


class LifecycleState(StrEnum):
    """Explicit lifecycle state machine for Phase 8.3 resource tracking."""

    AVAILABLE = "AVAILABLE"
    DISPATCHED = "DISPATCHED"
    TRAVELLING = "TRAVELLING"
    INTERVENING = "INTERVENING"
    WAITING = "WAITING"
    REPLENISHING = "REPLENISHING"
    RETURNING = "RETURNING"
    WITHDRAWING = "WITHDRAWING"
    UNAVAILABLE = "UNAVAILABLE"


ALLOWED_TRANSITIONS: dict[LifecycleState, frozenset[LifecycleState]] = {
    LifecycleState.AVAILABLE: frozenset(
        {
            LifecycleState.AVAILABLE,
            LifecycleState.DISPATCHED,
            LifecycleState.WAITING,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.DISPATCHED: frozenset(
        {
            LifecycleState.DISPATCHED,
            LifecycleState.TRAVELLING,
            LifecycleState.RETURNING,
            LifecycleState.INTERVENING,
            LifecycleState.REPLENISHING,
            LifecycleState.WAITING,
            LifecycleState.WITHDRAWING,
            LifecycleState.AVAILABLE,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.TRAVELLING: frozenset(
        {
            LifecycleState.TRAVELLING,
            LifecycleState.INTERVENING,
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.INTERVENING: frozenset(
        {
            LifecycleState.INTERVENING,
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.WAITING: frozenset(
        {
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.DISPATCHED,
            LifecycleState.TRAVELLING,
            LifecycleState.RETURNING,
            LifecycleState.INTERVENING,
            LifecycleState.REPLENISHING,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.REPLENISHING: frozenset(
        {
            LifecycleState.REPLENISHING,
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.RETURNING: frozenset(
        {
            LifecycleState.RETURNING,
            LifecycleState.REPLENISHING,
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.WITHDRAWING,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.WITHDRAWING: frozenset(
        {
            LifecycleState.WITHDRAWING,
            LifecycleState.WAITING,
            LifecycleState.AVAILABLE,
            LifecycleState.UNAVAILABLE,
        }
    ),
    LifecycleState.UNAVAILABLE: frozenset({LifecycleState.UNAVAILABLE}),
}


def validate_transition(src: LifecycleState, dst: LifecycleState, reason: str) -> None:
    """Validate an explicit lifecycle transition and require a non-empty reason."""
    if not reason or not isinstance(reason, str):
        raise ValueError("Lifecycle transitions require a non-empty reason")
    if dst not in ALLOWED_TRANSITIONS[src]:
        raise ValueError(f"Illegal lifecycle transition: {src.value} -> {dst.value} ({reason})")


def legacy_state_to_lifecycle(state: State, task_purpose: str | None = None, task_action: str | None = None) -> LifecycleState:
    """Map legacy `State` enum to the explicit `LifecycleState`."""
    if state == State.IDLE:
        return LifecycleState.AVAILABLE
    if state == State.ASSIGNED:
        if task_purpose == "withdrawal":
            return LifecycleState.WITHDRAWING
        return LifecycleState.DISPATCHED
    if state == State.TRAVEL:
        return LifecycleState.WITHDRAWING if task_purpose == "withdrawal" else LifecycleState.TRAVELLING
    if state == State.RETURN:
        return LifecycleState.RETURNING
    if state == State.WORK:
        return LifecycleState.INTERVENING
    if state == State.REFILL:
        return LifecycleState.REPLENISHING
    if state in (State.COOL, State.EMPTY):
        return LifecycleState.WAITING
    if state == State.OUT:
        return LifecycleState.UNAVAILABLE
    raise ValueError(f"Unknown legacy state: {state!r}")


@dataclass(frozen=True)
class ResourceProfile:
    """Capability-driven profile with explicit provenance and uncertainty bounds."""

    kind: str
    category: str  # "ground" | "aerial" | "support"
    action: str  # LINE | WATER | RET | TRANSFER
    material: str  # LINE | WATER | RET (conserved inventory pool)
    can_directly_suppress: bool
    nwcg_reference_class: str
    speed_cells_per_tick: float
    speed_uncertainty_bounds: tuple[float, float]
    payload_capacity: int
    dose_per_task: int
    payload_unit: str
    payload_uncertainty_bounds: tuple[int, int]
    endurance_capacity: int
    endurance_recovery_ticks: int
    mobilization_ticks: int
    service_ticks: int
    cooldown_ticks: int
    refill_ticks: int
    turnaround_ticks: int
    slope_limit_deg: float
    roads_only: bool
    aerial: bool
    wind_limit_ms: float | None
    strength: float
    strength_uncertainty_bounds: tuple[float, float]
    compatible_facilities: tuple[str, ...]
    can_receive_tender: bool
    provenance: str
    notes: str

    def __post_init__(self) -> None:
        if self.category not in ("ground", "aerial", "support"):
            raise ValueError(f"Invalid category: {self.category}")
        if self.material not in (LINE, WATER, RET):
            raise ValueError(f"Invalid material pool: {self.material}")
        if self.action not in (LINE, WATER, RET, TRANSFER):
            raise ValueError(f"Invalid action: {self.action}")
        if not isfinite(self.speed_cells_per_tick) or self.speed_cells_per_tick <= 0:
            raise ValueError("Speed must be finite and positive")
        if self.payload_capacity < self.dose_per_task or self.dose_per_task < 1:
            raise ValueError("Invalid payload/dose bounds")
        if self.endurance_capacity < 1 or self.endurance_recovery_ticks < 1:
            raise ValueError("Invalid endurance specification")
        if self.mobilization_ticks < 0 or self.service_ticks < 1 or self.refill_ticks < 1:
            raise ValueError("Invalid timing specification")
        if self.wind_limit_ms is not None and (not isfinite(self.wind_limit_ms) or self.wind_limit_ms <= 0):
            raise ValueError("Wind limit must be positive and finite")
        if not self.provenance:
            raise ValueError("Provenance is required")
        lo, hi = self.strength_uncertainty_bounds
        if not (0.0 <= lo <= self.strength <= hi):
            raise ValueError("Strength must lie within uncertainty bounds")

    def to_spec(self) -> Spec:
        """Return a compatible legacy `Spec` without modifying base suppression values."""
        if self.kind in SPECS:
            return SPECS[self.kind]
        # Support resource (water_tender): uses WATER pool; never dispatches direct WATER drops.
        return Spec(
            action=self.material,
            speed=self.speed_cells_per_tick,
            capacity=self.payload_capacity,
            dose=self.dose_per_task,
            work=self.service_ticks,
            cooldown=self.cooldown_ticks,
            slope_limit=self.slope_limit_deg,
            strength=max(self.strength, 1e-6),  # placeholder; guarded by can_directly_suppress=False
            aerial=self.aerial,
            refill=self.refill_ticks,
            roads_only=self.roads_only,
        )


# Base speeds, capacities, doses, work, cooldown, slope limits, and strengths match Phase 4 SPECS
# verbatim so no suppression parameter is inflated for better benchmark scores.
EXTENDED_PROFILES: dict[str, ResourceProfile] = {
    "hand_crew": ResourceProfile(
        kind="hand_crew",
        category="ground",
        action=LINE,
        material=LINE,
        can_directly_suppress=True,
        nwcg_reference_class="NWCG PMS 200 Type 1/2 Hand Crew (reference label only; unverified values)",
        speed_cells_per_tick=2.0,
        speed_uncertainty_bounds=(1.0, 3.0),
        payload_capacity=6,
        dose_per_task=1,
        payload_unit="cells_100m",
        payload_uncertainty_bounds=(4, 8),
        endurance_capacity=24,
        endurance_recovery_ticks=3,
        mobilization_ticks=1,
        service_ticks=3,
        cooldown_ticks=1,
        refill_ticks=2,
        turnaround_ticks=0,
        slope_limit_deg=42.0,
        roads_only=False,
        aerial=False,
        wind_limit_ms=None,
        strength=1.0,
        strength_uncertainty_bounds=(0.7, 1.0),
        compatible_facilities=("staging",),
        can_receive_tender=False,
        provenance="Phase 4 SPECS + Phase 8.3 synthetic logistics assumption",
        notes="Constructs permanent 100m cell-equivalent fuel barrier; foot access on steep terrain.",
    ),
    "dozer": ResourceProfile(
        kind="dozer",
        category="ground",
        action=LINE,
        material=LINE,
        can_directly_suppress=True,
        nwcg_reference_class="NWCG PMS 200 Dozer (reference label only; HTTP 403 prevented table fetch)",
        speed_cells_per_tick=3.0,
        speed_uncertainty_bounds=(2.0, 4.0),
        payload_capacity=10,
        dose_per_task=1,
        payload_unit="cells_100m",
        payload_uncertainty_bounds=(6, 12),
        endurance_capacity=18,
        endurance_recovery_ticks=3,
        mobilization_ticks=2,
        service_ticks=2,
        cooldown_ticks=1,
        refill_ticks=2,
        turnaround_ticks=0,
        slope_limit_deg=25.0,
        roads_only=False,
        aerial=False,
        wind_limit_ms=None,
        strength=1.0,
        strength_uncertainty_bounds=(0.8, 1.0),
        compatible_facilities=("staging",),
        can_receive_tender=False,
        provenance="Phase 4 SPECS + Phase 8.3 synthetic logistics assumption",
        notes="Faster line construction than hand crew but restricted to slopes <= 25 deg and shorter fuel endurance.",
    ),
    "engine": ResourceProfile(
        kind="engine",
        category="ground",
        action=WATER,
        material=WATER,
        can_directly_suppress=True,
        nwcg_reference_class="NWCG PMS 200 Wildland Engine Type 3-like (reference label only)",
        speed_cells_per_tick=4.0,
        speed_uncertainty_bounds=(2.5, 5.5),
        payload_capacity=3000,
        dose_per_task=1000,
        payload_unit="litres",
        payload_uncertainty_bounds=(1890, 3800),
        endurance_capacity=20,
        endurance_recovery_ticks=2,
        mobilization_ticks=1,
        service_ticks=1,
        cooldown_ticks=1,
        refill_ticks=2,
        turnaround_ticks=0,
        slope_limit_deg=20.0,
        roads_only=False,
        aerial=False,
        wind_limit_ms=None,
        strength=65.0,
        strength_uncertainty_bounds=(35.0, 95.0),
        compatible_facilities=("staging", "water_source", "tender"),
        can_receive_tender=True,
        provenance="Phase 4 SPECS + Phase 8.3 synthetic logistics assumption",
        notes="Temporary surface moisture addition (90 min half-life); can replenish from water sources, staging, or mobile water tenders.",
    ),
    "water_tender": ResourceProfile(
        kind="water_tender",
        category="support",
        action=TRANSFER,
        material=WATER,
        can_directly_suppress=False,
        nwcg_reference_class="NWCG PMS 200 Water Tender Support (reference label only)",
        speed_cells_per_tick=3.0,
        speed_uncertainty_bounds=(2.0, 4.0),
        payload_capacity=12000,
        dose_per_task=2000,
        payload_unit="litres",
        payload_uncertainty_bounds=(7500, 15000),
        endurance_capacity=24,
        endurance_recovery_ticks=2,
        mobilization_ticks=1,
        service_ticks=1,
        cooldown_ticks=1,
        refill_ticks=3,
        turnaround_ticks=0,
        slope_limit_deg=18.0,
        roads_only=False,
        aerial=False,
        wind_limit_ms=None,
        strength=0.0,
        strength_uncertainty_bounds=(0.0, 0.0),
        compatible_facilities=("staging", "water_source"),
        can_receive_tender=False,
        provenance="Phase 8.3 synthetic logistical support assumption",
        notes="Mobile water nurse unit; transfers conserved water to depleted engines without directly suppressing fire cells.",
    ),
    "helicopter": ResourceProfile(
        kind="helicopter",
        category="aerial",
        action=WATER,
        material=WATER,
        can_directly_suppress=True,
        nwcg_reference_class="NWCG PMS 200 Type 1/2 Helicopter bucket-like (reference label only)",
        speed_cells_per_tick=12.0,
        speed_uncertainty_bounds=(8.0, 16.0),
        payload_capacity=1600,
        dose_per_task=800,
        payload_unit="litres",
        payload_uncertainty_bounds=(1000, 2600),
        endurance_capacity=18,
        endurance_recovery_ticks=3,
        mobilization_ticks=1,
        service_ticks=1,
        cooldown_ticks=2,
        refill_ticks=2,
        turnaround_ticks=2,
        slope_limit_deg=90.0,
        roads_only=False,
        aerial=True,
        wind_limit_ms=22.0,
        strength=52.0,
        strength_uncertainty_bounds=(28.0, 80.0),
        compatible_facilities=("helispot", "water_source"),
        can_receive_tender=False,
        provenance="Phase 4 SPECS + Phase 8.3 synthetic aviation assumption",
        notes="Rotorcraft water drops; reloads at helispot or water source (NOT airtanker base exclusivity). Grounded above simulated 22 m/s wind limit.",
    ),
    "air_tanker": ResourceProfile(
        kind="air_tanker",
        category="aerial",
        action=RET,
        material=RET,
        can_directly_suppress=True,
        nwcg_reference_class="USDA FS Type 2/LAT Airtanker (2024 standards summary: 1,800-2,999 gal / 3,000-5,000 gal; simulation uses 4,000 L legacy payload)",
        speed_cells_per_tick=20.0,
        speed_uncertainty_bounds=(14.0, 26.0),
        payload_capacity=4000,
        dose_per_task=2000,
        payload_unit="litres",
        payload_uncertainty_bounds=(3000, 6000),
        endurance_capacity=14,
        endurance_recovery_ticks=4,
        mobilization_ticks=2,
        service_ticks=1,
        cooldown_ticks=3,
        refill_ticks=3,
        turnaround_ticks=3,
        slope_limit_deg=90.0,
        roads_only=False,
        aerial=True,
        wind_limit_ms=25.0,
        strength=0.91,
        strength_uncertainty_bounds=(0.60, 0.95),
        compatible_facilities=("airtanker_base",),
        can_receive_tender=False,
        provenance="Phase 4 SPECS + Phase 8.3 synthetic aviation assumption (no capacity inflation)",
        notes="Fixed-wing retardant drops (240 min half-life); MUST reload exclusively at an airtanker_base with longer turnaround.",
    ),
}

LEGACY_KINDS = tuple(SPECS.keys())
EXTENDED_KINDS = tuple(EXTENDED_PROFILES.keys())


def get_profile(kind: str) -> ResourceProfile:
    if kind not in EXTENDED_PROFILES:
        raise ValueError(f"Unknown resource kind: {kind!r}")
    return EXTENDED_PROFILES[kind]


@dataclass
class Facility:
    """Synthetic finite-inventory, finite-bay logistics facility."""

    id: str
    kind: str  # "staging" | "water_source" | "helispot" | "airtanker_base"
    pos: Cell
    supported_actions: tuple[str, ...]
    compatible_kinds: tuple[str, ...]
    stock: dict[str, int]
    max_parallel_service: int = 1
    active_users: list[str] = field(default_factory=list)
    wait_queue: list[str] = field(default_factory=list)
    authorized_supply_per_interval: dict[str, int] = field(default_factory=dict)
    total_supplied_out: dict[str, int] = field(default_factory=dict)
    total_authorized_in: dict[str, int] = field(default_factory=dict)
    is_synthetic: bool = True
    outage: bool = False
    provenance: str = "Phase 8.3 synthetic logistics fixture (not real infrastructure)"

    def __post_init__(self) -> None:
        if self.kind not in ("staging", "water_source", "helispot", "airtanker_base"):
            raise ValueError(f"Invalid facility kind: {self.kind}")
        if self.max_parallel_service < 1:
            raise ValueError("Facility max_parallel_service must be >= 1")
        for k, v in self.stock.items():
            if k not in (LINE, WATER, RET) or type(v) is not int or v < 0:
                raise ValueError(f"Invalid facility stock {k}={v!r}")
        for k in (LINE, WATER, RET):
            self.stock.setdefault(k, 0)
            self.total_supplied_out.setdefault(k, 0)
            self.total_authorized_in.setdefault(k, 0)

    def can_serve(self, agent_kind: str, material: str) -> bool:
        return (
            not self.outage
            and agent_kind in self.compatible_kinds
            and material in self.supported_actions
        )

    def has_bay(self, agent_id: str) -> bool:
        return agent_id in self.active_users or len(self.active_users) < self.max_parallel_service

    def request_bay(self, agent_id: str) -> bool:
        """Acquire a service bay if available, else append FIFO to wait_queue."""
        if agent_id in self.active_users:
            return True
        if len(self.active_users) < self.max_parallel_service:
            if agent_id in self.wait_queue:
                self.wait_queue.remove(agent_id)
            self.active_users.append(agent_id)
            return True
        if agent_id not in self.wait_queue:
            self.wait_queue.append(agent_id)
        return False

    def release_bay(self, agent_id: str) -> None:
        if agent_id in self.active_users:
            self.active_users.remove(agent_id)
        if agent_id in self.wait_queue:
            self.wait_queue.remove(agent_id)

    def apply_authorized_supply(self, interval_step: int) -> dict[str, int]:
        """Apply explicitly authorized (default 0) facility resupply."""
        added: dict[str, int] = {}
        for k, amount in self.authorized_supply_per_interval.items():
            if amount > 0:
                self.stock[k] += int(amount)
                self.total_authorized_in[k] += int(amount)
                added[k] = int(amount)
        return added


def build_synthetic_facilities(
    terrain: Terrain,
    depot: dict[str, int],
    staging_pos: Cell,
    initial_fire_mask: np.ndarray,
    *,
    include_airbase: bool = True,
    include_helispot: bool = True,
    include_water_source: bool = True,
    water_bay_capacity: int = 1,
    airbase_bay_capacity: int = 1,
    staging_bay_capacity: int = 2,
    airbase_pos: Cell | None = None,
    helispot_pos: Cell | None = None,
    water_pos: Cell | None = None,
) -> dict[str, Facility]:
    """Construct clearly labeled synthetic facilities conserving the exact input `depot` totals."""
    r, c = np.indices((64, 64))
    ground_ok = np.isfinite(terrain.cost(SPECS["engine"], initial_fire_mask))
    air_ok = terrain.valid & ~(initial_fire_mask.astype(bool))

    def nearest(mask: np.ndarray, target: Cell) -> Cell:
        if not mask.any():
            return staging_pos
        dist2 = np.where(mask, (r - target[0]) ** 2 + (c - target[1]) ** 2, np.inf)
        rr, cc = np.unravel_index(int(np.argmin(dist2)), mask.shape)
        return (int(rr), int(cc))

    line_stock = int(depot.get(LINE, 0))
    water_stock = int(depot.get(WATER, 0))
    ret_stock = int(depot.get(RET, 0))

    facilities: dict[str, Facility] = {}
    if include_water_source:
        wp = water_pos if water_pos is not None else nearest(ground_ok, (staging_pos[0], max(0, staging_pos[1] - 4)))
        staging_water = water_stock // 2
        source_water = water_stock - staging_water
    else:
        wp = staging_pos
        staging_water = water_stock
        source_water = 0

    facilities["staging-1"] = Facility(
        id="staging-1",
        kind="staging",
        pos=staging_pos,
        supported_actions=(LINE, WATER) if not include_airbase else (LINE, WATER),
        compatible_kinds=("hand_crew", "dozer", "engine", "water_tender"),
        stock={
            LINE: line_stock,
            WATER: staging_water,
            RET: 0 if include_airbase else ret_stock,
        },
        max_parallel_service=staging_bay_capacity,
    )
    if include_water_source:
        facilities["water_source-1"] = Facility(
            id="water_source-1",
            kind="water_source",
            pos=wp,
            supported_actions=(WATER,),
            compatible_kinds=("engine", "water_tender", "helicopter"),
            stock={LINE: 0, WATER: source_water, RET: 0},
            max_parallel_service=water_bay_capacity,
        )
    if include_helispot:
        hp = helispot_pos if helispot_pos is not None else nearest(air_ok, (max(0, staging_pos[0] + 4), staging_pos[1]))
        # Helispot shares no water unless no water_source exists; helicopters dip at water_source-1 or staging.
        facilities["helispot-1"] = Facility(
            id="helispot-1",
            kind="helispot",
            pos=hp,
            supported_actions=(WATER,),
            compatible_kinds=("helicopter",),
            stock={LINE: 0, WATER: 0, RET: 0},
            max_parallel_service=1,
        )
    if include_airbase:
        ap = airbase_pos if airbase_pos is not None else nearest(air_ok, (min(63, staging_pos[0] + 10), max(0, staging_pos[1] - 12)))
        facilities["airtanker_base-1"] = Facility(
            id="airtanker_base-1",
            kind="airtanker_base",
            pos=ap,
            supported_actions=(RET,),
            compatible_kinds=("air_tanker",),
            stock={LINE: 0, WATER: 0, RET: ret_stock},
            max_parallel_service=airbase_bay_capacity,
        )
    return facilities


def audit_conservation(
    initial_totals: dict[str, int],
    facilities: dict[str, Facility],
    agents: list[Any],
    profiles: dict[str, ResourceProfile],
) -> dict[str, Any]:
    """Verify exact mass balance across facilities, onboard payloads, consumption, and authorized inflows."""
    report: dict[str, Any] = {"ok": True, "pools": {}}
    for mat in (LINE, WATER, RET):
        fac_stock = sum(f.stock[mat] for f in facilities.values())
        auth_in = sum(f.total_authorized_in[mat] for f in facilities.values())
        onboard = 0
        consumed = 0
        reserved_refill = 0
        for a in agents:
            prof = profiles[a.kind]
            if prof.material != mat:
                continue
            onboard += int(a.stock)
            if not (0 <= a.stock <= a.spec.capacity):
                report["ok"] = False
            consumed += int(a.consumed)
            if a.task is not None and a.task.action == "refill":
                reserved_refill += int(a.task.quantity)
            # Note: transfer reservations are already deducted from tender.stock at dispatch!
            if a.task is not None and a.task.action == TRANSFER and a.kind == "water_tender":
                reserved_refill += int(a.task.quantity)
        if any(f.stock[mat] < 0 for f in facilities.values()):
            report["ok"] = False
        balance = fac_stock + onboard + consumed + reserved_refill
        expected = int(initial_totals.get(mat, 0)) + auth_in
        pool_ok = balance == expected
        if not pool_ok:
            report["ok"] = False
        report["pools"][mat] = {
            "initial": int(initial_totals.get(mat, 0)),
            "authorized_in": auth_in,
            "expected": expected,
            "facility_stock": fac_stock,
            "onboard": onboard,
            "consumed": consumed,
            "in_transit_reserved": reserved_refill,
            "balance": balance,
            "ok": pool_ok,
        }
    return report
