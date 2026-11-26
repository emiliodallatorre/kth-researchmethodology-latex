import math

import pytest

from drone_swarm_sim.sim.costs import BATTERY_FLOOR, battery_fraction, task_cost, validate_d_max
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.sim.world import Scenario
from drone_swarm_sim.strategies.centralized import Centralized
import drone_swarm_sim.strategies.centralized as centralized


def test_task_cost_divides_distance_by_floored_battery_fraction():
    assert task_cost(10.0, 0.0, 100.0) == 10.0
    assert task_cost(10.0, 50.0, 100.0) == pytest.approx(20.0)
    assert battery_fraction(99.0, 100.0) == BATTERY_FLOOR
    assert task_cost(10.0, 500.0, 100.0) == pytest.approx(10.0 / BATTERY_FLOOR)


def test_disabled_battery_uses_pure_distance():
    assert battery_fraction(1e9, None) == 1.0
    assert task_cost(3.5, 1e9, None) == 3.5


@pytest.mark.parametrize("value", [0, -1, math.inf, math.nan, True])
def test_invalid_d_max_is_rejected(value):
    with pytest.raises(ValueError):
        validate_d_max(value)


def test_centralized_costs_use_distances_reported_at_the_last_heartbeat(monkeypatch):
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig(), d_max=100.0)
    scenario.distance_by_drone.update({0: 40.0, 1: 10.0})
    reports = []
    allocator.messages.on_send = lambda kind, payload: reports.append(payload) if kind == "state_report" else None
    calls = []
    real_cost = centralized.task_cost

    def recording_cost(distance, distance_flown, d_max):
        calls.append((distance_flown, d_max))
        return real_cost(distance, distance_flown, d_max)

    monkeypatch.setattr(centralized, "task_cost", recording_cost)
    allocator.heartbeat(scenario, 0)
    assert {report["sender"]: report["distance_flown"] for report in reports} == {0: 40.0, 1: 10.0}
    assert {flown for flown, _ in calls} == {40.0, 10.0}
    assert {d_max for _, d_max in calls} == {100.0}
    # A later change is not visible to the station until the next report.
    scenario.distance_by_drone[0] = 90.0
    allocator.assigned.clear()
    calls.clear()
    allocator._plan(1)
    assert {flown for flown, _ in calls} == {40.0, 10.0}
