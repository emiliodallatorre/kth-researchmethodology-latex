from drone_swarm_sim.demos.strike import simulate_strikes


def test_failed_tasks_go_to_spares_until_none_remain():
    demo = simulate_strikes(targets=11, spares=2, failures=3, seed=100)
    failures = [event for event in demo.events if event["type"] == "failure"]
    reawards = [event for event in demo.events if event.get("kind") == "reauction"]
    strikes = [event for event in demo.events if event["type"] == "strike"]
    unassigned = [event["target"] for event in demo.events if event["type"] == "unassigned"]
    assert len(failures) == 3
    assert [event["target"] for event in reawards] == [event["target"] for event in failures[:2]]
    assert unassigned == [failures[2]["target"]]
    assert len(strikes) == 10
    assert len({event["drone"] for event in strikes}) == 10
    assert {event["target"] for event in strikes} == set(range(11)) - set(unassigned)
    assert all(len(set(owners.values())) == len(owners) for owners in demo.assignments)
