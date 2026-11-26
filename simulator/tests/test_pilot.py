import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from drone_swarm_sim.experiments.pilot import propose_timings
from drone_swarm_sim.experiments.batch import BatchConfig, CodeVersion, run_batch


def nominal_pilot():
    rows = []
    for seed in (100, 101):
        for strategy in ("non_cooperative", "centralized", "decentralized"):
            completion_steps = {"0": 10, "1": 20 + seed - 100, "2": 30, "3": 40}
            rows.append({"seed": seed, "N": 2, "strategy": strategy,
                         "R_c": 8.0 if strategy == "decentralized" else np.nan,
                         "failure_condition": "nominal", "completed": True,
                         "T_mission": 4.0, "steps": 50, "completed_targets": 4,
                         "T_one_third": completion_steps["1"] * 0.08,
                         "completion_steps": json.dumps(completion_steps),
                         "distance_by_drone": json.dumps({"0": 30.0 + seed - 100, "1": 12.5})})
    return pd.DataFrame(rows)


def test_pilot_timing_uses_all_nominal_trials_and_rounds_to_step():
    summary = propose_timings(nominal_pilot(), 0.08, sizes=(2,), seeds=(100, 101), radii=(8,))
    row = summary.iloc[0]
    assert row["expected_trials"] == row["observed_trials"] == 6
    assert row["median_one_third_step"] == 21
    assert row["candidate_max_steps"] == 150
    assert row["max_drone_distance"] == 31.0
    assert row["status"] == "ready_for_review"


def test_pilot_does_not_propose_run_limit_when_trials_are_incomplete_or_missing():
    data = nominal_pilot().iloc[:-1].copy()
    data.loc[data.index[0], "completed"] = False
    data.loc[data.index[0], "T_mission"] = np.nan
    row = propose_timings(data, 0.08, sizes=(2,), seeds=(100, 101), radii=(8,)).iloc[0]
    assert row["missing_trials"] == 1
    assert row["status"] == "incomplete_pilot"
    assert row["candidate_max_steps"] is None
    assert row["median_one_third_step"] == 20


def test_pilot_rejects_mismatched_timing():
    data = nominal_pilot()
    data.loc[0, "T_one_third"] = 99
    with pytest.raises(ValueError, match="disagrees"):
        propose_timings(data, 0.08, sizes=(2,), seeds=(100, 101), radii=(8,))


def test_pilot_cli_marks_missing_design_as_incomplete(tmp_path):
    config = BatchConfig.from_dict({
        "seeds": [100], "swarm_sizes": [1], "strategies": ["non_cooperative"],
        "failure_conditions": ["nominal"], "max_steps": {"1": 10},
    })
    batch = tmp_path / "batch"
    run_batch(config, batch, CodeVersion("0123456789abcdef", False))
    output = tmp_path / "pilot"
    subprocess.run([sys.executable, "-m", "drone_swarm_sim.experiments.pilot", "--input", str(batch / "trials.csv"),
                    "--output", str(output)], check=True, capture_output=True)
    candidates = json.loads((output / "candidate_settings.json").read_text())
    assert candidates["status"] == "incomplete_pilot"
    assert "failure_steps" not in candidates
    assert candidates["max_steps"] == {"5": None, "10": None, "20": None}
    assert (output / "one_third_by_strategy.csv").is_file()
