"""Static, non-cooperative allocation and nearest-next routing."""

import numpy as np

from drone_swarm_sim.strategies.base import AllocationStrategy
from drone_swarm_sim.sim.world import Scenario


class NonCooperative(AllocationStrategy):
    def __init__(self, scenario: Scenario) -> None:
        self.routes: dict[int, list[int]] = {drone_id: [] for drone_id in scenario.active_ids}
        for target_id, target in enumerate(scenario.targets):
            owner = min(
                scenario.active_ids,
                key=lambda drone_id: (
                    len(self.routes[drone_id]),
                    float(np.linalg.norm(scenario.world.swarm.positions[scenario.active_ids.index(drone_id)] - target)),
                    drone_id,
                ),
            )
            self.routes[owner].append(target_id)
        self.current: dict[int, int] = {}

    def assignments(self, scenario: Scenario) -> dict[int, int]:
        for index, drone_id in enumerate(scenario.active_ids):
            if drone_id not in self.current and self.routes[drone_id]:
                position = scenario.world.swarm.positions[index]
                self.current[drone_id] = min(
                    self.routes[drone_id],
                    key=lambda target_id: (
                        float(np.linalg.norm(position - scenario.targets[target_id])),
                        target_id,
                    ),
                )
        return {drone_id: self.current[drone_id] for drone_id in scenario.active_ids if drone_id in self.current}

    def complete(self, drone_id: int, target_id: int) -> None:
        if self.current.get(drone_id) != target_id:
            raise ValueError("completion does not match the current assignment")
        self.routes[drone_id].remove(target_id)
        del self.current[drone_id]
