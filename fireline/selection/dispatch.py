"""Experimental two-decision search over feasible rolling allocations."""

from copy import deepcopy
import numpy as np
from scipy.ndimage import binary_dilation, convolve
from fireline.contain.simulation import Simulation, settled
from fireline.contain.units import LINE, SUPPORT


def perimeter(env):
    return binary_dilation(env.burned_or_burning_mask) & (env.state == 0) & env._effective_burnable_mask()


def joins(env, units):
    line = env.interventions.firebreak_mask.copy()
    for a in units.values():
        if a.task and a.task.action == LINE:
            line[a.task.target] = True
    return convolve(line.astype(int), np.ones((3, 3), int), mode="constant") - line


class Linked(Simulation):
    linked = True
    delay = 0

    def plan(self, wx):
        if self.now >= self.delay:
            super().plan(wx)

    def refresh(self, wx):
        super().refresh(wx)
        if self.linked:
            # Move nearby gaps into the candidate set BEFORE top-k pruning.
            links = joins(self.env, self.units)
            self.score *= 1 + perimeter(self.env) * (0.55 + 0.65 * (links >= 1) + 0.9 * (links >= 2))

    def assignable(self, a, points, action, manual=False):
        opts = super().assignable(a, points, action, manual)
        if manual or not self.linked or action in SUPPORT:
            return opts
        links = joins(self.env, self.units)
        for o in opts:
            k = links[o.task.target]
            if action == LINE:
                o.utility *= 1 + 0.65 * (k > 0) + 0.9 * (k >= 2)
            o.utility /= 1 + 0.08 * o.task.travel + 0.15 * o.task.quantity / a.spec.capacity
        return opts


def loss(trial):
    m = trial.metrics()
    gaps = perimeter(trial.env)
    exposure = sum(trial.eta[a.pos] <= trial.now + 2 for a in trial.units.values())
    return (
        100 * m["new_km2"]
        + 180 * m["asset_km2"]
        + 0.25 * gaps.sum()
        + 0.5 * (gaps & (joins(trial.env, {}) >= 2)).sum()
        + 25 * m["violations"]
        + 2 * exposure
        + 0.18 * m["travel_km"]
        + 0.00006 * (m["water_l"] + m["retardant_l"])
        + 0.0005 * m["line_m"]
        + 0.5 * (trial.contained if trial.contained is not None else trial.now + 1)
    )


class Sequence(Linked):
    rolling_out = False

    def plan(self, wx):
        if self.rolling_out or self.now % self.cfg.interval or not self.left:
            return super().plan(wx)
        options = []
        for mode in (False, True):
            first = deepcopy(self)
            first.linked = mode
            Simulation.plan(first, wx)
            trial = deepcopy(first)
            trial.record = False
            trial.rolling_out = True
            for _ in range(min(2 * self.cfg.interval, self.cfg.horizon - self.now)):
                trial.step(wx)
            options.append((loss(trial), first))
        vars(self).update(vars(min(options, key=lambda pair: pair[0])[1]))


def passive(sim, wx):
    sim.env.step(wx)
    sim.streak = sim.streak + 1 if settled(sim.env) else 0
    if sim.streak >= sim.cfg.confirm and sim.contained is None:
        sim.contained = sim.now
