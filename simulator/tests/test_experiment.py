import csv
import fcntl
from dataclasses import asdict
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from drone_swarm_sim.experiments.batch import BatchConfig, CodeVersion, configuration_hash, run_batch, trial_configs
import drone_swarm_sim.experiments.batch as experiment


def small_config():
    return {
        "seeds": [2], "swarm_sizes": [1],
        "strategies": ["non_cooperative", "centralized", "decentralized"],
        "failure_conditions": ["nominal", "targeted"], "communication_radii": [4, 8],
        "max_steps": {"1": 6}, "failure_trigger": "step", "failure_steps": {"1": 2},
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
    {"failure_trigger": "time"},
    {"failure_trigger": "progress"},
    {"movement": {"dt": -1}},
    {"sensing": {"sigma": 0}},
    {"heartbeat_steps": 0},
    {"d_max": 0},
    {"d_max": float("inf")},
    {"d_max": "100"},
    {"damping_rate": -1},
    {"damping_rate": float("nan")},
    {"max_tasks_per_drone": 1},
    {"unknown": 1},
])
def test_config_rejects_invalid_values(changes):
    with pytest.raises(ValueError):
        BatchConfig.from_dict({**small_config(), **changes})


def test_progress_trigger_is_the_default_and_uses_one_third_of_the_targets():
    config = BatchConfig.from_dict({
        "seeds": [1], "swarm_sizes": [5, 10], "strategies": ["centralized"],
        "failure_conditions": ["nominal", "random"], "max_steps": {"5": 10, "10": 10},
    })
    assert config.failure_trigger == "progress"
    specs = {(spec["N"], spec["failure_condition"]): spec for spec in trial_configs(config)}
    assert specs[(5, "nominal")]["failure_trigger"] is None
    assert specs[(5, "nominal")]["failure_threshold"] is None
    assert specs[(5, "random")]["failure_trigger"] == "progress"
    assert specs[(5, "random")]["failure_threshold"] == 4
    assert specs[(10, "random")]["failure_threshold"] == 7
    failure = experiment.failure_config(specs[(10, "random")])
    assert failure.after_completions == 7 and failure.step is None


def test_d_max_defaults_to_disabled_and_is_part_of_the_trial_spec():
    assert BatchConfig.from_dict(small_config()).d_max is None
    config = BatchConfig.from_dict({**small_config(), "d_max": 700})
    assert config.d_max == 700.0
    assert {spec["d_max"] for spec in trial_configs(config)} == {700.0}
    damped = BatchConfig.from_dict({**small_config(), "damping_rate": 1})
    assert {spec["damping_rate"] for spec in trial_configs(damped)} == {1.0}


def test_configuration_hash_includes_effective_parameters():
    original = list(trial_configs(BatchConfig.from_dict(small_config())))[0]
    changed = dict(original, max_steps=7)
    assert configuration_hash(original) != configuration_hash(changed)
    assert configuration_hash(original) == configuration_hash(dict(reversed(list(original.items()))))


def test_decentralized_batch_gives_each_drone_at_most_one_task(tmp_path):
    config = BatchConfig.from_dict({
        "seeds": [100], "swarm_sizes": [5], "strategies": ["decentralized"],
        "failure_conditions": ["nominal"], "communication_radii": [16],
        "max_steps": {"5": 10},
    })
    run_batch(config, tmp_path, CodeVersion("0123456789abcdef", False), record=True)
    events = [json.loads(line) for line in next((tmp_path / "events").glob("*.jsonl")).read_text().splitlines()]
    current: dict[int, int | None] = {}
    for event in events:
        if event["kind"] == "assignment":
            current[event["drone_id"]] = event["target"]
            held = [target for target in current.values() if target is not None]
            assert len(held) == len(set(held))
    assert len([target for target in current.values() if target is not None]) == 5


