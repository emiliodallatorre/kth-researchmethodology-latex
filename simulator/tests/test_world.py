import numpy as np
import pytest
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.world import Scenario


def test_seeded_scenario_and_motion_are_reproducible():
    a = Scenario.create(5, 12)
    b = Scenario.create(5, 12)
    np.testing.assert_array_equal(a.world.swarm.positions, b.world.swarm.positions)
    np.testing.assert_array_equal(a.world.swarm.velocities, b.world.swarm.velocities)
    np.testing.assert_array_equal(a.targets, b.targets)
    assert a.targets.shape == (10, 2)
    assert np.min(np.linalg.norm(a.world.swarm.positions[:, None] - a.targets[None, :], axis=2)) > 1
    for _ in range(10):
        a.step({0: 0})
        b.step({0: 0})
    np.testing.assert_array_equal(a.world.swarm.positions, b.world.swarm.positions)
    assert a.distance == b.distance > 0


def test_idle_anchor_is_captured_when_drone_becomes_idle():
    scenario = Scenario.create(1, 0)
    scenario.step({0: 0})
    idle_at = scenario.world.swarm.positions[0].copy()
    scenario.step({})
    np.testing.assert_array_equal(scenario.world.task_targets[0], idle_at)
    scenario.step({})
    np.testing.assert_array_equal(scenario.world.task_targets[0], idle_at)


def test_removed_drone_cannot_move_or_receive_assignment():
    scenario = Scenario.create(3, 0)
    scenario.remove_drone(1)
    assert scenario.active_ids == [0, 2]
    with pytest.raises(ValueError, match="inactive"):
        scenario.step({1: 0})
    scenario.step({2: 0})
    assert scenario.world.swarm.positions.shape == (2, 2)
    scenario.remove_drone(0)
    scenario.remove_drone(2)
    scenario.step({})


def test_collision_events_count_new_pair_encounters():
    scenario = Scenario.create(2, 0, SimulationConfig())
    scenario.world.swarm.positions[:] = [[0, 0], [0.1, 0]]
    scenario._record_spacing()
    scenario._record_spacing()
    assert scenario.collisions == 1
    assert scenario.world.min_pairwise_distance == pytest.approx(0.1)
    scenario.world.swarm.positions[1] = [1, 0]
    scenario._record_spacing()
    scenario.world.swarm.positions[1] = [0.1, 0]
    scenario._record_spacing()
    assert scenario.collisions == 2


def test_collision_boundary_uses_numpy_norm_rounding():
    position = np.array([-0.06299546024887671, 0.7308691046229037])
    threshold = np.nextafter(np.linalg.norm(position), np.inf)
    scenario = Scenario.create(2, 0, SimulationConfig(collision_radius=threshold / 2))
    scenario.world.swarm.positions[:] = [[0, 0], position]
    scenario.collisions = 0
    scenario._colliding.clear()
    scenario._record_spacing()
    assert scenario.collisions == 1


def test_damping_lets_an_idle_drone_settle_at_its_hover_point():
    from swarm_sim.config import SimulationConfig
    movement = SimulationConfig(seek_weight=1.0, alignment_weight=0.1, cohesion_weight=0.05)
    spreads = {}
    for rate in (0.0, 1.0):
        scenario = Scenario.create(1, 0, movement, damping_rate=rate)
        scenario.world.swarm.velocities[:] = [[2.0, 0.0]]
        start = scenario.world.swarm.positions[0].copy()
        for _ in range(300):
            scenario.step({})
        distance_before = scenario.distance
        for _ in range(100):
            scenario.step({})
        spreads[rate] = (float(np.linalg.norm(scenario.world.swarm.positions[0] - start)),
                         scenario.distance - distance_before)
    assert spreads[1.0][0] < 0.05 and spreads[1.0][1] < 0.05
    assert spreads[0.0][1] > 1.0


def test_invalid_damping_rate_is_rejected():
    with pytest.raises(ValueError):
        Scenario.create(1, 0, damping_rate=-1)
