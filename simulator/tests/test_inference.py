import numpy as np
import pandas as pd
import pytest

from drone_swarm_sim.analysis.inference import (
    FactorialResult, InsufficientDesign, aligned_rank_model, coordinator_comparisons,
    factorial_model, paired_comparisons,
)


def factorial_data():
    rng = np.random.default_rng(42)
    rows = []
    for seed in range(12):
        for size in (5, 10, 20):
            for strategy_index, strategy in enumerate(("non_cooperative", "centralized", "decentralized")):
                for condition in ("random", "targeted"):
                    response = (10 + seed * 0.1 + size * strategy_index * 0.4
                                + (condition == "targeted") * strategy_index * 2
                                + rng.normal(0, 0.3))
                    rows.append({"seed": seed, "N": size, "strategy": strategy,
                                 "failure_condition": condition, "D_total": response})
    return pd.DataFrame(rows)


def test_factorial_model_includes_interactions_and_seed_block():
    data = factorial_data()
    result = factorial_model(data, "D_total", failure=True)
    assert "C(seed)" in result.table.index
    assert "C(strategy):C(N):C(failure_condition)" in result.table.index
    assert result.diagnostics["observations"] == len(data)
    assert result.diagnostics["seeds"] == 12
    assert result.diagnostics["anova_type"] == 2
    assert result.table.loc["C(strategy):C(N)", "partial_eta_squared"] > 0.9
    assert 0 <= result.diagnostics["shapiro_p"] <= 1
    assert 0 <= result.diagnostics["levene_p"] <= 1


def test_sensitivity_factorial_model_supports_one_swarm_size():
    data = factorial_data()
    data = data[data["N"] == 10].copy()
    result = factorial_model(data, "D_total", failure=True)
    assert result.diagnostics["size_factor_included"] is False
    assert "C(strategy):C(failure_condition)" in result.table.index
    assert not any("C(N)" in term for term in result.table.index)


def test_one_size_range_model_supports_sensitivity_design():
    rng = np.random.default_rng(7)
    rows = []
    for seed in range(10):
        for radius in (2, 4, 8):
            for condition in ("nominal", "targeted"):
                rows.append({
                    "seed": seed,
                    "N": 10,
                    "R_c": radius,
                    "failure_condition": condition,
                    "M_comm_bytes": radius * 10 + (condition == "targeted") + rng.normal(0, 0.2),
                })
    result = factorial_model(
        pd.DataFrame(rows), "M_comm_bytes", failure=True, range_model=True,
        failure_conditions=("nominal", "targeted"),
    )
    assert result.diagnostics["size_factor_included"] is False
    assert "C(R_c):C(failure_condition)" in result.table.index
    assert result.diagnostics["observations"] == 60
    result.interactions_significant = True
    result.diagnostics["assumptions_pass"] = True
    comparisons = paired_comparisons(result, failure=True)
    assert len(comparisons) == 6
    assert "N" not in comparisons.columns
    nominal = pd.DataFrame(rows)
    single = factorial_model(nominal[nominal["failure_condition"] == "nominal"], "M_comm_bytes",
                             range_model=True)
    single.interactions_significant = True
    single.diagnostics["assumptions_pass"] = True
    assert len(paired_comparisons(single)) == 3


def test_range_model_uses_radius_factor_and_range_pairwise_comparisons():
    data = factorial_data()
    data["R_c"] = data["strategy"].map({"non_cooperative": 2.0, "centralized": 4.0, "decentralized": 8.0})
    result = factorial_model(data, "D_total", failure=True, range_model=True)
    assert "C(R_c):C(N):C(failure_condition)" in result.table.index
    assert result.diagnostics["comparison_factor"] == "R_c"
    result.interactions_significant = True
    result.diagnostics["assumptions_pass"] = True
    comparisons = paired_comparisons(result, failure=True)
    assert set(comparisons["left"]) == {2, 4}
    assert set(comparisons["right"]) == {4, 8}


def test_factorial_model_rejects_missing_cells_instead_of_fitting_singular_design():
    data = factorial_data()
    data = data[~((data["N"] == 20) & (data["strategy"] == "centralized")
                  & (data["failure_condition"] == "targeted"))]
    with pytest.raises(InsufficientDesign, match="rank deficient"):
        factorial_model(data, "D_total", failure=True)


