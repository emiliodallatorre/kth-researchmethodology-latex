"""Headless trials for the implemented allocation baselines."""

from dataclasses import dataclass, field
from math import ceil
from typing import Any, Callable, Literal

import numpy as np
from numpy.typing import NDArray
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.failures import FailureConfig, select_failed_drones
from drone_swarm_sim.sim.kernels import sensing_range
from drone_swarm_sim.sim.metrics import localization_rmse, workload_statistics
from drone_swarm_sim.sim.recording import Trajectory
from drone_swarm_sim.sim.sensing import Fusion, SensingConfig, observe
from drone_swarm_sim.strategies.centralized import Centralized
from drone_swarm_sim.strategies.decentralized import Decentralized
from drone_swarm_sim.strategies.non_cooperative import NonCooperative
from drone_swarm_sim.sim.world import Scenario


@dataclass
class TrialResult:
    completed: bool
    steps: int
    mission_time: float | None
    completed_targets: int
    total_targets: int
    distance: float
    collisions: int
    minimum_separation: float | None
    safety_overrides: int
    completion_rate: float = 0.0
    localization_rmse: float | None = None
    localization_count: int = 0
    workload_cv: float | None = None
    workloads: dict[int, int] = field(default_factory=dict)
    unattributed_completions: int = 0
    duplicate_completions: int = 0
    distance_by_drone: dict[int, float] = field(default_factory=dict)
    one_third_time: float | None = None
    distance_to_last_completion: float | None = None
    last_completion_time: float | None = None
    completion_steps: dict[int, int] = field(default_factory=dict)
    failure_injected: bool = False
    failure_step: int | None = None
    failure_time: float | None = None
    failed_drone_id: int | None = None
    detection_latency: float | None = None
    messages: int = 0
    message_bytes: int = 0
    messages_by_type: dict[str, int] = field(default_factory=dict)
    message_bytes_by_type: dict[str, int] = field(default_factory=dict)
    transmissions: int = 0
    transmission_bytes: int = 0
    claims: int = 0
    outbids: int = 0
    reauctions: int = 0
    false_reauctions: int = 0
    failure_reauctions: int = 0
    duplicate_claim_steps: int = 0
    failed_task: int | None = None
    recovery_latency: float | None = None
    failures_injected: int = 0
    failed_drone_ids: list[int] = field(default_factory=list)
    false_detections: int = 0
    disconnected_steps: int = 0
    estimates: dict[int, NDArray[np.float64]] = field(default_factory=dict)


