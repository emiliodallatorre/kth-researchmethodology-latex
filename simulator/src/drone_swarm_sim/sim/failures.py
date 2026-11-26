"""Paired failure selection and scheduled injection."""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from drone_swarm_sim.sim.comms import communication_graph
from drone_swarm_sim.sim.world import Scenario

FailureCondition = Literal["nominal", "random", "targeted", "coordinator"]


@dataclass(frozen=True)
class FailureConfig:
    condition: FailureCondition = "nominal"
    step: int | None = None

    def __post_init__(self) -> None:
        if self.condition not in ("nominal", "random", "targeted", "coordinator"):
            raise ValueError("unknown failure condition")
        if self.condition == "nominal":
            if self.step is not None:
                raise ValueError("nominal trials must not specify a failure step")
        elif self.step is None or self.step < 0:
            raise ValueError("failure trials require a non-negative failure step")


def select_failed_drone(scenario: Scenario, seed: int, condition: FailureCondition, *,
                        assigned_counts: dict[int, int] | None = None,
                        initial_degrees: dict[int, int] | None = None) -> int | None:
    if condition == "random":
        rng = np.random.default_rng([seed, 7])
        return int(rng.choice(scenario.active_ids))
    if condition == "targeted":
        degrees = initial_degrees
        if degrees is None:
            degrees = dict(communication_graph(scenario, 8.0).degree)
        counts = assigned_counts if assigned_counts is not None else {}
        return min(degrees, key=lambda drone_id: (
            -degrees[drone_id], -counts.get(drone_id, 0), drone_id))
    return None
