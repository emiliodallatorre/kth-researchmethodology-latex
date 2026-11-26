import csv
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from drone_swarm_sim.analysis.summary import (
    add_failure_cost, failure_injection_summary, load_trials, matched_complete, matched_ranges,
    observed_trials, paired_power, power_summary, reference_trials,
)
from drone_swarm_sim.experiments.batch import BatchConfig, CodeVersion, run_batch


def paired_data():
    rows = []
    for seed in (0, 1):
        for strategy in ("non_cooperative", "centralized", "decentralized"):
            for condition in ("nominal", "targeted"):
                time = 10.0 if condition == "nominal" else 12.0
                if seed == 1 and strategy == "centralized" and condition == "nominal":
                    time = np.nan
                rows.append({"strategy": strategy, "N": 5, "seed": seed,
                             "R_c": 8.0 if strategy == "decentralized" else np.nan,
                             "failure_condition": condition, "T_mission": time,
                             "failure_injected": condition == "targeted"})
    rows.append({"strategy": "decentralized", "N": 5, "seed": 0, "R_c": 4.0,
                 "failure_condition": "nominal", "T_mission": 7.0, "failure_injected": False})
    return pd.DataFrame(rows)


def test_failure_cost_pairs_by_strategy_size_seed_and_radius():
    data = add_failure_cost(paired_data())
    target = data[(data["seed"] == 0) & (data["failure_condition"] == "targeted")]
    np.testing.assert_allclose(target["C_fail"], [0.2, 0.2, 0.2])
    central = data[(data["seed"] == 1) & (data["strategy"] == "centralized")
                     & (data["failure_condition"] == "targeted")]
    assert central["C_fail"].isna().all()
    nominal = data[(data["failure_condition"] == "nominal") & data["T_mission"].notna()]
    assert (nominal["C_fail"] == 0).all()
    incomplete_nominal = data[(data["failure_condition"] == "nominal") & data["T_mission"].isna()]
    assert incomplete_nominal["C_fail"].isna().all()


def test_failure_cost_and_analysis_exclude_trials_without_failure_injection():
    rows = []
    for strategy in ("non_cooperative", "centralized", "decentralized"):
        radius = 8.0 if strategy == "decentralized" else np.nan
        rows.append({"strategy": strategy, "N": 5, "seed": 0, "R_c": radius,
                     "failure_condition": "nominal", "T_mission": 10.0,
                     "failure_injected": False})
        rows.append({"strategy": strategy, "N": 5, "seed": 0, "R_c": radius,
                     "failure_condition": "targeted", "T_mission": 12.0,
                     "failure_injected": False})
        rows.append({"strategy": strategy, "N": 5, "seed": 0, "R_c": radius,
                     "failure_condition": "coordinator",
                     "T_mission": 12.0 if strategy == "centralized" else 10.0,
                     "failure_injected": strategy == "centralized"})
    data = add_failure_cost(pd.DataFrame(rows))
    targeted = data[data["failure_condition"] == "targeted"]
    assert targeted["C_fail"].isna().all()
    coordinator = data[data["failure_condition"] == "coordinator"]
    central = coordinator[coordinator["strategy"] == "centralized"].iloc[0]
    controls = coordinator[coordinator["strategy"] != "centralized"]
    assert central["C_fail"] == pytest.approx(0.2)
    assert (controls["C_fail"] == 0).all()
    observed = observed_trials(data)
    assert not (observed["failure_condition"] == "targeted").any()
    assert set(observed.loc[observed["failure_condition"] == "coordinator", "strategy"]) == {
        "non_cooperative", "centralized", "decentralized",
    }


def test_failure_injection_audit_distinguishes_skipped_and_control_trials():
    data = pd.DataFrame([
        {"N": 5, "seed": 0, "strategy": "centralized", "failure_condition": "targeted",
         "failure_injected": False, "failure_time": None},
        {"N": 5, "seed": 1, "strategy": "centralized", "failure_condition": "targeted",
         "failure_injected": True, "failure_time": 2.4},
        {"N": 5, "seed": 0, "strategy": "non_cooperative", "failure_condition": "coordinator",
         "failure_injected": False, "failure_time": None},
    ])
    audit = failure_injection_summary(data)
    central = audit[audit["strategy"] == "centralized"].iloc[0]
    control = audit[audit["strategy"] == "non_cooperative"].iloc[0]
    assert central["injected"] == 1
    assert central["skipped_before_failure"] == 1
    assert central["not_applicable"] == 0
    assert central["median_failure_time"] == 2.4
    assert control["not_applicable"] == 1


