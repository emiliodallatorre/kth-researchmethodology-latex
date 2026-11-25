"""Headless trials for the implemented allocation baselines."""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.failures import FailureConfig, select_failed_drone
from drone_swarm_sim.sensing import Fusion, SensingConfig, observe
from drone_swarm_sim.strategies.centralized import Centralized
from drone_swarm_sim.strategies.non_cooperative import NonCooperative
from drone_swarm_sim.world import Scenario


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
    failure_injected: bool = False
    failed_drone_id: int | None = None
    detection_latency: float | None = None
    messages: int = 0
    message_bytes: int = 0
    messages_by_type: dict[str, int] = field(default_factory=dict)
    message_bytes_by_type: dict[str, int] = field(default_factory=dict)
    estimates: dict[int, NDArray[np.float64]] = field(default_factory=dict)


def run_trial(seed: int, drones: int, max_steps: int,
              sensing: SensingConfig | None = None, *,
              strategy: Literal["non_cooperative", "centralized"] = "non_cooperative",
              failure: FailureConfig | None = None,
              heartbeat_steps: int = 5, timeout_steps: int = 15) -> TrialResult:
    if max_steps < 1:
        raise ValueError("max_steps must be positive")
    sensing = sensing or SensingConfig()
    failure = failure or FailureConfig()
    scenario = Scenario.create(drones, seed)
    failed_id = select_failed_drone(scenario, seed, failure.condition)
    if strategy == "centralized":
        allocator = Centralized(scenario, sensing, heartbeat_steps, timeout_steps)
    elif strategy == "non_cooperative":
        allocator = NonCooperative(scenario)
    else:
        raise ValueError("unknown allocation strategy")
    fusions = {target_id: Fusion(sensing) for target_id in range(len(scenario.targets))}
    estimates: dict[int, NDArray[np.float64]] = {}
    failure_injected = False
    steps = 0
    for step in range(max_steps):
        if failure.step == step:
            if failed_id is not None:
                scenario.remove_drone(failed_id)
                failure_injected = True
            elif failure.condition == "coordinator" and isinstance(allocator, Centralized):
                allocator.lose_station()
                failure_injected = True
        if isinstance(allocator, Centralized):
            allocator.heartbeat(scenario, step)
            estimates = allocator.estimates
            if len(estimates) == len(scenario.targets):
                break
        assignments = allocator.assignments(scenario)
        scenario.step(assignments)
        steps = step + 1
        for index, drone_id in enumerate(scenario.active_ids):
            if isinstance(allocator, Centralized):
                if not allocator.station_alive:
                    continue
                candidates = range(len(scenario.targets))
            else:
                current = assignments.get(drone_id)
                candidates = () if current is None else (current,)
            for target_id in candidates:
                if target_id in estimates:
                    continue
                target = scenario.targets[target_id]
                if np.linalg.norm(scenario.world.swarm.positions[index] - target) <= sensing.radius:
                    observation = observe(seed, drone_id, target_id, step, target, sensing.sigma)
                    if isinstance(allocator, Centralized):
                        allocator.record_observation(drone_id, target_id, observation)
                    else:
                        fusion = fusions[target_id]
                        fusion.add(observation)
                        if fusion.complete:
                            estimates[target_id] = fusion.estimate
                            allocator.complete(drone_id, target_id)
        if len(estimates) == len(scenario.targets):
            break
    completed = len(estimates) == len(scenario.targets)
    minimum = scenario.world.min_pairwise_distance
    detection_latency = None
    if isinstance(allocator, Centralized) and failed_id in allocator.detections:
        assert failure.step is not None
        detection_latency = (allocator.detections[failed_id] - failure.step) * scenario.world.config.dt
    messages = allocator.messages if isinstance(allocator, Centralized) else None
    return TrialResult(
        completed=completed, steps=steps,
        mission_time=steps * scenario.world.config.dt if completed else None,
        completed_targets=len(estimates), total_targets=len(scenario.targets),
        distance=scenario.distance, collisions=scenario.collisions,
        minimum_separation=minimum if np.isfinite(minimum) else None,
        safety_overrides=scenario.world.safety_overrides,
        failure_injected=failure_injected, failed_drone_id=failed_id if failure_injected else None,
        detection_latency=detection_latency, messages=messages.messages if messages else 0,
        message_bytes=messages.bytes if messages else 0,
        messages_by_type=messages.by_type.copy() if messages else {},
        message_bytes_by_type=messages.bytes_by_type.copy() if messages else {},
        estimates=estimates,
    )
