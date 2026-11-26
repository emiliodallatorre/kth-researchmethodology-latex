"""Component-local auctions, leases and synchronous max-consensus."""

from dataclasses import dataclass, field, replace
from math import inf
from typing import Any, Callable, Literal

import networkx as nx
import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.sim.comms import (
    MessageCounter,
    breadth_first_forest,
    communication_graph,
    route,
)
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.strategies.base import AllocationStrategy
from drone_swarm_sim.sim.world import Scenario

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Entry:
    status: Literal["pending", "assigned", "completed"] = "pending"
    epoch: int = 0
    owner: int | None = None
    bid: float | None = None
    lease_step: int = 0

    def priority(self) -> tuple[bool, int, float, float, int]:
        return (self.status == "completed", self.epoch,
                -self.bid if self.bid is not None else -inf,
                -self.owner if self.owner is not None else -inf, self.lease_step)

    def payload(self) -> dict:
        return {"status": self.status, "epoch": self.epoch, "owner": self.owner,
                "bid": self.bid, "lease_step": self.lease_step}


@dataclass
class Decentralized(AllocationStrategy):
    scenario: Scenario
    sensing: SensingConfig
    radius: float = 8.0
    heartbeat_steps: int = 5
    timeout_steps: int = 15
    d_max: float = 100.0
    messages: MessageCounter = field(default_factory=MessageCounter)
    estimates: dict[int, FloatArray] = field(default_factory=dict)
    completion_owners: dict[int, int | None] = field(default_factory=dict)
    tables: dict[int, dict[int, Entry]] = field(init=False)
    routes: dict[int, list[int]] = field(init=False)
    consensus_rounds: list[int] = field(default_factory=list)
    auction_rounds: int = 0
    reauctions: int = 0
    conflicts_detected: int = 0
    conflicts_resolved: int = 0
    heartbeat_detections: dict[int, list[int]] = field(default_factory=dict)
    lease_expirations: dict[int, list[int]] = field(default_factory=dict)
    information: dict[int, FloatArray] = field(init=False)
    information_vectors: dict[int, FloatArray] = field(init=False)
    evidence_counts: dict[int, NDArray[np.int64]] = field(init=False)
    evidence_vectors: dict[int, FloatArray] = field(init=False)
    _source_ids: tuple[int, ...] = field(init=False)
    _source_indices: dict[int, int] = field(init=False)
    _sent_evidence_counts: dict[tuple[int, int], dict[tuple[int, int], int]] = field(default_factory=dict)
    _dirty_evidence: dict[int, set[tuple[int, int]]] = field(init=False)
    _information_neighbors: dict[int, set[int]] = field(init=False)
    _evidence_predecessors: dict[int, dict[tuple[int, int], int]] = field(init=False)
    _pending_completions: dict[tuple[int, int], tuple[Entry, FloatArray]] = field(default_factory=dict)
    _last_heard: dict[tuple[int, int], int] = field(default_factory=dict)
    _silent_neighbors: set[tuple[int, int]] = field(default_factory=set)
    on_event: Callable[[str, dict[str, Any]], None] | None = None
    max_tasks_per_drone: int | None = None

    def __post_init__(self) -> None:
        if self.heartbeat_steps < 1 or self.timeout_steps < 1:
            raise ValueError("heartbeat and timeout must be positive step counts")
        if not np.isfinite(self.d_max) or self.d_max <= 0:
            raise ValueError("d_max must be finite and positive")
        if self.max_tasks_per_drone is not None and (
            type(self.max_tasks_per_drone) is not int or self.max_tasks_per_drone < 1
        ):
            raise ValueError("max_tasks_per_drone must be a positive integer or None")
        # Validate the radius even when no heartbeat has been run.
        communication_graph(self.scenario, self.radius)
        self.tables = {
            drone_id: {target: Entry() for target in range(len(self.scenario.targets))}
            for drone_id in self.scenario.active_ids
        }
        self.routes = {drone_id: [] for drone_id in self.scenario.active_ids}
        self._source_ids = tuple(sorted(self.scenario.active_ids))
        self._source_indices = {drone_id: index for index, drone_id in enumerate(self._source_ids)}
        self._dirty_evidence = {drone_id: set() for drone_id in self.scenario.active_ids}
        self._information_neighbors = {drone_id: set() for drone_id in self.scenario.active_ids}
        self._evidence_predecessors = {drone_id: {} for drone_id in self.scenario.active_ids}
        targets = len(self.scenario.targets)
        sources = len(self._source_ids)
        self.information = {
            drone_id: np.zeros((targets, 2, 2))
            for drone_id in self.scenario.active_ids
        }
        self.information_vectors = {
            drone_id: np.zeros((targets, 2))
            for drone_id in self.scenario.active_ids
        }
        self.evidence_counts = {
            drone_id: np.zeros((targets, sources), dtype=np.int64)
            for drone_id in self.scenario.active_ids
        }
        self.evidence_vectors = {
            drone_id: np.zeros((targets, sources, 2))
            for drone_id in self.scenario.active_ids
        }

    def heartbeat(self, scenario: Scenario, step: int) -> None:
        if step % self.heartbeat_steps:
            return
        graph = communication_graph(scenario, self.radius)
        conflicts = self._count_conflicts(graph)
        for drone_id in sorted(scenario.active_ids):
            renewed = []
            for target, entry in self.tables[drone_id].items():
                if entry.status == "assigned" and entry.owner == drone_id:
                    self.tables[drone_id][target] = replace(entry, lease_step=step)
                    renewed.append(target)
            for neighbor in sorted(graph.neighbors(drone_id)):
                self.messages.send("heartbeat", {
                    "sender": drone_id, "recipient": neighbor, "step": step, "leases": renewed,
                })
                self._last_heard[(neighbor, drone_id)] = step
                self._silent_neighbors.discard((neighbor, drone_id))
        for pair, last_heard in list(self._last_heard.items()):
            observer, neighbor = pair
            if (observer in graph and pair not in self._silent_neighbors
                    and step - last_heard >= self.timeout_steps):
                self.heartbeat_detections.setdefault(neighbor, []).append(step)
                self._silent_neighbors.add(pair)
        self._broadcast_completions(graph)
        self._consensus(graph, step, conflicts)
        self._sync_routes(scenario.active_ids)
        for component in sorted((sorted(c) for c in nx.connected_components(graph)), key=lambda c: c[0]):
            self._auction_component(scenario, graph, component, step)
        self._sync_routes(scenario.active_ids)

    def information_round(self, scenario: Scenario, step: int) -> None:
        graph = communication_graph(scenario, self.radius)
        counts = {drone: self.evidence_counts[drone] for drone in graph}
        vectors = {drone: self.evidence_vectors[drone] for drone in graph}
        received: dict[int, list[tuple[int, int, int, int, float, float]]] = {
            drone: [] for drone in graph
        }
        next_dirty = {drone: set() for drone in graph}
        for drone in sorted(graph):
            neighbors = sorted(graph.neighbors(drone))
            new_neighbors = set(neighbors) - self._information_neighbors[drone]
            keys_to_send = set(self._dirty_evidence[drone])
            if new_neighbors:
                keys_to_send.update(
                    (int(target), int(source))
                    for target, source in np.argwhere(counts[drone] > 0)
                )
            for neighbor in neighbors:
                sent = self._sent_evidence_counts.setdefault((drone, neighbor), {})
                updates = []
                for target, source_index in sorted(keys_to_send):
                    count = int(counts[drone][target, source_index])
                    source_id = self._source_ids[source_index]
                    key = (target, source_id)
                    if count <= sent.get(key, 0):
                        continue
                    if self._evidence_predecessors[drone].get((target, source_index)) == neighbor:
                        continue
                    updates.append([
                        target, source_id, count,
                        float(vectors[drone][target, source_index, 0]),
                        float(vectors[drone][target, source_index, 1]),
                    ])
                    sent[key] = count
                if updates:
                    self.messages.send("consensus", {
                        "sender": drone, "recipient": neighbor, "step": step,
                        "kind": "information", "contributions": updates,
                    })
                    received[neighbor].extend((drone, *update) for update in updates)
            for target, source_index in self._dirty_evidence[drone]:
                count = int(counts[drone][target, source_index])
                if not neighbors or any(
                    self._sent_evidence_counts.get((drone, neighbor), {}).get(
                        (target, self._source_ids[source_index]), 0
                    ) < count
                    for neighbor in neighbors
                ):
                    next_dirty[drone].add((target, source_index))
            self._information_neighbors[drone] = set(neighbors)
        for drone, updates in received.items():
            changed = False
            for sender, target, source_id, count, sum_x, sum_y in updates:
                source_index = self._source_indices[int(source_id)]
                target = int(target)
                if count <= self.evidence_counts[drone][target, source_index]:
                    continue
                self.evidence_counts[drone][target, source_index] = int(count)
                self.evidence_vectors[drone][target, source_index] = [sum_x, sum_y]
                next_dirty[drone].add((target, source_index))
                self._evidence_predecessors[drone][(target, source_index)] = sender
                self._sent_evidence_counts.setdefault((drone, sender), {})[
                    (target, int(source_id))
                ] = int(count)
                changed = True
            if changed:
                self._refresh_information(drone)
            self._dirty_evidence[drone] = next_dirty[drone]
        for drone in sorted(graph):
            for target, entry in self.tables[drone].items():
                if entry.status == "assigned" and entry.owner == drone:
                    if self._precise_enough(drone, target):
                        self.complete(drone, target)
        self._broadcast_completions(graph)
        self._sync_routes(scenario.active_ids)

    def _broadcast_completions(self, graph: nx.Graph) -> None:
        for owner, target in sorted(self._pending_completions):
            if owner not in graph:
                continue
            entry, estimate = self._pending_completions[(owner, target)]
            recipients = self.messages.flood(graph, owner, "completion", {
                "target": target, "entry": entry.payload(),
                "estimate": estimate.tolist(),
            })
            for recipient in recipients:
                current = self.tables[recipient][target]
                if entry.priority() > current.priority():
                    self.tables[recipient][target] = entry
        self._pending_completions.clear()

    def _count_conflicts(self, graph: nx.Graph) -> int:
        conflicts = 0
        for component in nx.connected_components(graph):
            for target in range(len(self.scenario.targets)):
                owners = {self.tables[drone_id][target].owner for drone_id in component
                          if self.tables[drone_id][target].status in ("assigned", "completed")}
                conflicts += len(owners) > 1
        return conflicts

    def _consensus(self, graph: nx.Graph, step: int, conflicts: int | None = None) -> None:
        if conflicts is None:
            conflicts = self._count_conflicts(graph)
        self.conflicts_detected += conflicts
        rounds = 0
        while graph.number_of_nodes():
            rounds += 1
            previous = {drone_id: table.copy() for drone_id, table in self.tables.items()
                        if drone_id in graph}
            updates_by_edge: dict[tuple[int, int], dict[int, Entry]] = {}
            for component in nx.connected_components(graph):
                nodes = sorted(component)
                children_by_holders: dict[tuple[int, ...], dict[int, list[int]]] = {}
                for target in range(len(self.scenario.targets)):
                    winner = max(
                        (previous[drone][target] for drone in nodes),
                        key=Entry.priority,
                    )
                    stale = [drone for drone in nodes if previous[drone][target] != winner]
                    if not stale:
                        continue
                    holders = tuple(
                        drone for drone in nodes if previous[drone][target] == winner
                    )
                    if holders not in children_by_holders:
                        children = {drone: [] for drone in nodes}
                        for child, parent in breadth_first_forest(graph, list(holders)).items():
                            if parent is not None:
                                children[parent].append(child)
                        children_by_holders[holders] = children
                    children = children_by_holders[holders]
                    for sender in nodes:
                        if previous[sender][target] != winner:
                            continue
                        for recipient in children[sender]:
                            if previous[recipient][target] != winner:
                                updates_by_edge.setdefault((sender, recipient), {})[target] = winner
            for (sender, recipient), entries in sorted(updates_by_edge.items()):
                self.messages.send("consensus", {
                    "sender": sender, "recipient": recipient, "step": step, "round": rounds,
                    "table": {str(target): entry.payload() for target, entry in entries.items()},
                })
            changed = False
            for (_, recipient), entries in updates_by_edge.items():
                for target, winner in entries.items():
                    if winner.priority() > self.tables[recipient][target].priority():
                        self.tables[recipient][target] = winner
                        changed = True
            if not changed:
                break
        self.consensus_rounds.append(rounds)
        self.conflicts_resolved += conflicts

    def _sync_routes(self, drone_ids: list[int]) -> None:
        for drone_id in drone_ids:
            owned = {target for target, entry in self.tables[drone_id].items()
                     if entry.status == "assigned" and entry.owner == drone_id}
            self.routes[drone_id] = [target for target in self.routes[drone_id] if target in owned]
            self.routes[drone_id].extend(sorted(owned - set(self.routes[drone_id])))

    def _auction_component(self, scenario: Scenario, graph: nx.Graph,
                           component: list[int], step: int) -> None:
        indices = {drone_id: scenario.active_ids.index(drone_id) for drone_id in component}
        targets = list(range(len(scenario.targets)))
        if self.max_tasks_per_drone is not None:
            # Recover expired work before assigning new work when capacity becomes available.
            targets.sort(key=lambda target: not (
                self.tables[component[0]][target].status == "assigned"
                and step - self.tables[component[0]][target].lease_step >= self.timeout_steps
            ))
        for target in targets:
            entry = self.tables[component[0]][target]
            expired = entry.status == "assigned" and step - entry.lease_step >= self.timeout_steps
            if entry.status != "pending" and not expired:
                continue
            eligible = [drone for drone in component if self.max_tasks_per_drone is None
                        or len(self.routes[drone]) < self.max_tasks_per_drone]
            if not eligible:
                continue
            if expired:
                assert entry.owner is not None
                self.lease_expirations.setdefault(entry.owner, []).append(step)
            epoch = entry.epoch + 1 if expired else entry.epoch
            announcer = min(component, key=lambda drone_id: (
                float(np.linalg.norm(scenario.world.swarm.positions[indices[drone_id]] - scenario.targets[target])),
                drone_id,
            ))
            self.messages.flood(graph, announcer, "announce", {"target": target, "epoch": epoch, "step": step})
            bids = []
            for drone_id in eligible:
                endpoint = (scenario.targets[self.routes[drone_id][-1]] if self.routes[drone_id]
                            else scenario.world.swarm.positions[indices[drone_id]])
                battery = 1 - scenario.distance_by_drone[drone_id] / self.d_max
                bid = float(np.linalg.norm(endpoint - scenario.targets[target])) / max(battery, 0.05)
                bids.append((bid, drone_id))
                self.messages.forward(graph, route(graph, drone_id, announcer), "bid", {
                    "target": target, "epoch": epoch, "bidder": drone_id, "bid": bid, "step": step,
                })
            bid, owner = min(bids)
            award = Entry("assigned", epoch, owner, bid, step)
            recipients = self.messages.flood(graph, announcer, "award", {
                "target": target, "entry": award.payload(), "step": step,
            })
            for recipient in recipients:
                self.tables[recipient][target] = award
            self._sync_routes(component)
            self.auction_rounds += 1
            self.reauctions += int(expired)
            if self.on_event is not None:
                self.on_event("auction", {"target": target, "epoch": epoch, "announcer": announcer,
                                          "owner": owner, "bid": bid, "reauction": expired,
                                          "component": component})

    def assignments(self, scenario: Scenario) -> dict[int, int]:
        self._sync_routes(scenario.active_ids)
        return {drone_id: self.routes[drone_id][0] for drone_id in scenario.active_ids
                if self.routes[drone_id]}

    def record_observation(self, drone_id: int, target_id: int, observation: FloatArray) -> None:
        entry = self.tables[drone_id][target_id]
        if entry.status == "completed":
            return
        source_index = self._source_indices[drone_id]
        self.evidence_counts[drone_id][target_id, source_index] += 1
        self.evidence_vectors[drone_id][target_id, source_index] += observation
        self._dirty_evidence[drone_id].add((target_id, source_index))
        self._evidence_predecessors[drone_id].pop((target_id, source_index), None)
        self._refresh_information(drone_id)

    def _refresh_information(self, drone_id: int) -> None:
        precision = 1 / self.sensing.sigma**2
        counts = self.evidence_counts[drone_id].sum(axis=1)
        self.information[drone_id] = counts[:, None, None] * precision * np.eye(2)
        self.information_vectors[drone_id] = (
            self.evidence_vectors[drone_id].sum(axis=1) * precision
        )

    def complete(self, drone_id: int, target_id: int) -> None:
        entry = self.tables[drone_id][target_id]
        if entry.status != "assigned" or entry.owner != drone_id:
            raise ValueError("completion does not match an active owner and fusion")
        matrix = self.information[drone_id][target_id]
        if not self._precise_enough(drone_id, target_id):
            raise ValueError("completion requires the observation threshold")
        estimate = np.linalg.solve(matrix, self.information_vectors[drone_id][target_id])
        if target_id not in self.estimates:
            self.estimates[target_id] = estimate
            self.completion_owners[target_id] = drone_id
        completed = replace(entry, status="completed")
        self.tables[drone_id][target_id] = completed
        self._pending_completions[(drone_id, target_id)] = (completed, estimate)
        if self.on_event is not None:
            self.on_event("local_completion", {"target": target_id, "owner": drone_id,
                                                "epoch": entry.epoch, "estimate": estimate.tolist()})
        self._sync_routes([drone_id])

    def _precise_enough(self, drone_id: int, target_id: int) -> bool:
        precision = float(np.linalg.eigvalsh(self.information[drone_id][target_id])[0])
        threshold = 1 / self.sensing.uncertainty**2
        return precision >= threshold or np.isclose(precision, threshold, rtol=1e-12, atol=0)
