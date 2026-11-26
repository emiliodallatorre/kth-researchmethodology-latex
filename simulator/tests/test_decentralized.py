import networkx as nx
import numpy as np
import pytest
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.comms import MessageCounter
from drone_swarm_sim.sim.failures import FailureConfig, progress_threshold
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario
from drone_swarm_sim.strategies.decentralized import Decentralized, Entry, EvidenceExchange

PILOT_MOVEMENT = SimulationConfig(seek_weight=1.0, alignment_weight=0.1, cohesion_weight=0.05)


def two_drone_scenario(positions, targets=None):
    scenario = Scenario.create(len(positions), 0)
    scenario.world.swarm.positions[:] = positions
    if targets is not None:
        scenario.targets[:] = targets
    return scenario


def settle(allocator, scenario, steps, start=1):
    for step in range(start, start + steps):
        allocator.heartbeat(scenario, step)
        allocator.exchange(scenario, step)


def test_idle_drones_claim_their_cheapest_task_and_consensus_removes_duplicates():
    scenario = two_drone_scenario([[0, 0], [0.5, 0]], [[1, 0], [10, 0], [20, 0], [30, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=8)
    allocator.exchange(scenario, 1)
    # Both drones claim target 0 locally; drone 1 is closer and wins the consensus.
    assert allocator.claims == {0: None, 1: 0}
    assert allocator.outbids == 1
    assert allocator.tables[0][0] == allocator.tables[1][0] == Entry("assigned", 0, 1, 0.5, 1)
    allocator.exchange(scenario, 2)
    assert allocator.claims == {0: 1, 1: 0}
    settle(allocator, scenario, 2, start=3)
    assert allocator.tables[0] == allocator.tables[1]


def test_drone_outbids_a_worse_claim_in_the_same_epoch():
    scenario = two_drone_scenario([[0, 0], [5, 0]], [[1, 0], [50, 0], [60, 0], [70, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=1)
    allocator.exchange(scenario, 1)
    assert allocator.claims == {0: 0, 1: 0}
    assert allocator.duplicate_claim_steps == 1
    scenario.world.swarm.positions[1] = [0.5, 0]
    allocator.exchange(scenario, 2)
    # Reconnection: drone 0 holds the lower bid (1.0 < 4.0) and keeps the task.
    assert allocator.claims[0] == 0 and allocator.claims[1] is None
    assert allocator.tables[1][0].owner == 0


def test_disconnected_drone_receives_no_assignment_information():
    scenario = two_drone_scenario([[0, 0], [100, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=2)
    settle(allocator, scenario, 10)
    assert allocator.messages.messages == allocator.messages.transmissions == 0
    for drone, other in ((0, 1), (1, 0)):
        assert all(entry.owner != other for entry in allocator.tables[drone].values())


def test_no_drone_holds_more_than_one_task_and_owners_are_unique_after_quiescence():
    scenario = Scenario.create(6, 3)
    allocator = Decentralized(scenario, SensingConfig(), radius=16)
    settle(allocator, scenario, 12)
    held = [task for task in allocator.claims.values() if task is not None]
    assert len(held) == len(set(held)) == 6
    for task in range(len(scenario.targets)):
        assert len({allocator.tables[drone][task] for drone in scenario.active_ids}) == 1
    for drone, task in allocator.claims.items():
        assert allocator.tables[drone][task].owner == drone


@pytest.mark.parametrize(
    "left,right,winner",
    [
        (Entry("assigned", 0, 0, 1, 0), Entry("assigned", 1, 1, 9, 0), 1),
        (Entry("completed", 0, 0, 9, 0), Entry("assigned", 1, 1, 1, 0), 0),
        (Entry("assigned", 0, 0, 2, 0), Entry("assigned", 0, 1, 1, 0), 1),
        (Entry("assigned", 0, 0, 1, 0), Entry("assigned", 0, 1, 1, 0), 0),
        (Entry("pending", 1, None, None, 5), Entry("assigned", 0, 1, 1, 9), None),
    ],
)
def test_consensus_priority(left, right, winner):
    scenario = Scenario.create(2, 0)
    allocator = Decentralized(scenario, SensingConfig())
    allocator.tables[0][0] = left
    allocator.tables[1][0] = right
    allocator._consensus_round(nx.path_graph(2), 5)
    assert allocator.tables[0][0] == allocator.tables[1][0]
    assert allocator.tables[0][0].owner == winner


def test_consensus_sends_only_entries_the_neighbor_is_not_known_to_hold():
    scenario = Scenario.create(3, 0)
    allocator = Decentralized(scenario, SensingConfig())
    graph = nx.path_graph(3)
    sent = []
    allocator.messages.on_send = lambda kind, payload: sent.append(payload)
    allocator.tables[0][0] = Entry("assigned", 0, 0, 2, 0)
    allocator._consensus_round(graph, 1)
    assert [(p["sender"], p["recipient"], set(p["entries"])) for p in sent] == [(0, 1, {"0"})]
    sent.clear()
    allocator._consensus_round(graph, 2)
    # Drone 1 forwards to drone 2, but not back to drone 0, which sent it.
    assert [(p["sender"], p["recipient"]) for p in sent] == [(1, 2)]
    sent.clear()
    allocator._consensus_round(graph, 3)
    assert sent == []
    assert all(allocator.tables[drone][0].owner == 0 for drone in graph)
    assert allocator.messages.by_type["consensus"] == 2
    assert allocator.messages.transmissions == 2


def test_broadcast_transmission_counts_one_message_for_all_neighbors():
    scenario = Scenario.create(3, 0)
    allocator = Decentralized(scenario, SensingConfig())
    graph = nx.star_graph(2)
    allocator.tables[0][1] = Entry("assigned", 0, 0, 2, 0)
    allocator._consensus_round(graph, 1)
    assert allocator.messages.messages == 2
    assert allocator.messages.transmissions == 1
    counter = MessageCounter()
    counter.transmit("consensus", {"sender": 0})
    assert counter.transmissions == 1 and counter.messages == 0


def test_lease_renewal_spreads_and_lowers_the_bid_only():
    scenario = two_drone_scenario([[0, 0], [1, 0]], [[3, 0], [50, 0], [60, 0], [70, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=8, heartbeat_steps=5)
    settle(allocator, scenario, 4)
    owner = allocator.tables[0][0].owner
    bid = allocator.tables[0][0].bid
    scenario.world.swarm.positions[scenario.active_ids.index(owner)] = [2.5, 0]
    allocator.heartbeat(scenario, 5)
    renewed = allocator.tables[owner][0]
    assert renewed.lease_step == 5 and renewed.bid == pytest.approx(0.5) and renewed.bid < bid
    allocator.exchange(scenario, 5)
    assert allocator.tables[1 - owner][0] == renewed
    scenario.world.swarm.positions[scenario.active_ids.index(owner)] = [-20, 0]
    allocator.heartbeat(scenario, 10)
    assert allocator.tables[owner][0].bid == pytest.approx(0.5)
    assert allocator.reauctions == 0


def test_failed_owner_lease_expires_and_task_is_reclaimed_in_a_new_epoch():
    scenario = two_drone_scenario([[0, 0], [1, 0]], [[0.5, 0], [1.5, 0], [60, 0], [70, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=8, heartbeat_steps=5, timeout_steps=15)
    settle(allocator, scenario, 4)
    failed = allocator.tables[0][0].owner
    survivor = 1 - failed
    original = allocator.tables[survivor][0]
    assert original.lease_step == 1
    scenario.remove_drone(failed)
    for step in range(5, 20):
        allocator.heartbeat(scenario, step)
    assert allocator.tables[survivor][0] == original
    allocator.heartbeat(scenario, 20)
    orphan = allocator.tables[survivor][0]
    assert orphan.status == "pending" and orphan.epoch == original.epoch + 1
    assert allocator.orphaned == {(0, orphan.epoch): (failed, 20)}
    assert allocator.lease_expirations == {failed: [20]}
    assert allocator.false_reauctions == 0
    # The survivor finishes its own task first, then reclaims the orphaned one.
    task = allocator.claims[survivor]
    for _ in range(25):
        allocator.record_observation(survivor, task, scenario.targets[task])
    allocator.exchange(scenario, 21)
    assert task in allocator.estimates
    assert allocator.claims[survivor] == 0
    assert allocator.tables[survivor][0].epoch == original.epoch + 1
    assert allocator.reclaimed == {(0, original.epoch + 1): 21}
    assert failed not in allocator.assignments(scenario)


def test_disconnection_is_counted_as_a_false_reauction():
    scenario = two_drone_scenario([[0, 0], [1, 0]], [[0.5, 0], [1.5, 0], [60, 0], [70, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=8, timeout_steps=15)
    settle(allocator, scenario, 4)
    scenario.world.swarm.positions[1] = [100, 0]
    for step in range(5, 21):
        allocator.heartbeat(scenario, step)
    assert allocator.reauctions == 2
    assert allocator.false_reauctions == 2


def test_neighbor_silence_is_detected_once():
    scenario = two_drone_scenario([[0, 0], [7, 0]])
    allocator = Decentralized(scenario, SensingConfig(), radius=8)
    allocator.heartbeat(scenario, 0)
    scenario.remove_drone(1)
    for step in (5, 10):
        allocator.heartbeat(scenario, step)
    assert 1 not in allocator.heartbeat_detections
    allocator.heartbeat(scenario, 15)
    allocator.heartbeat(scenario, 20)
    assert allocator.heartbeat_detections[1] == [15]


def test_shared_evidence_completes_at_the_owner_and_completion_spreads():
    scenario = two_drone_scenario([[0, 0], [1, 0]], [[0.5, 0], [1.5, 0], [60, 0], [70, 0]])
    allocator = Decentralized(scenario, SensingConfig(sigma=0.1, uncertainty=0.08), radius=2)
    settle(allocator, scenario, 3)
    owner = allocator.tables[0][0].owner
    other = 1 - owner
    allocator.record_observation(other, 0, np.array([0.0, 2.0]))
    allocator.exchange(scenario, 4)
    assert 0 not in allocator.estimates
    allocator.record_observation(owner, 0, np.array([2.0, 4.0]))
    allocator.exchange(scenario, 5)
    np.testing.assert_allclose(allocator.estimates[0], [1.0, 3.0])
    assert allocator.completion_owners[0] == owner
    assert allocator.tables[owner][0].status == "completed"
    allocator.exchange(scenario, 6)
    assert allocator.tables[other][0].status == "completed"
    before = allocator.evidence.observation_count(other, 0)
    allocator.record_observation(other, 0, np.array([9.0, 9.0]))
    assert allocator.evidence.observation_count(other, 0) == before


def test_evidence_exchange_does_not_double_count_or_echo():
    exchange = EvidenceExchange((0, 1, 2), 1, 0.5)
    graph = nx.path_graph(3)
    counter = MessageCounter()
    exchange.record(0, 0, np.array([2.0, 4.0]))
    exchange.exchange(graph, 1, counter)
    assert counter.messages == 1
    assert [exchange.observation_count(drone, 0) for drone in (0, 1, 2)] == [1, 1, 0]
    exchange.exchange(graph, 2, counter)
    assert counter.messages == 2
    assert [exchange.observation_count(drone, 0) for drone in (0, 1, 2)] == [1, 1, 1]
    for step in range(3, 6):
        exchange.exchange(graph, step, counter)
    assert counter.messages == 2
    np.testing.assert_allclose(exchange.information(2, 0), np.eye(2) * 4)
    np.testing.assert_allclose(exchange.estimate(2, 0), [2.0, 4.0])


def test_evidence_waits_for_connectivity_and_is_lost_only_if_unshared():
    scenario = two_drone_scenario([[0, 0], [100, 0]])
    exchange = EvidenceExchange((0, 1), 4, 0.5)
    counter = MessageCounter()
    exchange.record(1, 0, np.array([1.0, 1.0]))
    from drone_swarm_sim.sim.comms import communication_graph
    exchange.exchange(communication_graph(scenario, 2), 1, counter)
    assert exchange.observation_count(0, 0) == 0
    scenario.world.swarm.positions[1] = [1, 0]
    exchange.exchange(communication_graph(scenario, 2), 2, counter)
    assert exchange.observation_count(0, 0) == 1


def test_trial_is_deterministic_and_coordinator_condition_is_nominal():
    first = run_trial(3, 3, 100, strategy="decentralized", communication_radius=4)
    second = run_trial(3, 3, 100, strategy="decentralized", communication_radius=4,
                       failure=FailureConfig("coordinator", 0))
    assert not second.failure_injected
    assert first.distance == second.distance
    assert first.messages_by_type == second.messages_by_type
    assert first.message_bytes == second.message_bytes
    assert first.transmission_bytes == second.transmission_bytes
    assert first.claims > 0
    assert first.messages == sum(first.messages_by_type.values())


@pytest.mark.parametrize("radius", [4, 16])
def test_failed_owner_task_is_reclaimed_and_mission_completes(radius):
    failure = FailureConfig("targeted", after_completions=progress_threshold(10))
    result = run_trial(100, 5, 3000, SensingConfig(radius=1.2), strategy="decentralized",
                       communication_radius=radius, failure=failure, movement=PILOT_MOVEMENT,
                       damping_rate=1.0)
    assert result.completed and result.failure_injected
    assert result.failure_reauctions == 1
    assert result.recovery_latency is not None and result.recovery_latency > 0
    assert result.detection_latency is not None
    assert result.collisions == 0


def test_failed_drone_selection_matches_other_strategies():
    failure = FailureConfig("targeted", 6)
    decentralized = run_trial(2, 3, 30, strategy="decentralized",
                              communication_radius=4, failure=failure)
    centralized = run_trial(2, 3, 30, strategy="centralized", failure=failure)
    assert decentralized.failed_drone_id == centralized.failed_drone_id
