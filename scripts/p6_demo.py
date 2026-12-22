"""Portable development demo. Run as a standalone process, never import it in an API worker."""

from time import perf_counter

START = perf_counter()
import argparse
import json
import os
import sys
from pathlib import Path
from statistics import median
import platform
import hashlib

INPUTS = Path("integration/phase6/inputs")
CASES = ["model_ar35846_2019", "active_slow_fire", "rapid_propagation", "firefighting_intervention"]


def encode(x):
    return json.dumps(x, allow_nan=False, separators=(",", ":")).encode()


def offline():
    os.environ.update(
        CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PROJ_NETWORK="OFF"
    )

    def audit(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            raise RuntimeError("Demo forbids network access")

    sys.addaudithook(audit)


def run(output):
    offline()
    import psutil, torch
    from fireline.integration import Pipeline, IntegrationError

    torch.set_num_threads(2)
    if torch.cuda.is_available():
        raise RuntimeError("Device isolation failed")
    proc = psutil.Process()
    rss = lambda: round(proc.memory_info().rss / 2**20, 2)

    def now(t):
        return round(1000 * (perf_counter() - t), 3)

    def write(name, obj):
        path = output / (name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode(obj))

    def stats(values):
        values = sorted(values)
        return dict(
            n=len(values),
            median_ms=round(median(values), 3),
            p95_ms=values[int(0.95 * len(values) - 1e-10)],
            max_ms=max(values),
        )

    data = dict(
        python=platform.python_version(),
        platform=platform.system(),
        torch=torch.__version__,
        device="cpu",
        threads=2,
        network="Python audit blocks connect, getaddrinfo and sendto. PROJ network off.",
        import_ms=now(START),
        import_rss_mib=rss(),
        scenarios=[],
    )
    t = perf_counter()
    with Pipeline() as api:
        data.update(init_ms=now(t), init_rss_mib=rss(), release=api.capabilities()["sha256"])
        write("health", api.health())
        write("capabilities", api.capabilities())
        for case in CASES:
            print("Running", case, flush=True)
            env = json.loads((INPUTS / (case + ".json")).read_bytes())
            t = perf_counter()
            source = api.register(env)
            row = dict(
                scenario=case, origin=env["data_origin"], register_ms=now(t), input_bytes=len(encode(env))
            )
            q = dict(scenario_id=case)
            timers = {}

            def timed(k, fn, n):
                times = []
                for _ in range(n):
                    t = perf_counter()
                    res = fn()
                    times.append(now(t))
                timers[k] = stats(times)
                return res

            prevent = timed("prevent", lambda: api.prevent(q), 3)
            t = perf_counter()
            forecast = api.forecast(q)
            row["first_react_ms"] = now(t)
            forecast = timed("react48", lambda: api.forecast(q), 3)
            r = dict(**q, max_steps=72)
            sim = timed("create", lambda: api.simulation(r), 2)
            init = sim.snapshot()
            action = sim.transition(dict(action="start"))
            steps = []
            frames = []
            previous = {u["agent_id"]: (u["row"], u["col"]) for u in sim.inventory()["agents"]}
            moves = 0
            for i in range(72):
                t = perf_counter()
                state = sim.step()
                steps.append(now(t))
                plan = sim.contain()
                positions = {u["agent_id"]: (u["row"], u["col"]) for u in plan["agents"]}
                moves += sum(previous[k] != pos for k, pos in positions.items())
                previous = positions
                frames.append(dict(step_index=i + 1, agents=plan["agents"], metrics=plan["metrics"]))
                if i == 0:
                    first_event = sim.frame()
                    first_plan = plan
            timers["paired_step"] = stats(steps)
            timers["planning_tick"] = stats(steps[::6])
            row.update(
                timing=timers,
                steps_ms=round(sum(steps), 3),
                agent_position_changes=moves,
                forecast_new_cells=[v["new_burned_cells"] for v in forecast["horizons"]],
                issue=source["forecast_issue_time_utc"],
                valid_ranks=prevent["valid_cell_count"],
            )
            comparison = sim.compare()
            row.update(
                comparison=comparison,
                water_l=comparison["treated"]["water_l"],
                applied=len(sim.snapshot()["interventions_applied"]),
                rss_mib=rss(),
            )
            payloads = dict(
                prevent=prevent,
                react=forecast,
                snapshot=sim.snapshot(),
                contain=plan,
                history=sim.history(),
                delta=first_event,
                layers=sim.layers(),
                state=state,
            )
            row["bytes"] = {k: len(encode(obj)) for k, obj in payloads.items()}
            timed("encode_react", lambda: encode(forecast), 5)
            write(case + "/compare", comparison)
            if case in (CASES[0], CASES[-1]):
                for k, obj in payloads.items():
                    write(case + "/" + k, obj)
                write(case + "/initial", init)
                write(case + "/action", action)
                write(case + "/first_plan", first_plan)
                write(case + "/timeline", frames)
                geo = api.forecast(dict(**q, include_geojson_perimeters=True))
                write(case + "/forecast_layers", [h["perimeter_geojson"] for h in geo["horizons"]])
                assert [h["new_burn_mask"] for h in geo["horizons"]] == [
                    h["new_burn_mask"] for h in forecast["horizons"]
                ]
            else:
                write(case + "/layers", payloads["layers"])
            if case == CASES[-1]:
                write("synthetic_mock/contain", sim.contain(legacy_synthetic=True))
                write("synthetic_mock/delta", {**first_event, "data_origin": "synthetic_mock"})
                write(
                    "synthetic_mock/inputs",
                    dict(
                        prevent=q,
                        forecast=q,
                        create=r,
                        step={"steps": 1},
                        start={"action": "start"},
                        intervention={
                            "agent_id": "hand_crew-1",
                            "action_type": "control_line",
                            "rows": [36],
                            "cols": [28],
                        },
                    ),
                )
                assert moves > 0 and row["applied"] > 0
            data["scenarios"].append(row)
        for name, fn in {
            "invalid": lambda: api.forecast({"scenario_id": case, "max_horizon_hours": 13}),
            "unknown": lambda: api.environment("unknown"),
            "locked": lambda: api.environment("holdout"),
            "conflict": lambda: sim.step(),
            "unsupported": api.ignition_probability,
        }.items():
            try:
                fn()
            except IntegrationError as exc:
                write("errors/" + name, exc.body)
            else:
                raise AssertionError(name)
        write("catalog", api.scenarios())
        data.update(
            peak_rss_mib=round(getattr(proc.memory_info(), "peak_wset", proc.memory_info().rss) / 2**20, 2),
            peak_method=(
                "process peak working set"
                if hasattr(proc.memory_info(), "peak_wset")
                else "final process RSS"
            ),
            wall_s=round(perf_counter() - START, 3),
        )
        write("benchmark", data)
        print("Offline workflows passed", len(CASES), data["peak_rss_mib"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("phase6-demo"))
    path = p.parse_args().output
    path.mkdir(parents=True, exist_ok=False)
    run(path)
