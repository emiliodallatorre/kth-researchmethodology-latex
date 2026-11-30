"""Reproducible, explicitly configured headless trial batches."""

import argparse
import csv
import fcntl
import hashlib
import json
import math
import os
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, fields
from itertools import product
from pathlib import Path
from typing import Any

from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.costs import validate_d_max
from drone_swarm_sim.sim.failures import FailureConfig, failure_count, progress_schedule, progress_threshold
from drone_swarm_sim.sim.recording import JsonlEvents, Trajectory
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.sim.trial import TrialResult, run_trial

STRATEGIES = ("non_cooperative", "centralized", "decentralized")
FAILURES = ("nominal", "random", "targeted", "coordinator", "multiple")
TRIGGERS = ("progress", "step")
# Planned decentralized communication radii; the middle level is the reference for the RQ models.
COMMUNICATION_RADII = (2.0, 4.0, 8.0)
REFERENCE_RADIUS = 8.0
MESSAGE_TYPES = ("heartbeat", "state_report", "assignment", "completion", "consensus", "evidence")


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
    failure_trigger: str
    failure_steps: dict[int, int]
    sensing: SensingConfig
    movement: SimulationConfig
    heartbeat_steps: int
    timeout_steps: int
    d_max: float | None
    damping_rate: float = 0.0
    # Ranges of the centralized station; None means the station reaches every drone.
    station_ranges: tuple[float | None, ...] = (None,)
    # Fractions of the swarm that fail in the "multiple" condition.
    failure_fractions: tuple[float, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BatchConfig":
        if not isinstance(data, dict):
            raise ValueError("configuration must be a JSON object")
        allowed = {"seeds", "swarm_sizes", "strategies", "failure_conditions", "communication_radii",
                   "max_steps", "failure_trigger", "failure_steps", "sensing", "movement", "heartbeat_steps", "timeout_steps",
                   "d_max", "damping_rate", "station_ranges", "failure_fractions"}
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown configuration fields: {sorted(unknown)}")
        seeds = _integer_list(data.get("seeds"), "seeds", 0)
        sizes = _integer_list(data.get("swarm_sizes"), "swarm_sizes", 1)
        strategies = _choices(data.get("strategies", list(STRATEGIES)), "strategies", STRATEGIES)
        failures = _choices(data.get("failure_conditions", ["nominal"]), "failure_conditions", FAILURES)
        raw_radii = data.get("communication_radii", list(COMMUNICATION_RADII))
        if (not isinstance(raw_radii, list) or not raw_radii
                or any(type(radius) not in (int, float) or not math.isfinite(radius) or radius <= 0
                       for radius in raw_radii)
                or len(set(raw_radii)) != len(raw_radii)):
            raise ValueError("communication_radii must contain distinct positive finite numbers")
        max_steps = _steps(data.get("max_steps"), "max_steps", sizes, 1)
        trigger = data.get("failure_trigger", "progress")
        if trigger not in TRIGGERS:
            raise ValueError("failure_trigger must be 'progress' or 'step'")
        if trigger == "step" and any(condition != "nominal" for condition in failures):
            failure_steps = _steps(data.get("failure_steps"), "failure_steps", sizes, 0)
        elif trigger == "step":
            failure_steps = (_steps(data["failure_steps"], "failure_steps", sizes, 0)
                             if "failure_steps" in data and data["failure_steps"] != {} else {})
        else:
            if data.get("failure_steps", {}) != {}:
                raise ValueError("failure_steps require failure_trigger 'step'")
            failure_steps = {}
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
        d_max = data.get("d_max")
        if d_max is not None and type(d_max) not in (int, float):
            raise ValueError("d_max must be a number or null")
        validate_d_max(d_max)
        damping = data.get("damping_rate", 0.0)
        if type(damping) not in (int, float) or not math.isfinite(damping) or damping < 0:
            raise ValueError("damping_rate must be a finite non-negative number")
        raw_ranges = data.get("station_ranges", [None])
        if (not isinstance(raw_ranges, list) or not raw_ranges
                or any(item is not None and (type(item) not in (int, float) or not math.isfinite(item)
                                             or item <= 0) for item in raw_ranges)
                or len(set(raw_ranges)) != len(raw_ranges)):
            raise ValueError("station_ranges must contain distinct positive numbers or null")
        raw_fractions = data.get("failure_fractions", [])
        if (not isinstance(raw_fractions, list)
                or any(type(item) not in (int, float) or not 0 < item < 1 for item in raw_fractions)
                or len(set(raw_fractions)) != len(raw_fractions)):
            raise ValueError("failure_fractions must contain distinct numbers between 0 and 1")
        if ("multiple" in failures) != bool(raw_fractions):
            raise ValueError("the multiple condition requires failure_fractions, and only it uses them")
        if "multiple" in failures and trigger != "progress":
            raise ValueError("multiple failures require the progress trigger")
        return cls(seeds, sizes, strategies, failures, tuple(float(r) for r in raw_radii),
                   max_steps, trigger, failure_steps, sensing, movement, heartbeat, timeout,
                   None if d_max is None else float(d_max), float(damping),
                   tuple(None if item is None else float(item) for item in raw_ranges),
                   tuple(float(item) for item in raw_fractions))


@dataclass(frozen=True)
class CodeVersion:
    commit: str
    dirty: bool


def code_version() -> CodeVersion:
    repo = Path(__file__).resolve().parents[3]
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()
    dirty = git("status", "--porcelain", "--untracked-files=all", "--",
                "src", "pyproject.toml", "uv.lock", ".python-version")
    return CodeVersion(git("rev-parse", "--verify", "HEAD"), bool(dirty))


def trial_configs(config: BatchConfig):
    """Trial specifications in batch order.

    The station range and failure fraction keys appear only when a batch uses them, so that
    the configuration hashes of earlier batches are unchanged.
    """
    limited_station = config.station_ranges != (None,)
    for seed, size, strategy, condition in product(
        config.seeds, config.swarm_sizes, config.strategies, config.failure_conditions
    ):
        radii = config.communication_radii if strategy == "decentralized" else (None,)
        ranges = config.station_ranges if strategy == "centralized" else (None,)
        fractions = config.failure_fractions if condition == "multiple" else (None,)
        for radius, station_range, fraction in product(radii, ranges, fractions):
            schedule = (progress_schedule(2 * size, failure_count(size, fraction))
                        if fraction is not None else None)
            spec = {
                "seed": seed, "N": size, "strategy": strategy, "R_c": radius,
                "failure_condition": condition,
                "failure_trigger": None if condition == "nominal" else config.failure_trigger,
                "failure_threshold": (schedule[0] if schedule
                                      else _failure_threshold(config, condition, size)),
                "max_steps": config.max_steps[size], "sensing": asdict(config.sensing),
                "movement": asdict(config.movement), "damping_rate": config.damping_rate,
                "heartbeat_steps": config.heartbeat_steps,
                "timeout_steps": config.timeout_steps,
                "d_max": config.d_max,
            }
            if limited_station:
                spec["station_range"] = station_range
            if schedule is not None:
                spec["failure_fraction"] = fraction
                spec["failure_schedule"] = list(schedule)
            yield spec


def _failure_threshold(config: BatchConfig, condition: str, size: int) -> int | None:
    if condition == "nominal":
        return None
    if config.failure_trigger == "step":
        return config.failure_steps[size]
    return progress_threshold(2 * size)


def failure_config(spec: dict[str, Any]) -> FailureConfig:
    """Build the trial failure configuration from a batch trial specification."""
    if spec["failure_trigger"] is None:
        return FailureConfig(spec["failure_condition"])
    if spec["failure_trigger"] == "step":
        return FailureConfig(spec["failure_condition"], step=spec["failure_threshold"])
    schedule = spec.get("failure_schedule")
    if schedule:
        return FailureConfig(spec["failure_condition"], after_completions=schedule[0],
                             later_completions=tuple(schedule[1:]))
    return FailureConfig(spec["failure_condition"], after_completions=spec["failure_threshold"])


def configuration_hash(config: dict[str, Any]) -> str:
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def result_row(spec: dict[str, Any], result: TrialResult, version: CodeVersion, *,
               event_file: str | None = None, trajectory_file: str | None = None) -> dict[str, Any]:
    row: dict[str, Any] = {
        "seed": spec["seed"], "N": spec["N"], "strategy": spec["strategy"], "R_c": spec["R_c"],
        "failure_condition": spec["failure_condition"], "failure_trigger": spec["failure_trigger"],
        "failure_threshold": spec["failure_threshold"], "failure_step": result.failure_step,
        "failure_time": result.failure_time,
        "failed_drone_id": result.failed_drone_id, "failure_injected": result.failure_injected,
        "code_version": version.commit, "code_dirty": version.dirty,
        "configuration_hash": configuration_hash(spec), "completed": result.completed,
        "T_mission": result.mission_time, "R_comp": result.completion_rate, "D_total": result.distance,
        "D_last_completion": result.distance_to_last_completion,
        "T_last_completion": result.last_completion_time,
        "distance_by_drone": json.dumps(result.distance_by_drone, sort_keys=True),
        "workload_cv": result.workload_cv, "workloads": json.dumps(result.workloads, sort_keys=True),
        "unattributed_completions": result.unattributed_completions,
        "duplicate_completions": result.duplicate_completions,
        "M_comm_messages": result.messages, "M_comm_bytes": result.message_bytes,
        "M_comm_messages_per_task": result.messages / result.total_targets,
        "M_comm_bytes_per_task": result.message_bytes / result.total_targets,
        "localization_rmse": result.localization_rmse, "localization_count": result.localization_count,
        "T_one_third": result.one_third_time,
        "completion_steps": json.dumps(result.completion_steps, sort_keys=True),
        "collision_count": result.collisions, "minimum_separation": result.minimum_separation,
        "safety_overrides": result.safety_overrides,
        "M_comm_transmissions": result.transmissions, "M_comm_transmission_bytes": result.transmission_bytes,
        "claims": result.claims, "outbids": result.outbids, "reauctions": result.reauctions,
        "false_reauctions": result.false_reauctions, "failure_reauctions": result.failure_reauctions,
        "duplicate_claim_steps": result.duplicate_claim_steps,
        "detection_latency": result.detection_latency, "failed_task": result.failed_task,
        "recovery_latency": result.recovery_latency,
        "steps": result.steps,
        "station_range": spec.get("station_range"),
        "failure_fraction": spec.get("failure_fraction"),
        "failures_injected": result.failures_injected,
        "failed_drone_ids": json.dumps(result.failed_drone_ids),
        "false_detections": result.false_detections,
        "disconnected_steps": result.disconnected_steps,
        "completed_targets": result.completed_targets, "total_targets": result.total_targets,
        "event_file": event_file, "trajectory_file": trajectory_file,
    }
    for message_type in MESSAGE_TYPES:
        row[f"messages_{message_type}"] = result.messages_by_type.get(message_type, 0)
        row[f"bytes_{message_type}"] = result.message_bytes_by_type.get(message_type, 0)
    return row


def _batch_descriptor(config: BatchConfig, version: CodeVersion, record: bool) -> dict[str, Any]:
    return json.loads(json.dumps({"schema": 2, "configuration": asdict(config), "code_version": version.commit,
                                  "code_dirty": version.dirty, "record": record}, sort_keys=True))


def _csv_value(value: Any) -> str:
    return "" if value is None else str(value)


def _require_final_newline(path: Path) -> None:
    if path.exists() and path.stat().st_size:
        with path.open("rb") as stream:
            stream.seek(-1, 2)
            if stream.read(1) != b"\n":
                raise ValueError(f"incomplete record in {path}")


def _resume_state(output: Path, descriptor: dict[str, Any],
                  specs: dict[str, dict[str, Any]], fieldnames: list[str]
                  ) -> tuple[set[str], set[str], bool]:
    stored = json.loads((output / "batch.json").read_text(encoding="utf-8"))
    if stored != descriptor:
        raise ValueError("resume requires the original batch configuration, code version and recording mode")
    if descriptor["code_dirty"]:
        raise ValueError("cannot resume a batch with uncommitted simulator code")
    configurations = output / "configurations.jsonl"
    recorded: set[str] = set()
    if configurations.exists():
        _require_final_newline(configurations)
        for line in configurations.read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            digest = item["configuration_hash"]
            if (digest in recorded or digest not in specs or configuration_hash(item["configuration"]) != digest
                    or item["configuration"] != specs[digest]):
                raise ValueError("invalid or duplicate configuration in existing batch")
            recorded.add(digest)
    completed: set[str] = set()
    trials = output / "trials.csv"
    has_header = False
    if trials.exists() and trials.stat().st_size:
        _require_final_newline(trials)
        with trials.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            if reader.fieldnames != fieldnames:
                raise ValueError("existing trial CSV has an incompatible header")
            has_header = True
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("existing trial CSV contains an incomplete or malformed row")
                digest = row["configuration_hash"]
                if digest not in specs or digest in completed:
                    raise ValueError("existing trial CSV has an unknown or duplicate configuration")
                spec = specs[digest]
                if (row["code_version"] != descriptor["code_version"] or row["code_dirty"] != "False"
                        or any(row[key] != _csv_value(spec[key]) for key in
                               ("seed", "N", "strategy", "R_c", "failure_condition", "failure_trigger",
                                     "failure_threshold"))):
                    raise ValueError("existing trial row does not match the batch")
                if descriptor["record"]:
                    artifact_stems = []
                    for column, directory, suffix in (("event_file", "events", ".jsonl"),
                                                       ("trajectory_file", "trajectories", ".npz")):
                        path = Path(row[column])
                        if (path.parent != Path(directory) or path.suffix != suffix
                                or not re.fullmatch(rf"{digest}(?:-attempt-[1-9][0-9]*)?{re.escape(suffix)}",
                                                    path.name)
                                or not (output / path).is_file()):
                            raise ValueError("recorded trial artifacts are missing or invalid")
                        artifact_stems.append(path.stem)
                    if artifact_stems[0] != artifact_stems[1]:
                        raise ValueError("recorded trial artifacts belong to different attempts")
                elif row["event_file"] or row["trajectory_file"]:
                    raise ValueError("unrecorded trial has recording paths")
                completed.add(digest)
    return completed, recorded, has_header


def _record_paths(output: Path, digest: str) -> tuple[Path, Path]:
    events_dir, trajectory_dir = output / "events", output / "trajectories"
    events_dir.mkdir(exist_ok=True)
    trajectory_dir.mkdir(exist_ok=True)
    attempt = 0
    while True:
        name = digest if attempt == 0 else f"{digest}-attempt-{attempt}"
        events = events_dir / f"{name}.jsonl"
        trajectory = trajectory_dir / f"{name}.npz"
        if not events.exists() and not trajectory.exists():
            return events, trajectory
        attempt += 1


def run_batch(config: BatchConfig, output: Path, version: CodeVersion, *,
              record: bool = False, resume: bool = False, workers: int = 1) -> int:
    """Run every trial of the batch, in ``workers`` processes when greater than one.

    Trials are independent and deterministic, so results do not depend on the number of
    workers. Rows are written in configuration order as soon as all earlier trials are done.
    """
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".batch.lock").open("a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("another process is already running this batch") from error
        try:
            return _run_batch_locked(config, output, version, record=record, resume=resume,
                                     workers=workers)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


@dataclass(frozen=True)
class _TrialTask:
    digest: str
    spec: dict[str, Any]
    kwargs: dict[str, Any]
    events_path: Path | None
    trajectory_path: Path | None


def _trial_kwargs(config: BatchConfig, spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "seed": spec["seed"], "drones": spec["N"], "max_steps": spec["max_steps"],
        "strategy": spec["strategy"],
        "failure": failure_config(spec),
        "sensing": config.sensing, "movement": config.movement,
        "damping_rate": config.damping_rate,
        "heartbeat_steps": config.heartbeat_steps, "timeout_steps": config.timeout_steps,
        "d_max": config.d_max,
        "station_range": spec.get("station_range"),
        "communication_radius": spec["R_c"] if spec["R_c"] is not None else 8.0,
    }


def _execute(task: _TrialTask) -> TrialResult:
    """Run one trial; top-level so that worker processes can import it."""
    if task.events_path is None or task.trajectory_path is None:
        return run_trial(**task.kwargs)
    trajectory = Trajectory(task.spec["N"])
    with task.events_path.open("x", encoding="utf-8") as events:
        result = run_trial(**task.kwargs, event_sink=JsonlEvents(events), trajectory=trajectory)
    with task.trajectory_path.open("xb") as destination:
        trajectory.save(destination)
    return result


def _run_batch_locked(config: BatchConfig, output: Path, version: CodeVersion, *,
                      record: bool, resume: bool, workers: int) -> int:
    descriptor = _batch_descriptor(config, version, record)
    specs = {configuration_hash(spec): spec for spec in trial_configs(config)}
    example = next(iter(specs.values()))
    empty = TrialResult(False, 0, None, 0, 1, 0.0, 0, None, 0)
    fieldnames = list(result_row(example, empty, version))
    if resume:
        completed, recorded, has_header = _resume_state(output, descriptor, specs, fieldnames)
    else:
        for name in ("batch.json", "trials.csv", "configurations.jsonl"):
            if (output / name).exists():
                raise FileExistsError(f"batch output already exists: {output / name}")
        (output / "batch.json").write_text(json.dumps(descriptor, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        completed, recorded, has_header = set(), set(), False
    count = 0
    mode = "a" if resume else "x"
    with ((output / "trials.csv").open(mode, encoding="utf-8", newline="") as stream,
          (output / "configurations.jsonl").open(mode, encoding="utf-8") as configurations):
        writer = csv.DictWriter(stream, fieldnames=fieldnames)

        def write_manifest(digest: str, spec: dict[str, Any]) -> None:
            configurations.write(json.dumps({"configuration_hash": digest, "configuration": spec},
                                            sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
            configurations.flush()
            recorded.add(digest)

        tasks = []
        for digest, spec in specs.items():
            if digest in completed:
                if digest not in recorded:
                    write_manifest(digest, spec)
                continue
            events_path = trajectory_path = None
            if record:
                events_path, trajectory_path = _record_paths(output, digest)
            tasks.append(_TrialTask(digest, spec, _trial_kwargs(config, spec), events_path, trajectory_path))
        executor = ProcessPoolExecutor(max_workers=workers) if workers > 1 and len(tasks) > 1 else None
        try:
            results = executor.map(_execute, tasks) if executor else map(_execute, tasks)
            for task, result in zip(tasks, results):
                event_file = trajectory_file = None
                if task.events_path is not None and task.trajectory_path is not None:
                    event_file = str(task.events_path.relative_to(output))
                    trajectory_file = str(task.trajectory_path.relative_to(output))
                row = result_row(task.spec, result, version, event_file=event_file,
                                 trajectory_file=trajectory_file)
                if task.digest not in recorded:
                    write_manifest(task.digest, task.spec)
                if not has_header:
                    writer.writeheader()
                    has_header = True
                writer.writerow(row)
                stream.flush()
                count += 1
        finally:
            if executor:
                executor.shutdown(cancel_futures=True)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an explicitly configured trial batch")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--record", action="store_true", help="write event logs and trajectories")
    parser.add_argument("--resume", action="store_true", help="continue an interrupted clean-code batch")
    parser.add_argument("--workers", type=int, default=1,
                        help="number of parallel worker processes (default 1; 0 uses all CPU cores)")
    args = parser.parse_args()
    workers = args.workers or os.cpu_count() or 1
    if workers < 1:
        parser.error("--workers must be zero or a positive integer")
    config = BatchConfig.from_dict(json.loads(args.config.read_text(encoding="utf-8")))
    version = code_version()
    count = run_batch(config, args.output, version, record=args.record, resume=args.resume,
                      workers=workers)
    print(f"Wrote {count} trials to {args.output / 'trials.csv'}")


if __name__ == "__main__":
    main()
