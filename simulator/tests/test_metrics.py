import numpy as np
import pytest

from drone_swarm_sim.sim.metrics import localization_rmse, workload_statistics
from drone_swarm_sim.sim.trial import run_trial


def test_localization_rmse_is_based_on_two_dimensional_distance():
    targets = np.array([[0.0, 0.0], [1.0, 1.0], [9.0, 9.0]])
    assert localization_rmse({}, targets) is None
    estimates = {0: np.array([3.0, 4.0]), 1: np.array([1.0, 1.0])}
    assert localization_rmse(estimates, targets) == pytest.approx(np.sqrt(25 / 2))


def test_workload_cv_excludes_failed_and_unattributed_completions():
    workloads, cv = workload_statistics([0, 1], {0: 0, 1: 0, 2: 1, 3: 2, 4: None})
    assert workloads == {0: 2, 1: 1}
    assert cv == pytest.approx(np.sqrt(0.5) / 1.5)
    assert workload_statistics([0, 1], {})[1] is None
    assert workload_statistics([0], {0: 0})[1] is None


def test_trial_reports_localization_and_completion_metrics():
    result = run_trial(0, 1, 1200)
    assert result.completion_rate == 1
    assert result.localization_count == 2
    assert result.localization_rmse is not None
    assert result.workloads == {0: 2}
    assert result.workload_cv is None
    assert result.one_third_time == min(result.completion_steps.values()) * 0.08
    assert len(result.completion_steps) == result.completed_targets
