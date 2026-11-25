"""Reproducible, explicitly configured headless trial batches."""

import argparse
import csv
import hashlib
import json
import math
import subprocess
from dataclasses import asdict, dataclass, fields
from itertools import product
from pathlib import Path
from typing import Any

from swarm_sim.config import SimulationConfig

from drone_swarm_sim.failures import FailureConfig
from drone_swarm_sim.recording import JsonlEvents, Trajectory
from drone_swarm_sim.sensing import SensingConfig
from drone_swarm_sim.trial import TrialResult, run_trial

STRATEGIES = ("non_cooperative", "centralized", "decentralized")
FAILURES = ("nominal", "random", "targeted", "coordinator")
MESSAGE_TYPES = ("heartbeat", "state_report", "assignment", "completion", "announce",
                 "bid", "award", "consensus", "observation")


def _integer_list(value: Any, name: str, minimum: int) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{name} must be a non-empty list")
    if any(type(item) is not int or item < minimum for item in value) or len(set(value)) != len(value):
        raise ValueError(f"{name} must contain distinct integers >= {minimum}")
    return tuple(value)


def _choices(value: Any, name: str, allowed: tuple[str, ...]) -> tuple[str, ...]:
    if not isinstance(value, list) or not value or any(item not in allowed for item in value):
        raise ValueError(f"{name} must contain supported values")
    if len(set(value)) != len(value):
        raise ValueError(f"{name} must not contain duplicates")
    return tuple(value)


def _steps(value: Any, name: str, sizes: tuple[int, ...], minimum: int) -> dict[int, int]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must map each swarm size to an integer step count")
    if set(value) != {str(size) for size in sizes}:
        raise ValueError(f"{name} must contain exactly the configured swarm sizes")
    if any(type(step) is not int or step < minimum for step in value.values()):
        raise ValueError(f"{name} values must be integers >= {minimum}")
    return {size: value[str(size)] for size in sizes}


@dataclass(frozen=True)
class BatchConfig:
    seeds: tuple[int, ...]
    swarm_sizes: tuple[int, ...]
    strategies: tuple[str, ...]
    failure_conditions: tuple[str, ...]
    communication_radii: tuple[float, ...]
    max_steps: dict[int, int]
    failure_steps: dict[int, int]
    sensing: SensingConfig
    movement: SimulationConfig
    heartbeat_steps: int
    timeout_steps: int

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BatchConfig":
        if not isinstance(data, dict):
            raise ValueError("configuration must be a JSON object")
        allowed = {"seeds", "swarm_sizes", "strategies", "failure_conditions", "communication_radii",
                   "max_steps", "failure_steps", "sensing", "movement", "heartbeat_steps", "timeout_steps"}
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown configuration fields: {sorted(unknown)}")
        seeds = _integer_list(data.get("seeds"), "seeds", 0)
        sizes = _integer_list(data.get("swarm_sizes"), "swarm_sizes", 1)
        strategies = _choices(data.get("strategies", list(STRATEGIES)), "strategies", STRATEGIES)
        failures = _choices(data.get("failure_conditions", ["nominal"]), "failure_conditions", FAILURES)
        raw_radii = data.get("communication_radii", [4, 8, 16])
        if (not isinstance(raw_radii, list) or not raw_radii
                or any(type(radius) not in (int, float) or not math.isfinite(radius) or radius <= 0
                       for radius in raw_radii)
                or len(set(raw_radii)) != len(raw_radii)):
            raise ValueError("communication_radii must contain distinct positive finite numbers")
        max_steps = _steps(data.get("max_steps"), "max_steps", sizes, 1)
        if any(condition != "nominal" for condition in failures):
            failure_steps = _steps(data.get("failure_steps"), "failure_steps", sizes, 0)
        else:
            failure_steps = (_steps(data["failure_steps"], "failure_steps", sizes, 0)
                             if "failure_steps" in data else {})
        sensing_data = data.get("sensing", {})
        movement_data = data.get("movement", {})
        if not isinstance(sensing_data, dict) or not isinstance(movement_data, dict):
            raise ValueError("sensing and movement must be JSON objects")
        if set(sensing_data) - {item.name for item in fields(SensingConfig)}:
            raise ValueError("unknown sensing parameter")
        if set(movement_data) - {item.name for item in fields(SimulationConfig)}:
            raise ValueError("unknown movement parameter")
        if any(type(value) not in (int, float) or not math.isfinite(value)
               for value in [*sensing_data.values(), *movement_data.values()]):
            raise ValueError("sensing and movement parameters must be finite numbers")
        sensing = SensingConfig(**sensing_data)
        movement = SimulationConfig(**movement_data)
        positive = ("dt", "max_speed", "max_acceleration", "neighbor_radius", "collision_radius",
                    "safety_radius", "separation_radius", "obstacle_influence")
        if any(getattr(movement, name) <= 0 for name in positive):
            raise ValueError("movement time step, limits and radii must be positive")
        if any(getattr(movement, item.name) < 0 for item in fields(movement) if item.name.endswith("_weight")):
            raise ValueError("movement weights must be non-negative")
        if movement.obstacle_clearance < 0:
            raise ValueError("obstacle clearance must be non-negative")
        heartbeat = data.get("heartbeat_steps", 5)
        timeout = data.get("timeout_steps", 15)
        if any(type(item) is not int or item < 1 for item in (heartbeat, timeout)):
            raise ValueError("heartbeat_steps and timeout_steps must be positive integers")
        return cls(seeds, sizes, strategies, failures, tuple(float(r) for r in raw_radii),
                   max_steps, failure_steps, sensing, movement, heartbeat, timeout)


