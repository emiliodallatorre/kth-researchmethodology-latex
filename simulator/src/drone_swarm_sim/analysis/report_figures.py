"""Report figures with 95% confidence intervals, built from the main and sensitivity batches.

Usage, from ``simulator/``::

    uv run python -m drone_swarm_sim.analysis.report_figures \\
        --main results/main/trials.csv --sensitivity results/sensitivity --output results/report-figures

Each figure is written as PDF (for LaTeX) and PNG. Intervals are 95% t intervals of the mean
over seeds. Swarm size is discrete, so means are drawn as markers with error bars and are not
joined by lines. Mission time, distance and failure cost use only completed missions; the
matched-seed analysis in ``analysis/`` is the reference for inference.
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from drone_swarm_sim.analysis.summary import add_failure_cost, load_trials

# Reference categorical palette, first three slots (validated as a set, all pairs, light mode).
# Two slots are below 3:1 contrast on white, so every series also has a marker and a label.
COLORS = {"non_cooperative": "#257de0", "centralized": "#f47230", "decentralized": "#00b894"}
MARKERS = {"non_cooperative": "s", "centralized": "o", "decentralized": "D"}
LABELS = {"non_cooperative": "Non-cooperative", "centralized": "Centralized",
          "decentralized": "Decentralized ($R_c=8$)"}
# Ordinal communication radii: one hue, light to dark.
RADIUS_COLORS = {2.0: "#7fdcc5", 4.0: "#00b894", 8.0: "#00745d"}
RADIUS_MARKERS = {2.0: "v", 4.0: "^", 8.0: "D"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
REFERENCE_RADIUS = 8.0


def _style() -> None:
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.edgecolor": MUTED,
        "axes.labelcolor": TEXT, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TEXT,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
        "lines.linewidth": 2, "lines.markersize": 6, "legend.frameon": False,
        "savefig.bbox": "tight", "savefig.dpi": 200, "pdf.fonttype": 42,
    })


def mean_ci(values: pd.Series) -> tuple[float, float, int]:
    """Mean and 95% t-interval half-width over seeds."""
    values = values.dropna().astype(float)
    count = len(values)
    if count == 0:
        return np.nan, np.nan, 0
    if count == 1:
        return float(values.mean()), np.nan, 1
    half = stats.t.ppf(0.975, count - 1) * values.std(ddof=1) / np.sqrt(count)
    return float(values.mean()), float(half), count


def _variant(data: pd.DataFrame, strategy: str, radius: float = REFERENCE_RADIUS) -> pd.DataFrame:
    if strategy == "decentralized":
        return data[(data["strategy"] == strategy) & (data["R_c"] == radius)]
    return data[data["strategy"] == strategy]


def summarize(data: pd.DataFrame, metric: str, by: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in data.groupby(by, dropna=False):
        mean, half, count = mean_ci(group[metric])
        rows.append({**dict(zip(by, key if isinstance(key, tuple) else (key,))),
                     "mean": mean, "ci": half, "n": count})
    return pd.DataFrame(rows)


def _plot_by_size(axis, data: pd.DataFrame, metric: str, strategies: tuple[str, ...],
                  scale: float = 1.0, label_ends: bool = False) -> pd.DataFrame:
    sizes = sorted(data["N"].unique())
    offsets = np.linspace(-0.06, 0.06, len(strategies))
    table = []
    for offset, strategy in zip(offsets, strategies):
        summary = summarize(_variant(data, strategy), metric, ["N"]).set_index("N").reindex(sizes)
        x = np.log2(sizes) + offset
        axis.errorbar(x, summary["mean"] * scale, yerr=summary["ci"] * scale, color=COLORS[strategy],
                      marker=MARKERS[strategy], linestyle="none", capsize=3, elinewidth=1.2,
                      label=LABELS[strategy])
        if label_ends:
            axis.annotate(LABELS[strategy].split(" (")[0], (x[-1], summary["mean"].iloc[-1] * scale),
                          xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=TEXT)
        table.append(summary.assign(strategy=strategy).reset_index())
    axis.set_xticks(np.log2(sizes), [str(size) for size in sizes])
    axis.set_xlabel("Swarm size $N$ (drones)")
    return pd.concat(table)


def figure_rq1(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    nominal = data[(data["failure_condition"] == "nominal") & data["completed"]]
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), constrained_layout=True)
    strategies = ("non_cooperative", "centralized", "decentralized")
    time = _plot_by_size(axes[0], nominal, "T_mission", strategies, label_ends=True)
    axes[0].set(title="Mission time, nominal", ylabel="Mission time (s)", ylim=(0, None))
    # Centralized and decentralized lines nearly coincide, so only non-cooperative keeps its end
    # label; the legend identifies the others.
    for text in axes[0].texts[1:]:
        text.remove()
    distance = _plot_by_size(axes[1], nominal, "D_total", strategies, label_ends=False)
    axes[1].set(title="Total distance flown, nominal", ylabel="Distance (simulation units)", ylim=(0, None))
    axes[1].legend(loc="upper left")
    _save(figure, output / "rq1_efficiency")
    return pd.concat([time.assign(metric="T_mission"), distance.assign(metric="D_total")])


def figure_rq2_failure_cost(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    costs = data[data["C_fail"].notna()].copy()
    costs["C_fail_percent"] = costs["C_fail"] * 100
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True, constrained_layout=True)
    tables = []
    for axis, condition in zip(axes, ("random", "targeted")):
        subset = costs[costs["failure_condition"] == condition]
        table = _plot_by_size(axis, subset, "C_fail_percent", ("centralized", "decentralized"))
        axis.axhline(0, color=MUTED, linewidth=1)
        axis.set(title=f"{condition.capitalize()} drone failure")
        tables.append(table.assign(failure_condition=condition))
    axes[0].set_ylabel("Failure cost (% longer than nominal)")
    axes[0].legend(loc="upper right")
    _save(figure, output / "rq2_failure_cost")
    return pd.concat(tables)


def figure_rq2_completion(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    failures = data[data["failure_condition"].isin(["random", "targeted"])].copy()
    failures["R_comp_percent"] = failures["R_comp"] * 100
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True, constrained_layout=True)
    tables = []
    for axis, condition in zip(axes, ("random", "targeted")):
        subset = failures[failures["failure_condition"] == condition]
        table = _plot_by_size(axis, subset, "R_comp_percent",
                              ("non_cooperative", "centralized", "decentralized"))
        axis.set(title=f"{condition.capitalize()} drone failure", ylim=(80, 101))
        tables.append(table.assign(failure_condition=condition))
    axes[0].set_ylabel("Targets localized (%)")
    axes[0].legend(loc="lower right")
    _save(figure, output / "rq2_completion")
    return pd.concat(tables)


def figure_rq2_coordinator(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    sizes = sorted(data["N"].unique())
    figure, axis = plt.subplots(figsize=(4.2, 2.9), constrained_layout=True)
    rows = []
    width = 0.18
    variants = [("centralized", "nominal", "Centralized, nominal"),
                ("centralized", "coordinator", "Centralized, station lost"),
                ("decentralized", "coordinator", "Decentralized ($R_c=8$), no station")]
    for index, (strategy, condition, label) in enumerate(variants):
        subset = _variant(data[(data["failure_condition"] == condition) & data["completed"]], strategy)
        summary = summarize(subset, "T_mission", ["N"]).set_index("N").reindex(sizes)
        x = np.arange(len(sizes)) + (index - 1) * (width + 0.04)
        hatch = "////" if condition == "coordinator" and strategy == "centralized" else None
        axis.bar(x, summary["mean"], width, yerr=summary["ci"], capsize=3, color=COLORS[strategy],
                 alpha=0.45 if condition == "nominal" else 1.0, hatch=hatch, edgecolor="white",
                 linewidth=0, label=label, error_kw={"elinewidth": 1.2, "ecolor": TEXT})
        rows.append(summary.assign(strategy=strategy, failure_condition=condition).reset_index())
    axis.set_xticks(np.arange(len(sizes)), [str(size) for size in sizes])
    axis.set(xlabel="Swarm size $N$ (drones)", ylabel="Mission time (s)", title="Coordinator loss",
             ylim=(0, 30))
    axis.legend(loc="upper left", fontsize=7)
    _save(figure, output / "rq2_coordinator")
    return pd.concat(rows)


def figure_communication(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    nominal = data[data["failure_condition"] == "nominal"].copy()
    sizes = sorted(nominal["N"].unique())
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True, constrained_layout=True)
    rows = []
    for axis, (column, title) in zip(axes, (("M_comm_bytes", "Point-to-point messages"),
                                            ("M_comm_transmission_bytes", "Broadcast transmissions"))):
        nominal[f"{column}_mb"] = nominal[column] / 1e6
        series = [("centralized", None)] + [("decentralized", radius) for radius in (2.0, 4.0, 8.0)]
        for offset, (strategy, radius) in zip(np.linspace(-0.09, 0.09, len(series)), series):
            subset = (nominal[nominal["strategy"] == strategy] if radius is None
                      else nominal[(nominal["strategy"] == strategy) & (nominal["R_c"] == radius)])
            summary = summarize(subset, f"{column}_mb", ["N"]).set_index("N").reindex(sizes)
            color = COLORS[strategy] if radius is None else RADIUS_COLORS[radius]
            marker = MARKERS[strategy] if radius is None else RADIUS_MARKERS[radius]
            label = "Centralized" if radius is None else f"Decentralized, $R_c={radius:g}$"
            axis.errorbar(np.log2(sizes) + offset, summary["mean"], yerr=summary["ci"], color=color,
                          marker=marker, linestyle="none", capsize=3, elinewidth=1.2, label=label)
            rows.append(summary.assign(strategy=strategy, R_c=radius, measure=column).reset_index())
        axis.set_yscale("log")
        axis.set_xticks(np.log2(sizes), [str(size) for size in sizes])
        axis.set(title=title, xlabel="Swarm size $N$ (drones)")
    axes[0].set_ylabel("Data per mission (MB, log scale)")
    axes[1].legend(loc="lower right", fontsize=7)
    _save(figure, output / "communication")
    return pd.concat(rows)


def figure_range(data: pd.DataFrame, output: Path) -> pd.DataFrame:
    nominal = data[(data["failure_condition"] == "nominal") & (data["strategy"] == "decentralized")
                   & data["completed"]]
    sizes = sorted(nominal["N"].unique())
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), constrained_layout=True)
    rows = []
    for axis, (column, title, ylabel) in zip(axes, (
        ("T_mission", "Decentralized mission time", "Mission time (s)"),
        ("false_reauctions", "Live drones declared failed", "False re-auctions per mission"),
    )):
        for offset, radius in zip((-0.06, 0, 0.06), (2.0, 4.0, 8.0)):
            summary = summarize(nominal[nominal["R_c"] == radius], column, ["N"]).set_index("N").reindex(sizes)
            axis.errorbar(np.log2(sizes) + offset, summary["mean"], yerr=summary["ci"],
                          color=RADIUS_COLORS[radius], marker=RADIUS_MARKERS[radius], linestyle="none",
                          capsize=3, elinewidth=1.2, label=f"$R_c={radius:g}$")
            rows.append(summary.assign(R_c=radius, metric=column).reset_index())
        axis.set_xticks(np.log2(sizes), [str(size) for size in sizes])
        axis.set(title=title, xlabel="Swarm size $N$ (drones)", ylabel=ylabel)
    axes[0].legend(loc="upper left")
    _save(figure, output / "communication_range")
    return pd.concat(rows)


def sensitivity_table(directory: Path) -> pd.DataFrame:
    """Mission time and failure cost per sensitivity variant (N=10, reference strategies)."""
    index = json.loads((directory / "configs" / "index.json").read_text(encoding="utf-8"))
    entries = index["configurations"] if isinstance(index, dict) and "configurations" in index else index
    rows = []
    for entry in entries:
        name = Path(entry["file"]).stem
        trials = directory / name / "trials.csv"
        if not trials.is_file():
            continue
        data = add_failure_cost(load_trials(trials))
        for strategy in ("non_cooperative", "centralized", "decentralized"):
            subset = _variant(data, strategy)
            nominal = subset[(subset["failure_condition"] == "nominal") & subset["completed"]]
            targeted = subset[subset["failure_condition"] == "targeted"]
            time, time_ci, _ = mean_ci(nominal["T_mission"])
            cost, cost_ci, _ = mean_ci(targeted["C_fail"] * 100)
            completion, _, _ = mean_ci(targeted["R_comp"] * 100)
            rows.append({"variant": name, "parameter": entry.get("parameter") or "baseline",
                         "value": entry.get("value"), "strategy": strategy,
                         "T_mission": time, "T_mission_ci": time_ci,
                         "C_fail_percent": cost, "C_fail_percent_ci": cost_ci,
                         "targeted_completion_percent": completion})
    return pd.DataFrame(rows)


def figure_sensitivity(table: pd.DataFrame, output: Path) -> None:
    order = [variant for variant in table["variant"].unique()]
    order = ["baseline"] + sorted(variant for variant in order if variant != "baseline")
    labels = []
    for variant in order:
        row = table[table["variant"] == variant].iloc[0]
        labels.append("Baseline" if variant == "baseline"
                      else f"{row['parameter'].replace('_', ' ')} = {row['value']:g}")
    figure, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), sharey=True, constrained_layout=True)
    y = np.arange(len(order))
    for axis, (column, title) in zip(axes, (("T_mission", "Nominal mission time (s)"),
                                            ("C_fail_percent", "Targeted failure cost (%)"))):
        strategies = (("non_cooperative", "centralized", "decentralized") if column == "T_mission"
                      else ("centralized", "decentralized"))
        for offset, strategy in zip(np.linspace(-0.2, 0.2, len(strategies)), strategies):
            subset = table[table["strategy"] == strategy].set_index("variant").reindex(order)
            axis.errorbar(subset[column], y + offset, xerr=subset[f"{column}_ci"], fmt=MARKERS[strategy],
                          color=COLORS[strategy], capsize=2, elinewidth=1, label=LABELS[strategy])
        if column == "C_fail_percent":
            axis.axvline(0, color=MUTED, linewidth=1)
        axis.set(title=title)
        axis.grid(axis="x", color=GRID)
        axis.grid(axis="y", visible=False)
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    handles, names = axes[0].get_legend_handles_labels()
    figure.legend(handles, names, loc="outside lower center", ncol=3, fontsize=8)
    _save(figure, output / "sensitivity")


def _save(figure, stem: Path) -> None:
    figure.savefig(stem.with_suffix(".pdf"))
    figure.savefig(stem.with_suffix(".png"))
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build report figures with 95% confidence intervals")
    parser.add_argument("--main", type=Path, required=True, help="main batch trials.csv")
    parser.add_argument("--sensitivity", type=Path, help="directory with the sensitivity batches")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    _style()
    data = add_failure_cost(load_trials(args.main))
    args.output.mkdir(parents=True, exist_ok=False)
    tables = {
        "rq1_efficiency": figure_rq1(data, args.output),
        "rq2_failure_cost": figure_rq2_failure_cost(data, args.output),
        "rq2_completion": figure_rq2_completion(data, args.output),
        "rq2_coordinator": figure_rq2_coordinator(data, args.output),
        "communication": figure_communication(data, args.output),
        "communication_range": figure_range(data, args.output),
    }
    if args.sensitivity is not None:
        sensitivity = sensitivity_table(args.sensitivity)
        tables["sensitivity"] = sensitivity
        figure_sensitivity(sensitivity, args.output)
    for name, table in tables.items():
        table.to_csv(args.output / f"{name}.csv", index=False)
    print(f"Wrote report figures and their data tables to {args.output}")


if __name__ == "__main__":
    main()
