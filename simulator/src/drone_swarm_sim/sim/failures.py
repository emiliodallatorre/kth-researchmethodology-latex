"""Paired failure selection and injection triggers."""

from dataclasses import dataclass
from math import ceil
from typing import Literal

import numpy as np

from drone_swarm_sim.sim.comms import communication_graph
from drone_swarm_sim.sim.world import Scenario

FailureCondition = Literal["nominal", "random", "targeted", "coordinator", "multiple"]
FailureTrigger = Literal["progress", "step"]
TARGETED_SELECTION_RADIUS = 8.0


def progress_threshold(targets: int) -> int:
    """Number of completed tasks after which a progress-triggered failure is injected."""
    if targets < 1:
        raise ValueError("a mission needs at least one target")
    return ceil(targets / 3)


def failure_count(drones: int, fraction: float) -> int:
    """Number of drones that fail in a multiple-failure trial: the fraction, rounded up."""
    if not 0 < fraction < 1:
        raise ValueError("the failure fraction must be between 0 and 1")
    return max(1, min(drones - 1, ceil(fraction * drones - 1e-9)))


def progress_schedule(targets: int, count: int) -> tuple[int, ...]:
    """Completion counts at which ``count`` staggered failures are injected.

    One failure happens after a third of the targets, as in the single-failure conditions.
    Several failures are spread evenly from a sixth to two thirds of the targets.
    """
    if count < 1:
        raise ValueError("at least one failure is required")
    if count == 1:
        return (progress_threshold(targets),)
    return tuple(max(1, ceil(targets * (1 / 6 + index * 0.5 / (count - 1)) - 1e-9))
                 for index in range(count))


@dataclass(frozen=True)
class FailureConfig:
    """When a failure occurs.

    A failure is triggered either at a fixed simulation step (``step``) or at the start of
    the first step after the trial has recorded ``after_completions`` completed tasks.
    """

    condition: FailureCondition = "nominal"
    step: int | None = None
    after_completions: int | None = None
    # Completion counts of the later failures in a multiple-failure trial; the first one is
    # ``after_completions``.
    later_completions: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if self.condition not in ("nominal", "random", "targeted", "coordinator", "multiple"):
            raise ValueError("unknown failure condition")
        if self.later_completions and (self.condition != "multiple" or self.after_completions is None):
            raise ValueError("later failures require a progress-triggered multiple-failure trial")
        if any(type(item) is not int or item < 1 for item in self.later_completions):
            raise ValueError("later completion counts must be positive integers")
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

    @property
    def schedule(self) -> tuple[int, ...]:
        """Completion counts (or the step) at which each failure is injected, in order."""
        if self.condition == "nominal":
            return ()
        if self.step is not None:
            return (self.step,)
        assert self.after_completions is not None
        return (self.after_completions, *self.later_completions)

    def due_at(self, index: int, step: int, completions: int) -> bool:
        """Whether failure number ``index`` of the schedule is due at the start of ``step``."""
        if self.step is not None:
            return step == self.step
        return completions >= self.schedule[index]

    def due(self, step: int, completions: int) -> bool:
        """Whether the failure is due at the start of ``step``, given recorded completions."""
        if self.condition == "nominal":
            return False
        if self.step is not None:
            return step == self.step
        assert self.after_completions is not None
        return completions >= self.after_completions


def select_failed_drones(scenario: Scenario, seed: int, condition: FailureCondition,
                         count: int = 1) -> list[int]:
    """The drones that fail, in failure order.

    Multiple failure draws ``count`` distinct drones with ``default_rng([seed, 7])``; the other
    conditions use :func:`select_failed_drone`.
    """
    if condition == "multiple":
        rng = np.random.default_rng([seed, 7])
        return [int(drone) for drone in rng.choice(scenario.active_ids, size=count, replace=False)]
    failed = select_failed_drone(scenario, seed, condition)
    return [] if failed is None else [failed]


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
