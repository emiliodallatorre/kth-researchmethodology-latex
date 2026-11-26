# Drone task-allocation simulator

A reproducible 2D simulation that compares non-cooperative, centralized, and
decentralized consensus-based task allocation in a drone swarm that localizes
stationary targets, under nominal operation and drone or coordinator failure.
`PLAN.md` is the design brief and `WORK-QUEUE.md` tracks remaining work.

Movement, sensing, heartbeat, timeout, damping and battery parameters are
provisional until the pilot settings are approved. Defaults are engineering
values: with default movement and no damping, a short run may not complete its
mission. Use the pilot configurations in `configs/` for realistic settings.

## Setup

From `simulator/`, install dependencies and run the checks with:

```sh
uv sync --locked
uv run pytest
```

Run the full local check (the test suite, one trial per strategy, a small recorded batch with
parallel workers, the analysis, and the replay and video exports) with:

```sh
uv run check
```

It prints a pass/fail summary and exits non-zero on any failure. `uv run check --tests-only`
runs only the test suite. The ARTool and video steps are skipped when R with ARTool or FFmpeg
is missing; the devcontainer has both. CI runs the same command.

Numba compiles the distance and sensing kernels on first use and caches them,
so the first run starts more slowly than later ones. NetworkX handles
communication-graph semantics.

## Code layout

| Package | Contents |
|---|---|
| `drone_swarm_sim.sim` | Scenario and upstream dynamics adapter (`world`), compiled kernels, sensing, communication graph and message accounting (`comms`), shared task cost (`costs`), failure selection and triggers (`failures`), metrics, recording, and the trial loop (`trial`) |
| `drone_swarm_sim.strategies` | `non_cooperative`, `centralized`, and the `decentralized` package (`auction` and `evidence`) |
| `drone_swarm_sim.experiments` | Batch runner (`batch`), pilot calibration (`pilot`), sensitivity configurations (`sensitivity`) |
| `drone_swarm_sim.analysis` | Descriptive analysis and figures (`summary`), factorial models and paired tests (`inference`) |
| `drone_swarm_sim.visualization` | Browser replay (`replay`) and failure-recovery video (`video`) |
| `drone_swarm_sim.demos` | Illustrative arrival and strike demos; not research strategies |

## Run one trial

Print a JSON summary of one nominal trial:

```sh
uv run python -m drone_swarm_sim --seed 0 --drones 5 --steps 100
```

A decentralized trial with communication radius 4, damping, and a targeted
failure after one third of the tasks are complete:

```sh
uv run python -m drone_swarm_sim --strategy decentralized --communication-radius 4 --seed 100 --drones 5 --steps 3000 --damping-rate 1 --failure targeted
```

`--failure-step` injects at a fixed step instead. `--d-max` enables the
battery-weighted cost; it is disabled when omitted.

## Simulation model

### Movement

Drones follow the pinned upstream point-mass dynamics (`dt = 0.08`, maximum
speed 2.5) with separation, alignment, cohesion, a seek term toward the
current target, and a collision-avoidance safety layer. The upstream seek term
is an undamped spring, so a drone can orbit a target indefinitely. The
`damping_rate` parameter adds linear drag, `v ← v·exp(−rate·dt)`, before each
upstream step, so drones settle at their target or hover point. It is applied
in this project's adapter; the upstream package is unmodified. An idle drone
seeks the position where it became idle.

### Sensing and completion

A drone within the sensing radius of an incomplete target obtains one
observation per step with Gaussian noise. Noise realizations depend only on
seed, drone, target and step, so they are identical across strategies. A task
is complete when the fused estimate reaches the uncertainty threshold, which
for isotropic noise means `ceil((σ / u*)²)` observations.

### Task cost

Centralized matching and decentralized bids use the same cost:
`distance / max(1 − d_flown / d_max, 0.05)`. `d_max` is a nominal flight range;
`null` (the default) disables the battery term. Drones never stop because of
the battery. The centralized station uses the flown distance from each drone's
last state report.

