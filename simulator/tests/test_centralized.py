import numpy as np
from drone_swarm_sim.sim.failures import FailureConfig
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.strategies.centralized import Centralized
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario


def test_rectangular_matching_and_silence_reassignment():
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig(sigma=0.1))
    allocator.heartbeat(scenario, 0)
    assigned = allocator.assignments(scenario)
    assert len(assigned) == 2
    assert len(set(assigned.values())) == 2
    failed, task = next(iter(assigned.items()))
    scenario.remove_drone(failed)
    allocator.heartbeat(scenario, 5)
    allocator.heartbeat(scenario, 10)
    assert allocator.assigned[failed] == task
    assert failed not in allocator.detections
    allocator.heartbeat(scenario, 15)
    assert allocator.detections[failed] == 15
    assert failed not in allocator.assigned
    other = scenario.active_ids[0]
    current = allocator.assigned[other]
    scenario.world.swarm.positions[0] = scenario.targets[task]
    allocator.record_observation(other, current, np.array([1.0, 2.0]))
    allocator.heartbeat(scenario, 20)
    assert allocator.assigned[other] == task


def test_station_fuses_multiple_drones_observations_only_on_report():
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig())
    allocator.heartbeat(scenario, 0)
    target = next(iter(allocator.assigned.values()))
    for i in range(25):
        allocator.record_observation(i % 2, target, np.array([float(i), 2.0]))
    allocator.heartbeat(scenario, 4)
    assert target not in allocator.estimates
    allocator.heartbeat(scenario, 5)
    np.testing.assert_allclose(allocator.estimates[target], [12.0, 2.0])
    assert allocator.messages.by_type["completion"] == 1


def test_station_loss_uses_local_fusion_and_local_nearest_assignment():
    scenario = Scenario.create(1, 0)
    allocator = Centralized(scenario, SensingConfig())
    allocator.heartbeat(scenario, 0)
    target = allocator.assigned[0]
    for _ in range(25):
        allocator.record_observation(0, target, np.zeros(2))
    messages = allocator.messages.messages
    allocator.lose_station()
    allocator.heartbeat(scenario, 5)
    assert allocator.messages.messages == messages
    assert not allocator.estimates
    scenario.world.swarm.positions[0] = scenario.targets[target]
    assert allocator.assignments(scenario) == {0: target}
    allocator.record_observation(0, target, np.zeros(2))
    assert target in allocator.estimates
    assert allocator.assignments(scenario)[0] != target


def test_coordinator_failure_is_nominal_for_non_cooperative():
    nominal = run_trial(1, 2, 100)
    coordinator = run_trial(1, 2, 100, failure=FailureConfig("coordinator", 0))
    assert coordinator.distance == nominal.distance
    assert coordinator.completed_targets == nominal.completed_targets
    assert not coordinator.failure_injected
    central = run_trial(1, 2, 100, strategy="centralized", failure=FailureConfig("coordinator", 0))
    assert central.failure_injected
    assert run_trial(1, 1, 1200, strategy="centralized",
                     failure=FailureConfig("coordinator", 0)).completed
    assert central.messages == 0


def test_station_loss_counts_duplicate_local_completions():
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig(sigma=0.1))
    allocator.lose_station()
    allocator.record_observation(0, 0, np.zeros(2))
    allocator.record_observation(1, 0, np.ones(2))
    assert allocator.duplicate_completions == 1
    assert allocator.knows_completion(0, 0)
    assert allocator.knows_completion(1, 0)
    np.testing.assert_array_equal(allocator.estimates[0], np.zeros(2))


def test_centralized_trial_finishes_and_is_reproducible():
    first = run_trial(0, 1, 1200, strategy="centralized")
    second = run_trial(0, 1, 1200, strategy="centralized")
    assert first.completed
    assert first.steps == second.steps
    assert first.messages_by_type == second.messages_by_type
    assert first.message_bytes == sum(first.message_bytes_by_type.values())
    assert first.messages == sum(first.messages_by_type.values())
    for target in first.estimates:
        np.testing.assert_array_equal(first.estimates[target], second.estimates[target])


def test_failed_drone_unreported_observations_do_not_reach_station():
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig(sigma=0.1))
    allocator.heartbeat(scenario, 0)
    target = allocator.assigned[0]
    allocator.record_observation(0, target, np.zeros(2))
    scenario.remove_drone(0)
    for step in (5, 10, 15, 20):
        allocator.heartbeat(scenario, step)
    assert 0 in allocator.detections
    assert target not in allocator.estimates


def test_all_drones_can_fail_without_advancing_or_assigning_them():
    result = run_trial(0, 1, 25, strategy="centralized", failure=FailureConfig("random", 0))
    assert result.failure_injected
    assert not result.completed
    assert result.distance == 0
    assert result.detection_latency == 15 * 0.08
    assert result.messages == 0
