"""Factorial models and paired comparisons for validated reference trials."""

import math
import subprocess
import tempfile
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.graphics.gofplots import qqplot
from statsmodels.stats.anova import anova_lm
from statsmodels.stats.multitest import multipletests

from drone_swarm_sim.experiments.batch import COMMUNICATION_RADII, STRATEGIES


class RankFallbackUnavailable(RuntimeError):
    """Raised when Rscript or the ARTool package is not installed."""


class InsufficientDesign(ValueError):
    """The available trials cannot identify the requested factorial model."""


@dataclass
class FactorialResult:
    table: pd.DataFrame
    diagnostics: dict[str, Any]
    fitted: np.ndarray
    residuals: np.ndarray
    observations: pd.DataFrame
    interactions_significant: bool


def _fit(frame: pd.DataFrame, metric: str, failure: bool, log_transform: bool,
         range_model: bool, failure_conditions: tuple[str, ...] | None,
         strategies: tuple[str, ...] = STRATEGIES) -> FactorialResult:
    factor = "R_c" if range_model else "strategy"
    if "N" not in frame or frame["N"].nunique() == 0:
        raise InsufficientDesign("at least one swarm size is required")
    include_size = frame["N"].nunique() > 1
    factors = [factor] + (["N"] if include_size else [])
    if failure:
        factors.append("failure_condition")
    columns = factors + ["seed", metric]
    data = frame[columns].dropna().copy()
    levels = COMMUNICATION_RADII if range_model else strategies
    expected = set(levels)
    if set(data[factor]) != expected or data["seed"].nunique() < 2:
        raise InsufficientDesign(
            "all comparison levels and at least two seeds are required"
        )
    if failure:
        expected_conditions = set(failure_conditions or ("random", "targeted"))
        if set(data["failure_condition"]) != expected_conditions:
            raise InsufficientDesign(f"failure conditions {sorted(expected_conditions)} are required")
    values = data[metric].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{metric} contains non-finite values")
    if log_transform and (values <= 0).any():
        raise ValueError(f"{metric} cannot be log-transformed because it contains non-positive values")
    data["response"] = np.log(values) if log_transform else values
    terms = f"C({factor})"
    if include_size:
        terms += " * C(N)"
    if failure:
        terms += " * C(failure_condition)"
    specification = ols(f"response ~ {terms} + C(seed)", data=data)
    if (len(data) <= specification.exog.shape[1]
            or np.linalg.matrix_rank(specification.exog) < specification.exog.shape[1]):
        raise InsufficientDesign("the factorial design is rank deficient or has no residual degrees of freedom")
    model = specification.fit()
    residuals = np.asarray(model.resid, dtype=float)
    if len(residuals) < 3:
        raise InsufficientDesign("at least three residuals are required for normality diagnostics")
    test_residuals = (residuals if len(residuals) <= 5000
                      else np.random.default_rng(0).choice(residuals, 5000, replace=False))
    shapiro = float(stats.shapiro(test_residuals).pvalue)
    data["residual"] = residuals
    groups = [group["residual"].to_numpy() for _, group in data.groupby(factors, observed=True)]
    if len(groups) < 2 or any(len(group) < 2 for group in groups):
        raise InsufficientDesign("each observed factorial cell needs at least two residuals")
    levene = float(stats.levene(*groups, center="median").pvalue)
    if not math.isfinite(shapiro) or not math.isfinite(levene):
        raise InsufficientDesign("residual diagnostic tests returned non-finite results")
    table = anova_lm(model, typ=2)
    residual_ss = float(table.loc["Residual", "sum_sq"])
    table["partial_eta_squared"] = table["sum_sq"] / (table["sum_sq"] + residual_ss)
    table.loc["Residual", "partial_eta_squared"] = np.nan
    interaction_terms = [term for term in table.index if f"C({factor})" in term and ":" in term]
    interaction_significant = any(float(table.loc[term, "PR(>F)"]) < 0.05 for term in interaction_terms)
    diagnostics = {
        "metric": metric, "model": "failure" if failure else "nominal",
        "comparison_factor": factor,
        "comparison_levels": list(levels),
        "size_factor_included": include_size,
        "observations": len(data), "seeds": int(data["seed"].nunique()),
        "transformation": "log" if log_transform else "none",
        "shapiro_p": shapiro, "shapiro_sample_size": len(test_residuals),
        "levene_p": levene, "assumptions_pass": shapiro >= 0.05 and levene >= 0.05,
        "significant_comparison_interaction": interaction_significant,
        "anova_type": 2,
    }
    return FactorialResult(table, diagnostics, np.asarray(model.fittedvalues), residuals, data,
                           interaction_significant)


