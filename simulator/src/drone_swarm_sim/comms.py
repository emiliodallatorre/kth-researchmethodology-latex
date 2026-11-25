"""Communication topology and deterministic message accounting."""

import json
from dataclasses import dataclass, field
from typing import Any

import networkx as nx
import numpy as np

from drone_swarm_sim.world import Scenario


def communication_graph(scenario: Scenario, radius: float) -> nx.Graph:
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("communication radius must be finite and positive")
    graph = nx.Graph()
    graph.add_nodes_from(scenario.active_ids)
    for i, drone_id in enumerate(scenario.active_ids):
        for j in range(i + 1, len(scenario.active_ids)):
            if np.linalg.norm(scenario.world.swarm.positions[i] - scenario.world.swarm.positions[j]) <= radius:
                graph.add_edge(drone_id, scenario.active_ids[j])
    return graph


@dataclass
class MessageCounter:
    messages: int = 0
    bytes: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    bytes_by_type: dict[str, int] = field(default_factory=dict)

    def send(self, message_type: str, payload: dict[str, Any]) -> None:
        if "type" in payload:
            raise ValueError("payload must not override the message type")
        encoded = json.dumps(
            {"type": message_type, **payload},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        self.messages += 1
        self.bytes += len(encoded)
        self.by_type[message_type] = self.by_type.get(message_type, 0) + 1
        self.bytes_by_type[message_type] = self.bytes_by_type.get(message_type, 0) + len(encoded)
