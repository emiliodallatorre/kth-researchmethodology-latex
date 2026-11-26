import json

import pytest

from drone_swarm_sim.experiments.batch import BatchConfig, CodeVersion, run_batch
from drone_swarm_sim.visualization.replay import load_replay, write_replay


def test_replay_exports_sampled_positions_and_events(tmp_path):
    config = BatchConfig.from_dict({
        "seeds": [3], "swarm_sizes": [2], "strategies": ["centralized"],
        "failure_conditions": ["nominal", "targeted"], "max_steps": {"2": 23},
        "failure_trigger": "step", "failure_steps": {"2": 6}, "sensing": {"radius": 100},
    })
    run_batch(config, tmp_path, CodeVersion("0123456789abcdef", False), record=True)

    output = tmp_path / "replay.html"
    write_replay(load_replay(tmp_path, 2), output)
    html = output.read_text(encoding="utf-8")
    data = json.loads(html.split('<script id="replay-data" type="application/json">')[1].split("</script>")[0])
    assert data["metadata"]["failure_condition"] == "targeted"
    failure = next(event for event in data["events"] if event["kind"] == "failure")
    drone = failure["drone_id"]
    assert failure["step"] == 6
    assert data["positions"][data["steps"].index(5)][drone] is not None
    assert data["positions"][data["steps"].index(10)][drone] is None
    assert {"assignment", "completion", "observation_summary"} <= {event["kind"] for event in data["events"]}


def test_replay_reports_missing_recordings(tmp_path):
    (tmp_path / "trials.csv").write_text("trajectory_file,event_file\n,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="run the batch with --record"):
        load_replay(tmp_path, 1)


def test_replay_preserves_auction_awards(tmp_path):
    config = BatchConfig.from_dict({
        "seeds": [0], "swarm_sizes": [2], "strategies": ["decentralized"],
        "failure_conditions": ["nominal"], "communication_radii": [16],
        "max_steps": {"2": 10},
    })
    run_batch(config, tmp_path, CodeVersion("0123456789abcdef", False), record=True)
    auctions = [event for event in load_replay(tmp_path, 1).events if event["kind"] == "auction"]
    assert {event["target"] for event in auctions} == {0, 1, 2, 3}
    assert all(event["owner"] in (0, 1) and event["bid"] >= 0 for event in auctions)
