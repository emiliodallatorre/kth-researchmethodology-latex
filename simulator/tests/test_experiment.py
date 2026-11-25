import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from drone_swarm_sim.experiment import BatchConfig, CodeVersion, configuration_hash, run_batch, trial_configs


def small_config():
    return {
        "seeds": [2], "swarm_sizes": [1],
        "strategies": ["non_cooperative", "centralized", "decentralized"],
        "failure_conditions": ["nominal", "targeted"], "communication_radii": [4, 8],
        "max_steps": {"1": 6}, "failure_steps": {"1": 2},
    }


def test_batch_writes_paired_rows_configs_and_recordings(tmp_path):
    config = BatchConfig.from_dict(small_config())
    assert len(list(trial_configs(config))) == 8
    version = CodeVersion("0123456789abcdef", False)
    assert run_batch(config, tmp_path, version, record=True) == 8
    with (tmp_path / "trials.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    specs = [json.loads(line) for line in (tmp_path / "configurations.jsonl").read_text().splitlines()]
    assert len(rows) == len(specs) == 8
    assert {row["code_version"] for row in rows} == {version.commit}
    assert all(row["T_mission"] == "" and row["completed"] == "False" for row in rows)
    assert all(row["failed_drone_id"] == "0" for row in rows if row["failure_condition"] == "targeted")
    assert {row["configuration_hash"] for row in rows} == {spec["configuration_hash"] for spec in specs}
    for spec in specs:
        trial_id = spec["configuration_hash"]
        assert configuration_hash(spec["configuration"]) == trial_id
        assert (tmp_path / "events" / f"{trial_id}.jsonl").is_file()
        with np.load(tmp_path / "trajectories" / f"{trial_id}.npz", allow_pickle=False) as data:
            assert list(data["steps"]) == [0, 5, 6]
    original = (tmp_path / "trials.csv").read_text()
    with pytest.raises(FileExistsError):
        run_batch(config, tmp_path, version)
    assert (tmp_path / "trials.csv").read_text() == original


@pytest.mark.parametrize("changes", [
    {"seeds": [0, 0]},
    {"swarm_sizes": []},
    {"communication_radii": [0]},
    {"max_steps": {"1": 0}},
    {"failure_steps": {}},
    {"movement": {"dt": -1}},
    {"sensing": {"sigma": 0}},
    {"heartbeat_steps": 0},
    {"unknown": 1},
])
def test_config_rejects_invalid_values(changes):
    with pytest.raises(ValueError):
        BatchConfig.from_dict({**small_config(), **changes})


def test_configuration_hash_includes_effective_parameters():
    original = list(trial_configs(BatchConfig.from_dict(small_config())))[0]
    changed = dict(original, max_steps=7)
    assert configuration_hash(original) != configuration_hash(changed)
    assert configuration_hash(original) == configuration_hash(dict(reversed(list(original.items()))))


def test_batch_cli_records_the_current_git_revision(tmp_path):
    config = small_config()
    config["strategies"] = ["non_cooperative"]
    config["failure_conditions"] = ["nominal"]
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    output = tmp_path / "output"
    subprocess.run([sys.executable, "-m", "drone_swarm_sim.experiment",
                    "--config", str(path), "--output", str(output)], check=True, capture_output=True)
    with (output / "trials.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert len(rows[0]["code_version"]) == 40
    assert rows[0]["code_dirty"] in ("True", "False")


def test_nominal_pilot_example_covers_the_planned_grid():
    path = Path(__file__).resolve().parents[1] / "configs" / "pilot-nominal.example.json"
    config = BatchConfig.from_dict(json.loads(path.read_text(encoding="utf-8")))
    assert len(list(trial_configs(config))) == 75
    assert config.failure_conditions == ("nominal",)
