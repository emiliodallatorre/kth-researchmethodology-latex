"""Station-based matching, observation fusion and silence detection."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment

from drone_swarm_sim.comms import MessageCounter
from drone_swarm_sim.sensing import Fusion, SensingConfig
from drone_swarm_sim.strategies.base import AllocationStrategy
from drone_swarm_sim.world import Scenario

FloatArray = NDArray[np.float64]


@dataclass
class Centralized(AllocationStrategy):
    scenario: Scenario
    sensing: SensingConfig
    heartbeat_steps: int = 5
    timeout_steps: int = 15
    messages: MessageCounter = field(default_factory=MessageCounter)
    estimates: dict[int, FloatArray] = field(default_factory=dict)
    completion_owners: dict[int, int | None] = field(default_factory=dict)
    assigned: dict[int, int] = field(default_factory=dict)
    detections: dict[int, int] = field(default_factory=dict)
    station_alive: bool = True
    _reported_positions: dict[int, FloatArray] = field(default_factory=dict)
    _last_heard: dict[int, int] = field(default_factory=dict)
    _buffers: dict[int, list[tuple[int, FloatArray]]] = field(default_factory=dict)
    _fusions: dict[int, Fusion] = field(default_factory=dict)
    _hovering_after_station_loss: set[int] = field(default_factory=set)
    _planning_needed: bool = True

    def __post_init__(self) -> None:
        if self.heartbeat_steps < 1 or self.timeout_steps < 1:
            raise ValueError("heartbeat and timeout must be positive step counts")
        self._last_heard = {drone_id: 0 for drone_id in self.scenario.active_ids}
        self._buffers = {drone_id: [] for drone_id in self.scenario.active_ids}
        self._fusions = {task: Fusion(self.sensing) for task in range(len(self.scenario.targets))}

    def record_observation(self, drone_id: int, target_id: int, observation: FloatArray) -> None:
        if self.station_alive and target_id not in self.estimates:
            self._buffers[drone_id].append((target_id, observation))

    def heartbeat(self, scenario: Scenario, step: int) -> None:
        if not self.station_alive or step % self.heartbeat_steps:
            return
        for index, drone_id in enumerate(scenario.active_ids):
            position = scenario.world.swarm.positions[index].copy()
            observations = self._buffers[drone_id]
            self.messages.send("heartbeat", {"sender": drone_id, "recipient": "station", "step": step})
            self.messages.send("state_report", {
                "sender": drone_id, "recipient": "station", "step": step,
                "position": position.tolist(), "task": self.assigned.get(drone_id),
                "observations": [{"target": target, "value": value.tolist()} for target, value in observations],
            })
            self._reported_positions[drone_id] = position
            self._last_heard[drone_id] = step
            for target, observation in observations:
                if target not in self.estimates:
                    fusion = self._fusions[target]
                    fusion.add(observation)
                    if fusion.complete:
                        self.estimates[target] = fusion.estimate
                        owners = [owner for owner, task in self.assigned.items() if task == target]
                        self.completion_owners[target] = owners[0] if owners else None
                        for owner in owners:
                            self.complete(owner, target)
                            self.messages.send("completion", {
                                "sender": "station", "recipient": owner, "target": target, "step": step,
                            })
                        self._planning_needed = True
            observations.clear()
        for drone_id, last_heard in list(self._last_heard.items()):
            if drone_id not in self.detections and step - last_heard >= self.timeout_steps:
                self.detections[drone_id] = step
                self.assigned.pop(drone_id, None)
                self._reported_positions.pop(drone_id, None)
                self._buffers[drone_id].clear()
                self._planning_needed = True
        if self._planning_needed:
            self._plan(step)

    def _plan(self, step: int) -> None:
        idle = sorted(set(self._reported_positions) - set(self.assigned))
        pending = sorted(set(range(len(self.scenario.targets))) - set(self.estimates) - set(self.assigned.values()))
        if idle and pending:
            positions = np.array([self._reported_positions[drone_id] for drone_id in idle])
            targets = self.scenario.targets[pending]
            costs = np.linalg.norm(positions[:, None, :] - targets[None, :, :], axis=2)
            rows, columns = linear_sum_assignment(costs)
            for row, column in zip(rows, columns):
                drone_id, target = idle[int(row)], pending[int(column)]
                self.assigned[drone_id] = target
                self.messages.send("assignment", {
                    "sender": "station", "recipient": drone_id, "target": target, "step": step,
                })
        self._planning_needed = False

    def assignments(self, scenario: Scenario) -> dict[int, int]:
        assignments = {drone_id: target for drone_id, target in self.assigned.items()
                       if drone_id in scenario.active_ids}
        if not self.station_alive:
            for index, drone_id in enumerate(scenario.active_ids):
                target = assignments.get(drone_id)
                if target is not None and np.linalg.norm(
                    scenario.world.swarm.positions[index] - scenario.targets[target]
                ) <= self.sensing.radius:
                    self._hovering_after_station_loss.add(drone_id)
            assignments = {drone_id: target for drone_id, target in assignments.items()
                           if drone_id not in self._hovering_after_station_loss}
        return assignments

    def complete(self, drone_id: int, target_id: int) -> None:
        if self.assigned.get(drone_id) != target_id:
            raise ValueError("completion does not match the current assignment")
        del self.assigned[drone_id]

    def lose_station(self) -> None:
        self.station_alive = False
