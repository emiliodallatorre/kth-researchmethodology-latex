import numpy as np
import pytest
from swarm_sim.config import SimulationConfig

from drone_swarm_sim.experiments.batch import BatchConfig, configuration_hash, failure_config, trial_configs
from drone_swarm_sim.sim.failures import (
    FailureConfig, failure_count, progress_schedule, progress_threshold, select_failed_drones,
)
from drone_swarm_sim.sim.sensing import SensingConfig
from drone_swarm_sim.sim.trial import run_trial
from drone_swarm_sim.sim.world import Scenario
from drone_swarm_sim.strategies.centralized import STATION_POSITION, Centralized

PILOT_MOVEMENT = SimulationConfig(seek_weight=1.0, alignment_weight=0.1, cohesion_weight=0.05)
PILOT_SENSING = SensingConfig(radius=1.2, sigma=0.5, uncertainty=0.1)


def test_failure_count_rounds_up_and_keeps_one_survivor():
    assert failure_count(5, 0.1) == 1
    assert failure_count(5, 0.3) == 2
    assert failure_count(10, 0.3) == 3
    assert failure_count(20, 0.1) == 2
    assert failure_count(2, 0.9) == 1
    with pytest.raises(ValueError):
        failure_count(10, 1.0)


def test_progress_schedule_matches_single_failure_and_spreads_several():
    assert progress_schedule(20, 1) == (progress_threshold(20),)
    schedule = progress_schedule(20, 3)
    assert schedule == (4, 9, 14)
    assert list(schedule) == sorted(schedule)
    assert schedule[0] >= 1 and schedule[-1] <= 20


def test_multiple_failures_draw_distinct_drones_and_keep_single_draws():
    scenario = Scenario.create(10, 3)
    drones = select_failed_drones(scenario, 3, "multiple", 3)
    assert len(set(drones)) == 3
    assert select_failed_drones(scenario, 3, "multiple", 3) == drones
    assert select_failed_drones(scenario, 3, "random") == [
        int(np.random.default_rng([3, 7]).choice(scenario.active_ids))
    ]
    assert select_failed_drones(scenario, 3, "nominal") == []


def test_failure_config_validates_later_failures():
    config = FailureConfig("multiple", after_completions=2, later_completions=(4, 6))
    assert config.schedule == (2, 4, 6)
    assert config.due_at(1, 0, 4) and not config.due_at(2, 0, 5)
    with pytest.raises(ValueError):
        FailureConfig("random", after_completions=2, later_completions=(4,))


@pytest.mark.parametrize("strategy", ["non_cooperative", "centralized", "decentralized"])
def test_trial_injects_every_scheduled_failure(strategy):
    failure = FailureConfig("multiple", after_completions=2, later_completions=(4, 6))
    result = run_trial(5, 10, 1500, PILOT_SENSING, strategy=strategy, failure=failure,
                       movement=PILOT_MOVEMENT, damping_rate=1.0)
    assert result.failures_injected == 3
    assert len(set(result.failed_drone_ids)) == 3
    assert result.failed_drone_id == result.failed_drone_ids[0]
    if strategy != "non_cooperative":
        assert result.completed


def test_out_of_range_drone_gets_no_assignment_and_works_on_its_own():
    scenario = Scenario.create(2, 0)
    near, far = scenario.active_ids
    scenario.world.swarm.positions[1] = np.asarray(STATION_POSITION) + np.array([30.0, 0.0])
    allocator = Centralized(scenario, SensingConfig(sigma=0.1), station_range=5.0)
    allocator.heartbeat(scenario, 0)
    assert allocator.connected(near) and not allocator.connected(far)
    assignments = allocator.assignments(scenario)
    assert near in allocator.assigned and far not in allocator.assigned
    # The out-of-range drone picks the nearest target it does not know to be complete.
    own = assignments[far]
    position = scenario.world.swarm.positions[1]
    distances = np.linalg.norm(scenario.targets - position, axis=1)
    assert own == int(np.argmin(distances))
    # A local completion is recorded, and reported once the drone is back in range.
    for _ in range(100):
        allocator.record_observation(far, own, scenario.targets[own])
        if own in allocator.estimates:
            break
    assert own in allocator.estimates
    assert own not in allocator._station_known
    scenario.world.swarm.positions[1] = np.asarray(STATION_POSITION)
    allocator.heartbeat(scenario, 5)
    assert own in allocator._station_known


def test_silent_out_of_range_drone_is_falsely_detected_and_readmitted():
    scenario = Scenario.create(2, 0)
    allocator = Centralized(scenario, SensingConfig(sigma=0.1), station_range=5.0)
    allocator.heartbeat(scenario, 0)
    drone = scenario.active_ids[1]
    home = scenario.world.swarm.positions[1].copy()
    scenario.world.swarm.positions[1] = np.asarray(STATION_POSITION) + np.array([30.0, 0.0])
    for step in (5, 10, 15):
        allocator.heartbeat(scenario, step)
    assert allocator.detections[drone] == 15
    scenario.world.swarm.positions[1] = home
    allocator.heartbeat(scenario, 20)
    assert drone not in allocator.detections
    assert allocator.false_detections == 1
    assert drone in allocator.assigned


