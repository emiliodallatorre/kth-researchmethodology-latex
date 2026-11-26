import networkx as nx
import numpy as np
import pytest

from drone_swarm_sim.sim.comms import MessageCounter, breadth_first_forest, breadth_first_tree, route
from drone_swarm_sim.sim.failures import FailureConfig
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.strategies.decentralized import Decentralized, Entry
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario


def test_flood_and_routes_use_sorted_breadth_first_hops():
    graph = nx.Graph()
    graph.add_edges_from([(0, 2), (0, 1), (2, 3), (1, 3)])
    graph.add_node(4)
    assert breadth_first_tree(graph, 0) == {0: None, 1: 0, 2: 0, 3: 1}
    assert breadth_first_forest(nx.path_graph(3), [0, 2]) == {0: None, 2: None, 1: 0}
    assert route(graph, 0, 3) == [0, 1, 3]
    with pytest.raises(ValueError, match="reachable"):
        route(graph, 0, 4)
    counter = MessageCounter()
    assert counter.flood(graph, 0, "announce", {"target": 0}) == [0, 1, 2, 3]
    counter.forward(graph, route(graph, 3, 0), "bid", {"bidder": 3})
    assert counter.by_type == {"announce": 3, "bid": 2}


def test_auctions_are_component_local_and_break_bid_ties_by_id():
    scenario = Scenario.create(3, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [0, 0], [100, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=1)
    allocator.heartbeat(scenario, 0)
    assert allocator.tables[0][0].owner == allocator.tables[1][0].owner == 0
    assert allocator.tables[2][0].owner == 2
    assert allocator.auction_rounds == 2 * len(scenario.targets)
    assert allocator.tables[0] != allocator.tables[2]


def test_bids_account_for_distance_and_clamp_depleted_battery():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    scenario.targets[:] = [2, 0]
    scenario.distance_by_drone[1] = 100
    allocator = Decentralized(scenario, SensingConfig(), radius=8, d_max=100)
    allocator.heartbeat(scenario, 0)
    assert allocator.tables[0][0].owner == 0
    assert allocator.tables[0][0].bid == 2
    assert all(entry.owner == 0 for entry in allocator.tables[0].values())
    scenario.distance_by_drone[0] = 200
    allocator = Decentralized(scenario, SensingConfig(), radius=8, d_max=100)
    allocator.heartbeat(scenario, 0)
    assert allocator.tables[0][0].owner == 1
    assert allocator.tables[0][0].bid == 20


def test_disconnected_conflicts_resolve_when_components_reconnect():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [100, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=2)
    allocator.heartbeat(scenario, 0)
    assert allocator.tables[0][0].owner == 0
    assert allocator.tables[1][0].owner == 1
    scenario.world.swarm.positions[1] = [1, 0]
    allocator.heartbeat(scenario, 5)
    assert allocator.tables[0] == allocator.tables[1]
    winner = allocator.tables[0][0].owner
    loser = 1 - winner
    assert 0 not in allocator.routes[loser]
    assert allocator.conflicts_detected == len(scenario.targets)
    assert allocator.conflicts_resolved == allocator.conflicts_detected


def test_independent_completions_survive_reconnection():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [100, 0]]
    allocator = Decentralized(scenario, SensingConfig(sigma=0.1), radius=2)
    allocator.heartbeat(scenario, 0)
    allocator.record_observation(0, 0, np.array([1.0, 0.0]))
    allocator.record_observation(1, 0, np.array([2.0, 0.0]))
    allocator.information_round(scenario, 1)
    scenario.world.swarm.positions[1] = [1, 0]
    allocator.heartbeat(scenario, 5)
    assert allocator.tables[0][0] == allocator.tables[1][0]
    assert allocator.tables[0][0].status == "completed"
    assert allocator.conflicts_detected >= 1
    assert allocator.conflicts_resolved == allocator.conflicts_detected
    np.testing.assert_array_equal(allocator.estimates[0], [1.0, 0.0])


def test_max_consensus_is_synchronous_and_sends_only_tree_deltas():
    scenario = Scenario.create(3, 0)
    allocator = Decentralized(scenario, SensingConfig())
    graph = nx.path_graph(3)
    sent = []
    allocator.messages.on_send = lambda kind, payload: sent.append((kind, payload))
    allocator.tables[0][0] = Entry("assigned", 0, 0, 2, 0)
    allocator.tables[2][0] = Entry("assigned", 1, 2, 9, 0)
    allocator._consensus(graph, 5)
    assert all(allocator.tables[drone][0].owner == 2 for drone in graph.nodes)
    assert allocator.consensus_rounds == [3]
    assert allocator.messages.by_type["consensus"] == 2
    assert all(kind == "consensus" and set(payload["table"]) == {"0"}
               for kind, payload in sent)


