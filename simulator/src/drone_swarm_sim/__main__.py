"""Run a short, headless foundation trial."""

import argparse
import json
from dataclasses import asdict

from drone_swarm_sim.sim.failures import FailureConfig
from drone_swarm_sim.sim.trial import run_trial


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a headless baseline trial")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--drones", type=int, default=5)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--strategy", choices=["non_cooperative", "centralized", "decentralized"], default="non_cooperative")
    parser.add_argument("--communication-radius", type=float, default=8.0)
    parser.add_argument("--d-max", type=float, default=100.0)
    parser.add_argument("--failure", choices=["nominal", "random", "targeted", "coordinator"], default="nominal")
    parser.add_argument("--failure-step", type=int)
    args = parser.parse_args()
    result = asdict(run_trial(args.seed, args.drones, args.steps, strategy=args.strategy,
                              failure=FailureConfig(args.failure, args.failure_step),
                              communication_radius=args.communication_radius, d_max=args.d_max))
    result["estimates"] = {key: value.tolist() for key, value in result["estimates"].items()}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
