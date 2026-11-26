"""Run a short, headless foundation trial."""

import argparse
import json
from dataclasses import asdict

from drone_swarm_sim.sim.failures import FailureConfig, progress_threshold
from drone_swarm_sim.sim.trial import run_trial


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a headless baseline trial")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--drones", type=int, default=5)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--strategy", choices=["non_cooperative", "centralized", "decentralized"], default="non_cooperative")
    parser.add_argument("--communication-radius", type=float, default=8.0)
    parser.add_argument("--d-max", type=float, default=None,
                        help="nominal flight range for battery-weighted costs; omit to disable")
    parser.add_argument("--failure", choices=["nominal", "random", "targeted", "coordinator"], default="nominal")
    parser.add_argument("--failure-step", type=int,
                        help="inject at this step instead of after one third of the tasks are complete")
    parser.add_argument("--damping-rate", type=float, default=0.0,
                        help="linear velocity drag per simulation time unit")
    args = parser.parse_args()
    if args.failure == "nominal":
        failure = FailureConfig()
    elif args.failure_step is not None:
        failure = FailureConfig(args.failure, step=args.failure_step)
    else:
        failure = FailureConfig(args.failure, after_completions=progress_threshold(2 * args.drones))
    result = asdict(run_trial(args.seed, args.drones, args.steps, strategy=args.strategy,
                              failure=failure,
                              communication_radius=args.communication_radius, d_max=args.d_max,
                              damping_rate=args.damping_rate))
    result["estimates"] = {key: value.tolist() for key, value in result["estimates"].items()}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
