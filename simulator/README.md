# Drone task-allocation simulator

This is an early foundation for the simulation in `PLAN.md`. It uses
the pinned upstream point-mass dynamics, deterministic scenarios and sensing,
non-cooperative and centralized baselines, and a decentralized auction with
component-local consensus. Its default movement, sensing, heartbeat and timeout
parameters are provisional and have not been tuned or validated for the
experiment. A short run may not complete its mission.

From `simulator/`, install dependencies and run the checks with:

```sh
uv sync --locked
uv run pytest
```

Numba compiles the simulator's distance and sensing kernels on first use and
caches them for later runs. First-run startup therefore takes longer than a
warm trial. NetworkX still handles communication-graph semantics.

Run one nominal trial and print a JSON summary:

```sh
uv run python -m drone_swarm_sim --seed 0 --drones 5 --steps 100
```

For a centralized trial with a targeted failure after 20 steps:

```sh
uv run python -m drone_swarm_sim --strategy centralized --seed 0 --drones 5 --steps 100 --failure targeted --failure-step 20
```

For the decentralized strategy, select its communication radius in simulation
units:

```sh
uv run python -m drone_swarm_sim --strategy decentralized --communication-radius 4 --seed 0 --drones 5 --steps 100 --failure targeted --failure-step 20
```

Failure conditions are `nominal`, `random`, `targeted`, and `coordinator`.
Non-nominal conditions require a zero-based `--failure-step`. Random and
targeted selections use the same initial state and seed for all strategies.
For targeted degree ties, the remaining assigned workload at the failure step
comes from a nominal non-cooperative reference trial, keeping the failed drone
paired across strategies and ranges; remaining ties use the lowest drone ID.
The coordinator condition leaves the non-cooperative and decentralized
strategies unchanged.
Centralized observations are buffered until the next state report; unsent
observations from a failed drone are lost. Silence is checked at heartbeat
steps, so detection may occur later than the timeout. The default heartbeat
and timeout are five and fifteen simulation steps, respectively.
After station loss, each drone fuses its own observations, including those
collected before the loss, and pursues the nearest target it does not know
is complete when idle. Completions are not communicated; repeated local
completions are recorded as `duplicate_completions`.

Decentralized drones add observations to source-specific cumulative information
matrices and vectors. Each step, a drone sends changed observation summaries to
current neighbors; receivers keep the newest count from each source, so repeated
messages and reconnecting components do not count the same observation twice.
The owner's pooled estimate completes a target when the smallest information
eigenvalue reaches `1 / uncertainty²`, then floods the completion. New links
exchange previously learned summaries. Ownership changes retain each drone's
local estimate. Information already shared survives a failure, while
information held only by the failed drone is lost. Component disconnection can
still be mistaken for failure because silence and failure are indistinguishable.
The reported detection latency is the first observed heartbeat silence or lease
expiry after an injected failure, and can be null when neither is observed.
Decentralized bids divide marginal route distance by `max(1 - distance / d_max,
0.05)`. `d_max` defaults to 100 simulation distance units and is configurable
in batch JSON or with `--d-max`; drones continue flying after that distance.
The `distance_by_drone` result records the cumulative distances used for
pilot calibration.
Conflict counts record tasks with different known owners when components
reconnect. Consensus round counts include the final unchanged round needed to
detect convergence; for disconnected graphs, the count is the maximum across
components.

`mission_time` is null when the step limit is reached before every task is
localized. Collision counts represent new pairwise encounters below the
collision threshold, not the number of steps spent in contact. The idle
position is a seek target, not a guarantee of stationary flight.
Localization RMSE uses the Euclidean position error over completed targets.
Workload credits the task owner at completion and includes surviving drones
only. Centralized completions without an assigned owner are counted separately
as unattributed, rather than assigning credit to an arbitrary observer.

The trial API optionally accepts a JSON Lines event sink and a trajectory
recorder. Trajectories contain positions and velocities indexed by stable drone
ID, sampled initially, every five steps, and at the final step; failed drones
are represented by NaN after removal. Event records use simulation steps and
times. Recording is disabled unless requested.

