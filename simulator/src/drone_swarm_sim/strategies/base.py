"""Interface between the trial loop and allocation policies."""

from abc import ABC, abstractmethod

from drone_swarm_sim.sim.world import Scenario


class AllocationStrategy(ABC):
    @abstractmethod
    def assignments(self, scenario: Scenario) -> dict[int, int]:
        """Return at most one current target per active drone."""

    @abstractmethod
    def complete(self, drone_id: int, target_id: int) -> None:
        """Inform the strategy that an assigned target has been localized."""
