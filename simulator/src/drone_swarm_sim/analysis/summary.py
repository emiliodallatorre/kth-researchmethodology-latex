"""Descriptive and inferential analysis for paired simulator trials."""

import argparse
import json
import math
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.stats.power import TTestPower

from drone_swarm_sim.experiments.batch import (
    COMMUNICATION_RADII, REFERENCE_RADIUS, BatchConfig, STRATEGIES, configuration_hash, trial_configs,
)

KEYS = ["strategy", "N", "seed", "R_c"]
# Non-cooperative drones never reassign a failed drone's targets, so its missions cannot complete
# under drone failure; mission time and failure cost then compare only these strategies.
COMPLETABLE_UNDER_FAILURE = ("centralized", "decentralized")
DRONE_FAILURES = ("random", "targeted")


def compared_strategies(condition: str) -> tuple[str, ...]:
    """Strategies whose mission time and failure cost are compared in a failure condition."""
    return COMPLETABLE_UNDER_FAILURE if condition in DRONE_FAILURES else STRATEGIES
REQUIRED = {
    *KEYS, "failure_condition", "completed", "T_mission", "R_comp", "D_total",
    "M_comm_bytes", "workloads", "configuration_hash", "code_version", "code_dirty",
    "failure_trigger", "failure_threshold", "failure_step", "failure_time", "failure_injected",
    "completed_targets", "total_targets",
}


