"""Additional checkpoint guarantees."""

import numpy as np
import pytest
from scripts.p51_dispatch import start
from fireline.contain.scenarios import build
from fireline.contain.simulation import settled
from fireline.selection.dispatch import perimeter, passive


def test_seal_requires_confirmation():
    c = build("wind", None)
    s = start(c, "sealed")
    assert not perimeter(s.env).any()
    for _ in range(13):
        passive(s, c.weather[0])
        assert s.contained is None
    passive(s, c.weather[0])
    assert settled(s.env) and s.contained == 14


def test_gap_is_not_a_seal():
    c = build("wind", None)
    s = start(c, "gap")
    assert perimeter(s.env).sum() == 1
    for _ in range(15):
        passive(s, c.weather[0])
    assert s.contained is None


def test_delay_prevents_orders():
    c = build("wind", None)
    s = start(c, "delayed")
    for _ in range(6):
        s.step(c.weather[0])
    assert not s.jobs and not s.events


def test_rollout_is_private_and_repeatable():
    c = build("wind", None)
    plans = []
    for _ in range(2):
        s = start(c, "sequence")
        s.plan(c.weather[0])
        assert s.now == 0 and not s.events and not s.rolling_out
        assert all(t.assigned == 0 for t in s.jobs)
        plans.append([t.target for t in s.jobs])
    assert plans[0] and plans[0] == plans[1]


@pytest.mark.parametrize(
    "arm", ["budget110", "budget440", "twin", "slow_build", "no_refill", "lines_only", "distant"]
)
def test_sensitivity_does_not_change_strength(arm):
    case = build("wind", None)
    s = start(case, arm)
    for a in s.units.values():
        assert a.spec.strength == next(b for b in case.fleet if b.kind == a.kind).spec.strength