### Strategies

- **Non-cooperative:** each target is assigned at start to the drone with the
  fewest targets (ties by distance, then ID). Each drone visits its targets in
  nearest-next order and fuses only its own observations. No messages, no
  recovery
- **Centralized:** every heartbeat, each drone sends a state report with its
  position, flown distance and buffered observations to a station that reaches
  every drone. The station fuses observations, declares completions, and
  matches idle drones to pending targets with `linear_sum_assignment`, one task
  per drone. A drone silent for the timeout is declared failed and its task
  returns to the pending set. After station loss, each drone fuses its own
  observations and pursues the nearest target it does not know is complete;
  repeated local completions are recorded as `duplicate_completions`
- **Decentralized consensus-based auction** (single assignment, CBAA style):
  - every drone keeps a table `task → (status, epoch, owner, bid, lease_step)`
  - a drone without a task claims the cheapest task in its own table that is
    pending, or held by another drone with a worse bid in the same epoch
  - each step, a drone sends each neighbor the table entries that neighbor is
    not known to hold; receivers keep the entry with the highest priority
    `(completed, epoch, −bid, −owner, lease_step)`
  - a drone whose table no longer names it as owner of its task drops it
    (an outbid) and bids again in the next step
  - every heartbeat, an owner renews its lease and lowers its bid to its
    current cost if that is smaller; the change spreads by the same gossip
  - a drone that sees a lease older than the timeout marks the task pending in
    the next epoch, which outranks the stale entry, and the task is reclaimed
  - observations are shared as source-tagged cumulative summaries: each step a
    drone sends neighbors the summaries that changed; receivers keep the
    newest count per source, so nothing is double counted. The owner completes
    the task when its pooled evidence reaches the threshold
  - no drone uses information it has not received; a disconnection is
    indistinguishable from a failure, and the resulting expiries of live
    owners are counted as `false_reauctions`

Messages are delivered instantly and without loss within the communication
graph, whose edges join drones within the communication radius.

### Failures

Conditions are `nominal`, `random`, `targeted` and `coordinator`. By default a
failure is triggered by mission progress: it is injected at the start of the
first step after the trial has recorded `ceil(K/3)` completed tasks, so every
strategy is exposed at the same mission progress. A fixed-step trigger is
available for tests and demos. The failed drone is chosen from the initial
scenario, identically for all strategies: random uses `default_rng([seed, 7])`;
targeted takes the highest-degree drone in the initial graph at radius 8, with
ties broken by the smallest sum of distances to the other drones, then by the
lowest ID. Coordinator loss affects only the centralized strategy; for the
others the condition is a nominal control. A mission that never reaches the
threshold is not injected and is flagged `failure_injected = false`.

## Recorded metrics

Each trial row records, among others:

- `T_mission` (empty when incomplete), `R_comp`, `D_total`, and the distance
  and time at the last completion (`D_last_completion`, `T_last_completion`)
- the trigger, threshold, observed `failure_step` and `failure_time`, and the
  failed drone
- workload per drone and its coefficient of variation, localization RMSE
- `M_comm_messages` and `M_comm_bytes`, counting one message per sender and
  recipient, and `M_comm_transmissions` and `M_comm_transmission_bytes`,
  counting each local broadcast once; counts by message type
- decentralized diagnostics: `claims`, `outbids`, `reauctions`,
  `false_reauctions`, `failure_reauctions`, `duplicate_claim_steps` (summed
  over steps, tasks claimed by more than one drone), `detection_latency` and
  `recovery_latency` (from the failure until the failed drone's task is
  reclaimed; empty if the failed drone held no task)
- collisions (new pairwise encounters below the collision distance), minimum
  separation, and safety-layer overrides

