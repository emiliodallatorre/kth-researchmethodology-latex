# Drone task-allocation simulator

This is an early, headless foundation for the simulation in `PLAN.md`. It uses
the pinned upstream point-mass dynamics, deterministic scenarios and sensing,
and a nominal non-cooperative allocation baseline. Its default movement and
sensing parameters are provisional and have not been tuned or validated for
the experiment. A short run may not complete its mission.

From `simulator/`, install dependencies and run the checks with:

```sh
uv sync --locked
uv run pytest
```

Run one nominal trial and print a JSON summary:

```sh
uv run python -m drone_swarm_sim --seed 0 --drones 5 --steps 100
```

`mission_time` is null when the step limit is reached before every task is
localized. Collision counts represent new pairwise encounters below the
collision threshold, not the number of steps spent in contact. The idle
position is a seek target, not a guarantee of stationary flight.

The centralized and decentralized strategies, failure scheduling, message
accounting, experiment runner, logs, analysis and pilot are not implemented.
Do not use the current output as experimental results. Commands for the pilot,
main experiment, sensitivity sweeps and analysis will be added with those
components. Open questions in `PLAN.md` must be settled before the main study.
