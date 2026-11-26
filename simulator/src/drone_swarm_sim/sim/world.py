"""Seeded scenarios and an adapter for the upstream dynamics."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from swarm_sim.agent import SwarmState
from swarm_sim.config import SimulationConfig
from swarm_sim.formation import offsets_for
from swarm_sim.world import World

from drone_swarm_sim.sim.kernels import pairwise_distances, threshold_tolerance

FloatArray = NDArray[np.float64]


@dataclass
class Scenario:
    world: World
    targets: FloatArray
    active_ids: list[int]
    distance: float = 0.0
    distance_by_drone: dict[int, float] = field(default_factory=dict)
    collisions: int = 0
    _colliding: set[tuple[int, int]] = field(default_factory=set)
    _hover: dict[int, FloatArray] = field(default_factory=dict)
    _busy: set[int] = field(default_factory=set)
    damping_rate: float = 0.0

    @classmethod
    def create(cls, drones: int, seed: int, config: SimulationConfig | None = None, *,
               damping_rate: float = 0.0) -> "Scenario":
        """Create a seeded scenario.

        ``damping_rate`` adds linear velocity drag, ``v <- v * exp(-rate * dt)`` before each
        upstream step, so drones settle at their seek point instead of orbiting it.
        """
        if drones < 1 or seed < 0:
            raise ValueError("drones must be positive and seed must be non-negative")
        if not np.isfinite(damping_rate) or damping_rate < 0:
            raise ValueError("damping rate must be finite and non-negative")
        world = World.random_swarm(config or SimulationConfig(), drones, seed)
        world.swarm.positions += np.array([-10.0, 0.0])
        targets = offsets_for("grid", 2 * drones, spacing=2.2) + np.array([10.0, 0.0])
        scenario = cls(world, targets, list(range(drones)), damping_rate=float(damping_rate))
        scenario.distance_by_drone = {drone_id: 0.0 for drone_id in scenario.active_ids}
        scenario._hover = {
            drone_id: position.copy()
            for drone_id, position in zip(scenario.active_ids, world.swarm.positions)
        }
        scenario._record_spacing()
        return scenario

    def remove_drone(self, drone_id: int) -> None:
        """Remove a failed drone while preserving the identities of the survivors."""
        index = self.active_ids.index(drone_id)
        self.active_ids.pop(index)
        self.world.swarm = SwarmState(
            np.delete(self.world.swarm.positions, index, axis=0),
            np.delete(self.world.swarm.velocities, index, axis=0),
        )
        self._hover.pop(drone_id)
        self._busy.discard(drone_id)
        self._colliding = {pair for pair in self._colliding if drone_id not in pair}
        self.world.task_targets = None

    def step(self, assignments: dict[int, int]) -> None:
        """Move active drones toward their assigned target or their idle anchor."""
        if not set(assignments).issubset(self.active_ids):
            raise ValueError("assignments contain an inactive drone")
        if any(task < 0 or task >= len(self.targets) for task in assignments.values()):
            raise ValueError("assignment references an unknown target")
        if not self.active_ids:
            return
        destinations = []
        for index, drone_id in enumerate(self.active_ids):
            if drone_id in assignments:
                destinations.append(self.targets[assignments[drone_id]])
            else:
                if drone_id in self._busy:
                    self._hover[drone_id] = self.world.swarm.positions[index].copy()
                destinations.append(self._hover[drone_id])
        self._busy = set(assignments)
        self.world.task_targets = np.asarray(destinations)
        previous = self.world.swarm.positions.copy()
        if self.damping_rate:
            self.world.swarm.velocities *= np.exp(-self.damping_rate * self.world.config.dt)
        self.world.step()
        distances = np.linalg.norm(self.world.swarm.positions - previous, axis=1)
        self.distance += float(distances.sum())
        for drone_id, distance in zip(self.active_ids, distances):
            self.distance_by_drone[drone_id] += float(distance)
        self._record_spacing()

    def _record_spacing(self) -> None:
        distances = pairwise_distances(self.world.swarm.positions)
        pairs = set()
        collision_distance = 2 * self.world.config.collision_radius
        tolerance = threshold_tolerance(collision_distance)
        for i in range(len(self.active_ids)):
            for j in range(i + 1, len(self.active_ids)):
                distance = float(distances[i, j])
                self.world.min_pairwise_distance = min(self.world.min_pairwise_distance, distance)
                if abs(distance - collision_distance) <= tolerance:
                    distance = float(np.linalg.norm(self.world.swarm.positions[i] - self.world.swarm.positions[j]))
                if distance < collision_distance:
                    pairs.add((self.active_ids[i], self.active_ids[j]))
        self.collisions += len(pairs - self._colliding)
        self._colliding = pairs
