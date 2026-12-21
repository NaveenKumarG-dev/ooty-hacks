"""Small rolling assignment problem. No optimizer has access to future forcing."""

from dataclasses import dataclass
from copy import deepcopy
from math import ceil
import numpy as np
from scipy.ndimage import distance_transform_edt, maximum_filter
from scipy.optimize import milp, Bounds, LinearConstraint, linear_sum_assignment
from fireline.react.environment import WildfireSimEnv, WeatherState
from fireline.predictive import Prediction
from .units import Cell, Task

POLICIES = ("none", "static", "greedy", "hungarian", "milp", "rolling", "physics_only", "nearest")


@dataclass
class Option:
    task: Task
    path: list[Cell]
    utility: float
    cost: int


def lookahead(env: WildfireSimEnv, wx: WeatherState, steps: int) -> np.ndarray:
    """Hold current weather on a private copy, including in-flight edges and prior interventions."""
    trial = deepcopy(env)
    for _ in range(steps):
        trial.step(wx)
    return trial.arrival_time_min / 10


def signals(pred: Prediction | None, prevent: np.ndarray | None, step: int) -> tuple:
    """Use the next issue-relative horizon. Invalid inputs disable only their own branch."""
    blank = np.zeros((64, 64))
    p = u = s = blank
    g = 0.0
    if prevent is not None:
        v = np.asarray(prevent)
        if v.shape == blank.shape and np.issubdtype(v.dtype, np.number):
            s = np.where(np.isfinite(v) & (v >= 0) & (v <= 100), v / 100, 0.0)
    if pred is not None:
        try:
            i = next(i for i, h in enumerate(pred.hours) if h * 6 > step)
            q, e = pred.new_burn_probability[i], pred.uncertainty[i]
            a = float(pred.growth_probability[i])
            if 0 <= a <= 1 and all(
                v.shape == blank.shape and np.isfinite(v).all() and v.min() >= 0 and v.max() <= 1
                for v in (q, e)
            ):
                p, u, g = q, e, a
        except (AttributeError, IndexError, StopIteration, TypeError, ValueError):
            pass
    return p, u, g, s


def threat(
    env: WildfireSimEnv, eta: np.ndarray, assets: np.ndarray, pred=None, prevent=None, robust=False
) -> np.ndarray:
    p, u, g, s = signals(pred, prevent, env.step_index)
    dist = distance_transform_edt(~env.burned_or_burning_mask)
    adjacent = maximum_filter(env.active_front_mask, size=3)
    urgency = np.maximum(0, 1 - (eta - env.step_index) / 30)
    score = (
        2 / (1 + dist)
        + adjacent * 0.7
        + 2 * urgency
        + g * p * (1 - u * (0.85 if robust else 0.4))
        + 0.35 * s
    )
    score *= 1 + 2 * maximum_filter(assets, size=3)
    buf = env.interventions
    return np.where(
        (env.state == 0) & (buf.water_moisture_bonus_pct < 10) & (buf.retardant_damping > 0.85),
        score,
        0.0,
    )


def choose(options: list[Option], policy: str, budget: int, timeout: float) -> tuple[list[Option], bool]:
    """At most one job per unit and target. Return a fallback flag on solver failure."""
    if policy not in POLICIES:
        raise ValueError(policy)
    rows = [o for o in options if o.cost <= budget and o.utility > 0]
    if not rows or policy == "none":
        return [], False
    agents = sorted({o.task.agent_id for o in rows})
    cells = sorted({o.task.target for o in rows})
    ai = {k: i for i, k in enumerate(agents)}
    ci = {k: i for i, k in enumerate(cells)}

    def greedy(items):
        used = set()
        taken = set()
        left = budget
        result = []
        for o in sorted(items, key=lambda o: (-o.utility, o.task.agent_id, o.task.target)):
            t = o.task
            if t.agent_id in used or t.target in taken or left < o.cost:
                continue
            used.add(t.agent_id)
            taken.add(t.target)
            result.append(o)
            left -= o.cost
        return result

    if policy == "hungarian":
        mat = np.zeros((len(ai), len(ci) + len(ai)))
        pairs = {}
        for o in rows:
            key = (ai[o.task.agent_id], ci[o.task.target])
            mat[key] = o.utility
            pairs[key] = o
        return greedy([pairs[k] for k in zip(*linear_sum_assignment(-mat)) if k in pairs]), False
    if policy not in ("milp", "rolling"):
        return greedy(rows), False
    if timeout <= 0:
        return greedy(rows), True
    n = len(ai) + len(ci)
    a = np.zeros((n + 1, len(rows)))
    for i, o in enumerate(rows):
        a[ai[o.task.agent_id], i] = 1
        a[len(ai) + ci[o.task.target], i] = 1
        a[n, i] = o.cost
    try:
        r = milp(
            -np.array([o.utility for o in rows]),
            integrality=1,
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(a, 0, [1] * n + [budget]),
            options={"time_limit": timeout, "mip_rel_gap": 0.0},
        )
        if r.success and r.x is not None:
            result = [o for o, x in zip(rows, r.x) if x > 0.5]
            if result and len(greedy(result)) == len(result):
                return result, False
    except (ValueError, RuntimeError, TimeoutError):
        pass
    return greedy(rows), True
