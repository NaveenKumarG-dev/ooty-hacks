"""Predeclared Phase 5 policy. The strict Phase 4 endpoint remains authoritative."""

from copy import deepcopy
from math import isfinite
import numpy as np
from fireline.contain.simulation import Simulation
from fireline.contain.units import SUPPORT
from fireline.react.models import NEIGHBORS_16


def edge_audit(env):
    """Count unresolved directed edges, separating permanent supercover blocks."""
    pending = blocked = 0
    for k, r, c in zip(*np.where(env.cell_progress > 0)):
        dr, dc, *_ = NEIGHBORS_16[k]
        y, x = r + dr, c + dc
        if not (0 <= y < 64 and 0 <= x < 64) or env.state[y, x] != 0:
            continue
        pending += 1
        if dr and dc:
            a, b, i, j = r, x, y, c
            if abs(dr) == 2:
                a = i = (r + y) // 2
            if abs(dc) == 2:
                b = j = (c + x) // 2
            blocked += int(
                not (env._effective_burnable_mask()[a, b] and env._effective_burnable_mask()[i, j])
            )
    return pending, blocked


class Guarded(Simulation):
    """Compare two feasible joint dispatches under current-weather persistence."""

    previewing = False
    cautious = False

    def assignable(self, a, points, action, manual=False):
        options = super().assignable(a, points, action, manual)
        if action in SUPPORT or manual:
            return options
        kept = []
        for o in options:
            t = o.task
            slack = self.eta[t.target] - self.now - o.cost
            if not isfinite(slack):
                if o.cost + 3 >= self.cfg.preview:
                    continue
                o.utility *= 0.75
            if self.cautious:
                if slack < 4:
                    continue
                o.utility *= (1 + 0.5 * self.map.assets[t.target]) / (
                    1 + 0.12 * t.travel + 0.12 * t.quantity / a.spec.capacity
                )
            kept.append(o)
        return kept

    def plan(self, wx):
        if self.previewing:
            return
        if self.now % self.cfg.interval or not self.left:
            return super().plan(wx)
        plans = []
        for cautious in (False, True):
            option = deepcopy(self)
            option.cautious = cautious
            Simulation.plan(option, wx)
            trial = deepcopy(option)
            trial.previewing = True
            for _ in range(min(10, self.cfg.horizon - self.now)):
                trial.step(wx)
            m = trial.metrics()
            front = trial.env.active_front_mask.sum()
            exposed = sum(trial.eta[a.pos] <= trial.now + 2 for a in trial.units.values())
            loss = (
                100 * m["burned_km2"]
                + 180 * m["asset_km2"]
                + 0.6 * front
                + 20 * m["violations"]
                + 3 * exposed
                + 0.2 * m["travel_km"]
                + 0.00008 * (m["water_l"] + m["retardant_l"])
                + 0.0005 * m["line_m"]
            )
            plans.append((loss, option))
        best = min(plans, key=lambda p: p[0])[1]
        vars(self).update(vars(best))
