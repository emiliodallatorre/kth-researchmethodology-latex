"""A headless nominal trial using the non-cooperative baseline."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.sensing import Fusion, SensingConfig, observe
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
    estimates: dict[int, NDArray[np.float64]] = field(default_factory=dict)


def run_trial(seed: int, drones: int, max_steps: int,
              sensing: SensingConfig | None = None) -> TrialResult:
    if max_steps < 1:
        raise ValueError("max_steps must be positive")
    sensing = sensing or SensingConfig()
    scenario = Scenario.create(drones, seed)
    strategy = NonCooperative(scenario)
    fusions = {target_id: Fusion(sensing) for target_id in range(len(scenario.targets))}
    estimates: dict[int, NDArray[np.float64]] = {}
    steps = 0
    for step in range(max_steps):
        assignments = strategy.assignments(scenario)
        scenario.step(assignments)
        steps = step + 1
        for index, drone_id in enumerate(scenario.active_ids):
            target_id = assignments.get(drone_id)
            if target_id is None:
                continue
            target = scenario.targets[target_id]
            if np.linalg.norm(scenario.world.swarm.positions[index] - target) <= sensing.radius:
                fusion = fusions[target_id]
                fusion.add(observe(seed, drone_id, target_id, step, target, sensing.sigma))
                if fusion.complete:
                    estimates[target_id] = fusion.estimate
                    strategy.complete(drone_id, target_id)
        if len(estimates) == len(scenario.targets):
            break
    completed = len(estimates) == len(scenario.targets)
    minimum = scenario.world.min_pairwise_distance
    return TrialResult(
        completed=completed, steps=steps,
        mission_time=steps * scenario.world.config.dt if completed else None,
        completed_targets=len(estimates), total_targets=len(scenario.targets),
        distance=scenario.distance, collisions=scenario.collisions,
        minimum_separation=minimum if np.isfinite(minimum) else None,
        safety_overrides=scenario.world.safety_overrides, estimates=estimates,
    )