def test_unlimited_station_range_reproduces_the_default_trial():
    kwargs = dict(strategy="centralized", movement=PILOT_MOVEMENT, damping_rate=1.0,
                  failure=FailureConfig("targeted", after_completions=7))
    default = run_trial(1, 10, 1089, PILOT_SENSING, **kwargs)
    unlimited = run_trial(1, 10, 1089, PILOT_SENSING, station_range=None, **kwargs)
    assert default.mission_time == unlimited.mission_time
    assert default.message_bytes == unlimited.message_bytes


def test_limited_station_range_completes_with_false_detections():
    result = run_trial(1, 10, 1089, PILOT_SENSING, strategy="centralized", movement=PILOT_MOVEMENT,
                       damping_rate=1.0, station_range=15.0)
    assert result.completed
    assert result.disconnected_steps > 0


def _config(**changes):
    data = {
        "seeds": [0], "swarm_sizes": [10], "strategies": ["centralized", "decentralized"],
        "failure_conditions": ["nominal", "multiple"], "communication_radii": [8],
        "max_steps": {"10": 1089}, "failure_fractions": [0.1, 0.3], "station_ranges": [None, 15],
    }
    data.update(changes)
    return BatchConfig.from_dict(data)


def test_batch_expands_station_ranges_and_failure_fractions():
    specs = list(trial_configs(_config()))
    centralized = [spec for spec in specs if spec["strategy"] == "centralized"]
    decentralized = [spec for spec in specs if spec["strategy"] == "decentralized"]
    # Centralized: 2 ranges x (nominal + 2 fractions); decentralized: nominal + 2 fractions.
    assert len(centralized) == 6 and len(decentralized) == 3
    assert {spec["station_range"] for spec in centralized} == {None, 15.0}
    multiple = [spec for spec in specs if spec["failure_condition"] == "multiple"]
    assert {spec["failure_fraction"] for spec in multiple} == {0.1, 0.3}
    heavy = next(spec for spec in multiple if spec["failure_fraction"] == 0.3)
    assert heavy["failure_schedule"] == [4, 9, 14]
    assert failure_config(heavy).schedule == (4, 9, 14)
    assert len({configuration_hash(spec) for spec in specs}) == len(specs)


def test_batch_keeps_earlier_specs_unchanged_without_the_new_fields():
    config = BatchConfig.from_dict({
        "seeds": [0], "swarm_sizes": [5], "strategies": ["centralized"],
        "failure_conditions": ["random"], "communication_radii": [8], "max_steps": {"5": 690},
    })
    spec = next(trial_configs(config))
    assert "station_range" not in spec and "failure_fraction" not in spec


@pytest.mark.parametrize("changes", [
    {"failure_fractions": []},
    {"failure_conditions": ["nominal"]},
    {"failure_fractions": [1.2]},
    {"station_ranges": [0]},
    {"station_ranges": [15, 15]},
])
def test_batch_rejects_invalid_harsher_failure_settings(changes):
    with pytest.raises(ValueError):
        _config(**changes)


def test_harsh_analysis_labels_variants_and_pairs_failure_cost(tmp_path):
    from drone_swarm_sim.analysis.harsh import load
    rows = []
    for strategy, radius, station, condition, fraction, time in [
        ("centralized", None, None, "nominal", None, 10.0),
        ("centralized", None, None, "multiple", 0.2, 11.0),
        ("centralized", None, 20.0, "nominal", None, 20.0),
        ("centralized", None, 20.0, "multiple", 0.2, 25.0),
        ("decentralized", 8.0, None, "nominal", None, 12.0),
        ("decentralized", 8.0, None, "multiple", 0.2, 12.6),
    ]:
        rows.append({"seed": 0, "N": 10, "strategy": strategy, "R_c": radius, "station_range": station,
                     "failure_condition": condition, "failure_fraction": fraction, "completed": True,
                     "T_mission": time, "code_dirty": False, "code_version": "abc",
                     "configuration_hash": f"{strategy}{station}{condition}"})
    path = tmp_path / "trials.csv"
    import pandas as pd
    pd.DataFrame(rows).to_csv(path, index=False)
    data = load(path).set_index(["variant", "level"])
    assert data.loc[("centralized unlimited", "multiple 0.2"), "C_fail"] == pytest.approx(10.0)
    assert data.loc[("centralized 20", "multiple 0.2"), "C_fail"] == pytest.approx(25.0)
    assert data.loc[("decentralized 8", "multiple 0.2"), "C_fail"] == pytest.approx(5.0)
