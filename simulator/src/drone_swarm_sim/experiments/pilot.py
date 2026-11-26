"""Derive provisional timing candidates from nominal pilot trials."""

import argparse
import json
import math
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from drone_swarm_sim.analysis.summary import load_trials
from drone_swarm_sim.experiments.batch import STRATEGIES


def propose_timings(data: pd.DataFrame, dt: float, *,
                    sizes: tuple[int, ...] = (5, 10, 20),
                    seeds: tuple[int, ...] = (100, 101, 102, 103, 104),
                    radii: tuple[float, ...] = (4, 8, 16)) -> pd.DataFrame:
    if not math.isfinite(dt) or dt <= 0 or not sizes or not seeds or not radii:
        raise ValueError("pilot sizes, seeds, radii and time step must be valid and non-empty")
    if (len(set(sizes)) != len(sizes) or len(set(seeds)) != len(seeds)
            or len(set(radii)) != len(radii)):
        raise ValueError("pilot sizes, seeds and radii must be distinct")
    if (any(type(size) is not int or size < 1 for size in sizes)
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or any(not math.isfinite(radius) or radius <= 0 for radius in radii)):
        raise ValueError("pilot sizes, seeds or radii are invalid")
    required = {"strategy", "N", "seed", "R_c", "failure_condition", "completed",
                "T_mission", "T_one_third", "completion_steps", "completed_targets", "steps"}
    if not required.issubset(data.columns):
        raise ValueError(f"pilot timing requires columns: {sorted(required - set(data.columns))}")
    nominal = data[data["failure_condition"] == "nominal"]
    expected_strategies = [(strategy, None) for strategy in STRATEGIES if strategy != "decentralized"]
    expected_strategies += [("decentralized", float(radius)) for radius in radii]
    rows = []
    for size in sizes:
        expected = {(seed, strategy, radius) for seed, (strategy, radius) in product(seeds, expected_strategies)}
        group = nominal[(nominal["N"] == size) & (nominal["seed"].isin(seeds))]
        actual = {}
        for row in group.itertuples(index=False):
            radius = None if pd.isna(row.R_c) else float(row.R_c)
            key = (row.seed, row.strategy, radius)
            if key in expected:
                if key in actual:
                    raise ValueError("duplicate nominal pilot trial")
                actual[key] = row
        completion_times = []
        completed_steps = []
        for row in actual.values():
            steps = json.loads(row.completion_steps)
            if (not isinstance(steps, dict) or len(steps) != row.completed_targets
                    or any(not key.isdigit() or int(key) >= 2 * size for key in steps)
                    or any(type(value) is not int or not 0 <= value <= row.steps for value in steps.values())):
                raise ValueError("invalid pilot completion step data")
            threshold = math.ceil(2 * size / 3)
            if len(steps) >= threshold:
                third_step = sorted(steps.values())[threshold - 1]
                if pd.isna(row.T_one_third) or not np.isclose(row.T_one_third, third_step * dt):
                    raise ValueError("one-third completion time disagrees with completion steps")
                completion_times.append(third_step)
            elif not pd.isna(row.T_one_third):
                raise ValueError("one-third completion time exists without enough completions")
            if row.completed:
                if pd.isna(row.T_mission) or not np.isclose(row.T_mission, row.steps * dt):
                    raise ValueError("mission time disagrees with completed step count")
                completed_steps.append(row.steps)
        missing = len(expected - set(actual))
        reached = len(completion_times)
        complete = len(completed_steps)
        failure_step = (math.floor(float(np.median(completion_times)) + 0.5)
                        if not missing and reached == len(expected) else None)
        max_steps = 3 * max(completed_steps) if not missing and complete == len(expected) else None
        status = "ready_for_review" if failure_step is not None and max_steps is not None else "incomplete_pilot"
        rows.append({"N": size, "expected_trials": len(expected), "observed_trials": len(actual),
                     "missing_trials": missing, "reached_one_third": reached, "completed_trials": complete,
                     "candidate_failure_step": failure_step, "candidate_max_steps": max_steps, "status": status})
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate provisional timing candidates from a nominal pilot")
    parser.add_argument("--input", type=Path, required=True, help="path to pilot trials.csv")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args()
    data = load_trials(args.input, allow_dirty=args.allow_dirty)
    if "T_one_third" not in data or "completion_steps" not in data:
        raise ValueError("pilot trials must include one-third timing and completion steps")
    first = json.loads(args.input.with_name("configurations.jsonl").read_text(encoding="utf-8").splitlines()[0])
    dt = first["configuration"]["movement"]["dt"]
    summary = propose_timings(data, dt)
    candidates = {
        "status": "ready_for_review" if (summary["status"] == "ready_for_review").all() else "incomplete_pilot",
        "code_version": str(data["code_version"].iloc[0]),
        "code_dirty": bool(data["code_dirty"].any()),
        "dt": dt,
        "failure_steps": {str(row.N): None if pd.isna(row.candidate_failure_step) else int(row.candidate_failure_step)
                          for row in summary.itertuples(index=False)},
        "max_steps": {str(row.N): None if pd.isna(row.candidate_max_steps) else int(row.candidate_max_steps)
                      for row in summary.itertuples(index=False)},
    }
    args.output.mkdir(parents=True, exist_ok=False)
    summary.to_csv(args.output / "pilot_summary.csv", index=False)
    (args.output / "candidate_settings.json").write_text(
        json.dumps(candidates, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote provisional pilot timing to {args.output}")


if __name__ == "__main__":
    main()