def test_batch_cli_records_the_current_git_revision(tmp_path):
    config = small_config()
    config["strategies"] = ["non_cooperative"]
    config["failure_conditions"] = ["nominal"]
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    output = tmp_path / "output"
    subprocess.run([sys.executable, "-m", "drone_swarm_sim.experiments.batch",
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
    assert BatchConfig.from_dict(json.loads(json.dumps(asdict(config)))) == config


def test_failure_pilot_example_covers_all_conditions_with_the_progress_trigger():
    path = Path(__file__).resolve().parents[1] / "configs" / "pilot-failure.example.json"
    config = BatchConfig.from_dict(json.loads(path.read_text(encoding="utf-8")))
    assert len(list(trial_configs(config))) == 300
    assert config.failure_trigger == "progress" and config.d_max is None


def test_resume_preserves_completed_rows_and_rejects_mismatched_configuration(tmp_path, monkeypatch):
    config = BatchConfig.from_dict(small_config())
    version = CodeVersion("0123456789abcdef", False)
    original = experiment.run_trial
    calls = 0

    def interrupted(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("interrupted")
        return original(**kwargs)

    monkeypatch.setattr(experiment, "run_trial", interrupted)
    with pytest.raises(RuntimeError, match="interrupted"):
        run_batch(config, tmp_path, version)
    before = (tmp_path / "trials.csv").read_text()
    changed = BatchConfig.from_dict({**small_config(), "max_steps": {"1": 7}})
    with pytest.raises(ValueError, match="original batch"):
        run_batch(changed, tmp_path, version, resume=True)
    with pytest.raises(ValueError, match="original batch"):
        run_batch(config, tmp_path, CodeVersion("different", False), resume=True)
    assert (tmp_path / "trials.csv").read_text() == before
    monkeypatch.setattr(experiment, "run_trial", original)
    assert run_batch(config, tmp_path, version, resume=True) == 7
    assert run_batch(config, tmp_path, version, resume=True) == 0
    with (tmp_path / "trials.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len({row["configuration_hash"] for row in rows}) == 8
    assert len((tmp_path / "configurations.jsonl").read_text().splitlines()) == 8


def test_resume_recovers_missing_manifest_entry_for_completed_row(tmp_path, monkeypatch):
    config = BatchConfig.from_dict(small_config())
    version = CodeVersion("0123456789abcdef", False)
    original = experiment.run_trial
    calls = 0

    def interrupted(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("interrupted")
        return original(**kwargs)

    monkeypatch.setattr(experiment, "run_trial", interrupted)
    with pytest.raises(RuntimeError):
        run_batch(config, tmp_path, version)
    (tmp_path / "configurations.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(experiment, "run_trial", original)
    run_batch(config, tmp_path, version, resume=True)
    rows = (tmp_path / "configurations.jsonl").read_text().splitlines()
    assert len(rows) == 8
    assert len({json.loads(row)["configuration_hash"] for row in rows}) == 8


def test_resume_preserves_interrupted_recordings(tmp_path, monkeypatch):
    data = {**small_config(), "strategies": ["non_cooperative"], "failure_conditions": ["nominal"]}
    config = BatchConfig.from_dict(data)
    version = CodeVersion("0123456789abcdef", False)
    original = experiment.run_trial

    def interrupted(**kwargs):
        raise RuntimeError("interrupted")

    monkeypatch.setattr(experiment, "run_trial", interrupted)
    with pytest.raises(RuntimeError, match="interrupted"):
        run_batch(config, tmp_path, version, record=True)
    monkeypatch.setattr(experiment, "run_trial", original)
    assert run_batch(config, tmp_path, version, record=True, resume=True) == 1
    with (tmp_path / "trials.csv").open(newline="", encoding="utf-8") as stream:
        row = next(csv.DictReader(stream))
    assert "-attempt-1" in row["event_file"]
    assert (tmp_path / row["event_file"]).is_file()
    assert (tmp_path / row["trajectory_file"]).is_file()
    assert len(list((tmp_path / "events").glob("*.jsonl"))) == 2


def test_resume_reuses_orphan_configuration_entry(tmp_path):
    config = BatchConfig.from_dict({**small_config(), "strategies": ["non_cooperative"],
                                    "failure_conditions": ["nominal"]})
    version = CodeVersion("0123456789abcdef", False)
    run_batch(config, tmp_path, version)
    trials = tmp_path / "trials.csv"
    trials.write_text(trials.read_text().splitlines()[0] + "\n", encoding="utf-8")
    assert run_batch(config, tmp_path, version, resume=True) == 1
    assert len((tmp_path / "configurations.jsonl").read_text().splitlines()) == 1


@pytest.mark.parametrize("filename,truncate", [
    ("trials.csv", lambda text: text[:-1]),
    ("trials.csv", lambda text: text[:text.rfind(",")] + "\n"),
    ("configurations.jsonl", lambda text: text[:-1]),
])
def test_resume_rejects_partially_written_records(tmp_path, filename, truncate):
    config = BatchConfig.from_dict({**small_config(), "strategies": ["non_cooperative"],
                                    "failure_conditions": ["nominal"]})
    version = CodeVersion("0123456789abcdef", False)
    run_batch(config, tmp_path, version)
    path = tmp_path / filename
    path.write_text(truncate(path.read_text()), encoding="utf-8")
    with pytest.raises(ValueError, match="incomplete|malformed"):
        run_batch(config, tmp_path, version, resume=True)


def test_resume_rejects_dirty_code_and_concurrent_batch(tmp_path):
    config = BatchConfig.from_dict({**small_config(), "strategies": ["non_cooperative"],
                                    "failure_conditions": ["nominal"]})
    dirty = CodeVersion("0123456789abcdef", True)
    run_batch(config, tmp_path, dirty)
    with pytest.raises(ValueError, match="uncommitted"):
        run_batch(config, tmp_path, dirty, resume=True)
    with (tmp_path / ".batch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(RuntimeError, match="already running"):
            run_batch(config, tmp_path, dirty, resume=True)


def test_code_dirty_flag_ignores_results_but_detects_source_changes(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    source = repo / "simulator" / "src" / "drone_swarm_sim" / "experiments"
    source.mkdir(parents=True)
    source_file = source / "batch.py"
    source_file.write_text("pass\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "simulator/src"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "commit.gpgsign=false",
                    "-c", "core.hooksPath=/dev/null", "commit", "-qm", "test"], check=True)
    monkeypatch.setattr(experiment, "__file__", str(source_file))
    results = repo / "simulator" / "results"
    results.mkdir()
    (results / "trials.csv").write_text("result\n", encoding="utf-8")
    assert not experiment.code_version().dirty
    source_file.write_text("changed = True\n", encoding="utf-8")
    assert experiment.code_version().dirty


@pytest.mark.parametrize("record", [False, True])
def test_parallel_workers_write_the_same_batch_as_a_serial_run(tmp_path, record):
    config = BatchConfig.from_dict(small_config())
    version = CodeVersion("0123456789abcdef", False)
    assert run_batch(config, tmp_path / "serial", version, record=record) == 8
    assert run_batch(config, tmp_path / "parallel", version, record=record, workers=3) == 8
    for name in ("trials.csv", "configurations.jsonl", "batch.json"):
        assert (tmp_path / "serial" / name).read_text() == (tmp_path / "parallel" / name).read_text()
    if record:
        for directory in ("events", "trajectories"):
            serial = sorted(path.name for path in (tmp_path / "serial" / directory).iterdir())
            assert serial == sorted(path.name for path in (tmp_path / "parallel" / directory).iterdir())
        name = next((tmp_path / "serial" / "events").iterdir()).name
        assert ((tmp_path / "serial" / "events" / name).read_text()
                == (tmp_path / "parallel" / "events" / name).read_text())


def test_invalid_worker_count_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="workers"):
        run_batch(BatchConfig.from_dict(small_config()), tmp_path, CodeVersion("0", False), workers=0)