def run_trial(seed: int, drones: int, max_steps: int,
              sensing: SensingConfig | None = None, *,
              strategy: Literal["non_cooperative", "centralized", "decentralized"] = "non_cooperative",
              failure: FailureConfig | None = None,
              heartbeat_steps: int = 5, timeout_steps: int = 15,
              communication_radius: float = 8.0,
              d_max: float | None = None,
              station_range: float | None = None,
              movement: SimulationConfig | None = None,
              damping_rate: float = 0.0,
              event_sink: Callable[[dict[str, Any]], None] | None = None,
              trajectory: Trajectory | None = None) -> TrialResult:
    if max_steps < 1:
        raise ValueError("max_steps must be positive")
    sensing = sensing or SensingConfig()
    failure = failure or FailureConfig()
    scenario = Scenario.create(drones, seed, movement, damping_rate=damping_rate)
    failed_ids = select_failed_drones(scenario, seed, failure.condition, len(failure.schedule) or 1)
    failed_id = failed_ids[0] if failed_ids else None
    if strategy == "centralized":
        allocator = Centralized(scenario, sensing, heartbeat_steps, timeout_steps, d_max=d_max,
                                station_range=station_range)
    elif strategy == "decentralized":
        allocator = Decentralized(scenario, sensing, communication_radius, heartbeat_steps, timeout_steps,
                                  d_max=d_max)
    elif strategy == "non_cooperative":
        allocator = NonCooperative(scenario)
    else:
        raise ValueError("unknown allocation strategy")
    if trajectory is not None:
        if trajectory.drones != drones or trajectory.steps:
            raise ValueError("trajectory must be empty and match the swarm size")
        trajectory.sample(scenario, 0)
    fusions = {target_id: Fusion(sensing) for target_id in range(len(scenario.targets))}
    estimates: dict[int, NDArray[np.float64]] = {}
    completion_owners: dict[int, int | None] = {}
    reported_completions: set[int] = set()
    completion_steps: dict[int, int] = {}
    previous_assignments: dict[int, int] = {}
    failed_task: int | None = None
    recovery_step: int | None = None
    current_step = 0

    def emit(kind: str, **data: Any) -> None:
        if event_sink is not None:
            event_sink({"kind": kind, "step": current_step,
                        "time": current_step * scenario.world.config.dt, **data})

    last_completion_distance: float | None = None

    def report_completions() -> None:
        nonlocal last_completion_distance
        if set(estimates) - reported_completions:
            last_completion_distance = scenario.distance
        for target in sorted(set(estimates) - reported_completions):
            emit("completion", target=target, owner=completion_owners.get(target),
                 estimate=estimates[target].tolist())
            completion_steps[target] = current_step
            reported_completions.add(target)

    if event_sink is not None and isinstance(allocator, (Centralized, Decentralized)):
        allocator.messages.on_send = lambda kind, payload: emit("message", message_type=kind, payload=payload)
        if isinstance(allocator, Decentralized):
            allocator.on_event = lambda kind, payload: emit(kind, **payload)
    emit("trial_start", seed=seed, drones=drones, strategy=strategy,
         failure_condition=failure.condition, failure_trigger=failure.trigger,
         failure_threshold=failure.threshold)
    failure_injected = False
    failure_step: int | None = None
    next_failure = 0
    injected_ids: list[int] = []
    steps = 0
    for step in range(max_steps):
        current_step = step
        while (next_failure < len(failure.schedule)
               and failure.due_at(next_failure, step, len(completion_steps))):
            index = next_failure
            next_failure += 1
            injected = False
            victim = failed_ids[index] if index < len(failed_ids) else None
            if victim is not None:
                position = scenario.world.swarm.positions[
                    scenario.active_ids.index(victim)
                ].copy()
                if index == 0:
                    # The task held at injection; strategies may have changed it since the last move.
                    failed_task = allocator.assignments(scenario).get(victim)
                scenario.remove_drone(victim)
                injected_ids.append(victim)
                injected = True
                emit("failure", drone_id=victim, condition=failure.condition,
                     position=position.tolist())
            elif failure.condition == "coordinator" and isinstance(allocator, Centralized):
                allocator.lose_station()
                injected = True
                emit("failure", drone_id=None, condition=failure.condition)
            if injected and index == 0:
                failure_injected = True
                failure_step = step
        if isinstance(allocator, (Centralized, Decentralized)):
            before_central = set(allocator.detections) if isinstance(allocator, Centralized) else set()
            before_heartbeat = ({key: len(value) for key, value in allocator.heartbeat_detections.items()}
                                if isinstance(allocator, Decentralized) else {})
            before_leases = ({key: len(value) for key, value in allocator.lease_expirations.items()}
                             if isinstance(allocator, Decentralized) else {})
            if (step % heartbeat_steps == 0 and scenario.active_ids
                    and (not isinstance(allocator, Centralized) or allocator.station_alive)):
                emit("heartbeat", active_ids=scenario.active_ids.copy())
            allocator.heartbeat(scenario, step)
            if isinstance(allocator, Centralized):
                for drone_id in sorted(set(allocator.detections) - before_central):
                    emit("detection", drone_id=drone_id, source="station_silence")
            else:
                for source, records, before in (
                    ("neighbor_silence", allocator.heartbeat_detections, before_heartbeat),
                    ("lease_expiry", allocator.lease_expirations, before_leases),
                ):
                    for drone_id, timestamps in sorted(records.items()):
                        for _ in timestamps[before.get(drone_id, 0):]:
                            emit("detection", drone_id=drone_id, source=source)
            estimates = allocator.estimates
            completion_owners = allocator.completion_owners
            report_completions()
            if len(estimates) == len(scenario.targets):
                break
        assignments = allocator.assignments(scenario)
        if failed_task is not None and recovery_step is None and (
                failed_task in estimates or failed_task in assignments.values()):
            recovery_step = step
        for drone_id in sorted(set(previous_assignments) | set(assignments)):
            if previous_assignments.get(drone_id) != assignments.get(drone_id):
                emit("assignment", drone_id=drone_id, target=assignments.get(drone_id))
        previous_assignments = assignments.copy()
        scenario.step(assignments)
        steps = step + 1
        current_step = steps
        if trajectory is not None and steps % 5 == 0:
            trajectory.sample(scenario, steps)
        observation_counts: dict[int, int] = {}
        in_range = sensing_range(scenario.world.swarm.positions, scenario.targets, sensing.radius)
        for index, drone_id in enumerate(scenario.active_ids):
            if isinstance(allocator, Centralized):
                candidates = range(len(scenario.targets))
            elif isinstance(allocator, Decentralized):
                candidates = range(len(scenario.targets))
            else:
                current = assignments.get(drone_id)
                candidates = () if current is None else (current,)
            for target_id in candidates:
                if isinstance(allocator, Decentralized):
                    if allocator.tables[drone_id][target_id].status == "completed":
                        continue
                elif isinstance(allocator, Centralized):
                    if allocator.skips_observation(drone_id, target_id):
                        continue
                elif target_id in estimates:
                    continue
                target = scenario.targets[target_id]
                if in_range[index, target_id]:
                    observation_counts[drone_id] = observation_counts.get(drone_id, 0) + 1
                    observation = observe(seed, drone_id, target_id, step, target, sensing.sigma)
                    if isinstance(allocator, (Centralized, Decentralized)):
                        allocator.record_observation(drone_id, target_id, observation)
                    else:
                        fusion = fusions[target_id]
                        fusion.add(observation)
                        if fusion.complete:
                            estimates[target_id] = fusion.estimate
                            completion_owners[target_id] = drone_id
                            allocator.complete(drone_id, target_id)
        if isinstance(allocator, Decentralized):
            allocator.exchange(scenario, steps)
        if observation_counts:
            emit("observation_summary", counts=observation_counts)
        report_completions()
        if len(estimates) == len(scenario.targets):
            break
    completed = len(estimates) == len(scenario.targets)
    minimum = scenario.world.min_pairwise_distance
    detection_latency = None
    if isinstance(allocator, Centralized) and failed_id in allocator.detections:
        assert failure_step is not None
        detection_latency = (allocator.detections[failed_id] - failure_step) * scenario.world.config.dt
    if isinstance(allocator, Decentralized) and failed_id is not None and failure_step is not None:
        expirations = [step for step in (
            allocator.lease_expirations.get(failed_id, [])
            + allocator.heartbeat_detections.get(failed_id, [])
        ) if step >= failure_step]
        if expirations and failure_injected:
            detection_latency = (min(expirations) - failure_step) * scenario.world.config.dt
    messages = allocator.messages if isinstance(allocator, (Centralized, Decentralized)) else None
    decentralized = allocator if isinstance(allocator, Decentralized) else None
    failure_orphans = [key for key, (owner, _) in decentralized.orphaned.items()
                       if failure_injected and owner == failed_id] if decentralized else []
    # Time until another drone is assigned the failed drone's task, or the task completes.
    recovery_latency = (None if recovery_step is None or failure_step is None
                        else (recovery_step - failure_step) * scenario.world.config.dt)
    workloads, workload_cv = workload_statistics(scenario.active_ids, completion_owners)
    completion_order = sorted(completion_steps.values())
    one_third_count = ceil(len(scenario.targets) / 3)
    one_third_time = (completion_order[one_third_count - 1] * scenario.world.config.dt
                      if len(completion_order) >= one_third_count else None)
    if trajectory is not None and trajectory.steps[-1] != steps:
        trajectory.sample(scenario, steps)
    current_step = steps
    emit("trial_end", completed=completed, completed_targets=len(estimates),
         total_targets=len(scenario.targets))
    return TrialResult(
        completed=completed, steps=steps,
        mission_time=steps * scenario.world.config.dt if completed else None,
        completed_targets=len(estimates), total_targets=len(scenario.targets),
        distance=scenario.distance, collisions=scenario.collisions,
        minimum_separation=minimum if np.isfinite(minimum) else None,
        safety_overrides=scenario.world.safety_overrides,
        completion_rate=len(estimates) / len(scenario.targets),
        localization_rmse=localization_rmse(estimates, scenario.targets),
        localization_count=len(estimates), workload_cv=workload_cv, workloads=workloads,
        unattributed_completions=sum(owner is None for owner in completion_owners.values()),
        duplicate_completions=allocator.duplicate_completions if isinstance(allocator, Centralized) else 0,
        distance_by_drone=scenario.distance_by_drone.copy(),
        one_third_time=one_third_time, completion_steps=completion_steps,
        distance_to_last_completion=last_completion_distance,
        last_completion_time=(completion_order[-1] * scenario.world.config.dt
                              if completion_order else None),
        failure_injected=failure_injected, failure_step=failure_step,
        failure_time=None if failure_step is None else failure_step * scenario.world.config.dt,
        failed_drone_id=failed_id if failure_injected else None,
        detection_latency=detection_latency, messages=messages.messages if messages else 0,
        message_bytes=messages.bytes if messages else 0,
        messages_by_type=messages.by_type.copy() if messages else {},
        message_bytes_by_type=messages.bytes_by_type.copy() if messages else {},
        transmissions=messages.transmissions if messages else 0,
        transmission_bytes=messages.transmission_bytes if messages else 0,
        claims=decentralized.claims_made if decentralized else 0,
        outbids=decentralized.outbids if decentralized else 0,
        reauctions=decentralized.reauctions if decentralized else 0,
        false_reauctions=decentralized.false_reauctions if decentralized else 0,
        failure_reauctions=len(failure_orphans),
        duplicate_claim_steps=decentralized.duplicate_claim_steps if decentralized else 0,
        failed_task=failed_task, recovery_latency=recovery_latency,
        failures_injected=len(injected_ids) or int(failure_injected),
        failed_drone_ids=injected_ids,
        false_detections=allocator.false_detections if isinstance(allocator, Centralized) else 0,
        disconnected_steps=allocator.disconnected_steps if isinstance(allocator, Centralized) else 0,
        estimates=estimates,
    )
