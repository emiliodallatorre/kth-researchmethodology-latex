import json
import subprocess
import sys

import pytest

from drone_swarm_sim.experiments.sensitivity import prepare_sweep


def base_config():
    return {"seeds": list(range(10)), "swarm_sizes": [10],
            "failure_conditions": ["nominal", "targeted"],
            "max_steps": {"10": 100}, "failure_steps": {"10": 20}}


def sweep_values():
    return {"sigma": [0.25, 0.75], "sensing_radius": [0.5, 1.5],
            "timeout_steps": [10, 20], "seek_weight": [0.1, 0.5]}


def test_sweep_changes_one_parameter_per_configuration():
    variants = prepare_sweep(base_config(), sweep_values())
    assert len(variants) == 9
    baseline = variants[0][3]
    for _, parameter, value, config in variants[1:]:
        changed = []
        for section in ("sensing", "movement"):
            changed.extend((section, key) for key in baseline[section] if baseline[section][key] != config[section][key])
        changed.extend((None, key) for key in baseline if key not in ("sensing", "movement")
                       and baseline[key] != config[key])
        assert len(changed) == 1
        section, key = changed[0]
        assert (config[section][key] if section else config[key]) == value
        assert parameter in sweep_values()


@pytest.mark.parametrize("changes", [
    {"seeds": [0]}, {"swarm_sizes": [5], "max_steps": {"5": 100}, "failure_steps": {"5": 20}},
    {"failure_conditions": ["nominal"]}, {"communication_radii": [8]},
])
def test_sweep_requires_planned_design(changes):
    with pytest.raises(ValueError):
        prepare_sweep({**base_config(), **changes}, sweep_values())


def test_sweep_rejects_duplicate_baseline_or_invalid_values():
    values = sweep_values()
    values["sigma"] = [0.5]
    with pytest.raises(ValueError, match="baseline"):
        prepare_sweep(base_config(), values)
    values["sigma"] = [0.2, 0.2]
    with pytest.raises(ValueError, match="distinct"):
        prepare_sweep(base_config(), values)
    values["sigma"] = [0.2]
    values["timeout_steps"] = [1.5]
    with pytest.raises(ValueError, match="integers"):
        prepare_sweep(base_config(), values)


def test_sensitivity_cli_writes_configs_and_index(tmp_path):
    base = tmp_path / "base.json"
    values = tmp_path / "values.json"
    base.write_text(json.dumps(base_config()), encoding="utf-8")
    values.write_text(json.dumps(sweep_values()), encoding="utf-8")
    output = tmp_path / "configs"
    subprocess.run([sys.executable, "-m", "drone_swarm_sim.experiments.sensitivity",
                    "--base", str(base), "--values", str(values), "--output", str(output)],
                   check=True, capture_output=True)
    index = json.loads((output / "index.json").read_text())
    assert len(index) == 9
    assert all((output / entry["file"]).is_file() for entry in index)
