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


from test_react_physics import _make_uniform_scenario, _make_uniform_weather
from fireline.react.environment import WildfireSimEnv
from fireline.react.models import AnisotropicCAModel
from fireline.contain.simulation import Simulation, Settings, settled
from fireline.contain.units import WATER, RET
from dataclasses import replace
from fireline.contain.units import SPECS

wx = _make_uniform_weather()


def episode(kind="dozer", pos=(32, 33), rate=0.025, **kw):
    sc = _make_uniform_scenario()
    env = WildfireSimEnv(sc, AnisotropicCAModel(rate), seed=2026)
    agents = [Agent("A", kind, pos)] if kind else []
    return Simulation(env, terrain(), agents, {LINE: 2, WATER: 1000, RET: 2000}, **kw)


@pytest.mark.parametrize("kind,action", [("dozer", LINE), ("engine", WATER), ("air_tanker", RET)])
def test_causal_checkpoint(kind, action):
    sim = episode(kind)
    base = episode(None)
    t = sim.request("A", action, (32, 33), wx)
    for i in range(t.duration):
        assert not sim.events
        sim.step(wx)
        base.step(wx)
        np.testing.assert_array_equal(sim.env.arrival_time_min, base.env.arrival_time_min)
    assert sim.events[0]["step_index"] == t.duration
    assert sim.units["A"].state == State.COOL
    with pytest.raises(ValueError):
        sim.request("A", action, (32, 34), wx)
    saved = sim.checkpoint()
    sim.unavailable("A")
    for _ in range(12):
        sim.step(wx)
        base.step(wx)
    assert sim.env.arrival_time_min[32, 33] > base.env.arrival_time_min[32, 33]
    end = sim.env.arrival_time_min.copy()
    sim.restore(saved)
    sim.unavailable("A")
    for _ in range(12):
        sim.step(wx)
    np.testing.assert_array_equal(end, sim.env.arrival_time_min)
    assert sim.playback(0)["step"] == 0
    assert sim.units["A"].consumed == SPECS[kind].dose
    if action == WATER:
        assert 0 < sim.env.interventions.water_moisture_bonus_pct[32, 33] < 65
    if action == RET:
        assert 0.09 < sim.env.interventions.retardant_damping[32, 33] < 1


def test_resupply_conservation_and_conflict():
    sim = episode("engine", (20, 20))
    a = sim.units["A"]
    a.stock = 0
    a.consumed = a.spec.capacity
    sim.request("A", "refill", a.base, wx)
    assert sim.depot[WATER] == 0
    sim.step(wx)
    assert a.stock == 0 and a.state == State.REFILL
    sim.step(wx)
    assert a.stock == 1000 and a.state == State.IDLE
    with pytest.raises(ValueError):
        sim.request("A", LINE, (20, 21), wx)
    sim.request("A", WATER, (20, 21), wx)
    sim.step(wx)
    assert len(sim.events) == 0 and a.pos == (20, 21)
    sim.step(wx)
    assert a.stock == 0
    for _ in range(3):
        sim.step(wx)
    assert a.state == State.EMPTY


def test_boundary_and_inflight():
    sim = episode(None)
    sim.env.state[32, 32] = 2
    sim.env.cell_progress[1, 32, 32] = 0.1
    assert not settled(sim.env)
    sim.env.cell_progress.fill(0)
    assert settled(sim.env)
    sim.env.boundary_contact_steps = 1
    assert not settled(sim.env)


def test_replan_and_budget():
    sim = episode("hand_crew", (22, 22), cfg=Settings(budget=20))
    sim.request("A", LINE, (22, 26), wx)
    sim.map.blocked[22, 23] = True
    sim.step(wx)
    assert sim.reroutes == 1 and sim.units["A"].pos != (22, 23)
    assert not sim.events
    with pytest.raises(ValueError):
        episode(cfg=Settings(budget=1)).request("A", LINE, (32, 33), wx)


def test_exhausted_withdrawal():
    sim = episode("engine", (32, 33), cfg=Settings(budget=0))
    a = sim.units["A"]
    a.stock = 0
    a.consumed = a.spec.capacity
    a.state = State.EMPTY
    sim.eta[32, 33] = 7
    sim.withdraw()
    assert a.task.purpose == "withdrawal" and sim.escape_left["A"] < 24 and sim.left == 0
    assert a.route
    sim.step(wx)
    assert a.distance_m > 0


def test_strategies_and_boundary():
    from fireline.contain.scenarios import build, compare, POLICIES, historical

    with pytest.raises(ValueError):
        historical("unknown")
    case = build("boundary", None, Settings(horizon=10))
    rows = compare(case, "aniso")
    assert len(rows) == len(POLICIES)
    assert rows[0]["tasks"] == 0
    assert all(row["steps"] == 10 and not row["contained"] for row in rows)
    assert all(row["budget_used"] <= 220 for row in rows)
