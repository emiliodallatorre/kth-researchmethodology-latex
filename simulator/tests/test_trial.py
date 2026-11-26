from dataclasses import asdict

import numpy as np
import pytest

from drone_swarm_sim.sim.failures import FailureConfig
from drone_swarm_sim.strategies.non_cooperative import NonCooperative
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario


def test_static_routes_balance_work_and_choose_nearest_next():
    scenario = Scenario.create(5, 7)
    strategy = NonCooperative(scenario)
    assert all(len(route) == 2 for route in strategy.routes.values())
    assert sorted(task for route in strategy.routes.values() for task in route) == list(range(10))
    assignments = strategy.assignments(scenario)
    for index, drone_id in enumerate(scenario.active_ids):
        expected = min(
            strategy.routes[drone_id],
            key=lambda task: (np.linalg.norm(scenario.world.swarm.positions[index] - scenario.targets[task]), task),
        )
        assert assignments[drone_id] == expected


def test_trial_is_reproducible_and_reports_incomplete_mission():
    first = asdict(run_trial(seed=1, drones=5, max_steps=100))
    second = asdict(run_trial(seed=1, drones=5, max_steps=100))
    assert first == second
    assert not first["completed"]
    assert first["mission_time"] is None
    assert first["completed_targets"] < first["total_targets"]
    assert first["collisions"] == 0
    assert np.isclose(sum(first["distance_by_drone"].values()), first["distance"])


def test_single_drone_can_localize_both_targets_reproducibly():
    first = run_trial(seed=0, drones=1, max_steps=1200)
    second = run_trial(seed=0, drones=1, max_steps=1200)
    assert first.completed
    assert first.completed_targets == first.total_targets == 2
    assert first.mission_time == first.steps * 0.08
    assert first.minimum_separation is None
    assert first.steps == second.steps
    for task in first.estimates:
        np.testing.assert_array_equal(first.estimates[task], second.estimates[task])


def test_static_assignment_breaks_equal_distance_ties_by_id():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [0, 0]]
    strategy = NonCooperative(scenario)
    assert strategy.routes[0][0] == 0
    assert strategy.routes[1][0] == 1


@pytest.mark.parametrize(
    "strategy,condition,radius",
    [("non_cooperative", "nominal", 8), ("centralized", "targeted", 8),
     ("decentralized", "nominal", 8), ("decentralized", "targeted", 16)],
)
def test_trials_match_scalar_distance_reference(monkeypatch, strategy, condition, radius):
    import drone_swarm_sim.sim.comms as comms
    import drone_swarm_sim.sim.trial as trial
    import drone_swarm_sim.sim.world as world

    def reference_distances(positions):
        distances = np.zeros((len(positions), len(positions)))
        for i in range(len(positions)):
            for j in range(i + 1, len(positions)):
                distances[i, j] = distances[j, i] = np.linalg.norm(positions[i] - positions[j])
        return distances

    def reference_sensing(positions, targets, sensing_radius):
        return np.array([[np.linalg.norm(position - target) <= sensing_radius
                          for target in targets] for position in positions], dtype=bool).reshape(
                              len(positions), len(targets))

    def run():
        return asdict(run_trial(0, 3, 500, strategy=strategy, communication_radius=radius,
                                failure=FailureConfig(condition, 150 if condition == "targeted" else None)))

    accelerated = run()
    monkeypatch.setattr(comms, "pairwise_distances", reference_distances)
    monkeypatch.setattr(world, "pairwise_distances", reference_distances)
    monkeypatch.setattr(trial, "sensing_range", reference_sensing)
    reference = run()

    def compare(actual, expected):
        if isinstance(expected, dict):
            assert actual.keys() == expected.keys()
            for key in expected:
                compare(actual[key], expected[key])
        elif isinstance(expected, list):
            assert len(actual) == len(expected)
            for left, right in zip(actual, expected):
                compare(left, right)
        elif isinstance(expected, np.ndarray):
            np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)
        elif isinstance(expected, float):
            assert actual == pytest.approx(expected, rel=1e-12, abs=1e-12)
        else:
            assert actual == expected

    compare(accelerated, reference)


def test_distance_to_last_completion_excludes_motion_after_the_last_completion():
    from drone_swarm_sim.sim.failures import FailureConfig
    result = run_trial(0, 2, 1500, failure=FailureConfig("random", 50))
    assert not result.completed and result.completed_targets > 0
    assert result.distance_to_last_completion is not None
    assert result.distance_to_last_completion < result.distance
    assert result.last_completion_time == max(result.completion_steps.values()) * 0.08
    nothing = run_trial(0, 2, 3)
    assert nothing.distance_to_last_completion is None and nothing.last_completion_time is None
