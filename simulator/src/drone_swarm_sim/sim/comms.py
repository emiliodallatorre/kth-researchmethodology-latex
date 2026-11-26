"""Communication topology and deterministic message accounting."""

import json
from collections import deque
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


def breadth_first_tree(graph: nx.Graph, source: int) -> dict[int, int | None]:
    """Return deterministic parents for the source's connected component."""
    if source not in graph:
        raise ValueError("source is not in the communication graph")
    parents: dict[int, int | None] = {source: None}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for neighbor in sorted(graph.neighbors(node)):
            if neighbor not in parents:
                parents[neighbor] = node
                queue.append(neighbor)
    return parents


def breadth_first_forest(graph: nx.Graph, sources: list[int]) -> dict[int, int | None]:
    """Return deterministic parents for a forest rooted at the given sources."""
    roots = sorted(set(sources))
    if not roots or any(source not in graph for source in roots):
        raise ValueError("sources must be non-empty nodes in the communication graph")
    parents: dict[int, int | None] = {source: None for source in roots}
    queue = deque(roots)
    while queue:
        node = queue.popleft()
        for neighbor in sorted(graph.neighbors(node)):
            if neighbor not in parents:
                parents[neighbor] = node
                queue.append(neighbor)
    return parents


def route(graph: nx.Graph, source: int, destination: int) -> list[int]:
    parents = breadth_first_tree(graph, source)
    if destination not in parents:
        raise ValueError("destination is not reachable")
    path = [destination]
    while path[-1] != source:
        parent = parents[path[-1]]
        assert parent is not None
        path.append(parent)
    return list(reversed(path))


@dataclass
class MessageCounter:
    messages: int = 0
    bytes: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    bytes_by_type: dict[str, int] = field(default_factory=dict)
    on_send: Callable[[str, dict[str, Any]], None] | None = None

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
        if self.on_send is not None:
            self.on_send(message_type, payload)

    def forward(self, graph: nx.Graph, path: list[int], message_type: str,
                payload: dict[str, Any]) -> None:
        if not path or any(node not in graph for node in path):
            raise ValueError("path contains unknown nodes")
        if any(not graph.has_edge(a, b) for a, b in zip(path, path[1:])):
            raise ValueError("path contains a non-edge")
        for sender, recipient in zip(path, path[1:]):
            self.send(message_type, {"sender": sender, "recipient": recipient, "body": payload})

    def flood(self, graph: nx.Graph, source: int, message_type: str,
              payload: dict[str, Any]) -> list[int]:
        parents = breadth_first_tree(graph, source)
        for recipient, sender in parents.items():
            if sender is not None:
                self.send(message_type, {"sender": sender, "recipient": recipient, "body": payload})
        return list(parents)