def load_trials(path: Path, *, allow_dirty: bool = False) -> pd.DataFrame:
    data = pd.read_csv(path)
    if not REQUIRED.issubset(data.columns):
        raise ValueError(f"missing trial columns: {sorted(REQUIRED - set(data.columns))}")
    if data.empty:
        raise ValueError("the trial file is empty")
    if (not data["completed"].isin([True, False]).all()
            or not data["code_dirty"].isin([True, False]).all()
            or not data["failure_injected"].isin([True, False]).all()):
        raise ValueError("completed, code_dirty and failure_injected must be boolean")
    if data["code_dirty"].any() and not allow_dirty:
        raise ValueError("dirty-code trials require --allow-dirty and are not reproducible from the commit")
    if data["code_version"].isna().any() or data["code_version"].nunique() != 1:
        raise ValueError("all trials must have the same recorded code version")
    if not data["strategy"].isin(STRATEGIES).all():
        raise ValueError("unknown allocation strategy")
    if not data["failure_condition"].isin(["nominal", "random", "targeted", "coordinator"]).all():
        raise ValueError("unknown failure condition")
    decentralized = data["strategy"] == "decentralized"
    if (data.loc[decentralized, "R_c"].isna().any()
            or (data.loc[decentralized, "R_c"] <= 0).any()
            or not np.isfinite(data.loc[decentralized, "R_c"].to_numpy(dtype=float)).all()
            or data.loc[~decentralized, "R_c"].notna().any()):
        raise ValueError("R_c must be positive for decentralized trials and empty for other strategies")
    if data.duplicated(KEYS + ["failure_condition"]).any():
        raise ValueError("duplicate trial identifiers")
    if data["T_mission"].loc[data["completed"]].isna().any() or (
        data["T_mission"].loc[~data["completed"]].notna().any()
    ):
        raise ValueError("mission time must be present only for completed trials")
    numeric = data[["N", "seed", "R_comp", "D_total", "M_comm_bytes"]]
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError("trial identifiers and metrics must be finite")
    if ((data["N"] < 1).any() or (data["seed"] < 0).any()
            or not data["R_comp"].between(0, 1).all()
            or (data["D_total"] < 0).any() or (data["M_comm_bytes"] < 0).any()
            or (data.loc[data["completed"], "T_mission"] <= 0).any()):
        raise ValueError("trial identifiers or metrics are outside their valid range")
    if not np.isfinite(data.loc[data["completed"], "T_mission"].to_numpy(dtype=float)).all():
        raise ValueError("completed mission times must be finite")
    if (data.loc[data["completed"], "R_comp"] != 1).any() or (
        data.loc[~data["completed"], "R_comp"] >= 1
    ).any():
        raise ValueError("completion status and completion rate disagree")
    if ((data["total_targets"] != 2 * data["N"]).any()
            or (data["completed_targets"] < 0).any()
            or (data["completed_targets"] > data["total_targets"]).any()
            or not np.allclose(data["R_comp"], data["completed_targets"] / data["total_targets"])):
        raise ValueError("completion counts and completion rate disagree")
    manifest_path = path.with_name("configurations.jsonl")
    records = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
    manifest = {}
    shared = set()
    limits: dict[int, set[int]] = {}
    failure_triggers: dict[int, set[tuple[str, int]]] = {}
    for record in records:
        spec = record["configuration"]
        digest = record["configuration_hash"]
        if digest != configuration_hash(spec) or digest in manifest:
            raise ValueError("configuration manifest has an invalid or duplicate hash")
        manifest[digest] = spec
        shared.add(json.dumps({key: spec[key] for key in ("movement", "damping_rate", "sensing",
                                                           "heartbeat_steps", "timeout_steps", "d_max")},
                              sort_keys=True))
        limits.setdefault(spec["N"], set()).add(spec["max_steps"])
        if spec["failure_trigger"] is not None:
            failure_triggers.setdefault(spec["N"], set()).add(
                (spec["failure_trigger"], spec["failure_threshold"]))
    if set(data["configuration_hash"]) != set(manifest):
        raise ValueError("trial rows and configuration manifest do not match")
    batch_path = path.with_name("batch.json")
    if batch_path.exists():
        batch = json.loads(batch_path.read_text(encoding="utf-8"))
        if (not isinstance(batch, dict) or batch.get("schema") != 2
                or not isinstance(batch.get("configuration"), dict)
                or type(batch.get("code_dirty")) is not bool
                or type(batch.get("record")) is not bool
                or batch.get("code_version") != data["code_version"].iloc[0]
                or not (data["code_dirty"] == batch["code_dirty"]).all()):
            raise ValueError("invalid batch descriptor or trial code version")
        expected = {configuration_hash(spec) for spec in trial_configs(BatchConfig.from_dict(batch["configuration"]))}
        if set(manifest) != expected:
            raise ValueError("batch is incomplete or does not match its configuration")
    if (len(shared) != 1 or any(len(values) != 1 for values in limits.values())
            or any(len(values) != 1 for values in failure_triggers.values())):
        raise ValueError("batch mixes movement, sensing, heartbeat, run-limit or failure-time settings")
    for row in data.itertuples(index=False):
        spec = manifest[row.configuration_hash]
        radius_matches = (pd.isna(row.R_c) and spec["R_c"] is None) or row.R_c == spec["R_c"]
        failure_step_matches = (
            ((pd.isna(row.failure_trigger) and spec["failure_trigger"] is None)
             or row.failure_trigger == spec["failure_trigger"])
            and ((pd.isna(row.failure_threshold) and spec["failure_threshold"] is None)
                 or row.failure_threshold == spec["failure_threshold"])
            and (pd.isna(row.failure_step) != bool(row.failure_injected))
        )
        if (row.seed != spec["seed"] or row.N != spec["N"] or row.strategy != spec["strategy"]
                or row.failure_condition != spec["failure_condition"] or not radius_matches
                or not failure_step_matches):
            raise ValueError("trial identifiers do not match their configuration")
    return data


def reference_trials(data: pd.DataFrame, radius: float = REFERENCE_RADIUS) -> pd.DataFrame:
    return data[(data["strategy"] != "decentralized") | (data["R_c"] == radius)].copy()


def add_failure_cost(data: pd.DataFrame) -> pd.DataFrame:
    nominal = data.loc[data["failure_condition"] == "nominal", KEYS + ["T_mission"]].rename(
        columns={"T_mission": "T_nominal"}
    )
    result = data.merge(nominal, on=KEYS, how="left", validate="many_to_one")
    coordinator_control = (
        (result["failure_condition"] == "coordinator")
        & (result["strategy"] != "centralized")
        & ~result["failure_injected"]
    )
    valid = (
        (result["failure_condition"] != "nominal")
        & (result["failure_injected"] | coordinator_control)
        & result["T_mission"].notna()
        & result["T_nominal"].notna()
    )
    if (result.loc[valid, "T_nominal"] <= 0).any():
        raise ValueError("nominal completion time must be positive")
    result["C_fail"] = np.nan
    nominal_complete = (
        (result["failure_condition"] == "nominal")
        & result["T_mission"].notna()
    )
    result.loc[nominal_complete, "C_fail"] = 0.0
    result.loc[valid, "C_fail"] = (
        result.loc[valid, "T_mission"] - result.loc[valid, "T_nominal"]
    ) / result.loc[valid, "T_nominal"]
    result.loc[coordinator_control & valid, "C_fail"] = 0.0
    return result


