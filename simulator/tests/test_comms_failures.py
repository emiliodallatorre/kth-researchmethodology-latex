import json

import numpy as np
import pytest

from drone_swarm_sim.comms import MessageCounter, communication_graph
from drone_swarm_sim.failures import FailureConfig, select_failed_drone
from drone_swarm_sim.trial import run_trial
from drone_swarm_sim.world import Scenario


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
    scenario.world.swarm.positions[2] = [9, 0]
    assert select_failed_drone(scenario, 1, "targeted") == 1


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
