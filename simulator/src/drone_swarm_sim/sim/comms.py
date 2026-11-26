"""Communication topology and deterministic message accounting."""

import json
from dataclasses import dataclass, field
from typing import Any, Callable

import networkx as nx
import numpy as np

from drone_swarm_sim.sim.kernels import pairwise_distances, threshold_tolerance
from drone_swarm_sim.sim.world import Scenario


def communication_graph(scenario: Scenario, radius: float) -> nx.Graph:
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("communication radius must be finite and positive")
    graph = nx.Graph()
    graph.add_nodes_from(scenario.active_ids)
    distances = pairwise_distances(scenario.world.swarm.positions)
    tolerance = threshold_tolerance(radius)
    for i, drone_id in enumerate(scenario.active_ids):
        for j in range(i + 1, len(scenario.active_ids)):
            distance = distances[i, j]
            if abs(distance - radius) <= tolerance:
                distance = np.linalg.norm(scenario.world.swarm.positions[i] - scenario.world.swarm.positions[j])
            if distance <= radius:
                graph.add_edge(drone_id, scenario.active_ids[j])
    return graph


def encoded_size(message_type: str, payload: dict[str, Any]) -> int:
    """UTF-8 size of a message as compact JSON with sorted keys."""
    if "type" in payload:
        raise ValueError("payload must not override the message type")
    return len(json.dumps(
        {"type": message_type, **payload},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8"))


@dataclass
class MessageCounter:
    """Counts messages under two conventions.

    ``messages`` and ``bytes`` count point-to-point messages, one per sender and recipient.
    ``transmissions`` and ``transmission_bytes`` count radio transmissions: a point-to-point
    message is one transmission, and a local broadcast heard by all neighbors is one
    transmission carrying the union of what the sender has for them.
    """

    messages: int = 0
    bytes: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    bytes_by_type: dict[str, int] = field(default_factory=dict)
    transmissions: int = 0
    transmission_bytes: int = 0
    on_send: Callable[[str, dict[str, Any]], None] | None = None

    def send(self, message_type: str, payload: dict[str, Any], *, transmitted: bool = True) -> None:
        """Count one point-to-point message; ``transmitted=False`` when it is part of a broadcast."""
        size = encoded_size(message_type, payload)
        self.messages += 1
        self.bytes += size
        self.by_type[message_type] = self.by_type.get(message_type, 0) + 1
        self.bytes_by_type[message_type] = self.bytes_by_type.get(message_type, 0) + size
        if transmitted:
            self.transmissions += 1
            self.transmission_bytes += size
        if self.on_send is not None:
            self.on_send(message_type, payload)

    def transmit(self, message_type: str, payload: dict[str, Any]) -> None:
        """Count one local broadcast transmission whose recipients are counted with ``send``."""
        self.transmissions += 1
        self.transmission_bytes += encoded_size(message_type, payload)
