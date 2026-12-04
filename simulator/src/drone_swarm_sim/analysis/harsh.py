"""Planned analyses of the harsher-failure experiment (see PLAN.md).

Usage:
    python -m drone_swarm_sim.analysis.harsh --input results/main-harsh/trials.csv \
        --output results/main-harsh/analysis

To redraw the figures from their saved tables, without the trials:
    python -m drone_swarm_sim.analysis.harsh --replot results/main-harsh/analysis/figures
"""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from drone_swarm_sim.analysis.inference import RankFallbackUnavailable, _compare, _holm
from drone_swarm_sim.sim.failures import failure_count

REFERENCE_RADIUS = 8.0
DECENTRALIZED = "decentralized"
STATION_LEVELS = ("unlimited", "25", "20", "15")


def _range_label(value: Any) -> str:
    return "unlimited" if pd.isna(value) else f"{float(value):g}"


def variant(row: pd.Series) -> str:
    """Strategy variant: centralized by station range, decentralized by radius."""
    if row["strategy"] == "centralized":
        return f"centralized {_range_label(row['station_range'])}"
    if row["strategy"] == "decentralized":
        return f"decentralized {float(row['R_c']):g}"
    return "non_cooperative"


def failure_level(row: pd.Series) -> str:
    if row["failure_condition"] == "multiple":
        return f"multiple {float(row['failure_fraction']):g}"
    return str(row["failure_condition"])


def load(path: Path, *, allow_dirty: bool = False) -> pd.DataFrame:
    data = pd.read_csv(path)
    if not allow_dirty and data["code_dirty"].astype(str).eq("True").any():
        raise ValueError("trials come from uncommitted code")
    if data["code_version"].nunique() != 1:
        raise ValueError("trials come from more than one code version")
    if data["configuration_hash"].duplicated().any():
        raise ValueError("duplicate trial configurations")
    data["variant"] = data.apply(variant, axis=1)
    data["level"] = data.apply(failure_level, axis=1)
    nominal = data.loc[data["level"] == "nominal", ["seed", "N", "variant", "T_mission"]]
    merged = data.merge(nominal, on=["seed", "N", "variant"], how="left",
                        suffixes=("", "_nominal"), validate="many_to_one")
    merged["C_fail"] = np.where(
        merged["completed"] & merged["T_mission_nominal"].notna(),
        (merged["T_mission"] - merged["T_mission_nominal"]) / merged["T_mission_nominal"] * 100,
        np.nan,
    )
    return merged


def _art(frame: pd.DataFrame, response: str, factors: list[str]) -> pd.DataFrame:
    """ARTool aligned-rank ANOVA with the seed as a random effect."""
    script = r"""
args <- commandArgs(trailingOnly = TRUE)
if (!requireNamespace("ARTool", quietly = TRUE)) quit(status = 3)
data <- read.csv(args[[1]], stringsAsFactors = FALSE, check.names = FALSE)
factors <- strsplit(args[[3]], ",")[[1]]
data$seed <- factor(data$seed)
for (name in factors) data[[name]] <- factor(data[[name]])
model <- ARTool::art(as.formula(paste("response ~", paste(factors, collapse = " * "), "+ (1 | seed)")),
                     data = data)
result <- as.data.frame(stats::anova(model))
utils::write.csv(data.frame(term = rownames(result), df = result[["Df"]], df_residual = result[["Df.res"]],
                            F = result[["F"]], p_value = result[["Pr(>F)"]]), args[[2]], row.names = FALSE)
"""
    data = frame[["seed", *factors, response]].dropna().rename(columns={response: "response"})
    with tempfile.TemporaryDirectory(prefix="harsh-art-") as directory:
        root = Path(directory)
        (root / "art.R").write_text(script, encoding="utf-8")
        data.to_csv(root / "input.csv", index=False)
        try:
            subprocess.run(["Rscript", "--vanilla", str(root / "art.R"), str(root / "input.csv"),
                            str(root / "output.csv"), ",".join(factors)],
                           check=True, capture_output=True, text=True)
        except FileNotFoundError as error:
            raise RankFallbackUnavailable("ARTool analysis requires Rscript") from error
        except subprocess.CalledProcessError as error:
            if error.returncode == 3:
                raise RankFallbackUnavailable("ARTool analysis requires the R package ARTool") from error
            raise RuntimeError(error.stderr.strip() or str(error)) from error
        table = pd.read_csv(root / "output.csv")
    table["partial_eta_squared"] = table["F"] * table["df"] / (table["F"] * table["df"] + table["df_residual"])
    table["observations"] = len(data)
    return table


