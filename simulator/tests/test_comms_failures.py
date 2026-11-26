import json

import numpy as np
import pytest
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.comms import MessageCounter, communication_graph
from drone_swarm_sim.sim.failures import FailureConfig, progress_threshold, select_failed_drone
from drone_swarm_sim.sim.sensing import SensingConfig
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


def test_graph_and_targeted_selection_use_initial_degree_spread_and_id_ties():
    scenario = Scenario.create(4, 1)
    scenario.world.swarm.positions[:] = [[0, 0], [1, 0], [2, 0], [20, 0]]
    graph = communication_graph(scenario, 1)
    assert sorted(graph.edges()) == [(0, 1), (1, 2)]
    # At the reference radius 8, drones 0-2 all have degree 2; drones 1 and 2 have the
    # smallest distance sum (21), and the lower ID wins.
    assert select_failed_drone(scenario, 1, "targeted") == 1
    scenario.world.swarm.positions[2] = [9, 0]
    assert select_failed_drone(scenario, 1, "targeted") == 1
    pair = Scenario.create(2, 1)
    pair.world.swarm.positions[:] = [[0, 0], [1, 0]]
    assert select_failed_drone(pair, 1, "targeted") == 0


def test_graph_boundary_uses_numpy_norm_rounding():
    scenario = Scenario.create(2, 0)
    scenario.world.swarm.positions[:] = [[0, 0], [-0.06299546024887671, 0.7308691046229037]]
    radius = np.linalg.norm(scenario.world.swarm.positions[0] - scenario.world.swarm.positions[1])
    assert communication_graph(scenario, radius).has_edge(0, 1)


@pytest.mark.parametrize("condition", ["random", "targeted"])
def test_progress_trigger_injects_after_the_threshold_completion_for_every_strategy(condition):
    threshold = progress_threshold(10)
    failure = FailureConfig(condition, after_completions=threshold)
    movement = SimulationConfig(seek_weight=1.0, alignment_weight=0.1, cohesion_weight=0.05)
    results = [run_trial(3, 5, 4000, SensingConfig(radius=1.2), strategy=name, failure=failure,
                         communication_radius=16, movement=movement)
               for name in ("non_cooperative", "centralized", "decentralized")]
    assert len({result.failed_drone_id for result in results}) == 1
    for result in results:
        assert result.failure_injected
        threshold_step = sorted(result.completion_steps.values())[threshold - 1]
        # Completions found while sensing are stamped with the following step; station
        # completions found during a heartbeat are stamped with the current step.
        assert threshold_step <= result.failure_step <= threshold_step + 1
        assert result.failure_time == pytest.approx(result.failure_step * 0.08)


def test_progress_trigger_is_not_injected_before_the_threshold_is_reached():
    result = run_trial(3, 5, 5, strategy="centralized",
                       failure=FailureConfig("coordinator", after_completions=4))
    assert not result.failure_injected
    assert result.failure_step is None and result.failure_time is None


def test_failure_trigger_due_rules():
    assert not FailureConfig().due(10, 100)
    assert FailureConfig("random", step=3).due(3, 0)
    assert not FailureConfig("random", step=3).due(4, 0)
    progress = FailureConfig("targeted", after_completions=2)
    assert not progress.due(0, 1) and progress.due(0, 2)
    assert progress.trigger == "progress" and progress.threshold == 2
    assert progress_threshold(10) == 4 and progress_threshold(20) == 7 and progress_threshold(40) == 14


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


@pytest.mark.parametrize("kwargs", [
    {"condition": "nominal", "after_completions": 1},
    {"condition": "random", "step": 1, "after_completions": 1},
    {"condition": "random", "after_completions": 0},
])
def test_invalid_progress_failure_config(kwargs):
    with pytest.raises(ValueError):
        FailureConfig(**kwargs)


def test_recovery_latency_measures_reassignment_of_the_failed_drones_task():
    movement = SimulationConfig(seek_weight=1.0, alignment_weight=0.1, cohesion_weight=0.05)
    failure = FailureConfig("random", after_completions=progress_threshold(10))
    results = {name: run_trial(101, 5, 3000, SensingConfig(radius=1.2), strategy=name, failure=failure,
                               communication_radius=8, movement=movement, damping_rate=1.0)
               for name in ("non_cooperative", "centralized", "decentralized")}
    assert all(result.failed_task is not None for result in results.values())
    assert results["non_cooperative"].recovery_latency is None
    assert not results["non_cooperative"].completed
    for name in ("centralized", "decentralized"):
        assert results[name].completed
        assert 0 < results[name].recovery_latency < 5
    # The station reassigns only after detecting the silence.
    assert results["centralized"].recovery_latency >= results["centralized"].detection_latency
