# Drone task-allocation simulator

This is an early, headless foundation for the simulation in `PLAN.md`. It uses
the pinned upstream point-mass dynamics, deterministic scenarios and sensing,
and non-cooperative and centralized baselines. Its default movement, sensing,
heartbeat and timeout parameters are provisional and have not been tuned or
validated for the experiment. A short run may not complete its mission.

From `simulator/`, install dependencies and run the checks with:

```sh
uv sync --locked
uv run pytest
```

Run one nominal trial and print a JSON summary:

```sh
uv run python -m drone_swarm_sim --seed 0 --drones 5 --steps 100
```

For a centralized trial with a targeted failure after 20 steps:

```sh
uv run python -m drone_swarm_sim --strategy centralized --seed 0 --drones 5 --steps 100 --failure targeted --failure-step 20
```

Failure conditions are `nominal`, `random`, `targeted`, and `coordinator`.
Non-nominal conditions require a zero-based `--failure-step`. Random and
targeted selections use the same initial state and seed for both baselines.
The coordinator condition leaves the non-cooperative baseline unchanged.
Centralized observations are buffered until the next state report; unsent
observations from a failed drone are lost. Silence is checked at heartbeat
steps, so detection may occur later than the timeout. The default heartbeat
and timeout are five and fifteen simulation steps, respectively.

`mission_time` is null when the step limit is reached before every task is
localized. Collision counts represent new pairwise encounters below the
collision threshold, not the number of steps spent in contact. The idle
position is a seek target, not a guarantee of stationary flight.

The JSON summary includes message counts and compact-JSON payload byte totals.
The decentralized strategy, experiment runner, event logs, analysis and pilot
are not implemented. Do not use the current output as experimental results.
Commands for the pilot, main experiment, sensitivity sweeps and analysis will
be added with those components. Open questions in `PLAN.md` must be settled
before the main study.