def test_complete_case_filter_excludes_unmatched_seeds_for_each_cell():
    data = reference_trials(add_failure_cost(paired_data()))
    selected, audit = matched_complete(data[data["failure_condition"] == "targeted"], "C_fail")
    assert set(selected["seed"]) == {0}
    # Non-cooperative missions cannot complete under drone failure, so they are not compared.
    assert set(selected["strategy"]) == {"centralized", "decentralized"}
    assert audit.iloc[0]["seeds_total"] == 2
    assert audit.iloc[0]["seeds_excluded"] == 1
    mission, audit = matched_complete(data[data["failure_condition"] == "nominal"], "T_mission")
    assert set(mission["seed"]) == {0}
    assert audit.iloc[0]["seeds_excluded"] == 1


def test_range_matching_requires_each_planned_radius():
    rows = []
    for seed, radii in [(0, (2, 4, 8, 16)), (1, (4, 8))]:
        for radius in radii:
            rows.append({"strategy": "decentralized", "N": 10, "seed": seed, "R_c": radius,
                         "failure_condition": "nominal", "T_mission": 10.0})
    selected, audit = matched_ranges(pd.DataFrame(rows), "T_mission")
    assert set(selected["seed"]) == {0}
    assert set(selected["R_c"]) == {2, 4, 8}
    assert audit.iloc[0]["seeds_excluded"] == 1


def test_paired_power_reports_standardized_and_absolute_effect():
    result = paired_power(np.array([1.0, 2.0, 3.0]), effect_size=0.5)
    assert result["paired_sd"] == pytest.approx(1.0)
    assert result["absolute_effect"] == pytest.approx(0.5)
    assert result["required_pairs"] == 34
    with pytest.raises(ValueError):
        paired_power(np.array([1.0]))


def test_power_summary_marks_zero_variance_and_insufficient_pairs():
    data = reference_trials(add_failure_cost(paired_data())).assign(R_comp=0.5)
    mission, _ = matched_complete(data, "T_mission")
    failure, _ = matched_complete(data[data["failure_condition"] == "targeted"], "C_fail")
    summary = power_summary(data, mission, failure, 0.5)
    completion = summary[summary["metric"] == "R_comp"]
    assert set(completion["status"]) == {"zero_variance"}
    assert completion["required_pairs"].isna().all()
    assert "insufficient_pairs" in set(summary["status"])


def build_batch(tmp_path, *, dirty=False):
    config = BatchConfig.from_dict({
        "seeds": [0], "swarm_sizes": [1],
        "strategies": ["non_cooperative", "centralized", "decentralized"],
        "failure_conditions": ["nominal", "targeted"], "communication_radii": [4, 8],
        "max_steps": {"1": 6}, "failure_trigger": "step", "failure_steps": {"1": 2},
    })
    run_batch(config, tmp_path, CodeVersion("0123456789abcdef", dirty))
    return tmp_path / "trials.csv"


def test_analysis_validates_manifest_and_dirty_code(tmp_path):
    path = build_batch(tmp_path, dirty=True)
    with pytest.raises(ValueError, match="dirty-code"):
        load_trials(path)
    assert len(load_trials(path, allow_dirty=True)) == 8
    manifest = path.with_name("configurations.jsonl")
    manifest.write_text(manifest.read_text().replace('"max_steps":6', '"max_steps":7', 1))
    with pytest.raises(ValueError, match="invalid or duplicate hash"):
        load_trials(path, allow_dirty=True)


def test_analysis_rejects_partially_completed_batch(tmp_path):
    path = build_batch(tmp_path)
    data = pd.read_csv(path)
    removed = data.iloc[-1]["configuration_hash"]
    data.iloc[:-1].to_csv(path, index=False)
    manifest = path.with_name("configurations.jsonl")
    import json
    records = manifest.read_text().splitlines()
    manifest.write_text("\n".join(line for line in records
                                  if json.loads(line)["configuration_hash"] != removed) + "\n")
    with pytest.raises(ValueError, match="batch is incomplete"):
        load_trials(path)


def test_analysis_cli_handles_incomplete_trials_and_writes_figures(tmp_path):
    path = build_batch(tmp_path / "trials")
    output = tmp_path / "analysis"
    subprocess.run([sys.executable, "-m", "drone_swarm_sim.analysis.summary",
                    "--input", str(path), "--output", str(output), "--inferential", "--power-check"],
                   check=True, capture_output=True)
    with (output / "matched_seed_exclusions.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert all(int(row["seeds_excluded"]) == 1 for row in rows)
    assert (output / "figures" / "efficiency_n1.png").is_file()
    assert (output / "figures" / "completion_n1.png").is_file()
    assert (output / "figures" / "workload.png").is_file()
    assert (output / "figures" / "communication_scaling.png").is_file()
    assert (output / "failure_injection_audit.csv").is_file()
    assert (output / "power_check.csv").is_file()
    import json
    status = json.loads((output / "models" / "status.json").read_text())
    assert all(value["status"] in ("insufficient_design", "no_variance") for value in status.values())
