"""Time the Numba kernels against their pure Python versions.

Usage: python -m drone_swarm_sim.experiments.kernel_benchmark --output results/kernel-benchmark
"""

import argparse
import csv
import platform
import timeit
from pathlib import Path

import numba
import numpy as np

from drone_swarm_sim.sim.kernels import _sensing_range, pairwise_distances

SIZES = (5, 10, 20, 200)
TOLERANCE = 1e-12


def _best_time(function, *args, budget=2000):
    number = max(1, budget // len(args[0]))
    return min(timeit.repeat(lambda: function(*args), number=number, repeat=5)) / number


def run(seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for drones in SIZES:
        positions = rng.uniform(-10.0, 10.0, (drones, 2))
        targets = rng.uniform(-10.0, 10.0, (2 * drones, 2))
        kernels = {
            "pairwise_distances": (pairwise_distances, (positions,)),
            "sensing_range": (_sensing_range, (positions, targets, 1.2, TOLERANCE)),
        }
        for name, (kernel, args) in kernels.items():
            kernel(*args)  # compile before timing
            compiled = _best_time(kernel, *args)
            python = _best_time(kernel.py_func, *args)
            rows.append({
                "kernel": name,
                "drones": drones,
                "targets": 2 * drones,
                "numba_us": round(compiled * 1e6, 2),
                "python_us": round(python * 1e6, 2),
                "speedup": round(python / compiled, 1),
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = run()
    with open(args.output / "kernels.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.output / "environment.txt").write_text(
        f"python {platform.python_version()}\nnumba {numba.__version__}\n"
        f"numpy {np.__version__}\nmachine {platform.machine()}\n"
    )
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
