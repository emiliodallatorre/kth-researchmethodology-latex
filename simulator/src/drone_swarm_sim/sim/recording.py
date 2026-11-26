"""Optional, deterministic event and trajectory recording."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, TextIO

import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.sim.world import Scenario


@dataclass
class JsonlEvents:
    stream: TextIO

    def __call__(self, event: dict[str, Any]) -> None:
        self.stream.write(json.dumps(event, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False) + "\n")


@dataclass
class Trajectory:
    drones: int
    steps: list[int] = field(default_factory=list)
    positions: list[NDArray[np.float64]] = field(default_factory=list)
    velocities: list[NDArray[np.float64]] = field(default_factory=list)
    targets: NDArray[np.float64] | None = None
    dt: float | None = None

    def sample(self, scenario: Scenario, step: int) -> None:
        if self.steps and step <= self.steps[-1]:
            raise ValueError("trajectory steps must increase")
        positions = np.full((self.drones, 2), np.nan)
        velocities = np.full((self.drones, 2), np.nan)
        if self.targets is None:
            self.targets = scenario.targets.copy()
            self.dt = scenario.world.config.dt
        positions[scenario.active_ids] = scenario.world.swarm.positions
        velocities[scenario.active_ids] = scenario.world.swarm.velocities
        self.steps.append(step)
        self.positions.append(positions)
        self.velocities.append(velocities)

    def save(self, path: Path | BinaryIO) -> None:
        if self.targets is None or self.dt is None:
            raise ValueError("cannot save an empty trajectory")
        steps = np.asarray(self.steps, dtype=np.int64)
        np.savez_compressed(path, steps=steps, time=steps * self.dt,
                            positions=np.asarray(self.positions), velocities=np.asarray(self.velocities),
                            targets=self.targets)