def observed_trials(data: pd.DataFrame) -> pd.DataFrame:
    """Keep actual failure exposures and the nominal coordinator control trials."""
    coordinator_control = (
        (data["failure_condition"] == "coordinator")
        & (data["strategy"] != "centralized")
        & ~data["failure_injected"]
    )
    return data[
        (data["failure_condition"] == "nominal")
        | data["failure_injected"]
        | coordinator_control
    ].copy()


def failure_injection_summary(data: pd.DataFrame) -> pd.DataFrame:
    """Audit scheduled failures that were injected, skipped, or not applicable."""
    scheduled = data[data["failure_condition"] != "nominal"].copy()
    if scheduled.empty:
        return pd.DataFrame(columns=[
            "N", "strategy", "failure_condition", "trials", "injected",
            "skipped_before_failure", "not_applicable", "median_failure_time",
        ])
    scheduled["not_applicable"] = (
        (scheduled["failure_condition"] == "coordinator")
        & (scheduled["strategy"] != "centralized")
    )
    scheduled["skipped_before_failure"] = (
        ~scheduled["failure_injected"] & ~scheduled["not_applicable"]
    )
    return scheduled.groupby(
        ["N", "strategy", "failure_condition"], as_index=False, observed=True
    ).agg(
        trials=("seed", "size"),
        injected=("failure_injected", "sum"),
        skipped_before_failure=("skipped_before_failure", "sum"),
        not_applicable=("not_applicable", "sum"),
        median_failure_time=("failure_time", "median"),
    )


