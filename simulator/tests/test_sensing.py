import numpy as np
import pytest

from drone_swarm_sim.sim.sensing import Fusion, SensingConfig, observe


def test_observation_is_keyed_by_seed_drone_target_and_step():
    target = np.array([10.0, 2.0])
    first = observe(7, 1, 2, 3, target, 0.5)
    np.testing.assert_array_equal(first, observe(7, 1, 2, 3, target, 0.5))
    for key in [(8, 1, 2, 3), (7, 2, 2, 3), (7, 1, 3, 3), (7, 1, 2, 4)]:
        assert not np.array_equal(first, observe(*key, target, 0.5))


def test_completion_requires_threshold_and_estimate_is_mean():
    fusion = Fusion(SensingConfig())
    with pytest.raises(ValueError):
        _ = fusion.estimate
    for _ in range(24):
        fusion.add(np.array([1.0, 2.0]))
    assert not fusion.complete
    fusion.add(np.array([26.0, 27.0]))
    assert fusion.complete
    np.testing.assert_allclose(fusion.estimate, [2.0, 3.0])


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_sensing_parameters(value):
    with pytest.raises(ValueError):
        SensingConfig(radius=value)