@pytest.mark.parametrize(
    "left,right,winner",
    [
        (Entry("assigned", 0, 0, 1, 0), Entry("assigned", 1, 1, 9, 0), 1),
        (Entry("completed", 0, 0, 9, 0), Entry("assigned", 1, 1, 1, 0), 0),
        (Entry("assigned", 0, 0, 2, 0), Entry("assigned", 0, 1, 1, 0), 1),
        (Entry("assigned", 0, 0, 1, 0), Entry("assigned", 0, 1, 1, 0), 0),
    ],
)
def test_consensus_priority(left, right, winner):
    scenario = Scenario.create(2, 0)
    allocator = Decentralized(scenario, SensingConfig())
    allocator.tables[0][0] = left
    allocator.tables[1][0] = right
    allocator._consensus(nx.path_graph(2), 5)
    assert allocator.tables[0][0].owner == winner
    assert allocator.tables[0][0] == allocator.tables[1][0]


def test_lease_renewal_reaches_the_component():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=8)
    allocator.heartbeat(scenario, 0)
    allocator.heartbeat(scenario, 5)
    assert allocator.tables[0] == allocator.tables[1]
    assert all(entry.lease_step == 5 for entry in allocator.tables[0].values())
    assert allocator.reauctions == 0


def test_failure_reauction_waits_for_lease_expiry():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=8)
    allocator.heartbeat(scenario, 0)
    original = allocator.tables[0][0]
    failed = original.owner
    assert failed is not None
    survivor = 1 - failed
    scenario.remove_drone(failed)
    allocator.heartbeat(scenario, 5)
    allocator.heartbeat(scenario, 10)
    assert allocator.tables[survivor][0] == original
    allocator.heartbeat(scenario, 15)
    recovered = allocator.tables[survivor][0]
    assert recovered.owner == survivor
    assert recovered.epoch == original.epoch + 1
    assert allocator.reauctions >= 1
    assert allocator.lease_expirations[failed][0] == 15
    assert failed not in allocator.assignments(scenario)


def test_neighbor_silence_is_detected_even_without_a_lease():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [7, 0]]
    scenario.targets[:] = [[0, 0], [0.1, 0], [0.2, 0], [0.3, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=8)
    allocator.heartbeat(scenario, 0)
    assert all(entry.owner == 0 for entry in allocator.tables[0].values())
    scenario.remove_drone(1)
    for step in (5, 10):
        allocator.heartbeat(scenario, step)
    assert 1 not in allocator.heartbeat_detections
    allocator.heartbeat(scenario, 15)
    assert allocator.heartbeat_detections[1] == [15]
    allocator.heartbeat(scenario, 20)
    assert allocator.heartbeat_detections[1] == [15]


def test_single_task_capacity_spreads_initial_work_across_drones():
    scenario = Scenario.create(5, 100)
    allocator = Decentralized(scenario, SensingConfig(), radius=16, max_tasks_per_drone=1)
    allocator.heartbeat(scenario, 0)
    assignments = allocator.assignments(scenario)
    assert set(assignments) == set(scenario.active_ids)
    assert len(set(assignments.values())) == 5
    assert all(len(route) == 1 for route in allocator.routes.values())
    assert allocator.auction_rounds == 5


def test_single_task_capacity_recovers_failed_work_before_new_work():
    scenario = Scenario.create(2, 0)
    sensing = SensingConfig(sigma=0.1)
    allocator = Decentralized(scenario, sensing, radius=16, max_tasks_per_drone=1)
    allocator.heartbeat(scenario, 0)
    original = allocator.tables[0][0]
    failed = original.owner
    survivor = next(drone for drone in scenario.active_ids if drone != failed)
    current = allocator.assignments(scenario)[survivor]
    scenario.remove_drone(failed)
    allocator.heartbeat(scenario, 15)
    assert allocator.assignments(scenario)[survivor] == current
    assert allocator.reauctions == 0
    allocator.record_observation(survivor, current, scenario.targets[current])
    allocator.information_round(scenario, 16)
    allocator.heartbeat(scenario, 20)
    recovered = allocator.tables[survivor][0]
    assert recovered.owner == survivor
    assert recovered.epoch == original.epoch + 1
    assert allocator.assignments(scenario) == {survivor: 0}
    assert allocator.reauctions == 1
    assert len(allocator.routes[survivor]) == 1


def test_observations_wait_for_connectivity_and_fuse_at_owner():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    allocator = Decentralized(scenario, SensingConfig(sigma=0.1, uncertainty=0.08), radius=2)
    allocator.heartbeat(scenario, 0)
    target = 0
    owner = allocator.tables[0][target].owner
    assert owner is not None
    sender = 1 - owner
    allocator.record_observation(owner, target, np.array([0.0, 2.0]))
    scenario.world.swarm.positions[sender] = [100, 0]
    allocator.record_observation(sender, target, np.array([2.0, 4.0]))
    allocator.information_round(scenario, 5)
    assert target not in allocator.estimates
    scenario.world.swarm.positions[sender] = [1, 0]
    allocator.information_round(scenario, 10)
    np.testing.assert_allclose(allocator.estimates[target], [1.0, 3.0])
    assert allocator.tables[0][target].status == allocator.tables[1][target].status == "completed"
    assert allocator.messages.by_type["consensus"] >= 2


def test_information_consensus_is_synchronous_and_preserves_information_on_reassignment():
    scenario = Scenario.create(3, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0], [2, 0]]
    allocator = Decentralized(scenario, SensingConfig(), radius=1.1)
    allocator.record_observation(0, 0, np.array([2.0, 4.0]))
    before = allocator.messages.messages
    allocator.information_round(scenario, 1)
    assert allocator.messages.messages - before == 1
    np.testing.assert_allclose(allocator.information[0][0], np.eye(2) * 4)
    np.testing.assert_allclose(allocator.information[1][0], np.eye(2) * 4)
    np.testing.assert_allclose(allocator.information[2][0], 0)
    before = allocator.messages.messages
    allocator.information_round(scenario, 2)
    assert allocator.messages.messages - before == 1
    np.testing.assert_allclose(allocator.information[2][0], np.eye(2) * 4)
    retained = allocator.information[2][0].copy()
    allocator.tables[2][0] = Entry("assigned", 1, 2, 1, 2)
    before = allocator.messages.messages
    allocator.information_round(scenario, 3)
    assert allocator.messages.messages == before
    np.testing.assert_array_equal(allocator.information[2][0], retained)
    assert allocator.evidence_counts[2][0].sum() == 1


