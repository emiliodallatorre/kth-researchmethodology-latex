"""Station-based matching, observation fusion and silence detection.

The station sits at ``station_position``. With ``station_range`` set, a drone can report to the
station and receive messages only while it is within that range; out of range, it keeps its last
assignment and then acts on its own observations, as after a loss of the station. With
``station_range`` left as None, the station reaches every drone.
"""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment

from drone_swarm_sim.sim.comms import MessageCounter
from drone_swarm_sim.sim.costs import task_cost, validate_d_max
from drone_swarm_sim.sim.sensing import Fusion, SensingConfig
from drone_swarm_sim.strategies.base import AllocationStrategy
from drone_swarm_sim.sim.world import Scenario

FloatArray = NDArray[np.float64]
# Launch point of the swarm, where a range-limited station is placed.
STATION_POSITION = (-10.0, 0.0)


@dataclass
class Centralized(AllocationStrategy):
    scenario: Scenario
    sensing: SensingConfig
    heartbeat_steps: int = 5
    timeout_steps: int = 15
    d_max: float | None = None
    station_range: float | None = None
    station_position: tuple[float, float] = STATION_POSITION
    messages: MessageCounter = field(default_factory=MessageCounter)
    estimates: dict[int, FloatArray] = field(default_factory=dict)
    completion_owners: dict[int, int | None] = field(default_factory=dict)
    assigned: dict[int, int] = field(default_factory=dict)
    detections: dict[int, int] = field(default_factory=dict)
    station_alive: bool = True
    _reported_positions: dict[int, FloatArray] = field(default_factory=dict)
    _reported_distances: dict[int, float] = field(default_factory=dict)
    _last_heard: dict[int, int] = field(default_factory=dict)
    _buffers: dict[int, list[tuple[int, FloatArray]]] = field(default_factory=dict)
    _fusions: dict[int, Fusion] = field(default_factory=dict)
    _local_fusions: dict[tuple[int, int], Fusion] = field(default_factory=dict)
    _known_completed: dict[int, set[int]] = field(init=False)
    duplicate_completions: int = 0
    false_detections: int = 0
    disconnected_steps: int = 0
    _planning_needed: bool = True
    # What each drone believes its current task is; the station's view is ``assigned``.
    _drone_task: dict[int, int] = field(default_factory=dict)
    # Targets the station knows to be complete.
    _station_known: set[int] = field(default_factory=set)
    # Completions a drone made on its own and has not reported to the station yet.
    _unreported: dict[int, list[int]] = field(default_factory=dict)
    _connected: set[int] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.heartbeat_steps < 1 or self.timeout_steps < 1:
            raise ValueError("heartbeat and timeout must be positive step counts")
        validate_d_max(self.d_max)
        if self.station_range is not None and not self.station_range > 0:
            raise ValueError("station_range must be positive or None")
        self._last_heard = {drone_id: 0 for drone_id in self.scenario.active_ids}
        self._buffers = {drone_id: [] for drone_id in self.scenario.active_ids}
        self._known_completed = {drone_id: set() for drone_id in self.scenario.active_ids}
        self._fusions = {task: Fusion(self.sensing) for task in range(len(self.scenario.targets))}
        self._unreported = {drone_id: [] for drone_id in self.scenario.active_ids}
        self._update_links(self.scenario)

    def _update_links(self, scenario: Scenario) -> None:
        if not self.station_alive:
            self._connected = set()
        elif self.station_range is None:
            self._connected = set(scenario.active_ids)
        else:
            distances = np.linalg.norm(
                scenario.world.swarm.positions - np.asarray(self.station_position), axis=1)
            self._connected = {drone_id for drone_id, distance in zip(scenario.active_ids, distances)
                               if distance <= self.station_range}

    def connected(self, drone_id: int) -> bool:
        return drone_id in self._connected

    def skips_observation(self, drone_id: int, target_id: int) -> bool:
        """Whether a drone ignores a target because it believes the target is complete."""
        if drone_id in self._connected:
            return target_id in self._station_known
        return target_id in self._known_completed[drone_id]

    def record_observation(self, drone_id: int, target_id: int, observation: FloatArray) -> None:
        if target_id in self._known_completed[drone_id]:
            return
        local = self._local_fusions.setdefault((drone_id, target_id), Fusion(self.sensing))
        local.add(observation)
        if drone_id in self._connected:
            if target_id not in self._station_known:
                self._buffers[drone_id].append((target_id, observation))
            return
        if self.station_alive:
            self._buffers[drone_id].append((target_id, observation))
        if local.complete:
            self._known_completed[drone_id].add(target_id)
            if target_id in self.estimates:
                self.duplicate_completions += 1
            else:
                self.estimates[target_id] = local.estimate
                self.completion_owners[target_id] = drone_id
            if self.station_alive:
                self._unreported[drone_id].append(target_id)
            if self._drone_task.get(drone_id) == target_id:
                del self._drone_task[drone_id]
            if not self.station_alive and self.assigned.get(drone_id) == target_id:
                del self.assigned[drone_id]

    def knows_completion(self, drone_id: int, target_id: int) -> bool:
        return target_id in self._known_completed[drone_id]

    def heartbeat(self, scenario: Scenario, step: int) -> None:
        self._update_links(scenario)
        self.disconnected_steps += len(scenario.active_ids) - len(self._connected)
        if not self.station_alive or step % self.heartbeat_steps:
            return
        for index, drone_id in enumerate(scenario.active_ids):
            if drone_id not in self._connected:
                continue
            position = scenario.world.swarm.positions[index].copy()
            distance_flown = scenario.distance_by_drone[drone_id]
            observations = self._buffers[drone_id]
            unreported = self._unreported[drone_id]
            report = {
                "sender": drone_id, "recipient": "station", "step": step,
                "position": position.tolist(), "distance_flown": distance_flown,
                "task": self._drone_task.get(drone_id),
                "observations": [{"target": target, "value": value.tolist()} for target, value in observations],
            }
            if unreported:
                report["completed"] = list(unreported)
            self.messages.send("heartbeat", {"sender": drone_id, "recipient": "station", "step": step})
            self.messages.send("state_report", report)
            if drone_id in self.detections:
                # A drone declared failed while out of range has come back.
                del self.detections[drone_id]
                self.false_detections += 1
                self._planning_needed = True
            self._reported_positions[drone_id] = position
            self._reported_distances[drone_id] = distance_flown
            self._last_heard[drone_id] = step
            for target in unreported:
                self._station_learns_completion(target, step)
            unreported.clear()
            station_task = self.assigned.get(drone_id)
            if station_task is None and drone_id in self._drone_task:
                # The drone returns holding a task of its own; the station plans it afresh.
                del self._drone_task[drone_id]
                self._planning_needed = True
            elif station_task is not None and self._drone_task.get(drone_id) != station_task:
                # An assignment sent while the drone was out of range is sent again.
                self._drone_task[drone_id] = station_task
                self.messages.send("assignment", {
                    "sender": "station", "recipient": drone_id, "target": station_task, "step": step,
                })
            for target, observation in observations:
                if target not in self._station_known:
                    fusion = self._fusions[target]
                    fusion.add(observation)
                    if fusion.complete:
                        if target in self.estimates:
                            self.duplicate_completions += 1
                        else:
                            self.estimates[target] = fusion.estimate
                        self._station_learns_completion(target, step, fusion_owner=True)
            observations.clear()
        for drone_id, last_heard in list(self._last_heard.items()):
            if drone_id not in self.detections and step - last_heard >= self.timeout_steps:
                self.detections[drone_id] = step
                self.assigned.pop(drone_id, None)
                if drone_id not in scenario.active_ids:
                    self._drone_task.pop(drone_id, None)
                self._reported_positions.pop(drone_id, None)
                self._reported_distances.pop(drone_id, None)
                self._buffers[drone_id].clear()
                self._planning_needed = True
        if self._planning_needed:
            self._plan(step)

    def _station_learns_completion(self, target: int, step: int, fusion_owner: bool = False) -> None:
        """Record a completion at the station and release the drones assigned to it."""
        if target in self._station_known:
            return
        self._station_known.add(target)
        owners = [owner for owner, task in self.assigned.items() if task == target]
        if fusion_owner and target not in self.completion_owners:
            self.completion_owners[target] = owners[0] if owners else None
        for owner in owners:
            del self.assigned[owner]
            # The station transmits without knowing whether the drone is in range or alive.
            self.messages.send("completion", {
                "sender": "station", "recipient": owner, "target": target, "step": step,
            })
            if owner in self._connected:
                self._known_completed[owner].add(target)
                if self._drone_task.get(owner) == target:
                    del self._drone_task[owner]
        self._planning_needed = True

    def _plan(self, step: int) -> None:
        # The station plans for every drone it has heard from and not declared failed.
        idle = sorted(set(self._reported_positions) - set(self.assigned))
        pending = sorted(set(range(len(self.scenario.targets))) - self._station_known
                         - set(self.assigned.values()))
        if idle and pending:
            positions = np.array([self._reported_positions[drone_id] for drone_id in idle])
            targets = self.scenario.targets[pending]
            distances = np.linalg.norm(positions[:, None, :] - targets[None, :, :], axis=2)
            costs = np.array([
                [task_cost(float(distance), self._reported_distances[drone_id], self.d_max)
                 for distance in row]
                for drone_id, row in zip(idle, distances)
            ])
            rows, columns = linear_sum_assignment(costs)
            for row, column in zip(rows, columns):
                drone_id, target = idle[int(row)], pending[int(column)]
                self.assigned[drone_id] = target
                if drone_id in self._connected:
                    self._drone_task[drone_id] = target
                self.messages.send("assignment", {
                    "sender": "station", "recipient": drone_id, "target": target, "step": step,
                })
        self._planning_needed = False

    def assignments(self, scenario: Scenario) -> dict[int, int]:
        """Each active drone's current task, as the drone itself believes it."""
        assignments = {}
        for index, drone_id in enumerate(scenario.active_ids):
            task = self._drone_task.get(drone_id)
            if task is None and drone_id not in self._connected:
                pending = set(range(len(scenario.targets))) - self._known_completed[drone_id]
                if pending:
                    position = scenario.world.swarm.positions[index]
                    task = min(pending, key=lambda target: (
                        float(np.linalg.norm(position - scenario.targets[target])), target))
                    self._drone_task[drone_id] = task
                    if not self.station_alive:
                        self.assigned[drone_id] = task
            if task is not None:
                assignments[drone_id] = task
        return assignments

    def complete(self, drone_id: int, target_id: int) -> None:
        if self.assigned.get(drone_id) != target_id:
            raise ValueError("completion does not match the current assignment")
        del self.assigned[drone_id]
        if self._drone_task.get(drone_id) == target_id:
            del self._drone_task[drone_id]

    def lose_station(self) -> None:
        self.station_alive = False
        self._connected = set()
