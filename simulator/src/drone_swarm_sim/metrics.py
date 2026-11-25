"""Metrics calculated from completed tasks and surviving drones."""

import numpy as np
from numpy.typing import NDArray


def localization_rmse(estimates: dict[int, NDArray[np.float64]],
                      targets: NDArray[np.float64]) -> float | None:
    if not estimates:
        return None
    squared_errors = [float(np.sum((estimate - targets[target]) ** 2))
                      for target, estimate in estimates.items()]
    return float(np.sqrt(np.mean(squared_errors)))


def workload_statistics(active_ids: list[int], completion_owners: dict[int, int | None]
                        ) -> tuple[dict[int, int], float | None]:
    workloads = {drone_id: 0 for drone_id in active_ids}
    for owner in completion_owners.values():
        if owner in workloads:
            workloads[owner] += 1
    values = np.asarray(list(workloads.values()), dtype=float)
    if len(values) < 2 or not values.mean():
        return workloads, None
    return workloads, float(values.std(ddof=1) / values.mean())
