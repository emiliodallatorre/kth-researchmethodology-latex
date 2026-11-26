"""Paired failure selection and injection triggers."""

from dataclasses import dataclass
from math import ceil
from typing import Literal

import numpy as np

from drone_swarm_sim.sim.comms import communication_graph
from drone_swarm_sim.sim.world import Scenario

FailureCondition = Literal["nominal", "random", "targeted", "coordinator"]
FailureTrigger = Literal["progress", "step"]
TARGETED_SELECTION_RADIUS = 8.0


def progress_threshold(targets: int) -> int:
    """Number of completed tasks after which a progress-triggered failure is injected."""
    if targets < 1:
        raise ValueError("a mission needs at least one target")
    return ceil(targets / 3)


@dataclass(frozen=True)
class FailureConfig:
    """When a failure occurs.

    A failure is triggered either at a fixed simulation step (``step``) or at the start of
    the first step after the trial has recorded ``after_completions`` completed tasks.
    """

    condition: FailureCondition = "nominal"
    step: int | None = None
    after_completions: int | None = None

    def __post_init__(self) -> None:
        if self.condition not in ("nominal", "random", "targeted", "coordinator"):
            raise ValueError("unknown failure condition")
        if self.condition == "nominal":
            if self.step is not None or self.after_completions is not None:
                raise ValueError("nominal trials must not specify a failure trigger")
            return
        if (self.step is None) == (self.after_completions is None):
            raise ValueError("failure trials require exactly one of a failure step or a completion count")
        if self.step is not None and (type(self.step) is not int or self.step < 0):
            raise ValueError("the failure step must be a non-negative integer")
        if self.after_completions is not None and (
            type(self.after_completions) is not int or self.after_completions < 1
        ):
            raise ValueError("the completion count must be a positive integer")

    @property
    def trigger(self) -> FailureTrigger | None:
        if self.condition == "nominal":
            return None
        return "step" if self.step is not None else "progress"

    @property
    def threshold(self) -> int | None:
        return self.step if self.step is not None else self.after_completions

    def due(self, step: int, completions: int) -> bool:
        """Whether the failure is due at the start of ``step``, given recorded completions."""
        if self.condition == "nominal":
            return False
        if self.step is not None:
            return step == self.step
        assert self.after_completions is not None
        return completions >= self.after_completions


def select_failed_drone(scenario: Scenario, seed: int, condition: FailureCondition) -> int | None:
    """Select the failed drone from the initial scenario, independently of the strategy.

    Random failure draws one drone with ``default_rng([seed, 7])``. Targeted failure takes the
    highest-degree drone in the initial communication graph at the reference radius; ties are
    broken by the smallest sum of distances to the other drones, then by the lowest drone ID.
    """
    if condition == "random":
        rng = np.random.default_rng([seed, 7])
        return int(rng.choice(scenario.active_ids))
    if condition == "targeted":
        degrees = dict(communication_graph(scenario, TARGETED_SELECTION_RADIUS).degree)
        positions = scenario.world.swarm.positions
        spread = {
            drone_id: float(np.linalg.norm(positions - positions[index], axis=1).sum())
            for index, drone_id in enumerate(scenario.active_ids)
        }
        return min(degrees, key=lambda drone_id: (-degrees[drone_id], spread[drone_id], drone_id))
    return None
