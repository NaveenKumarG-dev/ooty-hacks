import numpy as np
import pytest
from fireline.contain.units import Agent, Task, State, LINE
from fireline.contain.navigation import Terrain, move, routes


def terrain():
    b = np.zeros((64, 64), bool)
    return Terrain(b.astype(float), ~b, b.copy(), b.copy(), b.copy(), b.astype(float))


def test_route():
    t = terrain()
    t.water[:, 2] = True
    t.slope[1, 1] = 60
    t.blocked[3, 1] = True
    eta = np.full((64, 64), np.inf)
    crew = Agent("g", "hand_crew", (2, 0))
    air = Agent("a", "helicopter", (2, 0))
    goal = (2, 4)
    cost = t.cost(crew.spec, t.roads)
    assert not routes(crew, {goal}, cost, eta, 0, 1)
    assert not np.isfinite(cost[1, 1]) and not np.isfinite(cost[3, 1])
    assert routes(air, {goal}, t.cost(air.spec, t.roads), eta, 0, 1)[goal][1] == 1
    t.water[2, 2] = False
    cost = t.cost(crew.spec, t.roads)
    path, d = routes(crew, {goal}, cost, eta, 0, 1)[goal]
    assert d == 3
    crew.assign(Task("x", goal, LINE, 1, 10, 0, d, 3, 1, "g"), path)
    assert crew.state == State.ASSIGNED
    assert move(crew, cost, eta, 0, 1) and crew.distance_m == 100
    eta[2, 2] = 2
    assert not move(crew, cost, eta, 1, 1)
    assert not routes(crew, {goal}, cost, eta, 1, 1)
    crew.release(False)
    assert crew.state == State.IDLE


def test_bad_agent():
    with pytest.raises(ValueError):
        Agent("x", "engine", (-1, 2))


from fireline.contain.planning import choose, Option, signals


def test_assignment_and_timeout(monkeypatch):
    def opt(a, c, u):
        return Option(Task("t", (0, c), LINE, u, 4, 0, 0, 2, 1, a), [], u, 2)

    options = [opt("a", 1, 9), opt("b", 1, 8), opt("a", 2, 7)]
    for policy in ("hungarian", "milp", "rolling"):
        result, fail = choose(options, policy, 4, 2.0)
        assert not fail and sum(o.utility for o in result) == 15
    assert choose(options, "milp", 1, 1) == ([], False)
    assert choose(options, "milp", 4, 0) == ([options[0]], True)
    monkeypatch.setattr(
        "fireline.contain.planning.milp", lambda *a, **k: type("Failed", (), {"success": False})
    )
    assert choose(options, "milp", 4, 2)[1]


def test_invalid_predictions():
    for x in (None, object()):
        p, u, g, s = signals(x, np.full((64, 64), np.nan), 0)
        assert not (p.any() or u.any() or g or s.any())