def factorial_model(frame: pd.DataFrame, metric: str, *, failure: bool = False,
                    strategies: tuple[str, ...] = STRATEGIES,
                    range_model: bool = False,
                    failure_conditions: tuple[str, ...] | None = None) -> FactorialResult:
    """Fit Type II ANOVA, retrying time/distance on a log scale when needed."""
    result = _fit(frame, metric, failure, False, range_model, failure_conditions, strategies)
    if not result.diagnostics["assumptions_pass"] and metric in ("T_mission", "D_total"):
        if (result.observations[metric] > 0).all():
            raw_diagnostics = result.diagnostics
            result = _fit(frame, metric, failure, True, range_model, failure_conditions, strategies)
            result.diagnostics["raw_shapiro_p"] = raw_diagnostics["shapiro_p"]
            result.diagnostics["raw_levene_p"] = raw_diagnostics["levene_p"]
    result.diagnostics["rank_fallback_required"] = not result.diagnostics["assumptions_pass"]
    return result


def aligned_rank_model(frame: pd.DataFrame, metric: str, *, failure: bool = False,
                       strategies: tuple[str, ...] = STRATEGIES,
                       range_model: bool = False,
                       failure_conditions: tuple[str, ...] | None = None) -> FactorialResult:
    """Fit the planned ARTool mixed-effects ANOVA when parametric assumptions fail."""
    baseline = _fit(frame, metric, failure, False, range_model, failure_conditions, strategies)
    factor = baseline.diagnostics["comparison_factor"]
    include_size = baseline.diagnostics["size_factor_included"]
    include_failure = failure
    r_source = r"""
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 5) stop("expected input, output, factor, size flag, and failure flag")
if (!requireNamespace("ARTool", quietly = TRUE)) quit(status = 3)
data <- read.csv(args[[1]], stringsAsFactors = FALSE, check.names = FALSE)
factor_name <- args[[3]]
include_size <- identical(args[[4]], "true")
include_failure <- identical(args[[5]], "true")
data$seed <- factor(data$seed)
data[[factor_name]] <- factor(data[[factor_name]])
fixed_terms <- factor_name
if (include_size) {
  data$N <- factor(data$N)
  fixed_terms <- paste(fixed_terms, "N", sep = " * ")
}
if (include_failure) {
  data$failure_condition <- factor(data$failure_condition)
  fixed_terms <- paste(fixed_terms, "failure_condition", sep = " * ")
}
model_formula <- as.formula(paste("response ~", fixed_terms, "+ (1 | seed)"))
model <- ARTool::art(model_formula, data = data)
result <- as.data.frame(stats::anova(model))
result$term <- rownames(result)
output <- data.frame(
  term = result$term,
  df = result[["Df"]],
  df_residual = result[["Df.res"]],
  F = result[["F"]],
  p_value = result[["Pr(>F)"]]
)
utils::write.csv(output, args[[2]], row.names = FALSE)
"""
    with tempfile.TemporaryDirectory(prefix="drone-swarm-art-") as directory:
        root = Path(directory)
        input_path = root / "observations.csv"
        output_path = root / "anova.csv"
        observations = baseline.observations.copy()
        observations["response"] = observations["response"].astype(float)
        columns = ["seed", factor] + (["N"] if include_size else [])
        if include_failure:
            columns.append("failure_condition")
        columns.append("response")
        observations[columns].to_csv(input_path, index=False)
        script_path = root / "aligned_rank.R"
        script_path.write_text(r_source, encoding="utf-8")
        command = [
            "Rscript", "--vanilla", str(script_path), str(input_path), str(output_path), factor,
            str(include_size).lower(), str(include_failure).lower(),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except FileNotFoundError as error:
            raise RankFallbackUnavailable("aligned-rank fallback requires Rscript and the R package ARTool") from error
        except subprocess.CalledProcessError as error:
            if error.returncode == 3:
                raise RankFallbackUnavailable("aligned-rank fallback requires the R package ARTool") from error
            detail = error.stderr.strip() or error.stdout.strip() or str(error)
            raise RuntimeError(f"ARTool aligned-rank fallback failed: {detail}") from error
        if not output_path.is_file():
            raise RuntimeError("ARTool completed without producing its ANOVA table")
        table = pd.read_csv(output_path)
    required = {"term", "df", "df_residual", "F", "p_value"}
    if not required.issubset(table.columns) or table.empty:
        raise RuntimeError("ARTool returned an invalid ANOVA table")
    table = table.set_index("term")
    if not np.isfinite(table[["df", "df_residual", "F", "p_value"]].to_numpy(dtype=float)).all():
        raise RuntimeError("ARTool returned non-finite ANOVA results")
    table["partial_eta_squared"] = (
        table["F"] * table["df"] / (table["F"] * table["df"] + table["df_residual"])
    )
    interactions = [term for term in table.index if factor in term and ":" in term]
    significant = any(float(table.loc[term, "p_value"]) < 0.05 for term in interactions)
    diagnostics = {
        **baseline.diagnostics,
        "analysis_method": "ARTool",
        "rank_fallback_required": False,
        "aligned_rank_fallback_used": True,
        "significant_comparison_interaction": significant,
        "artool_random_effect": "seed",
    }
    return FactorialResult(
        table, diagnostics, baseline.fitted, baseline.residuals, baseline.observations, significant,
    )


def _rank_biserial(differences: np.ndarray) -> float:
    values = differences[differences != 0]
    if not len(values):
        return 0.0
    ranks = stats.rankdata(np.abs(values))
    return float((ranks[values > 0].sum() - ranks[values < 0].sum()) / ranks.sum())


def _cohen_d(differences: np.ndarray) -> float | None:
    deviation = float(np.std(differences, ddof=1))
    if deviation == 0:
        return 0.0 if np.all(differences == 0) else None
    return float(np.mean(differences) / deviation)


def _bootstrap_interval(differences: np.ndarray, kind: str) -> tuple[float | None, float | None]:
    rng = np.random.default_rng(0)
    values = []
    for _ in range(2000):
        sample = rng.choice(differences, size=len(differences), replace=True)
        effect = _cohen_d(sample) if kind == "cohen_d" else _rank_biserial(sample)
        if effect is not None and math.isfinite(effect):
            values.append(effect)
    if len(values) < 20:
        return None, None
    bounds = np.quantile(values, [0.025, 0.975])
    return float(bounds[0]), float(bounds[1])


def _compare(differences: np.ndarray) -> dict[str, Any]:
    row: dict[str, Any] = {"pairs": len(differences), "test": None, "normality_p": None,
                           "p_value": None, "effect_type": None, "effect": None,
                           "ci_low": None, "ci_high": None, "status": "insufficient_pairs"}
    if len(differences) < 3:
        return row
    row["status"] = "ok"
    if np.all(differences == 0):
        row.update(test="identical", p_value=1.0, effect_type="rank_biserial",
                   effect=0.0, ci_low=0.0, ci_high=0.0)
    elif np.std(differences, ddof=1) == 0:
        row.update(test="constant_difference", status="undefined_variance")
    else:
        sample = (differences if len(differences) <= 5000 else
                  np.random.default_rng(0).choice(differences, 5000, replace=False))
        normality = float(stats.shapiro(sample).pvalue)
        row["normality_p"] = normality if math.isfinite(normality) else None
        if not math.isfinite(normality):
            row["status"] = "normality_unavailable"
        else:
            if normality >= 0.05:
                row["test"] = "paired_t"
                row["p_value"] = float(stats.ttest_1samp(differences, 0).pvalue)
                row["effect_type"] = "cohen_d"
                row["effect"] = _cohen_d(differences)
            else:
                row["test"] = "wilcoxon"
                row["p_value"] = float(stats.wilcoxon(differences).pvalue)
                row["effect_type"] = "rank_biserial"
                row["effect"] = _rank_biserial(differences)
            if not math.isfinite(row["p_value"]):
                row["p_value"] = None
                row["status"] = "p_value_unavailable"
            row["ci_low"], row["ci_high"] = _bootstrap_interval(differences, row["effect_type"])
    return row


def _holm(records: list[dict[str, Any]]) -> pd.DataFrame:
    comparisons = pd.DataFrame(records)
    if not comparisons.empty:
        valid = comparisons["p_value"].notna()
        comparisons["p_holm"] = np.nan
        if valid.any():
            comparisons.loc[valid, "p_holm"] = multipletests(comparisons.loc[valid, "p_value"], method="holm")[1]
    return comparisons


def paired_comparisons(result: FactorialResult, *, failure: bool = False) -> pd.DataFrame:
    """Compare strategies by cell only after a significant, diagnostically valid interaction."""
    columns = (["N"] if result.diagnostics.get("size_factor_included", True) else []) + (
        ["failure_condition"] if failure else [])
    records: list[dict[str, Any]] = []
    if (not result.interactions_significant
            or (not result.diagnostics["assumptions_pass"]
                and result.diagnostics.get("analysis_method") != "ARTool")):
        return pd.DataFrame()
    data = result.observations
    factor = result.diagnostics.get("comparison_factor", "strategy")
    levels = result.diagnostics.get(
        "comparison_levels", COMMUNICATION_RADII if factor == "R_c" else STRATEGIES)
    groups = data.groupby(columns, observed=True) if columns else [((), data)]
    for cell, group in groups:
        cell_values = cell if isinstance(cell, tuple) else (cell,)
        for left, right in combinations(levels, 2):
            left_values = group.loc[group[factor] == left, ["seed", "response"]]
            right_values = group.loc[group[factor] == right, ["seed", "response"]]
            paired = left_values.merge(right_values, on="seed", validate="one_to_one", suffixes=("_left", "_right"))
            differences = (paired["response_left"] - paired["response_right"]).to_numpy(dtype=float)
            row: dict[str, Any] = dict(zip(columns, cell_values))
            row.update({"left": left, "right": right, **_compare(differences)})
            records.append(row)
    return _holm(records)


def coordinator_comparisons(data: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Compare coordinator failure against nominal within each strategy and size."""
    records: list[dict[str, Any]] = []
    for (size, strategy), group in data.groupby(["N", "strategy"], observed=True):
        nominal = group.loc[group["failure_condition"] == "nominal", ["seed", metric]].dropna()
        failure = group.loc[group["failure_condition"] == "coordinator", ["seed", metric]].dropna()
        paired = failure.merge(nominal, on="seed", validate="one_to_one", suffixes=("_failure", "_nominal"))
        differences = (paired[f"{metric}_failure"] - paired[f"{metric}_nominal"]).to_numpy(dtype=float)
        records.append({"N": size, "strategy": strategy, **_compare(differences)})
    return _holm(records)


def residual_figure(result: FactorialResult, output: Path) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(9, 4), constrained_layout=True)
    axes[0].scatter(result.fitted, result.residuals, s=12)
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_xlabel("Fitted value")
    axes[0].set_ylabel("Residual")
    axes[0].set_title("Residuals versus fitted")
    qqplot(result.residuals, line="45", fit=True, ax=axes[1])
    axes[1].set_title("Residual normal quantiles")
    figure.savefig(output, dpi=150)
    plt.close(figure)
