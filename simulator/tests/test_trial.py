from dataclasses import asdict

import numpy as np

from drone_swarm_sim.strategies.non_cooperative import NonCooperative
from drone_swarm_sim.trial import run_trial
from drone_swarm_sim.world import Scenario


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
