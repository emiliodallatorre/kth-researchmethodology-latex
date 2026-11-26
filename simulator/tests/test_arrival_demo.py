import numpy as np
import pytest

from drone_swarm_sim.demos.arrival import simulate_arrivals


def test_arrival_removes_each_drone_at_its_unique_target():
    demo = simulate_arrivals(drones=3, seed=100)
    assert len(demo.arrivals) == 3
    assert {event["target"] for event in demo.arrivals} == {0, 1, 2}
    assert np.isnan(demo.positions[-1]).all()
    for event in demo.arrivals:
        drone, step, target = event["drone"], event["step"], event["target"]
        assert np.isfinite(demo.positions[step - 1, drone]).all()
        assert np.isnan(demo.positions[step:, drone]).all()
        assert np.linalg.norm(
            np.asarray(event["position"]) - demo.targets[target]
        ) <= demo.arrival_radius


def test_incomplete_demo_is_not_reported_as_complete():
    with pytest.raises(RuntimeError, match="still active"):
        simulate_arrivals(drones=3, max_steps=1)
