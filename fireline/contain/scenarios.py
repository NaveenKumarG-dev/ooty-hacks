"""Predeclared research fixtures. Historical cases use only 2019 training starts."""

from dataclasses import dataclass
from pathlib import Path
import json, hashlib
import numpy as np
from fireline.predictive import Predictor, environmental_vulnerability
from fireline.predictive.inputs import engines, WX_KEYS
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from .units import SPECS, Agent, State, WATER, RET, LINE
from .navigation import Terrain
from .simulation import Settings, Simulation
from .planning import POLICIES

SYNTH = (
    "slow",
    "wind",
    "veer",
    "clusters",
    "limited",
    "exhaustion",
    "inaccessible",
    "breach",
    "assets",
    "boundary",
    "outage",
    "infeasible",
    "pocket",
    "corridor",
)
HIST = (
    "AZ3326110999720190625",
    "AZ3525811164320190721",
    "CA4186612267020190905",
    "NM3361010740620190713",
)
ROOT = Path("artifacts/models/phase3_v1")


@dataclass
class Case:
    name: str
    scenario: SimulationScenario
    terrain: Terrain
    fleet: list[Agent]
    depot: dict[str, int]
    weather: list[WeatherState]
    prediction: object
    prevent: np.ndarray | None
    settings: Settings
    params: dict

    def start(self, engine: str, policy: str, record=False) -> Simulation:
        model = engines(self.params)[{"aniso": 1, "grouped": 2}[engine]]
        env = WildfireSimEnv(self.scenario, model, seed=2026)
        if self.name == "breach":
            rows = [r for r in range(19, 46) if r != 32]
            env.apply_intervention(LINE, rows, [33] * len(rows))
        return Simulation(
            env,
            self.terrain,
            self.fleet,
            self.depot,
            policy,
            self.settings,
            self.prediction,
            self.prevent,
            record,
        )


def field(value):
    return np.full((64, 64), value, np.float32)


def synthetic(name: str):
    if name not in SYNTH:
        raise ValueError(name)
    r, c = np.indices((64, 64))
    seed = (r == 32) & (c == (62 if name == "boundary" else 32))
    if name == "clusters":
        seed[23, 39] = True
    fuel = field(102)
    if name == "pocket":
        fuel[:] = 99
        fuel[32, 32:35] = 102
    if name == "corridor":
        fuel[:] = 99
        fuel[32, 24:50] = 102
    slope = field(3)
    if name == "inaccessible":
        slope[:, 34:40] = 55
    sc = SimulationScenario(field(500), slope, field(270), fuel, seed)

    def wx(d):
        speed = {
            "slow": 1,
            "wind": 21,
            "veer": 18,
            "breach": 22,
            "boundary": 20,
            "pocket": 4,
            "corridor": 12,
        }.get(name, 10)
        return WeatherState(
            *map(field, (speed, d, 11 if name == "slow" else 5, 8, 11, 55, 80)), temperature_c=field(30)
        )

    return sc, [wx(270), wx(0 if name == "veer" else 270)], None


def historical(name: str):
    if name not in HIST:
        raise ValueError("2019 allow-list required")
    import pandas as pd

    row = pd.read_csv("reports/phase_2_1/inputs.csv").set_index("event_id").loc[name]
    if row.year != 2019 or row.split != "train" or row.cohort != "wildfire_only":
        raise ValueError("Split mismatch")
    p = Path("artifacts/processed/compact_conus/historical") / f"pyrostack_{name}_g64x64_100m.npz"
    meta = p.with_suffix(".json")
    for path, digest in [(p, row.npz_sha256), (meta, row.sidecar_sha256)]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Input changed")
    inc = _load_incident_for_sim(p, meta)
    i = weather_index(inc["wx_ts"], inc["fire_ts"][0])
    wx = WeatherState(*(inc["wx_stack"][k][i] for k in WX_KEYS))
    with np.load(p) as z:
        frp = np.nan_to_num(
            z["fire_data"][0, json.loads(meta.read_text())["fire_channels"].index("frp_w_m2")]
        )
    return inc["scenario"], [wx, wx], frp


def build(name: str, models: Predictor | None, settings=Settings()) -> Case:
    sc, weather, frp = historical(name) if name in HIST else synthetic(name)
    r, c = np.indices((64, 64))
    valid = np.isfinite(sc.slope_deg) & np.isfinite(sc.elevation_m)
    if sc.operational_valid_mask is not None:
        valid &= sc.operational_valid_mask
    assets = field(0)
    assets[29:36, 34:41] = 5 if name == "assets" else 1
    roads = (r == 36) | (c == 28)
    water = sc.fuel_code_40 == 98
    if name == "inaccessible":
        water |= r == 35
    blocked = np.zeros_like(valid)
    if name == "infeasible":
        blocked = (r != 36) | (c != 28)
    terrain = Terrain(sc.slope_deg, valid, roads, water, blocked, assets)
    fleet = []
    for i, kind in enumerate(SPECS):
        if name in ("limited", "infeasible") and i > 0:
            continue
        if name == "exhaustion" and kind != "engine":
            continue
        ok = np.isfinite(terrain.cost(SPECS[kind], sc.initial_fire_mask))
        if not ok.any():
            continue
        pos = np.unravel_index(
            np.argmin(np.where(ok, (r - 36) ** 2 + (c - 28 - i) ** 2, np.inf)), r.shape
        )
        fleet.append(Agent(f"{kind}-1", kind, tuple(map(int, pos))))
    if name == "outage":
        fleet[1].state = State.OUT
    depot = {LINE: 12, WATER: 8000, RET: 4000} if name not in ("exhaustion", "limited") else {}
    wx = weather[0]
    pred = models.predict(sc, wx, frp, hours=12) if models is not None else None
    prevent = None
    if name in SYNTH and name != "pocket":
        prevent = environmental_vulnerability(
            fuel_model_40=sc.fuel_code_40,
            slope_deg=sc.slope_deg,
            dead_fm_1h_pct=wx.dead_fm_1h_pct,
            wind_speed_ms=wx.wind_speed_ms,
            temperature_c=wx.temperature_c,
            precipitation_24h_mm=field(0),
        ).relative_percentile
    params = json.loads(Path("reports/phase_3/training.json").read_text())["config"]["physics"]
    return Case(name, sc, terrain, fleet, depot, weather, pred, prevent, settings, params)


def compare(case: Case, engine: str, policies=POLICIES) -> list[dict]:
    rows = []
    for policy in dict.fromkeys(("none", *policies)):
        sim = case.start(engine, policy)
        for i in range(case.settings.horizon):
            if case.name == "outage" and i == 14 and sim.units:
                sim.unavailable("dozer-1")
            sim.step(case.weather[int(i >= case.settings.horizon // 2)])
        row = sim.metrics()
        ref = rows[0]["burned_km2"] if rows else row["burned_km2"]
        rows.append(
            dict(
                case=case.name,
                engine=engine,
                avoided_km2=ref - row["burned_km2"],
                reduction_pct=100 * (ref - row["burned_km2"]) / ref,
                **row,
            )
        )
    return rows
