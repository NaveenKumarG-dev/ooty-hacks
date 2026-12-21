"""One source to many targets. Four-connected Dijkstra, entry costs in free-cell units."""

from dataclasses import dataclass
from heapq import heappush, heappop
from math import ceil
import numpy as np
from .units import Agent, Cell, Spec, State


@dataclass
class Terrain:
    slope: np.ndarray
    valid: np.ndarray
    roads: np.ndarray
    water: np.ndarray
    blocked: np.ndarray
    assets: np.ndarray

    def __post_init__(self):
        if (
            any(a.shape != (64, 64) for a in vars(self).values())
            or not np.isfinite(self.assets).all()
            or self.assets.min() < 0
        ):
            raise ValueError("Invalid terrain")
        if any(a.dtype != bool for a in (self.valid, self.roads, self.water, self.blocked)):
            raise ValueError("Expected masks")

    def cost(self, s: Spec, active: np.ndarray) -> np.ndarray:
        ok = self.valid & ~active
        if s.aerial:
            return np.where(ok, 1.0, np.inf)
        ok &= (
            ~self.water
            & ~self.blocked
            & np.isfinite(self.slope)
            & (self.slope >= 0)
            & (self.slope <= s.slope_limit)
        )
        if s.roads_only:
            ok &= self.roads
        return np.where(ok, np.where(self.roads, 1.0, 1.25 + self.slope / 30), np.inf)


def routes(
    unit: Agent, targets: set[Cell], cost: np.ndarray, eta: np.ndarray, now: int, margin: int
) -> dict[Cell, tuple[list[Cell], int]]:
    """Absolute ETA in ticks. An earlier arrival dominates all later labels."""
    pending = {p for p in targets if np.isfinite(cost[p]) and eta[p] > now + margin}
    origin = unit.pos
    q = [(0.0, origin)]
    dist = {origin: 0.0}
    prev = {}
    out = {}
    while q and pending:
        d, p = heappop(q)
        if d != dist[p]:
            continue
        if p in pending:
            path = []
            cur = p
            while cur != origin:
                path.append(cur)
                cur = prev[cur]
            out[p] = (path[::-1], ceil(d / unit.spec.speed))
            pending.remove(p)
        r, c = p
        for v in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if not (0 <= v[0] < 64 and 0 <= v[1] < 64):
                continue
            nd = d + cost[v]
            if nd >= dist.get(v, np.inf):
                continue
            ticks = ceil(nd / unit.spec.speed)
            if eta[v] <= now + ticks + margin or eta[p] <= now + ticks + margin:
                continue
            dist[v] = nd
            prev[v] = p
            heappush(q, (nd, v))
    return out


def move(unit: Agent, cost: np.ndarray, eta: np.ndarray, now: int, margin: int) -> bool:
    """Validate each edge, including the cell occupied during partial travel."""
    unit.state = State.RETURN if unit.task.action == "refill" else State.TRAVEL
    unit.credit += unit.spec.speed
    while unit.route:
        p = unit.route[0]
        if (
            sum(abs(a - b) for a, b in zip(p, unit.pos)) != 1
            or not np.isfinite(cost[p])
            or min(eta[unit.pos], eta[p]) <= now + 1 + margin
        ):
            unit.credit = 0
            return False
        if cost[p] > unit.credit:
            break
        unit.credit -= cost[p]
        unit.pos = unit.route.pop(0)
        unit.distance_m += 100
    if not unit.route:
        unit.credit = 0
    return True