def _paired(frame: pd.DataFrame, response: str, factor: str, pairs: list[tuple[str, str]],
            cells: list[str]) -> pd.DataFrame:
    records = []
    for cell, group in frame.groupby(cells, observed=True):
        cell_values = cell if isinstance(cell, tuple) else (cell,)
        for left, right in pairs:
            left_values = group.loc[group[factor] == left, ["seed", response]].dropna()
            right_values = group.loc[group[factor] == right, ["seed", response]].dropna()
            paired = left_values.merge(right_values, on="seed", validate="one_to_one",
                                       suffixes=("_left", "_right"))
            differences = (paired[f"{response}_left"] - paired[f"{response}_right"]).to_numpy(float)
            records.append({**dict(zip(cells, cell_values)), "left": left, "right": right,
                            "mean_left": float(paired[f"{response}_left"].mean()),
                            "mean_right": float(paired[f"{response}_right"].mean()),
                            **_compare(differences)})
    return _holm(records)


def descriptive(data: pd.DataFrame) -> pd.DataFrame:
    def ci(values: pd.Series) -> float:
        values = values.dropna()
        if len(values) < 2:
            return float("nan")
        from scipy import stats
        return float(stats.t.ppf(0.975, len(values) - 1) * values.std(ddof=1) / np.sqrt(len(values)))

    rows = []
    for (size, level, name), group in data.groupby(["N", "level", "variant"], observed=True):
        row = {"N": size, "level": level, "variant": name, "trials": len(group),
               "completed": float(group["completed"].mean()),
               "R_comp": float(group["R_comp"].mean())}
        for metric in ("T_mission", "C_fail", "M_comm_bytes", "false_detections", "false_reauctions",
                       "failures_injected"):
            row[metric] = float(group[metric].mean())
            if metric in ("T_mission", "C_fail"):
                row[f"{metric}_ci"] = ci(group[metric])
        rows.append(row)
    return pd.DataFrame(rows)


def run(data: pd.DataFrame, output: Path) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    dec = f"{DECENTRALIZED} {REFERENCE_RADIUS:g}"
    centralized = [f"centralized {level}" for level in STATION_LEVELS]
    drone_failures = data[data["failure_condition"].isin(["random", "targeted", "multiple"])]
    expected = drone_failures.apply(
        lambda row: 1 if row["failure_condition"] != "multiple"
        else failure_count(int(row["N"]), float(row["failure_fraction"])), axis=1)
    coordinator_trials = data[(data["level"] == "coordinator") & (data["strategy"] == "centralized")]
    status: dict[str, Any] = {
        "code_version": data["code_version"].iloc[0], "trials": len(data),
        "collisions": int(data["collision_count"].sum()),
        "drone_failures_injected": bool(drone_failures["failure_injected"].all()),
        "all_scheduled_drones_failed": bool((drone_failures["failures_injected"] == expected).all()),
        "coordinator_failures_injected": bool(coordinator_trials["failure_injected"].all()),
    }
    descriptive(data).to_csv(output / "descriptive.csv", index=False)

    # A: station range under nominal conditions.
    nominal = data[(data["level"] == "nominal") & data["variant"].isin([*centralized, dec])]
    _art(nominal, "T_mission", ["variant", "N"]).to_csv(output / "a_station_range_anova.csv", index=False)
    _paired(nominal, "T_mission", "variant", [(name, dec) for name in centralized], ["N"]).to_csv(
        output / "a_station_range_comparisons.csv", index=False)

    # B: number of failures with an unlimited station.
    levels = ["random", "multiple 0.2", "multiple 0.4"]
    failures = data[data["level"].isin(levels) & data["variant"].isin(["centralized unlimited", dec])]
    _art(failures, "C_fail", ["variant", "N", "level"]).to_csv(output / "b_failures_anova.csv", index=False)
    _paired(failures, "C_fail", "variant", [("centralized unlimited", dec)], ["N", "level"]).to_csv(
        output / "b_failures_comparisons.csv", index=False)

    # C: heaviest failures with a limited station.
    heavy = data[(data["level"] == "multiple 0.4") & data["variant"].isin([*centralized, dec])]
    _paired(heavy, "T_mission", "variant", [(name, dec) for name in centralized], ["N"]).to_csv(
        output / "c_heavy_failures_comparisons.csv", index=False)

    # D: coordinator loss at each station range.
    coordinator = data[data["level"].isin(["nominal", "coordinator"]) & data["variant"].isin(centralized)]
    _paired(coordinator, "T_mission", "level", [("coordinator", "nominal")], ["N", "variant"]).to_csv(
        output / "d_coordinator_comparisons.csv", index=False)

    (output / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--replot", type=Path, metavar="FIGURES_DIR",
                        help="only redraw the figures from the CSV tables saved in this directory")
    args = parser.parse_args()
    if args.replot is not None:
        replot(args.replot)
        return
    if args.input is None or args.output is None:
        parser.error("--input and --output are required unless --replot is given")
    data = load(args.input, allow_dirty=args.allow_dirty)
    status = run(data, args.output)
    figures(data, args.output / "figures")
    print(json.dumps(status, indent=2))



