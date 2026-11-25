"""Numerical kernels for distance-based simulation checks."""

import numpy as np
from numba import njit

_FLOAT_INFO = np.finfo(np.float64)
_MIN_SUBNORMAL = np.nextafter(0.0, 1.0)
_SAFE_MIN = 4 * np.sqrt(_FLOAT_INFO.tiny)
_SAFE_MAX = np.sqrt(_FLOAT_INFO.max) / 4


@njit(cache=True)
def pairwise_distances(positions):
    count = len(positions)
    distances = np.zeros((count, count))
    for i in range(count):
        for j in range(i + 1, count):
            dx = positions[i, 0] - positions[j, 0]
            dy = positions[i, 1] - positions[j, 1]
            distance = np.sqrt(dx * dx + dy * dy)
            distances[i, j] = distance
            distances[j, i] = distance
    return distances


def threshold_tolerance(radius):
    # NumPy's dot product can round differently, especially near underflow.
    magnitude = abs(radius)
    if magnitude < _SAFE_MIN or magnitude > _SAFE_MAX:
        return float("inf")
    return 8 * (_FLOAT_INFO.eps * magnitude + _MIN_SUBNORMAL)


@njit(cache=True)
def _sensing_range(positions, targets, radius, tolerance):
    in_range = np.empty((len(positions), len(targets)), dtype=np.bool_)
    boundary = []
    for i in range(len(positions)):
        for j in range(len(targets)):
            dx = positions[i, 0] - targets[j, 0]
            dy = positions[i, 1] - targets[j, 1]
            distance = np.sqrt(dx * dx + dy * dy)
            in_range[i, j] = distance <= radius
            if abs(distance - radius) <= tolerance:
                boundary.append((i, j))
    return in_range, boundary


def sensing_range(positions, targets, radius):
    in_range, boundary = _sensing_range(positions, targets, radius, threshold_tolerance(radius))
    for i, j in boundary:
        in_range[i, j] = np.linalg.norm(positions[i] - targets[j]) <= radius
    return in_range
