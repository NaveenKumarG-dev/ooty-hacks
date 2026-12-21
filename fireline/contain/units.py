"""Discrete research units. Speed in free cells per tick, stock in litres or line cells."""

from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite

Cell = tuple[int, int]
LINE = "control_line"
WATER = "water"
RET = "retardant"
SUPPORT = ("refill", "reposition")


class State(StrEnum):
    IDLE = "idle"
    ASSIGNED = "dispatched"
    TRAVEL = "en_route"
    WORK = "working"
    RETURN = "returning"
    REFILL = "refilling"
    COOL = "cooldown"
    OUT = "out_of_service"
    EMPTY = "exhausted"


@dataclass(frozen=True)
class Spec:
    action: str
    speed: float
    capacity: int
    dose: int
    work: int
    cooldown: int
    slope_limit: float
    strength: float
    aerial: bool = False
    refill: int = 2
    roads_only: bool = False

    def __post_init__(self):
        if (
            self.action not in (LINE, WATER, RET)
            or not all(isfinite(x) for x in (self.speed, self.strength, self.slope_limit))
            or self.speed <= 0
            or self.strength <= 0
            or self.slope_limit < 0
            or any(
                type(x) != int for x in (self.work, self.cooldown, self.dose, self.capacity, self.refill)
            )
            or min(self.work, self.refill, self.dose) < 1
            or self.capacity < self.dose
            or self.cooldown < 0
            or (self.action == LINE and self.dose != 1)
            or (self.action == RET and self.strength > 1)
        ):
            raise ValueError("Invalid simulation unit specification")


SPECS = {
    "hand_crew": Spec(LINE, 2, 6, 1, 3, 1, 42, 1),
    "dozer": Spec(LINE, 3, 10, 1, 2, 1, 25, 1),
    "engine": Spec(WATER, 4, 3000, 1000, 1, 1, 20, 65),
    "helicopter": Spec(WATER, 12, 1600, 800, 1, 2, 90, 52, True),
    "air_tanker": Spec(RET, 20, 4000, 2000, 1, 3, 90, 0.91, True),
}


@dataclass
class Task:
    id: str
    target: Cell
    action: str
    priority: float
    deadline: int
    assigned: int
    travel: int
    duration: int
    quantity: int
    agent_id: str
    purpose: str = "front"
    progress: int = 0
    status: str = "in_progress"


@dataclass
class Agent:
    id: str
    kind: str
    base: Cell
    spec: Spec | None = None
    state: State = State.IDLE
    pos: Cell = field(init=False)
    stock: int = field(init=False)
    route: list[Cell] = field(default_factory=list)
    task: Task | None = None
    wait: int = 0
    distance_m: int = 0
    consumed: int = 0
    supplied: int = 0
    busy: int = 0
    credit: float = 0.0

    def __post_init__(self):
        if not self.id or self.kind not in SPECS or not inside(self.base):
            raise ValueError("Invalid agent")
        self.spec = self.spec or SPECS[self.kind]
        self.pos = self.base
        self.stock = self.spec.capacity

    def assign(self, t: Task, path: list[Cell]):
        if (
            self.state != State.IDLE
            or t.agent_id != self.id
            or t.action not in (*SUPPORT, self.spec.action)
        ):
            raise ValueError("Unit unavailable or ineligible")
        self.task = t
        self.route = list(path)
        self.state = State.ASSIGNED
        self.credit = 0.0

    def release(self, success: bool):
        self.task.status = "completed" if success else "aborted"
        self.wait = self.spec.cooldown if success and self.task.action not in SUPPORT else 0
        self.route = []
        self.task = None
        self.credit = 0.0
        self.state = State.COOL if self.wait else State.IDLE


def inside(p: Cell) -> bool:
    return len(p) == 2 and all(type(v) == int and 0 <= v < 64 for v in p)