def test_shared_information_survives_owner_failure_and_completion_is_flooded():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    allocator = Decentralized(scenario, SensingConfig(sigma=0.1, uncertainty=0.08), radius=2)
    allocator.heartbeat(scenario, 0)
    owner = allocator.tables[0][0].owner
    assert owner is not None
    survivor = 1 - owner
    allocator.record_observation(owner, 0, np.array([2.0, 4.0]))
    allocator.information_round(scenario, 1)
    scenario.remove_drone(owner)
    for step in (5, 10, 15):
        allocator.heartbeat(scenario, step)
    assert allocator.tables[survivor][0].owner == survivor
    for _ in range(2):
        allocator.record_observation(survivor, 0, np.array([2.0, 4.0]))
    allocator.information_round(scenario, 16)
    np.testing.assert_allclose(allocator.estimates[0], [2.0, 4.0])


def test_consensus_completion_stops_recipient_observations_without_double_counting():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0]]
    allocator = Decentralized(scenario, SensingConfig(sigma=0.1, uncertainty=0.05), radius=2)
    allocator.heartbeat(scenario, 0)
    for drone in (0, 1):
        allocator.record_observation(drone, 0, np.array([1.0, 2.0]))
    for step in range(1, 5):
        allocator.information_round(scenario, step)
    assert 0 not in allocator.estimates
    np.testing.assert_allclose(allocator.information[0][0], np.eye(2) * 200)
    np.testing.assert_allclose(allocator.information[1][0], np.eye(2) * 200)
    for step in range(5, 9):
        allocator.information_round(scenario, step)
    assert 0 not in allocator.estimates
    np.testing.assert_allclose(allocator.information[0][0], np.eye(2) * 200)
    for drone in (0, 1):
        allocator.record_observation(drone, 0, np.array([1.0, 2.0]))
    allocator.information_round(scenario, 9)
    assert all(allocator.tables[drone][0].status == "completed" for drone in (0, 1))
    before = allocator.information[1][0].copy()
    allocator.record_observation(1, 0, np.array([9.0, 9.0]))
    np.testing.assert_array_equal(allocator.information[1][0], before)


def test_trial_is_deterministic_and_coordinator_condition_is_nominal():
    first = run_trial(3, 3, 100, strategy="decentralized", communication_radius=4)
    second = run_trial(3, 3, 100, strategy="decentralized", communication_radius=4,
                       failure=FailureConfig("coordinator", 0))
    assert not second.failure_injected
    assert first.distance == second.distance
    assert first.messages_by_type == second.messages_by_type
    assert first.message_bytes == second.message_bytes
    assert first.consensus_rounds == second.consensus_rounds
    assert first.auction_rounds > 0
    assert first.messages == sum(first.messages_by_type.values())


def test_failed_drone_selection_matches_other_strategies():
    failure = FailureConfig("targeted", 6)
    decentralized = run_trial(2, 3, 30, strategy="decentralized",
                              communication_radius=4, failure=failure)
    centralized = run_trial(2, 3, 30, strategy="centralized", failure=failure)
    assert decentralized.failed_drone_id == centralized.failed_drone_id