Run the short, provisional batch configuration with:

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/reference.json --output results
```

Add `--record` to write JSON Lines events and compressed trajectories under
`results/events/` and `results/trajectories/`. The batch writes `trials.csv` and
`configurations.jsonl`, which records each trial's full effective parameters and
SHA-256 configuration hash, and `batch.json`, which records the batch settings.
Each row also records the Git commit and whether simulator source or dependency
files were dirty at batch start. Dirty runs are not reproducible from the commit
alone. A new batch refuses to overwrite existing batch output.

To resume an interrupted batch, use the same command with `--resume` (and
`--record` if it was originally enabled). Resumption requires the original
configuration and Git commit, with clean simulator source and dependency files.
Completed trials are retained; interrupted trials are rerun, and any orphaned
recording files are preserved under their original names. A batch lock prevents
concurrent writers. Malformed or partially written records cause resumption to
fail rather than being silently discarded. Older batches without `batch.json`
cannot be resumed. Partial output must not be treated as a completed batch.

The reference configuration is a short engineering check, not a pilot or a
frozen experiment configuration. For other batches, supply explicit seeds,
swarm sizes, strategies, failure conditions, maximum steps and, for failure
conditions, failure steps by swarm size. `movement`, `sensing`,
`heartbeat_steps` and `timeout_steps` may be specified in the JSON file.
Communication messages and bytes per task are divided by the total number of
planned targets, including incomplete ones.

## Replay a recorded trial

Record a fresh reference batch in a separate directory, then export its
centralized targeted-failure trial as an interactive HTML file:

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/reference.json --output results/recorded-reference --record
uv run python -m drone_swarm_sim.visualization.replay --batch results/recorded-reference --trial 4
```

Open `results/recorded-reference/replay-4.html` in a browser. The file works
offline without a server. Select a different trial by its one-based data row
in `trials.csv` (not counting the header). Use `--output` to choose a different
HTML path; existing files are not overwritten. Batches run without `--record`
contain no data for replay.

Play, pause, adjust playback speed, or scrub through recorded samples. The
map shows movement, assigned targets, observation activity by drone, completed
targets and their fused estimates, and failure markers. The event list
includes the recorded steps for assignment changes, localizations, failures,
and detections. Positions are not interpolated between samples. The
visualizer does not run or modify the simulation.

## Export a failure and recovery video

