"""Battery-weighted task cost shared by the centralized and decentralized strategies."""

from math import isfinite

BATTERY_FLOOR = 0.05


def validate_d_max(d_max: float | None) -> None:
    """``None`` disables the battery term; otherwise ``d_max`` must be finite and positive."""
    if d_max is not None and (isinstance(d_max, bool) or not isfinite(d_max) or d_max <= 0):
        raise ValueError("d_max must be finite and positive, or None to disable the battery term")


def battery_fraction(distance_flown: float, d_max: float | None) -> float:
    """Remaining nominal battery fraction ``1 - d_flown / d_max``, floored for bidding."""
    if d_max is None:
        return 1.0
    return max(1.0 - distance_flown / d_max, BATTERY_FLOOR)


def task_cost(distance: float, distance_flown: float, d_max: float | None) -> float:
    """Travel distance to a task divided by the floored remaining battery fraction.

    Drones never stop because of the battery; it only makes depleted drones less attractive.
    """
    return distance / battery_fraction(distance_flown, d_max)
