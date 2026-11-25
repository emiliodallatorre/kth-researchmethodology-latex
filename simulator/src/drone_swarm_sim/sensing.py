"""Deterministic observations and independent localization accumulators."""

from dataclasses import dataclass, field
from math import ceil, isfinite

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class SensingConfig:
    radius: float = 1.0
    sigma: float = 0.5
    uncertainty: float = 0.1

    def __post_init__(self) -> None:
        if not all(isfinite(x) and x > 0 for x in (self.radius, self.sigma, self.uncertainty)):
            raise ValueError("sensing parameters must be finite and positive")

    @property
    def required_observations(self) -> int:
        return ceil((self.sigma / self.uncertainty) ** 2)


def observe(seed: int, drone_id: int, target_id: int, step: int,
            target: FloatArray, sigma: float) -> FloatArray:
    """Generate a strategy-independent observation for one drone, target and step."""
    rng = np.random.default_rng([seed, drone_id, target_id, step])
    return target + rng.normal(0.0, sigma, size=2)


@dataclass
class Fusion:
    config: SensingConfig
    count: int = 0
    total: FloatArray = field(default_factory=lambda: np.zeros(2))

    def add(self, observation: FloatArray) -> None:
        self.total += observation
        self.count += 1

    @property
    def complete(self) -> bool:
        return self.count >= self.config.required_observations

    @property
    def estimate(self) -> FloatArray:
        if not self.count:
            raise ValueError("cannot estimate a target without observations")
        return self.total / self.count
