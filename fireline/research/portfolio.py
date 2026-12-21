"""Bounded policy selection on private simulations. Actual dispatch remains online."""

from copy import deepcopy
from dataclasses import fields, replace
from math import isfinite
import numpy as np
from fireline.contain.planning import lookahead
from fireline.contain.simulation import Simulation
from fireline.contain.units import LINE, WATER, RET, SUPPORT
from fireline.selection.dispatch import passive
from fireline.selection.offline import dispatch

RECIPES = ("both", "wide", "timed", "line")
COSTS = ("travel_km", "water_l", "retardant_l", "line_m", "violations", "asset_km2", "escape", "burned_km2")


def dominates_or_equal(a, b, reserve=False):
    constraints = COSTS + (("withdrawal_used", "budget_used") if reserve else ())
    return (
        all(a[k] <= b[k] + 1e-9 for k in constraints)
        and a["contained"] >= b["contained"]
        and (not b["contained"] or a["contain_min"] <= b["contain_min"])
    )


def choose(rows, reserve=False):
    ref = rows["both"]
    safe = [k for k, p in rows.items() if all(dominates_or_equal(p[h], ref[h], reserve) for h in (12, 24))]
    # Strict dominance screen, then minimize active-window area first. Stable ties use insertion order.
    return min(
        safe,
        key=lambda k: (
            rows[k][12]["burned_km2"],
            rows[k][24]["burned_km2"],
            rows[k][12]["violations"],
            rows[k][12]["asset_km2"],
            rows[k][12]["travel_km"],
            rows[k][12]["water_l"] + rows[k][12]["retardant_l"],
        ),
    )


def same(a, b):
    return a is not None and all(np.array_equal(getattr(a, k.name), getattr(b, k.name)) for k in fields(b))


class Allocation(Simulation):
    recipe = "both"
    caps = None
    selecting = False
    reserve = False
    previous = None
    choices = ()
    forecast = None

    def set_recipe(self, name, caps=None):
        if name not in RECIPES:
            raise ValueError(name)
        self.recipe = name
        self.caps = caps
        self.cfg = replace(self.cfg, top=18 if name == "both" else 64)
        self.forecast = None

    def refresh(self, wx):
        super().refresh(wx)
        if self.recipe in ("timed", "line"):
            # Forecast without additional interventions. Existing treatments remain in force.
            self.forecast = lookahead(self.env, wx, self.cfg.horizon - self.now)
            lead = self.forecast - self.now
            self.score *= np.where(np.isfinite(lead), 1 + 1 / (1 + lead.clip(min=0) / 18), 0.0)

    def assignable(self, a, points, action, manual=False):
        if action in SUPPORT or manual:
            return super().assignable(a, points, action, manual)
        if self.recipe == "line" and action != LINE:
            return []
        if self.caps is not None:
            reserved = sum(
                u.consumed + (u.task.quantity if u.task and u.task.action == action else 0)
                for u in self.units.values()
                if u.spec.action == action
            )
            if reserved + a.spec.dose > self.caps[action]:
                return []
        opts = super().assignable(a, points, action, manual)
        if self.recipe not in ("timed", "line"):
            return opts
        kept = []
        for o in opts:
            slack = self.forecast[o.task.target] - self.now - o.task.travel - o.task.duration
            if not isfinite(slack) or slack <= 0:
                continue
            if action != LINE:
                half = 9 if action == WATER else 24
                if slack > 2 * half:
                    continue
                o.utility *= 2 ** (-slack / half)
            o.utility /= 1 + 0.10 * o.task.travel
            kept.append(o)
        return kept

    def dispatch(self, o):
        t = o.task
        if self.caps is not None and t.action not in SUPPORT:
            units = [u for u in self.units.values() if u.spec.action == t.action]
            reserved = sum(
                u.consumed + (u.task.quantity if u.task and u.task.action == t.action else 0) for u in units
            )
            if reserved + t.quantity > self.caps[t.action]:
                return False
        return super().dispatch(o)

    def preview(self, wx):
        rows = {}
        limits = None
        for mode in RECIPES:
            trial = deepcopy(self)
            trial.selecting = trial.record = False
            trial.set_recipe(mode, None if mode == "both" else limits)
            while trial.now < trial.cfg.horizon:
                trial.step(wx)
            m = trial.metrics()
            if mode == "both":
                limits = {LINE: round(m["line_m"] / 100), WATER: m["water_l"], RET: m["retardant_l"]}
            for _ in range(72):
                passive(trial, wx)
            rows[mode] = {12: m, 24: trial.metrics()}
        name = choose(rows, self.reserve)
        self.set_recipe(name, None if name == "both" else limits)
        self.choices += ((self.now, name),)
        self.previous = deepcopy(wx)

    def plan(self, wx):
        if self.selecting and not same(self.previous, wx):
            self.preview(wx)
        super().plan(wx)


def allocate(case, strategy="portfolio"):
    if strategy not in (*RECIPES, "portfolio", "constrained"):
        raise ValueError(strategy)
    s = dispatch(case, "both")
    if s.cfg.horizon != 72 or s.env.stochastic_sigma:
        raise ValueError("Requires deterministic 12 h case")
    sim = Allocation(
        s.env, s.map, list(s.units.values()), s.depot, "rolling", s.cfg, s.pred, s.prevent, False
    )
    sim.selecting = strategy in ("portfolio", "constrained")
    sim.reserve = strategy == "constrained"
    sim.set_recipe("both" if sim.selecting else strategy)
    return sim
