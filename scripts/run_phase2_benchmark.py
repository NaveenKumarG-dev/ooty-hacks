"""Run Phase 2 calibration, validation benchmarking, ablations, and figures."""

from fireline.core.config import FirelineConfig
from fireline.react.benchmark import run_phase2_benchmark

if __name__ == "__main__":
    run_phase2_benchmark(FirelineConfig.load(), max_feds_horizon=4)