## Run a batch

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/reference.json --output results/reference
```

Add `--workers N` to run trials in `N` parallel processes (`--workers 0` uses every CPU
core); the output is identical to a serial run. A batch configuration lists seeds, swarm sizes, strategies, failure
conditions, communication radii and maximum steps per swarm size, and may set
`failure_trigger` (`progress` or `step`, with `failure_steps` per size),
`movement`, `damping_rate`, `sensing`, `heartbeat_steps`, `timeout_steps` and
`d_max`. The batch writes `trials.csv`, `configurations.jsonl` with each trial's
full parameters and SHA-256 configuration hash, and `batch.json`. Every row
records the Git commit and whether simulator source or dependency files were
dirty; dirty runs are not reproducible from the commit alone. Existing output
is never overwritten.

Add `--record` to write JSON Lines events and compressed trajectories under
`events/` and `trajectories/`. Resume an interrupted clean-code batch with
`--resume` (and `--record` if it was used); this requires the same
configuration and commit, and malformed partial records make resumption fail.

## Pilot and calibration

`configs/pilot-nominal.example.json` and `configs/pilot-failure.example.json`
are provisional candidates (seeds 100–104, all sizes, strategies and radii,
damping 1.0, battery disabled). Run the nominal pilot from a clean commit, then
derive run limits and a `d_max` candidate:

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/pilot-nominal.example.json --output results/pilot-nominal
uv run python -m drone_swarm_sim.experiments.pilot --input results/pilot-nominal/trials.csv --output results/pilot-timing
```

The run-limit candidate is three times the longest completed nominal trial per
size. The `d_max` candidate is twice the longest per-drone nominal distance; it
is meaningful only when the pilot ran with the battery disabled.
`one_third_by_strategy.csv` reports when each strategy reaches the failure
threshold, for information.

## Analyze a batch

```sh
uv run python -m drone_swarm_sim.analysis.summary --input results/trials.csv --output results/analysis
```

The analysis checks the configuration manifest, batch completeness and shared
settings, and refuses dirty-code runs unless `--allow-dirty` is given. It
writes descriptive summaries, a failure-injection audit and matched-seed
exclusion counts. Mission time, distance and failure cost use seeds where all
compared strategies completed. `--inferential` fits the planned Type II
factorial ANOVAs with seed as a block, residual diagnostics, and Holm-corrected
paired comparisons when a strategy interaction is significant; if assumptions
fail it calls the R `ARTool` aligned-rank ANOVA, which requires `Rscript` and
the `ARTool` package. `--power-check` estimates paired seed requirements for
the effect size given by `--effect-size` (default 0.5).

After the settings are frozen, prepare one-factor-at-a-time sensitivity
configurations with:

```sh
uv run python -m drone_swarm_sim.experiments.sensitivity --base configs/sensitivity-base.json --values configs/sensitivity-values.json --output results/sensitivity-configs
```

## Visualize a recorded trial

Export a recorded trial as an offline HTML replay (trial is the one-based data
row in `trials.csv`):

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/reference.json --output results/recorded-reference --record
uv run python -m drone_swarm_sim.visualization.replay --batch results/recorded-reference --trial 4
```

The replay shows movement, assignments, claims, outbids, lease expiries,
completions and failures from recorded samples; it does not run the simulation.

Render an MP4 of a decentralized failure and recovery (requires FFmpeg):

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/failure-video.example.json --output results/failure-video --record
uv run python -m drone_swarm_sim.visualization.video --batch results/failure-video --output results/failure-video/failure-video.mp4
```

The burst and pauses are presentation effects only.

## Illustrative demos

`drone_swarm_sim.demos.arrival` and `drone_swarm_sim.demos.strike` render
stand-alone videos with their own simplified assignment rules (arrival instead
of localization, no consensus or heartbeat detection). They are not research
strategies and do not affect batch results:

```sh
uv run python -m drone_swarm_sim.demos.arrival --output results/arrival-demo/arrival-demo.mp4
uv run python -m drone_swarm_sim.demos.strike --output results/strike-demo/strike-demo.mp4
```