def figures(data: pd.DataFrame, output: Path) -> None:
    """Station-range and failure-count figures (PDF, PNG and the plotted values as CSV)."""
    from drone_swarm_sim.analysis.report_figures import mean_ci

    output.mkdir(parents=True, exist_ok=True)
    dec = f"{DECENTRALIZED} {REFERENCE_RADIUS:g}"
    sizes = sorted(data["N"].unique())

    # Mission time against station range, nominal and with 40% of the drones failing.
    rows = []
    for level in ("nominal", "multiple 0.4"):
        for size in sizes:
            subset = data[(data["N"] == size) & (data["level"] == level)]
            for name in [f"centralized {station}" for station in STATION_LEVELS] + [dec]:
                mean, half, count = mean_ci(subset.loc[subset["variant"] == name, "T_mission"])
                rows.append({"N": size, "level": level, "variant": name, "mean": mean, "ci": half, "n": count})
    station = pd.DataFrame(rows)
    station.to_csv(output / "harsh_station_range.csv", index=False)

    # Failure cost against the number of failed drones, unlimited station.
    rows = []
    levels = ("random", "multiple 0.2", "multiple 0.4")
    for size in sizes:
        subset = data[data["N"] == size]
        counts = [1] + [failure_count(int(size), fraction) for fraction in (0.2, 0.4)]
        for name in ("centralized unlimited", dec):
            for level, count in zip(levels, counts):
                mean, half, n = mean_ci(subset.loc[(subset["variant"] == name) & (subset["level"] == level),
                                                   "C_fail"])
                rows.append({"N": size, "level": level, "failed_drones": count, "variant": name,
                             "mean": mean, "ci": half, "n": n})
    failures = pd.DataFrame(rows)
    failures.to_csv(output / "harsh_failures.csv", index=False)

    plot_figures(station, failures, output)


def replot(directory: Path) -> None:
    """Redraw both figures from the CSV tables that :func:`figures` saved in ``directory``."""
    plot_figures(pd.read_csv(directory / "harsh_station_range.csv"),
                 pd.read_csv(directory / "harsh_failures.csv"), directory)