def matched_complete(data: pd.DataFrame, metric: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if metric not in ("T_mission", "C_fail"):
        raise ValueError("matched filtering is only defined for mission time or failure cost")
    groups = ["N", "failure_condition", "seed"]
    compared = np.array([strategy in compared_strategies(condition)
                         for strategy, condition in zip(data["strategy"], data["failure_condition"])],
                        dtype=bool)
    valid = data[data[metric].notna().to_numpy() & compared]
    if valid.empty:
        included = pd.DataFrame(columns=groups)
    else:
        eligible = valid.groupby(groups, dropna=False)["strategy"].agg(set).reset_index()
        eligible = eligible[[values == set(compared_strategies(condition))
                             for values, condition in zip(eligible["strategy"], eligible["failure_condition"])]]
        included = eligible[groups]
    selected = valid.merge(included, on=groups, how="inner", validate="many_to_one")
    available = data[groups].drop_duplicates()
    available = available.merge(included.assign(included=True), on=groups, how="left")
    available["included"] = available["included"].fillna(False).astype(bool)
    audit = available.groupby(["N", "failure_condition"], as_index=False).agg(
        seeds_total=("seed", "size"), seeds_included=("included", "sum")
    )
    audit["seeds_excluded"] = audit["seeds_total"] - audit["seeds_included"]
    audit["metric"] = metric
    return selected, audit


def matched_ranges(data: pd.DataFrame, metric: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if metric not in ("T_mission", "C_fail"):
        raise ValueError("range matching is only defined for mission time or failure cost")
    decentralized = data[(data["strategy"] == "decentralized") & data["R_c"].isin(COMMUNICATION_RADII)]
    groups = ["N", "failure_condition", "seed"]
    valid = decentralized[decentralized[metric].notna()]
    eligible = valid.groupby(groups, dropna=False)["R_c"].agg(lambda values: set(values) == set(COMMUNICATION_RADII))
    included = eligible[eligible].reset_index()[groups]
    selected = valid.merge(included, on=groups, how="inner", validate="many_to_one")
    available = decentralized[groups].drop_duplicates()
    available = available.merge(included.assign(included=True), on=groups, how="left")
    available["included"] = available["included"].fillna(False).astype(bool)
    audit = available.groupby(["N", "failure_condition"], as_index=False).agg(
        seeds_total=("seed", "size"), seeds_included=("included", "sum")
    )
    audit["seeds_excluded"] = audit["seeds_total"] - audit["seeds_included"]
    audit["metric"] = f"range_{metric}"
    return selected, audit


def descriptive_table(data: pd.DataFrame, mission: pd.DataFrame, failure_cost: pd.DataFrame) -> pd.DataFrame:
    groups = ["strategy", "N", "failure_condition", "R_c"]
    tables = []
    for metric, frame in (("T_mission", mission), ("C_fail", failure_cost),
                          ("R_comp", data), ("D_total", mission), ("M_comm_bytes", data)):
        grouped = frame.groupby(groups, dropna=False)[metric].agg(["count", "mean", "std"]).reset_index()
        grouped.insert(len(groups), "metric", metric)
        tables.append(grouped)
    return pd.concat(tables, ignore_index=True)


def paired_power(differences: np.ndarray, effect_size: float = 0.5,
                 alpha: float = 0.05, power: float = 0.8) -> dict[str, float | int]:
    values = np.asarray(differences, dtype=float)
    if values.ndim != 1 or len(values) < 2 or not np.isfinite(values).all():
        raise ValueError("at least two finite paired differences are required")
    if not math.isfinite(effect_size) or effect_size <= 0 or not 0 < alpha < 1 or not 0 < power < 1:
        raise ValueError("effect size, alpha and power are invalid")
    standard_deviation = float(np.std(values, ddof=1))
    required = math.ceil(float(TTestPower().solve_power(effect_size=effect_size, alpha=alpha,
                                                        power=power, alternative="two-sided")))
    return {"pairs": len(values), "paired_sd": standard_deviation, "effect_size": effect_size,
            "absolute_effect": effect_size * standard_deviation, "required_pairs": required,
            "alpha": alpha, "power": power}


def power_summary(reference: pd.DataFrame, mission: pd.DataFrame, failure_cost: pd.DataFrame,
                  effect_size: float) -> pd.DataFrame:
    if not math.isfinite(effect_size) or effect_size <= 0:
        raise ValueError("effect size must be finite and positive")
    rows = []
    sources = [
        ("T_mission", mission[mission["failure_condition"] == "nominal"]),
        ("C_fail", failure_cost[failure_cost["failure_condition"].isin(["random", "targeted"])]),
        ("R_comp", reference[reference["failure_condition"].isin(["nominal", "random", "targeted"])]),
    ]
    for metric, frame in sources:
        for (size, condition), group in frame.groupby(["N", "failure_condition"], observed=True):
            for left, right in combinations(STRATEGIES, 2):
                a = group.loc[group["strategy"] == left, ["seed", metric]].dropna()
                b = group.loc[group["strategy"] == right, ["seed", metric]].dropna()
                pairs = a.merge(b, on="seed", validate="one_to_one", suffixes=("_left", "_right"))
                differences = (pairs[f"{metric}_left"] - pairs[f"{metric}_right"]).to_numpy(dtype=float)
                row: dict[str, Any] = {"metric": metric, "N": size, "failure_condition": condition,
                                       "left": left, "right": right, "pairs": len(differences),
                                       "paired_sd": None, "effect_size": effect_size, "absolute_effect": None,
                                       "required_pairs": None, "alpha": 0.05, "power": 0.8,
                                       "status": "insufficient_pairs"}
                if len(differences) >= 2:
                    summary = paired_power(differences, effect_size)
                    row.update(summary)
                    row["status"] = "ok" if summary["paired_sd"] > 0 else "zero_variance"
                    if row["status"] == "zero_variance":
                        row["absolute_effect"] = None
                        row["required_pairs"] = None
                rows.append(row)
    return pd.DataFrame(rows)


def _strategy_pivot(frame: pd.DataFrame, metric: str) -> pd.DataFrame:
    return frame.groupby(["failure_condition", "strategy"], observed=True)[metric].mean().unstack()


def write_figures(data: pd.DataFrame, mission: pd.DataFrame, scaling_data: pd.DataFrame, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    conditions = ["nominal", "random", "targeted", "coordinator"]
    for size in sorted(data["N"].unique()):
        figure, axes = plt.subplots(1, 2, figsize=(11, 4), constrained_layout=True)
        for axis, (metric, frame, label) in zip(axes, [
            ("T_mission", mission, "Mission time"), ("D_total", mission, "Total distance")
        ]):
            table = _strategy_pivot(frame[frame["N"] == size], metric).reindex(conditions)
            for index, strategy in enumerate(STRATEGIES):
                values = table[strategy].to_numpy() if strategy in table else np.full(len(conditions), np.nan)
                axis.bar(np.arange(len(conditions)) + (index - 1) * 0.24, values, width=0.24, label=strategy)
            axis.set_xticks(np.arange(len(conditions)), conditions, rotation=20)
            unit = "simulation time units" if metric == "T_mission" else "simulation distance units"
            axis.set_ylabel(f"{label} ({unit})")
            axis.set_title(f"{label}, N={size}")
        axes[0].legend()
        figure.savefig(output / f"efficiency_n{size}.png", dpi=150)
        plt.close(figure)
        completion = _strategy_pivot(data[data["N"] == size], "R_comp").reindex(conditions)
        figure, axis = plt.subplots(figsize=(7, 4), constrained_layout=True)
        for index, strategy in enumerate(STRATEGIES):
            values = completion[strategy].to_numpy() if strategy in completion else np.full(len(conditions), np.nan)
            axis.bar(np.arange(len(conditions)) + (index - 1) * 0.24, values, width=0.24, label=strategy)
        axis.set_xticks(np.arange(len(conditions)), conditions, rotation=20)
        axis.set_ylabel("Mean completion rate")
        axis.set_ylim(0, 1)
        axis.set_title(f"Completion rate, N={size}")
        axis.legend()
        figure.savefig(output / f"completion_n{size}.png", dpi=150)
        plt.close(figure)
    figure, axis = plt.subplots(figsize=(7, 4), constrained_layout=True)
    nominal_scaling = scaling_data[scaling_data["failure_condition"] == "nominal"]
    for (strategy, radius), group in nominal_scaling.groupby(["strategy", "R_c"], dropna=False):
        if strategy == "non_cooperative":
            continue
        points = group.groupby("N")["M_comm_bytes"].mean().sort_index()
        label = strategy if pd.isna(radius) else f"{strategy}, R_c={radius:g}"
        axis.plot(points.index, points.values, marker="o", label=label)
    axis.set_xlabel("Swarm size")
    axis.set_ylabel("Mean transmitted bytes per trial")
    axis.set_title("Communication scaling under nominal conditions")
    if axis.lines:
        axis.legend()
    figure.savefig(output / "communication_scaling.png", dpi=150)
    plt.close(figure)
    workloads = {strategy: [] for strategy in STRATEGIES}
    for row in data.itertuples(index=False):
        counts = json.loads(row.workloads)
        workloads[row.strategy].extend(counts.values())
    available = [(name, workloads[name]) for name in STRATEGIES if workloads[name]]
    if available:
        figure, axis = plt.subplots(figsize=(7, 4), constrained_layout=True)
        axis.boxplot([values for _, values in available], tick_labels=[name for name, _ in available])
        axis.set_ylabel("Completed tasks per surviving drone")
        axis.set_title("Workload distribution")
        figure.savefig(output / "workload.png", dpi=150)
        plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze paired simulator results")
    parser.add_argument("--input", type=Path, required=True, help="path to trials.csv")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--inferential", action="store_true",
                        help="also fit factorial models where the data support them")
    parser.add_argument("--power-check", action="store_true", help="estimate paired seed requirements")
    parser.add_argument("--effect-size", type=float, default=0.5,
                        help="standardized paired effect for the power check (provisional default: 0.5)")
    args = parser.parse_args()
    if args.power_check and (not math.isfinite(args.effect_size) or args.effect_size <= 0):
        parser.error("--effect-size must be finite and positive")
    data = add_failure_cost(load_trials(args.input, allow_dirty=args.allow_dirty))
    injection_audit = failure_injection_summary(data)
    analysis_data = observed_trials(data)
    reference = reference_trials(analysis_data)
    mission, mission_audit = matched_complete(reference, "T_mission")
    failure_cost, failure_audit = matched_complete(
        reference[reference["failure_condition"].isin(["random", "targeted", "coordinator"])], "C_fail"
    )
    range_mission, range_mission_audit = matched_ranges(analysis_data, "T_mission")
    range_cost, range_cost_audit = matched_ranges(analysis_data, "C_fail")
    models = {}
    model_status = {}
    if args.inferential:
        from drone_swarm_sim.analysis.inference import (
            InsufficientDesign, RankFallbackUnavailable, aligned_rank_model, factorial_model,
        )

        model_inputs = [
            ("rq1_mission", mission[mission["failure_condition"] == "nominal"],
             "T_mission", False, False, None),
            ("rq1_distance", mission[mission["failure_condition"] == "nominal"],
             "D_total", False, False, None),
            ("rq1_completion", reference[reference["failure_condition"] == "nominal"],
             "R_comp", False, False, None),
            ("rq2_failure_cost", failure_cost[failure_cost["failure_condition"].isin(["random", "targeted"])],
             "C_fail", True, False, None),
            ("rq2_completion", reference[reference["failure_condition"].isin(["random", "targeted"])],
             "R_comp", True, False, None),
            ("range_mission", range_mission[range_mission["failure_condition"] == "nominal"],
             "T_mission", False, True, None),
            ("range_completion", analysis_data[(analysis_data["strategy"] == "decentralized")
                                                & analysis_data["R_c"].isin(COMMUNICATION_RADII)
                                                & (analysis_data["failure_condition"] == "nominal")],
             "R_comp", False, True, None),
            ("range_bytes", analysis_data[(analysis_data["strategy"] == "decentralized")
                                           & analysis_data["R_c"].isin(COMMUNICATION_RADII)
                                           & (analysis_data["failure_condition"] == "nominal")],
             "M_comm_bytes", False, True, None),
            ("range_failure_cost", range_cost[range_cost["failure_condition"].isin(["random", "targeted"])],
             "C_fail", True, True, None),
            ("range_failure_completion", analysis_data[(analysis_data["strategy"] == "decentralized")
                                                        & analysis_data["R_c"].isin(COMMUNICATION_RADII)
                                                        & analysis_data["failure_condition"].isin(["random", "targeted"])],
             "R_comp", True, True, None),
            ("range_failure_bytes", analysis_data[(analysis_data["strategy"] == "decentralized")
                                                   & analysis_data["R_c"].isin(COMMUNICATION_RADII)
                                                   & analysis_data["failure_condition"].isin(["random", "targeted"])],
             "M_comm_bytes", True, True, None),
        ]
        sensitivity_conditions = {"nominal", "targeted"}
        if (analysis_data["N"].nunique() == 1
                and sensitivity_conditions.issubset(set(analysis_data["failure_condition"]))):
            sensitivity_reference = reference[
                reference["failure_condition"].isin(sensitivity_conditions)
            ]
            sensitivity_mission = mission[
                mission["failure_condition"].isin(sensitivity_conditions)
            ]
            sensitivity_cost, _ = matched_complete(
                sensitivity_reference, "C_fail"
            )
            sensitivity_range = analysis_data[
                (analysis_data["strategy"] == "decentralized")
                & analysis_data["R_c"].isin(COMMUNICATION_RADII)
                & analysis_data["failure_condition"].isin(sensitivity_conditions)
            ]
            sensitivity_range_mission, _ = matched_ranges(
                sensitivity_range, "T_mission"
            )
            sensitivity_range_cost, _ = matched_ranges(
                sensitivity_range, "C_fail"
            )
            condition_levels = ("nominal", "targeted")
            model_inputs.extend([
                ("sensitivity_mission", sensitivity_mission, "T_mission", True, False,
                 condition_levels),
                ("sensitivity_failure_cost", sensitivity_cost, "C_fail", True, False,
                 condition_levels),
                ("sensitivity_distance", sensitivity_mission, "D_total", True, False,
                 condition_levels),
                ("sensitivity_completion", sensitivity_reference, "R_comp", True, False,
                 condition_levels),
                ("sensitivity_range_mission", sensitivity_range_mission, "T_mission", True, True,
                 condition_levels),
                ("sensitivity_range_failure_cost", sensitivity_range_cost, "C_fail", True, True,
                 condition_levels),
                ("sensitivity_range_completion", sensitivity_range, "R_comp", True, True,
                 condition_levels),
                ("sensitivity_range_bytes", sensitivity_range, "M_comm_bytes", True, True,
                 condition_levels),
            ])
        for name, frame, metric, failure_model, range_model, condition_levels in model_inputs:
            conditions = condition_levels or (DRONE_FAILURES if failure_model else ("nominal",))
            strategies = STRATEGIES
            if (not range_model and metric in ("T_mission", "C_fail", "D_total")
                    and set(conditions) & set(DRONE_FAILURES)):
                strategies = COMPLETABLE_UNDER_FAILURE
                frame = frame[frame["strategy"].isin(strategies)]
            if frame[metric].notna().sum() == 0:
                model_status[name] = {"status": "insufficient_design",
                                      "reason": f"no matched observations of {metric}"}
                continue
            if frame[metric].nunique(dropna=True) <= 1:
                model_status[name] = {"status": "no_variance",
                                      "reason": f"{metric} takes at most one value in this design"}
                continue
            try:
                model = factorial_model(
                    frame, metric, failure=failure_model, range_model=range_model,
                    failure_conditions=condition_levels, strategies=strategies,
                )
            except InsufficientDesign as error:
                model_status[name] = {"status": "insufficient_design", "reason": str(error)}
            else:
                if model.diagnostics["rank_fallback_required"]:
                    try:
                        model = aligned_rank_model(
                            frame, metric, failure=failure_model, range_model=range_model,
                            failure_conditions=condition_levels, strategies=strategies,
                        )
                    except RuntimeError as error:
                        # The parametric model's assumptions failed, so it is not reported either.
                        status = ("rank_fallback_unavailable" if isinstance(error, RankFallbackUnavailable)
                                  else "rank_fallback_failed")
                        model_status[name] = {"status": status, "reason": str(error), **model.diagnostics}
                        continue
                models[name] = (model, failure_model)
                model_status[name] = {
                    "status": ("aligned_rank_transform" if model.diagnostics.get("aligned_rank_fallback_used")
                               else "ok"),
                    **model.diagnostics,
                }
    args.output.mkdir(parents=True, exist_ok=False)
    data.to_csv(args.output / "paired_trials.csv", index=False)
    injection_audit.to_csv(args.output / "failure_injection_audit.csv", index=False)
    descriptive_table(reference, mission, failure_cost).to_csv(args.output / "descriptive.csv", index=False)
    pd.concat([mission_audit, failure_audit, range_mission_audit, range_cost_audit]).to_csv(
        args.output / "matched_seed_exclusions.csv", index=False
    )
    write_figures(reference, mission, analysis_data, args.output / "figures")
    if args.inferential:
        from drone_swarm_sim.analysis.inference import coordinator_comparisons, paired_comparisons, residual_figure

        model_dir = args.output / "models"
        model_dir.mkdir()
        (model_dir / "status.json").write_text(json.dumps(model_status, indent=2, sort_keys=True,
                                                          allow_nan=False) + "\n", encoding="utf-8")
        for name, (model, failure_model) in models.items():
            model.table.to_csv(model_dir / f"{name}_anova.csv", index_label="term")
            residual_figure(model, model_dir / f"{name}_residuals.png")
            posthoc = paired_comparisons(model, failure=failure_model)
            if not posthoc.empty:
                posthoc.to_csv(model_dir / f"{name}_comparisons.csv", index=False)
        coordinator_comparisons(mission, "T_mission").to_csv(
            model_dir / "coordinator_mission_comparisons.csv", index=False
        )
        coordinator_comparisons(reference, "R_comp").to_csv(
            model_dir / "coordinator_completion_comparisons.csv", index=False
        )
    if args.power_check:
        power_summary(reference, mission, failure_cost, args.effect_size).to_csv(
            args.output / "power_check.csv", index=False
        )
    print(f"Wrote analysis to {args.output}")


if __name__ == "__main__":
    main()
