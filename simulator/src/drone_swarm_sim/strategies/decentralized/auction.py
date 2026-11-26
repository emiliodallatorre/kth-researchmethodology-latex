"""Consensus-based single-assignment auction with leases (CBAA style).

Every decision a drone makes depends only on its own state and on messages it has received:

- **Bidding:** a drone without a task claims the cheapest task in its own table that is
  pending, or held by another drone with a worse bid in the same epoch
- **Consensus:** each step, drones send each neighbor the table entries that the neighbor is
  not known to hold; receivers keep the entry with the highest priority (max-consensus)
- **Outbid:** a drone whose table no longer names it as owner of its task drops the task
- **Leases:** at each heartbeat an owner renews its entry; a drone that sees an entry whose
  lease is older than the timeout marks the task pending in a new epoch, which outranks
  the stale entry everywhere it spreads
- **Completion:** the owner completes a task when its pooled evidence is precise enough;
  the completed entry spreads like any other change
"""

from dataclasses import dataclass, field, replace
from math import inf
from typing import Any, Callable, Literal

import networkx as nx
import numpy as np
from numpy.typing import NDArray

from drone_swarm_sim.sim.comms import MessageCounter, communication_graph
from drone_swarm_sim.sim.costs import task_cost, validate_d_max
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.sim.world import Scenario
from drone_swarm_sim.strategies.base import AllocationStrategy
from drone_swarm_sim.strategies.decentralized.evidence import EvidenceExchange

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Entry:
    status: Literal["pending", "assigned", "completed"] = "pending"
    epoch: int = 0
    owner: int | None = None
    bid: float | None = None
    lease_step: int = 0

    def priority(self) -> tuple[bool, int, float, float, int]:
        """Total order for max-consensus: completion, then the newest epoch, then the lowest
        bid, then the lowest owner ID, then the newest lease renewal."""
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
    d_max: float | None = None
    messages: MessageCounter = field(default_factory=MessageCounter)
    on_event: Callable[[str, dict[str, Any]], None] | None = None
    estimates: dict[int, FloatArray] = field(default_factory=dict)
    completion_owners: dict[int, int | None] = field(default_factory=dict)
    tables: dict[int, dict[int, Entry]] = field(init=False)
    claims: dict[int, int | None] = field(init=False)
    evidence: EvidenceExchange = field(init=False)
    # Diagnostics, measured by the simulation rather than known to the drones.
    claims_made: int = 0
    outbids: int = 0
    reauctions: int = 0
    false_reauctions: int = 0
    duplicate_claim_steps: int = 0
    orphaned: dict[tuple[int, int], tuple[int | None, int]] = field(default_factory=dict)
    reclaimed: dict[tuple[int, int], int] = field(default_factory=dict)
    heartbeat_detections: dict[int, list[int]] = field(default_factory=dict)
    lease_expirations: dict[int, list[int]] = field(default_factory=dict)
    _known: dict[tuple[int, int], dict[int, Entry]] = field(default_factory=dict)
    _links: dict[int, set[int]] = field(init=False)
    _last_heard: dict[tuple[int, int], int] = field(default_factory=dict)
    _silent_neighbors: set[tuple[int, int]] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.heartbeat_steps < 1 or self.timeout_steps < 1:
            raise ValueError("heartbeat and timeout must be positive step counts")
        validate_d_max(self.d_max)
        # Validate the radius even when no exchange has been run.
        communication_graph(self.scenario, self.radius)
        targets = len(self.scenario.targets)
        self.tables = {drone: {target: Entry() for target in range(targets)}
                       for drone in self.scenario.active_ids}
        self.claims = {drone: None for drone in self.scenario.active_ids}
        self._links = {drone: set() for drone in self.scenario.active_ids}
        self.evidence = EvidenceExchange(tuple(self.scenario.active_ids), targets, self.sensing.sigma)

    # Interface used by the trial loop

    def heartbeat(self, scenario: Scenario, step: int) -> None:
        """Exchange heartbeats, renew leases and detect expired leases at heartbeat steps."""
        if step % self.heartbeat_steps:
            return
        graph = communication_graph(scenario, self.radius)
        for drone in sorted(scenario.active_ids):
            self._renew_lease(scenario, drone, step)
            neighbors = sorted(graph.neighbors(drone))
            for neighbor in neighbors:
                self.messages.send("heartbeat", {"sender": drone, "recipient": neighbor, "step": step},
                                   transmitted=False)
                self._last_heard[(neighbor, drone)] = step
                self._silent_neighbors.discard((neighbor, drone))
            if neighbors:
                self.messages.transmit("heartbeat", {"sender": drone, "step": step})
        for pair, last_heard in list(self._last_heard.items()):
            observer, neighbor = pair
            if (observer in graph and pair not in self._silent_neighbors
                    and step - last_heard >= self.timeout_steps):
                self.heartbeat_detections.setdefault(neighbor, []).append(step)
                self._silent_neighbors.add(pair)
        for drone in sorted(scenario.active_ids):
            self._expire_leases(scenario, drone, step)

    def exchange(self, scenario: Scenario, step: int) -> None:
        """One communication round after sensing: evidence, completion, bidding, consensus."""
        graph = communication_graph(scenario, self.radius)
        self.evidence.exchange(graph, step, self.messages,
                               skip=lambda drone, target: self.tables[drone][target].status == "completed")
        for drone in sorted(graph):
            task = self.claims[drone]
            if task is not None and self._owns(drone, task) and self.evidence.precise_enough(
                    drone, task, self.sensing.uncertainty):
                self.complete(drone, task)
        for drone in sorted(graph):
            if self.claims[drone] is None:
                self._bid(scenario, drone, step)
        self._consensus_round(graph, step)
        for drone in sorted(graph):
            task = self.claims[drone]
            if task is not None and not self._owns(drone, task):
                self.claims[drone] = None
                if self.tables[drone][task].status != "completed":
                    self.outbids += 1
                    self._emit("outbid", {"drone_id": drone, "target": task,
                                          "owner": self.tables[drone][task].owner})
        claimed = [task for drone, task in self.claims.items()
                   if task is not None and drone in scenario.active_ids]
        self.duplicate_claim_steps += len(claimed) - len(set(claimed))

    def assignments(self, scenario: Scenario) -> dict[int, int]:
        return {drone: task for drone, task in self.claims.items()
                if task is not None and drone in scenario.active_ids}

    def record_observation(self, drone_id: int, target_id: int, observation: FloatArray) -> None:
        if self.tables[drone_id][target_id].status == "completed":
            return
        self.evidence.record(drone_id, target_id, observation)

    def complete(self, drone_id: int, target_id: int) -> None:
        if not self._owns(drone_id, target_id):
            raise ValueError("completion does not match an active owner")
        if not self.evidence.precise_enough(drone_id, target_id, self.sensing.uncertainty):
            raise ValueError("completion requires the observation threshold")
        estimate = self.evidence.estimate(drone_id, target_id)
        if target_id not in self.estimates:
            self.estimates[target_id] = estimate
            self.completion_owners[target_id] = drone_id
        entry = self.tables[drone_id][target_id]
        self.tables[drone_id][target_id] = replace(entry, status="completed")
        self.claims[drone_id] = None
        self._emit("local_completion", {"target": target_id, "owner": drone_id,
                                        "epoch": entry.epoch, "estimate": estimate.tolist()})

    # Protocol steps

    def _owns(self, drone: int, task: int) -> bool:
        entry = self.tables[drone][task]
        return entry.status == "assigned" and entry.owner == drone

    def _cost(self, scenario: Scenario, drone: int, task: int) -> float:
        position = scenario.world.swarm.positions[scenario.active_ids.index(drone)]
        distance = float(np.linalg.norm(position - scenario.targets[task]))
        return task_cost(distance, scenario.distance_by_drone[drone], self.d_max)

    def _bid(self, scenario: Scenario, drone: int, step: int) -> None:
        best: tuple[float, int] | None = None
        for task, entry in self.tables[drone].items():
            if entry.status == "completed":
                continue
            cost = self._cost(scenario, drone, task)
            if entry.status == "assigned" and entry.owner != drone:
                assert entry.bid is not None and entry.owner is not None
                if (cost, drone) >= (entry.bid, entry.owner):
                    continue
            if best is None or (cost, task) < best:
                best = (cost, task)
        if best is None:
            return
        cost, task = best
        epoch = self.tables[drone][task].epoch
        self.tables[drone][task] = Entry("assigned", epoch, drone, cost, step)
        self.claims[drone] = task
        self.claims_made += 1
        reclaim = (task, epoch) in self.orphaned
        if reclaim and (task, epoch) not in self.reclaimed:
            self.reclaimed[(task, epoch)] = step
        self._emit("claim", {"target": task, "epoch": epoch, "owner": drone, "bid": cost,
                             "reauction": reclaim})

    def _renew_lease(self, scenario: Scenario, drone: int, step: int) -> None:
        task = self.claims[drone]
        if task is None or not self._owns(drone, task):
            return
        entry = self.tables[drone][task]
        assert entry.bid is not None
        # A bid only ever decreases, so max-consensus keeps propagating the renewal.
        bid = min(entry.bid, self._cost(scenario, drone, task))
        self.tables[drone][task] = replace(entry, bid=bid, lease_step=step)

    def _expire_leases(self, scenario: Scenario, drone: int, step: int) -> None:
        for task, entry in self.tables[drone].items():
            if (entry.status != "assigned" or entry.owner == drone
                    or step - entry.lease_step < self.timeout_steps):
                continue
            epoch = entry.epoch + 1
            self.tables[drone][task] = Entry("pending", epoch, None, None, step)
            if (task, epoch) in self.orphaned:
                continue
            assert entry.owner is not None
            self.orphaned[(task, epoch)] = (entry.owner, step)
            self.reauctions += 1
            self.false_reauctions += entry.owner in scenario.active_ids
            self.lease_expirations.setdefault(entry.owner, []).append(step)
            self._emit("orphaned", {"target": task, "epoch": epoch, "previous_owner": entry.owner,
                                    "detector": drone})

    def _consensus_round(self, graph: nx.Graph, step: int) -> None:
        """Synchronous max-consensus round: send entries each neighbor is not known to hold."""
        snapshot = {drone: dict(self.tables[drone]) for drone in graph}
        received: dict[int, list[tuple[int, int, Entry]]] = {drone: [] for drone in graph}
        for drone in sorted(graph):
            neighbors = sorted(graph.neighbors(drone))
            for neighbor in set(neighbors) - self._links[drone]:
                self._known[(drone, neighbor)] = {}
            for neighbor in self._links[drone] - set(neighbors):
                self._known.pop((drone, neighbor), None)
            self._links[drone] = set(neighbors)
            union: dict[int, Entry] = {}
            for neighbor in neighbors:
                known = self._known[(drone, neighbor)]
                changed = {task: entry for task, entry in snapshot[drone].items()
                           if entry != known.get(task, Entry())}
                if not changed:
                    continue
                self.messages.send("consensus", {
                    "sender": drone, "recipient": neighbor, "step": step,
                    "entries": {str(task): entry.payload() for task, entry in sorted(changed.items())},
                }, transmitted=False)
                known.update(changed)
                union.update(changed)
                received[neighbor].extend((drone, task, entry) for task, entry in changed.items())
            if union:
                self.messages.transmit("consensus", {
                    "sender": drone, "step": step,
                    "entries": {str(task): entry.payload() for task, entry in sorted(union.items())},
                })
        for drone, updates in received.items():
            for sender, task, entry in updates:
                self._known.setdefault((drone, sender), {})[task] = entry
                if entry.priority() > self.tables[drone][task].priority():
                    self.tables[drone][task] = entry

    def _emit(self, kind: str, payload: dict[str, Any]) -> None:
        if self.on_event is not None:
            self.on_event(kind, payload)