def test_posthoc_is_gated_and_holm_adjusted_per_cell():
    data = factorial_data()
    result = factorial_model(data, "D_total", failure=True)
    result.interactions_significant = True
    result.diagnostics["assumptions_pass"] = False
    assert paired_comparisons(result, failure=True).empty
    result.diagnostics["assumptions_pass"] = True
    comparisons = paired_comparisons(result, failure=True)
    assert len(comparisons) == 18
    assert set(comparisons["pairs"]) == {12}
    assert (comparisons["p_holm"] >= comparisons["p_value"]).all()
    assert comparisons["effect"].notna().all()
    assert comparisons["ci_low"].notna().all()
    assert comparisons["ci_high"].notna().all()


def test_aligned_rank_model_uses_artool_and_enables_interaction_posthoc(monkeypatch):
    def fake_run(command, **kwargs):
        assert command[0] == "Rscript"
        assert command[6:] == ["true", "true"]
        assert pd.read_csv(command[3]).shape[0] == len(factorial_data())
        pd.DataFrame([
            {"term": "strategy", "df": 2, "df_residual": 30, "F": 4.0, "p_value": 0.02},
            {"term": "strategy:failure_condition", "df": 2, "df_residual": 30,
             "F": 5.0, "p_value": 0.01},
        ]).to_csv(command[4], index=False)

    monkeypatch.setattr("drone_swarm_sim.analysis.inference.subprocess.run", fake_run)
    result = aligned_rank_model(factorial_data(), "D_total", failure=True)
    assert result.diagnostics["analysis_method"] == "ARTool"
    assert result.interactions_significant
    assert result.table.loc["strategy:failure_condition", "partial_eta_squared"] == pytest.approx(0.25)
    assert len(paired_comparisons(result, failure=True)) == 18


def test_aligned_rank_model_reports_missing_rscript(monkeypatch):
    def missing_rscript(*args, **kwargs):
        raise FileNotFoundError("Rscript")

    monkeypatch.setattr("drone_swarm_sim.analysis.inference.subprocess.run", missing_rscript)
    with pytest.raises(RuntimeError, match="requires Rscript.*ARTool"):
        aligned_rank_model(factorial_data(), "D_total", failure=True)


def test_posthoc_handles_identical_paired_observations():
    observations = pd.DataFrame([
        {"N": 5, "seed": seed, "strategy": strategy, "response": float(seed)}
        for seed in range(4)
        for strategy in ("non_cooperative", "centralized", "decentralized")
    ])
    result = FactorialResult(pd.DataFrame(), {"assumptions_pass": True}, np.array([]),
                             np.array([]), observations, True)
    comparisons = paired_comparisons(result)
    assert set(comparisons["test"]) == {"identical"}
    assert set(comparisons["p_holm"]) == {1.0}
    assert set(comparisons["effect"]) == {0.0}


def test_coordinator_comparison_uses_paired_seed_values():
    rows = []
    for seed in range(5):
        for strategy in ("non_cooperative", "centralized", "decentralized"):
            for condition in ("nominal", "coordinator"):
                value = seed / 10
                if strategy == "centralized" and condition == "coordinator":
                    value += 0.1 * (seed + 1)
                rows.append({"N": 5, "seed": seed, "strategy": strategy,
                             "failure_condition": condition, "R_comp": value})
    result = coordinator_comparisons(pd.DataFrame(rows), "R_comp")
    non_cooperative = result[result["strategy"] == "non_cooperative"].iloc[0]
    assert non_cooperative["pairs"] == 5
    assert non_cooperative["test"] == "identical"
    assert non_cooperative["p_value"] == 1


def _artool_installed() -> bool:
    import shutil
    import subprocess
    if shutil.which("Rscript") is None:
        return False
    check = subprocess.run(["Rscript", "-e", "quit(status = !requireNamespace('ARTool', quietly = TRUE))"],
                           capture_output=True)
    return check.returncode == 0


@pytest.mark.skipif(not _artool_installed(), reason="requires Rscript and the R package ARTool")
def test_aligned_rank_model_runs_with_the_real_artool_package():
    result = aligned_rank_model(factorial_data(), "D_total", failure=True)
    assert result.diagnostics["analysis_method"] == "ARTool"
    assert {"strategy", "strategy:failure_condition"}.issubset(result.table.index)
    assert result.table["p_value"].between(0, 1).all()
    assert result.table["partial_eta_squared"].between(0, 1).all()


def test_missing_artool_package_is_reported_as_unavailable(monkeypatch):
    import subprocess
    from drone_swarm_sim.analysis.inference import RankFallbackUnavailable

    def missing_package(command, **kwargs):
        raise subprocess.CalledProcessError(3, command, stderr="")

    monkeypatch.setattr("drone_swarm_sim.analysis.inference.subprocess.run", missing_package)
    with pytest.raises(RankFallbackUnavailable, match="ARTool"):
        aligned_rank_model(factorial_data(), "D_total", failure=True)