def plot_figures(station: pd.DataFrame, failures: pd.DataFrame, output: Path) -> None:
    """Draw the station-range and failure-count figures from their summary tables.

    Means are drawn as markers with 95% intervals, not joined by lines, because the station
    ranges and failure levels are discrete conditions.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from drone_swarm_sim.analysis.report_figures import COLORS, MARKERS, MUTED, _style

    _style()
    output.mkdir(parents=True, exist_ok=True)
    dec = f"{DECENTRALIZED} {REFERENCE_RADIUS:g}"
    sizes = sorted(station["N"].unique())

    def lookup(table: pd.DataFrame, **keys: Any) -> tuple[float, float]:
        row = table
        for key, value in keys.items():
            row = row[row[key] == value]
        return float(row["mean"].iloc[0]), float(row["ci"].iloc[0])

    figure, axes = plt.subplots(2, len(sizes), figsize=(8.2, 4.8), squeeze=False)
    for row_index, level in enumerate(("nominal", "multiple 0.4")):
        for column, size in enumerate(sizes):
            ax = axes[row_index][column]
            centralized = [lookup(station, N=size, level=level, variant=f"centralized {name}")
                           for name in STATION_LEVELS]
            decentralized = lookup(station, N=size, level=level, variant=dec)
            positions = np.arange(len(STATION_LEVELS))
            ax.axhspan(decentralized[0] - decentralized[1], decentralized[0] + decentralized[1],
                       color=COLORS["decentralized"], alpha=0.18, linewidth=0)
            ax.axhline(decentralized[0], color=COLORS["decentralized"], linestyle="--", linewidth=1.6,
                       label="Decentralized ($R_c=8$)")
            ax.errorbar(positions, [item[0] for item in centralized], yerr=[item[1] for item in centralized],
                        color=COLORS["centralized"], marker=MARKERS["centralized"], linestyle="none",
                        capsize=3, label="Centralized")
            ax.set_xticks(positions, ["∞", "25", "20", "15"])
            if row_index == 0:
                ax.set_title(f"$N = {size}$")
            if row_index == 1:
                ax.set_xlabel("Station range (units)")
            if column == 0:
                ax.set_ylabel(("Nominal" if level == "nominal" else "40% of drones fail")
                              + "\nmission time (s)")
    for row_index, level in enumerate(("nominal", "multiple 0.4")):
        subset = station[station["level"] == level]
        top = float((subset["mean"] + subset["ci"].fillna(0)).max())
        for ax in axes[row_index]:
            ax.set_ylim(0, top * 1.08)
        for ax in axes[row_index][1:]:
            ax.tick_params(labelleft=False)
    axes[0][0].legend(loc="lower left")
    figure.tight_layout()
    for suffix in ("pdf", "png"):
        figure.savefig(output / f"harsh_station_range.{suffix}")
    plt.close(figure)

    # One-row version for slides: nominal mission time against station range.
    nominal = station[station["level"] == "nominal"]
    top = float((nominal["mean"] + nominal["ci"].fillna(0)).max())
    figure, axes = plt.subplots(1, len(sizes), figsize=(8.2, 2.6), sharey=True, squeeze=False)
    for column, size in enumerate(sizes):
        ax = axes[0][column]
        centralized = [lookup(station, N=size, level="nominal", variant=f"centralized {name}")
                       for name in STATION_LEVELS]
        decentralized = lookup(station, N=size, level="nominal", variant=dec)
        positions = np.arange(len(STATION_LEVELS))
        ax.axhspan(decentralized[0] - decentralized[1], decentralized[0] + decentralized[1],
                   color=COLORS["decentralized"], alpha=0.18, linewidth=0)
        ax.axhline(decentralized[0], color=COLORS["decentralized"], linestyle="--", linewidth=1.6,
                   label="Decentralized ($R_c=8$), no station")
        ax.errorbar(positions, [item[0] for item in centralized], yerr=[item[1] for item in centralized],
                    color=COLORS["centralized"], marker=MARKERS["centralized"], linestyle="none",
                    capsize=3, label="Centralized")
        ax.set_xticks(positions, ["∞", "25", "20", "15"])
        ax.set_ylim(0, top * 1.08)
        ax.set_title(f"$N = {size}$")
        ax.set_xlabel("Station range (units)")
        if column == 0:
            ax.set_ylabel("Mission time (s)")
    axes[0][0].legend(loc="lower left", fontsize=7)
    figure.tight_layout()
    for suffix in ("pdf", "png"):
        figure.savefig(output / f"harsh_station_range_nominal.{suffix}")
    plt.close(figure)

    levels = ("random", "multiple 0.2", "multiple 0.4")
    figure, axes = plt.subplots(1, len(sizes), figsize=(8.2, 2.7), sharey=True, squeeze=False)
    for column, size in enumerate(sizes):
        ax = axes[0][column]
        counts = [int(failures[(failures["N"] == size) & (failures["level"] == level)]["failed_drones"].iloc[0])
                  for level in levels]
        for offset, (name, strategy) in zip((-0.08, 0.08), (("centralized unlimited", "centralized"),
                                                            (dec, "decentralized"))):
            stats_ = [lookup(failures, N=size, level=level, variant=name) for level in levels]
            ax.errorbar(np.arange(3) + offset, [item[0] for item in stats_], yerr=[item[1] for item in stats_],
                        color=COLORS[strategy], marker=MARKERS[strategy], linestyle="none", capsize=3,
                        label="Centralized (unlimited station)" if strategy == "centralized"
                        else "Decentralized ($R_c=8$)")
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_xticks(np.arange(3), ["1 drone", f"20% ({counts[1]})", f"40% ({counts[2]})"])
        ax.set_title(f"$N = {size}$")
        ax.set_xlabel("Failed drones")
        if column == 0:
            ax.set_ylabel("Failure cost (%)")
    axes[0][0].legend(loc="upper left")
    figure.tight_layout()
    for suffix in ("pdf", "png"):
        figure.savefig(output / f"harsh_failures.{suffix}")
    plt.close(figure)

if __name__ == "__main__":
    main()
