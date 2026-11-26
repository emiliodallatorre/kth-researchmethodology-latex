import json

import numpy as np
import pytest

from drone_swarm_sim.sim.comms import MessageCounter, communication_graph
from drone_swarm_sim.sim.failures import FailureConfig, select_failed_drone
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario


def test_message_size_counts_compact_sorted_utf8_json():
    counter = MessageCounter()
    payload = {"sender": 1, "note": "é"}
    counter.send("heartbeat", payload)
    encoded = json.dumps({"type": "heartbeat", **payload}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    assert counter.messages == 1
    assert counter.bytes == len(encoded)
    assert counter.by_type == {"heartbeat": 1}
    assert counter.bytes_by_type == {"heartbeat": len(encoded)}
    with pytest.raises(ValueError):
        counter.send("heartbeat", {"type": "other"})


def test_graph_and_targeted_selection_use_initial_degree_and_id_ties():
    scenario = Scenario.create(4, 1)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0], [2, 0], [20, 0]]
    graph = communication_graph(scenario, 1)
    assert sorted(graph.edges()) == [(0, 1), (1, 2)]
    assert select_failed_drone(scenario, 1, "targeted") == 0
    assert select_failed_drone(scenario, 1, "targeted", assigned_counts={0: 1, 1: 3, 2: 2}) == 1
    scenario.world.swarm.positions[2] = [9, 0]
    assert select_failed_drone(scenario, 1, "targeted") == 1


def test_graph_boundary_uses_numpy_norm_rounding():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [-0.06299546024887671, 0.7308691046229037]]
    radius = np.linalg.norm(scenario.world.swarm.positions[0] - scenario.world.swarm.positions[1])
    assert communication_graph(scenario, radius).has_edge(0, 1)


def test_targeted_workload_tie_break_is_paired_at_failure_time(monkeypatch):
    import drone_swarm_sim.sim.trial as trial
    real_run = trial.run_trial

    def run_reference(*args, **kwargs):
        result = real_run(*args, **kwargs)
        result.workloads = {0: 2, 1: 0, 2: 1}
        return result

    # Intercept only the nominal reference run made by the original trial.
    monkeypatch.setattr(trial, "run_trial", run_reference)
    failure = FailureConfig("targeted", 2)
    results = [real_run(2, 3, 3, strategy=name, failure=failure)
               for name in ("non_cooperative", "centralized", "decentralized")]
    assert [result.failed_drone_id for result in results] == [1, 1, 1]


def test_random_selection_is_paired_between_baselines():
    failure = FailureConfig("random", 6)
    non_cooperative = run_trial(3, 5, 25, failure=failure)
    central = run_trial(3, 5, 25, strategy="centralized", failure=failure)
    assert central.failure_injected and non_cooperative.failure_injected
    assert central.failed_drone_id == non_cooperative.failed_drone_id
    assert central.detection_latency == pytest.approx((20 - 6) * 0.08)
    assert non_cooperative.detection_latency is None


def test_failure_not_injected_after_completed_mission():
    result = run_trial(0, 1, 1200, failure=FailureConfig("random", 1100))
    assert result.completed
    assert not result.failure_injected
    assert result.failed_drone_id is None


@pytest.mark.parametrize("condition,step", [("nominal", 1), ("random", None), ("targeted", -1)])
def test_invalid_failure_config(condition, step):
    with pytest.raises(ValueError):
        FailureConfig(condition, step)
