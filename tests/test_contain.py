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
