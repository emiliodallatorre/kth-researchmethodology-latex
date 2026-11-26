import numpy as np
import pytest

from drone_swarm_sim.sim.kernels import pairwise_distances, sensing_range


@pytest.mark.parametrize("count", [0, 1, 5, 20])
def test_pairwise_distances_match_scalar_reference(count):
    positions = np.random.default_rng(42).normal(size=(count, 2))
    expected = np.zeros((count, count))
    for i in range(count):
        for j in range(i + 1, count):
            expected[i, j] = expected[j, i] = np.linalg.norm(positions[i] - positions[j])
    np.testing.assert_allclose(pairwise_distances(positions), expected, rtol=1e-15, atol=0)


@pytest.mark.parametrize("count", [0, 1, 5, 20])
def test_sensing_range_matches_scalar_reference(count):
    rng = np.random.default_rng(123)
    positions = rng.normal(size=(count, 2))
    targets = rng.normal(size=(2 * count, 2))
    expected = np.array([
        [np.linalg.norm(position - target) <= 1.0 for target in targets]
        for position in positions
    ], dtype=bool).reshape(count, 2 * count)
    np.testing.assert_array_equal(sensing_range(positions, targets, 1.0), expected)


def test_sensing_radius_is_inclusive_at_the_boundary():
    positions = np.array([[0.0, 0.0]])
    targets = np.array([[1.0, 0.0], [np.nextafter(1.0, 0.0), 0.0],
                        [np.nextafter(1.0, np.inf), 0.0], [0.6, 0.8]])
    np.testing.assert_array_equal(sensing_range(positions, targets, 1.0),
                                  [[True, True, False, True]])


def test_sensing_boundary_uses_numpy_norm_rounding():
    positions = np.array([[0.0, 0.0]])
    targets = np.array([[-0.06299546024887671, 0.7308691046229037]])
    radius = np.linalg.norm(targets[0] - positions[0])
    assert sensing_range(positions, targets, radius)[0, 0]


def test_sensing_uses_reference_at_extreme_scales():
    positions = np.zeros((1, 2))
    for scale in (1e-160, 4e153):
        targets = np.array([[0.6 * scale, 0.8 * scale], [scale, scale]])
        radius = np.linalg.norm(targets[0])
        expected = [[np.linalg.norm(target) <= radius for target in targets]]
        np.testing.assert_array_equal(sensing_range(positions, targets, radius), expected)