Run a recorded decentralized trial with a mid-flight drone failure, then render
an MP4 showing the cartoon failure burst, actual re-auction awards, assignment
links, and localization progress:

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/failure-video.example.json --output results/failure-video-single-task --record
uv run python -m drone_swarm_sim.visualization.video --batch results/failure-video-single-task --output results/failure-video-single-task/failure-video.mp4
```

FFmpeg must be installed. The example uses the provisional pilot movement and
sensing parameters, five drones, ten targets, and a seeded random failure at
step 60. The example opts into `max_tasks_per_drone: 1`, so each drone bids for
one unfinished task at a time instead of allowing one drone to queue many
targets. All five drones initially receive different targets. Seed 100 removes
drone 2 mid-flight. Surviving drones detect silence or expired leases; when a
survivor finishes its current task, the expired task takes priority over new
work in the next auction.

This capacity limit is a demonstration variant, not a change to the agreed
research method. Omitting `max_tasks_per_drone` retains the existing unlimited
route queues and original bidding formula. The effective capacity is recorded
in the batch configuration and its hash; do not pool the variant with the
existing pilot results. Surviving drones remain operational after completing
tasks. The burst and short playback pauses are presentation effects only.

The video command also accepts `--trial` for another one-based batch row.
Older drone-failure recordings without the exact failure position must be
rerun before video export. Completion is shown from recorded events, not
assumed from reaching a target.

## Render an arrival demo

Generate a separate illustrative simulation and an MP4 with a small cartoon
burst when each drone reaches its target:

```sh
uv run python -m drone_swarm_sim.demos.arrival --output results/arrival-demo/arrival-demo.mp4
```

FFmpeg must be installed. The default is 20 drones and 20 targets, with seed
100. A one-to-one minimum-distance assignment is made initially. The demo
uses the upstream dynamics with seek weight 1 and alignment/cohesion weights
0, plus velocity damping at rate 1.5 per simulation time unit to allow arrival
instead of sustained oscillation. Each drone is removed from the simulated swarm when it gets within 0.2
simulation units of its target. The burst is only a visual effect and does
not affect other drones. A JSON sidecar records all arrivals. Existing output
is not overwritten, and an incomplete simulation raises an error.

This is not one of the research strategies: arrival replaces localization,
there is one target per drone, and no consensus or failure experiment runs.
The research trial behavior and batch results are unchanged.

## Render a strike demo with mid-air failures

Generate an illustrative auction demo where each drone is consumed when it
reaches its target and some drones fail before arriving:

```sh
uv run python -m drone_swarm_sim.demos.strike --output results/strike-demo/strike-demo.mp4
```

The default is 11 targets, 13 drones and 3 mid-air failures at steps 40, 80
and 120, with seed 100. Each free drone may win at most one target, and
greedy single-item auctions award the lowest-distance bid first. Initially the
two spare drones hold position. A seeded random assigned drone fails at each
failure step, and its target is re-auctioned to the free drones. Once the
spares are used, a failed drone's target has no free bidder and stays unhit,
because every other drone is committed to its own target. With the defaults,
10 of 11 targets are hit. The movement settings match the arrival demo, and a
JSON sidecar records every award, failure, strike and unassigned target.

This is not one of the research strategies and does not use localization,
consensus or heartbeat-based failure detection.

## Analyze a batch

Prepare paired failure costs, descriptive summaries, seed-exclusion counts and
figures from a completed batch:

```sh
uv run python -m drone_swarm_sim.analysis.summary --input results/trials.csv --output results/analysis
```

Add `--inferential` to fit the planned Type II factorial ANOVAs, block on seed,
save residual diagnostics, and run Holm-corrected paired comparisons when a
strategy interaction is significant. The coordinator condition is compared
against nominal separately. Communication-radius effects are modeled
separately within the decentralized strategy, including transmitted bytes.
Mission-time and failure-cost radius comparisons require matched seeds across
all three planned radii. Effect-size intervals are deterministic percentile
bootstrap intervals. Models with insufficient data are marked in
`models/status.json`. Single-size sensitivity batches are analyzed without a
swarm-size factor. If residual assumptions fail, analysis uses the planned
ARTool aligned-rank mixed-effects ANOVA and records that method in the status
file; this fallback requires `Rscript` and the R package `ARTool`.

Add `--power-check` to estimate paired seed requirements and report pilot
standard deviations. `--effect-size` sets the standardized effect; its default
of 0.5 is provisional and must be confirmed before the main study. Cells with
insufficient pairs or zero paired variance are explicitly marked.

The analysis requires `configurations.jsonl` beside the trial CSV, checks batch
completeness when `batch.json` is present, rejects mixed commits or incompatible
settings, and refuses dirty-code runs unless
`--allow-dirty` is explicitly supplied. Mission time and failure cost summaries
use seeds where all three reference strategies completed; the exclusion file
reports the number of unmatched seeds. Failure-condition summaries exclude
trials where the scheduled failure was not injected; the analysis also writes
`failure_injection_audit.csv`. Non-coordinator strategies remain nominal
controls in the coordinator condition. Communication scaling uses nominal
trials and includes each configured decentralized radius. For older batches
without `batch.json`, completeness cannot be verified automatically.

For the nominal pilot, use seeds 100-104, swarm sizes 5, 10 and 20, all three
strategies and decentralized radii 4, 8 and 16 in a batch configuration. Set
explicit provisional movement parameters and run limits; the reference
configuration is not a suitable pilot. `configs/pilot-nominal.example.json`
contains one provisional candidate based on limited exploratory runs; it is
not validated or frozen, and the full batch may take substantial time. Run the
nominal pilot and then derive provisional failure and run-limit steps with:

```sh
uv run python -m drone_swarm_sim.experiments.batch --config configs/pilot-nominal.example.json --output results/pilot-nominal
uv run python -m drone_swarm_sim.experiments.pilot --input results/pilot-nominal/trials.csv --output results/pilot-timing
```

The candidate failure step is the median one-third-completion step across all
nominal pilot trials, including each decentralized radius, rounded to the
nearest step with halves rounded up. The candidate run limit is three times
the longest completed nominal trial. Missing or incomplete pilot trials are
flagged and do not produce a candidate run limit. These values are proposals,
not frozen settings; review and confirm the open questions before using them in
the main study.

After reviewing the frozen base configuration, prepare sensitivity batch
configurations with:

```sh
uv run python -m drone_swarm_sim.experiments.sensitivity --base configs/sensitivity-base.json --values configs/sensitivity-values.json --output results/sensitivity-configs
```

The base must specify 10 seeds, swarm size 10, all strategies, nominal and
targeted failures, and decentralized radii 4, 8 and 16. The values file must
explicitly provide non-empty lists for `sigma`, `sensing_radius`,
`timeout_steps` and `seek_weight`. Each generated configuration changes one
parameter from the baseline; no sweep values are chosen automatically.
`index.json` records the generated configurations and their hashes. Run each
configuration separately with the experiment runner and a new output
directory.

The JSON summary includes message counts and compact-JSON payload byte totals.
The full pilot has not been run. Do not use the reference output as experimental
results. The main experiment and sensitivity sweep settings must be confirmed
before use. Open questions in `PLAN.md` must be settled before the main study.
In an exploratory run with seed 100, 20 drones, decentralized radius 16 and
movement weights 1.0/0.1/0.05 (seek/alignment/cohesion), 37 of 40 tasks
completed within 3,000 steps at sensing radius 1.0. With sensing radius 1.2,
all 40 completed in 1,904 steps. This is one scenario, not a validation of
these provisional settings.
