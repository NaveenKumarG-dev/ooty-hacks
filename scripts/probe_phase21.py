"""Run once per code version. No historical inputs."""

from pathlib import Path
import json
import sys
import numpy as np

old = "--original" in sys.argv
if old:
    sys.path.insert(0, str(Path("artifacts/benchmarks/p2snapshot").resolve()))
from fireline.react import models
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv

if old != ("p2snapshot" in Path(models.__file__).parts):
    raise RuntimeError("Wrong source version")


def simple_run(size, steps, speed, wall=False):
    a = np.zeros((size, size))
    src = a.astype(bool)
    src[size // 2, size // 2] = True
    sc = SimulationScenario(a, a, a, a + 102, src)
    env = WildfireSimEnv(sc, models.IsotropicCAModel(speed), n_substeps=steps)
    if wall:
        env.apply_intervention("control_line", np.arange(size), [size // 2 + 1] * size)
    for _ in range(6):
        env.step(WeatherState(*[a] * 7))
    return env


def competing():
    arr = np.array([[0.0, np.inf, 0.0]], dtype=np.float32 if old else float)
    progress = np.zeros((1, 3) if old else (16, 1, 3))
    u = np.ones_like(arr)
    for i in range(3):
        speed = np.array([[1.0, 1.0, 0.01]]) if i == 0 else np.array([[0.01, 1.0, 1.0]])
        models._advance_travel_time_wavefront(
            arr, progress, u > 0, speed, u * 0, u, u * 0, float(i), i + 1.0, 100.0
        )
    return float(arr[0, 1])


if __name__ == "__main__":
    a, b = [simple_run(33, n, 0.23).arrival_time_min for n in (1, 7)]
    both = np.isfinite(a) & np.isfinite(b)
    out = dict(
        wall_leaks=int(simple_run(15, 1, 0.5, True).burned_or_burning_mask[:, 9:].sum()),
        step_disagreements=int((np.isfinite(a) != np.isfinite(b)).sum()),
        max_common_delta_minutes=float(abs(a[both] - b[both]).max()),
        competing_minutes=competing(),
    )
    version = "original" if old else "revised"
    print(version, out)
    Path(f"reports/phase_2_1/{version}_probe.json").write_text(json.dumps(out, indent=2))
