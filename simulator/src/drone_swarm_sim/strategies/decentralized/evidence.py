"""Source-tagged observation evidence exchanged between neighboring drones."""

from dataclasses import dataclass, field
from typing import Callable

import networkx as nx
import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.sim.comms import MessageCounter

FloatArray = NDArray[np.float64]
EvidenceKey = tuple[int, int]  # (target, source index)


@dataclass
class EvidenceExchange:
    """Per-drone cumulative observation sums, indexed by the drone that made them.

    Each step a drone sends each neighbor the source summaries that changed since it last sent
    them on that link. Receivers keep the newest count from each source, so repeated messages
    and reconnecting components never count the same observation twice. A summary received
    from a neighbor is not echoed straight back to it. New links exchange all known summaries.
    """

    drone_ids: tuple[int, ...]
    targets: int
    sigma: float
    counts: dict[int, NDArray[np.int64]] = field(init=False)
    sums: dict[int, FloatArray] = field(init=False)
    _source_indices: dict[int, int] = field(init=False)
    _dirty: dict[int, set[EvidenceKey]] = field(init=False)
    _neighbors: dict[int, set[int]] = field(init=False)
    _predecessors: dict[int, dict[EvidenceKey, int]] = field(init=False)
    _sent: dict[tuple[int, int], dict[tuple[int, int], int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.drone_ids = tuple(sorted(self.drone_ids))
        self._source_indices = {drone: index for index, drone in enumerate(self.drone_ids)}
        sources = len(self.drone_ids)
        self.counts = {drone: np.zeros((self.targets, sources), dtype=np.int64) for drone in self.drone_ids}
        self.sums = {drone: np.zeros((self.targets, sources, 2)) for drone in self.drone_ids}
        self._dirty = {drone: set() for drone in self.drone_ids}
        self._neighbors = {drone: set() for drone in self.drone_ids}
        self._predecessors = {drone: {} for drone in self.drone_ids}

    def record(self, drone: int, target: int, observation: FloatArray) -> None:
        source = self._source_indices[drone]
        self.counts[drone][target, source] += 1
        self.sums[drone][target, source] += observation
        self._dirty[drone].add((target, source))
        self._predecessors[drone].pop((target, source), None)

    def observation_count(self, drone: int, target: int) -> int:
        return int(self.counts[drone][target].sum())

    def information(self, drone: int, target: int) -> FloatArray:
        """Pooled information matrix of independent isotropic observations."""
        return self.observation_count(drone, target) / self.sigma**2 * np.eye(2)

    def estimate(self, drone: int, target: int) -> FloatArray:
        count = self.observation_count(drone, target)
        if not count:
            raise ValueError("cannot estimate a target without observations")
        return self.sums[drone][target].sum(axis=0) / count

    def precise_enough(self, drone: int, target: int, uncertainty: float) -> bool:
        precision = self.observation_count(drone, target) / self.sigma**2
        threshold = 1 / uncertainty**2
        return precision >= threshold or bool(np.isclose(precision, threshold, rtol=1e-12, atol=0))

    def exchange(self, graph: nx.Graph, step: int, messages: MessageCounter,
                 skip: Callable[[int, int], bool] = lambda drone, target: False) -> None:
        """Run one synchronous exchange round over the current communication graph.

        ``skip(drone, target)`` suppresses summaries for targets the sender knows are complete.
        """
        received: dict[int, list[tuple[int, int, int, int, float, float]]] = {drone: [] for drone in graph}
        next_dirty: dict[int, set[EvidenceKey]] = {drone: set() for drone in graph}
        for drone in sorted(graph):
            counts, sums = self.counts[drone], self.sums[drone]
            neighbors = sorted(graph.neighbors(drone))
            keys = set(self._dirty[drone])
            if set(neighbors) - self._neighbors[drone]:
                keys.update((int(target), int(source)) for target, source in np.argwhere(counts > 0))
            broadcast: dict[EvidenceKey, list] = {}
            for neighbor in neighbors:
                sent = self._sent.setdefault((drone, neighbor), {})
                updates = []
                for target, source in sorted(keys):
                    if skip(drone, target):
                        continue
                    count = int(counts[target, source])
                    source_id = self.drone_ids[source]
                    if count <= sent.get((target, source_id), 0):
                        continue
                    if self._predecessors[drone].get((target, source)) == neighbor:
                        continue
                    update = [target, source_id, count,
                              float(sums[target, source, 0]), float(sums[target, source, 1])]
                    updates.append(update)
                    broadcast[(target, source)] = update
                    sent[(target, source_id)] = count
                if updates:
                    messages.send("evidence", {"sender": drone, "recipient": neighbor, "step": step,
                                               "contributions": updates}, transmitted=False)
                    received[neighbor].extend((drone, *update) for update in updates)
            if broadcast:
                messages.transmit("evidence", {"sender": drone, "step": step,
                                               "contributions": [broadcast[key] for key in sorted(broadcast)]})
            for target, source in self._dirty[drone]:
                count = int(counts[target, source])
                source_id = self.drone_ids[source]
                if not skip(drone, target) and (not neighbors or any(
                    self._sent.get((drone, neighbor), {}).get((target, source_id), 0) < count
                    for neighbor in neighbors
                )):
                    next_dirty[drone].add((target, source))
            self._neighbors[drone] = set(neighbors)
        for drone, updates in received.items():
            for sender, target, source_id, count, sum_x, sum_y in updates:
                source = self._source_indices[int(source_id)]
                if count <= self.counts[drone][target, source]:
                    continue
                self.counts[drone][target, source] = int(count)
                self.sums[drone][target, source] = [sum_x, sum_y]
                next_dirty[drone].add((target, source))
                self._predecessors[drone][(target, source)] = sender
                self._sent.setdefault((drone, sender), {})[(target, int(source_id))] = int(count)
            self._dirty[drone] = next_dirty[drone]