@dataclass(frozen=True)
class CodeVersion:
    commit: str
    dirty: bool


def code_version() -> CodeVersion:
    repo = Path(__file__).resolve().parents[2]
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()
    return CodeVersion(git("rev-parse", "--verify", "HEAD"), bool(git("status", "--porcelain")))


def trial_configs(config: BatchConfig):
    for seed, size, strategy, condition in product(
        config.seeds, config.swarm_sizes, config.strategies, config.failure_conditions
    ):
        radii = config.communication_radii if strategy == "decentralized" else (None,)
        for radius in radii:
            yield {
                "seed": seed, "N": size, "strategy": strategy, "R_c": radius,
                "failure_condition": condition,
                "failure_step": None if condition == "nominal" else config.failure_steps[size],
                "max_steps": config.max_steps[size], "sensing": asdict(config.sensing),
                "movement": asdict(config.movement), "heartbeat_steps": config.heartbeat_steps,
                "timeout_steps": config.timeout_steps,
            }


def configuration_hash(config: dict[str, Any]) -> str:
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def result_row(spec: dict[str, Any], result: TrialResult, version: CodeVersion) -> dict[str, Any]:
    row: dict[str, Any] = {
        "seed": spec["seed"], "N": spec["N"], "strategy": spec["strategy"], "R_c": spec["R_c"],
        "failure_condition": spec["failure_condition"], "failure_step": spec["failure_step"],
        "failed_drone_id": result.failed_drone_id, "failure_injected": result.failure_injected,
        "code_version": version.commit, "code_dirty": version.dirty,
        "configuration_hash": configuration_hash(spec), "completed": result.completed,
        "T_mission": result.mission_time, "R_comp": result.completion_rate, "D_total": result.distance,
        "workload_cv": result.workload_cv, "workloads": json.dumps(result.workloads, sort_keys=True),
        "unattributed_completions": result.unattributed_completions,
        "M_comm_messages": result.messages, "M_comm_bytes": result.message_bytes,
        "M_comm_messages_per_task": result.messages / result.total_targets,
        "M_comm_bytes_per_task": result.message_bytes / result.total_targets,
        "localization_rmse": result.localization_rmse, "localization_count": result.localization_count,
        "T_one_third": result.one_third_time,
        "completion_steps": json.dumps(result.completion_steps, sort_keys=True),
        "collision_count": result.collisions, "minimum_separation": result.minimum_separation,
        "safety_overrides": result.safety_overrides, "auction_rounds": result.auction_rounds,
        "reauctions": result.reauctions, "conflicts_detected": result.conflicts_detected,
        "conflicts_resolved": result.conflicts_resolved, "detection_latency": result.detection_latency,
        "consensus_rounds": json.dumps(result.consensus_rounds), "steps": result.steps,
        "completed_targets": result.completed_targets, "total_targets": result.total_targets,
    }
    for message_type in MESSAGE_TYPES:
        row[f"messages_{message_type}"] = result.messages_by_type.get(message_type, 0)
        row[f"bytes_{message_type}"] = result.message_bytes_by_type.get(message_type, 0)
    return row


def run_batch(config: BatchConfig, output: Path, version: CodeVersion, *, record: bool = False) -> int:
    output.mkdir(parents=True, exist_ok=True)
    count = 0
    with ((output / "trials.csv").open("x", encoding="utf-8", newline="") as stream,
          (output / "configurations.jsonl").open("x", encoding="utf-8") as configurations):
        writer = None
        for spec in trial_configs(config):
            kwargs = {
                "seed": spec["seed"], "drones": spec["N"], "max_steps": spec["max_steps"],
                "strategy": spec["strategy"],
                "failure": FailureConfig(spec["failure_condition"], spec["failure_step"]),
                "sensing": config.sensing, "movement": config.movement,
                "heartbeat_steps": config.heartbeat_steps, "timeout_steps": config.timeout_steps,
                "communication_radius": spec["R_c"] if spec["R_c"] is not None else 8.0,
            }
            if record:
                events_dir, trajectory_dir = output / "events", output / "trajectories"
                events_dir.mkdir(exist_ok=True)
                trajectory_dir.mkdir(exist_ok=True)
                trial_id = configuration_hash(spec)
                trajectory = Trajectory(spec["N"])
                with (events_dir / f"{trial_id}.jsonl").open("x", encoding="utf-8") as events:
                    result = run_trial(**kwargs, event_sink=JsonlEvents(events), trajectory=trajectory)
                with (trajectory_dir / f"{trial_id}.npz").open("xb") as trajectory_file:
                    trajectory.save(trajectory_file)
            else:
                result = run_trial(**kwargs)
            row = result_row(spec, result, version)
            configurations.write(json.dumps({"configuration_hash": row["configuration_hash"],
                                             "configuration": spec}, sort_keys=True,
                                            separators=(",", ":"), allow_nan=False) + "\n")
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            stream.flush()
            configurations.flush()
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an explicitly configured trial batch")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--record", action="store_true", help="write event logs and trajectories")
    args = parser.parse_args()
    config = BatchConfig.from_dict(json.loads(args.config.read_text(encoding="utf-8")))
    version = code_version()
    count = run_batch(config, args.output, version, record=args.record)
    print(f"Wrote {count} trials to {args.output / 'trials.csv'}")


if __name__ == "__main__":
    main()
