import numpy as np
import pandas as pd
import pytest

from drone_swarm_sim.inference import (
    FactorialResult, InsufficientDesign, coordinator_comparisons, factorial_model, paired_comparisons,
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


def test_range_model_uses_radius_factor_and_range_pairwise_comparisons():
    data = factorial_data()
    data["R_c"] = data["strategy"].map({"non_cooperative": 4.0, "centralized": 8.0, "decentralized": 16.0})
    result = factorial_model(data, "D_total", failure=True, range_model=True)
    assert "C(R_c):C(N):C(failure_condition)" in result.table.index
    assert result.diagnostics["comparison_factor"] == "R_c"
    result.interactions_significant = True
    result.diagnostics["assumptions_pass"] = True
    comparisons = paired_comparisons(result, failure=True)
    assert set(comparisons["left"]) == {4, 8}
    assert set(comparisons["right"]) == {8, 16}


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
