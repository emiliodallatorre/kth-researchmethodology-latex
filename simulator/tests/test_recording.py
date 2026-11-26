import io
import json

import numpy as np
import pytest
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.sim.failures import FailureConfig
from drone_swarm_sim.sim.recording import JsonlEvents, Trajectory
from drone_swarm_sim.sim.trial import run_trial


def test_event_log_and_trajectory_capture_failure_and_messages(tmp_path):
    stream = io.StringIO()
    trajectory = Trajectory(2)
    result = run_trial(3, 2, 23, strategy="centralized",
                       failure=FailureConfig("random", 6),
                       event_sink=JsonlEvents(stream), trajectory=trajectory)
    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert events[0]["kind"] == "trial_start"
    assert events[-1]["kind"] == "trial_end"
    failure = next(event for event in events if event["kind"] == "failure")
    assert failure["step"] == 6 and failure["drone_id"] == result.failed_drone_id
    expected = Trajectory(2)
    run_trial(3, 2, 6, strategy="centralized", trajectory=expected)
    np.testing.assert_array_equal(failure["position"],
                                  expected.positions[-1][result.failed_drone_id])
    detection = next(event for event in events if event["kind"] == "detection")
    assert detection["step"] == 20
    assert detection["time"] == pytest.approx(1.6)
    assert sum(event["kind"] == "message" for event in events) == result.messages
    assert any(event["kind"] == "assignment" for event in events)
    assert trajectory.steps == [0, 5, 10, 15, 20, 23]
    assert np.isfinite(trajectory.positions[1][result.failed_drone_id]).all()
    assert np.isnan(trajectory.positions[2][result.failed_drone_id]).all()
    path = tmp_path / "trajectory.npz"
    trajectory.save(path)
    with np.load(path, allow_pickle=False) as data:
        np.testing.assert_array_equal(data["steps"], trajectory.steps)
        assert data["positions"].shape == (6, 2, 2)
        assert data["targets"].shape == (4, 2)


def test_isolated_drone_claims_one_task_without_messages():
    events = []
    result = run_trial(0, 1, 10, strategy="decentralized", event_sink=events.append)
    claims = [event for event in events if event["kind"] == "claim"]
    assert len(claims) == result.claims == 1
    assert claims[0]["owner"] == 0 and not claims[0]["reauction"]
    assert result.messages == result.transmissions == 0


def test_recording_is_optional_and_movement_can_be_configured():
    movement = SimulationConfig(seek_weight=0.5)
    plain = run_trial(0, 2, 20, movement=movement)
    recorded = run_trial(0, 2, 20, movement=movement, event_sink=lambda event: None,
                         trajectory=Trajectory(2))
    assert plain.distance == recorded.distance
    assert plain.completed_targets == recorded.completed_targets
    assert plain.distance != run_trial(0, 2, 20).distance
