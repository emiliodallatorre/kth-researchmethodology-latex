"""Run a short, headless foundation trial."""

import argparse
import json
from dataclasses import asdict

from drone_swarm_sim.trial import run_trial


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a nominal non-cooperative trial")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--drones", type=int, default=5)
    parser.add_argument("--steps", type=int, default=100)
    args = parser.parse_args()
    result = asdict(run_trial(args.seed, args.drones, args.steps))
    result["estimates"] = {key: value.tolist() for key, value in result["estimates"].items()}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
