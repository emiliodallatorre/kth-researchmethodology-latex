# Drone task-allocation simulator plan

This plan is the implementation brief for the simulator and experiment behind the final report. It consolidates commitments from `research-proposal/II2202-proposal.tex`, `research-plan/II2202-research-plan.tex` (the authoritative source when they differ), the mentor feedback in `meta/Research proposal feedback.md`, and decisions taken with the user afterwards. Items marked **proposed default** are reasonable starting values that the pilot may change; items under [Open questions](#open-questions) must be confirmed with the user before they influence the main experiment.

## Research questions and hypotheses

- **RQ1 (efficiency):** How do decentralized auction-based, centralized, and non-cooperative task-allocation strategies compare in mission efficiency under nominal operating conditions in FPV swarms?
- **RQ2 (resilience):** How do decentralized auction-based, centralized, and non-cooperative task-allocation strategies compare in resilience to random and targeted drone failures in FPV swarms?
- **H1:** Under nominal conditions, centralized allocation achieves the shortest mission-completion time
- **H2:** Under random and targeted failures, in particular when the coordinator or a high-centrality drone fails, decentralized auction-based allocation exhibits a lower failure cost and a higher task-completion rate than the centralized and non-cooperative baselines
- Workload balance, communication overhead, and localization error are supporting measures without hypothesis tests. The research plan expects decentralized communication overhead to be bounded by local neighbor degree

Metric-to-question mapping:

- RQ1: `T_mission`, `D_total`, and `R_comp` under nominal conditions
- RQ2: `C_fail` and `R_comp` under random, targeted, and coordinator failure
- Supporting: workload CV, `M_comm`, and localization RMSE

## Scope

- Abstract 2D simulation with point-mass kinematics; no aerodynamics, flight-stack firmware, video pipelines, electronic warfare, or weaponization
- Civilian inspection-style mission: drones localize stationary points of interest
- Messages are delivered instantly and without loss within the communication graph. Link loss and latency are out of scope and must be stated as a limitation
- Report what was actually implemented; every deviation from the research plan goes into the final report

## Source and environment

- Base simulator: [EmirhanCalik/swarm-drone-sim](https://github.com/EmirhanCalik/swarm-drone-sim), MIT license, pinned to commit `f15e73d7147946f0a63ce03bc63b736f0908489c`
- Reuse `World`, `SwarmState`, `SimulationConfig`, `World.random_swarm`, and `offsets_for`. Keep the upstream package unmodified; implement everything else in this project
- Upstream provides point-mass integration (`dt = 0.08`, `max_speed = 2.5`), Reynolds separation/alignment/cohesion, a seek term through `World.task_targets`, a collision-avoidance safety layer, and minimum-separation tracking. It has no task loop, sensing, communication, or failure model
- The upstream assignment helpers require equal numbers of drones and targets; use `scipy.optimize.linear_sum_assignment` for rectangular matching
- Manage the environment with uv. Keep the Git dependency pinned in `pyproject.toml` and `uv.lock`, keep the Python 3.11 development pin, and stay compatible with Python 3.10+
- Declare every directly imported library as a direct dependency. Expected: NumPy, SciPy, NetworkX (communication topology, as stated in the research plan), pandas, statsmodels, Matplotlib, and pytest as a development dependency. Numba is added for profiled hot spots, as decided by the user

## Algorithm references

All keys are in `research-plan/II2202-research-plan.bib`. Verify each source before citing it and cite only methods actually used.

- `smith1980`: Contract Net Protocol (announce, bid, award, execute)
- `gerkey2002murdoch`: auctions with contract monitoring for online failure recovery
- `dias2006`, `khamis2015`: market-based multi-robot coordination surveys
- `tavares2022`: decentralized auctions combined with consensus in ad-hoc topologies
- The consensus-based auction (CBAA) of Choi, Brunet, and How, "Consensus-based decentralized auctions for robust task allocation", IEEE Transactions on Robotics, 2009, is the closest model of the implemented protocol. It is not yet in the bibliography; verify the publisher's details before citing it
- `gerkey2004`, `aziz2022`: MRTA taxonomy and centralized versus decentralized trade-offs
- `reynolds1987`: flocking rules used by the upstream movement model

## Simulated world

### Drones and movement

- Swarm sizes `N ∈ {5, 10, 20}`
- Initial positions from `World.random_swarm(config, N, seed)`, shifted 10 units left. Each drone has a stable integer ID `0..N-1`
- Acceleration combines task seeking with separation, alignment, and cohesion, matching the research-plan model `a = w_t a_task + w_s a_sep + w_a a_align + w_c a_cohesion`. Keep the upstream safety layer
- The upstream seek term is an undamped spring, so drones orbit their targets and idle drones keep moving. The project adapter therefore applies linear velocity damping, `v ← v·exp(−damping_rate·dt)`, before each upstream step. `damping_rate` is a movement parameter (provisional 1.0) frozen with the others
- Tune `seek_weight`, `alignment_weight`, `cohesion_weight`, and `damping_rate` in the pilot so drones reliably reach targets; freeze them before the main experiment and report them in the appendix
- A drone with a task seeks its current target. An idle drone seeks the position where it became idle, so it hovers rather than drifts toward neighbors
- Failed drones are removed from the active `SwarmState`. Maintain an explicit mapping from active-array index to stable drone ID
- Collisions: two active drones closer than `2 * collision_radius` (0.5 units with upstream defaults). Count collision events and track the minimum pairwise distance

### Points of interest

- `K = 2N` stationary targets with stable IDs `0..K-1`
- Positions from `offsets_for("grid", K, spacing=2.2)`, shifted 10 units right, so no target is initially within sensing range
- Every strategy in a paired trial receives identical drone positions, velocities, and targets

### Sensing and localization

The research plan defines task completion as localizing a point of interest to a required precision.

- A drone within sensing radius `R_s` of an incomplete target obtains one observation `z = x_k + ε`, `ε ~ N(0, σ² I)`, per simulation step
- Any active drone may observe any incomplete target in range, not only the assigned owner. Whether those observations count depends on the strategy's fusion model
- Noise realizations must be identical across strategies: derive each observation from `numpy.random.default_rng([seed, drone_id, target_id, step])`
- For non-cooperative and central fusion, the fused estimate is the mean of the observations available at the fusion point. Its standard uncertainty is `σ / sqrt(n)`. The task completes when this uncertainty is at most the threshold `u*`, that is, when `n ≥ ceil((σ / u*)²)`. Decentralized fusion pools the observations the owner has received, with the same threshold
- **Proposed default:** `R_s = 1.0`, `σ = 0.5`, `u* = 0.1` (25 observations, about 2 s of dwell)
- Fusion point by strategy:
  - Non-cooperative: each drone fuses only its own observations of its own assigned targets
  - Centralized: drones report observations to the station in periodic state broadcasts; the station fuses and declares completion
  - Decentralized: drones fuse observations through iterative source-tagged evidence exchange; see open question 3
- Record the fused estimate at completion and compute localization RMSE against ground truth over completed tasks, reporting the number of tasks included

### Communication graph

- Undirected graph over active drones; an edge exists when distance is at most `R_c`
- `R_c ∈ {2, 4, 8}` for the decentralized strategy; `R_c = 8` is the reference level. The originally planned 16 was dropped because the swarm is already fully connected at 8
- The centralized station reaches every active drone regardless of distance. Range affects only decentralized communication
- Build graphs with NetworkX or an equivalent tested implementation; use breadth-first trees with neighbors visited in ID order for deterministic flooding

### Heartbeats and messages

- Every active drone emits a heartbeat every `h` seconds. A drone or the station declares another drone failed after not hearing from it for `τ` seconds
- **Proposed default:** `h = 0.4 s` (5 steps), `τ = 3h`
- Count every message and its payload size as UTF-8 bytes of compact JSON with sorted keys. Message types: `heartbeat`, `state_report`, `assignment`, `completion`, `consensus` (assignment table entries), and `evidence` (observation summaries)
- Two conventions are recorded: point-to-point messages (one per sender and recipient) and radio transmissions (a local broadcast heard by all neighbors counts once, carrying the union of what the sender has for them; a point-to-point message is one transmission)
- Report `M_comm` as total messages and bytes, also normalized per task, under both conventions

## Allocation strategies

### Non-cooperative baseline

- At mission start, assign each target in ID order to the drone with the fewest assigned targets, breaking ties by shortest distance and then lowest drone ID
- Each drone visits its targets in nearest-next order and fuses only its own observations
- No messages, negotiation, failure detection, or reassignment. Targets of a failed drone remain incomplete

### Centralized baseline

- A central station receives a `state_report` from every active drone at each heartbeat period, containing position, cumulative flown distance, status, and new observations
- At each planning event, the station globally matches idle drones to pending targets with `linear_sum_assignment`, using the shared battery-weighted cost (see below) with the reported flown distance, then sends one `assignment` per matched drone
- Planning events: mission start, a task completion, and a drone declared failed after silence of `τ`
- A failed drone's task returns to the pending set only after the station detects it
- While the station is active it is the only fusion point and declares completions; after station loss drones use their own observations, including observations collected before the loss

### Task cost

- Both the centralized matching and the decentralized bids use `cost = distance / max(1 − d_flown / d_max, 0.05)`, where `d_flown` is the drone's cumulative flight distance and `d_max` a nominal flight range. Drones never stop because of the battery
- `d_max` is calibrated as twice the longest per-drone flight distance in a nominal pilot run with the battery term disabled (`d_max = null`), then frozen

### Decentralized auction with consensus

The protocol is a single-assignment consensus-based auction in the style of CBAA, following the research-plan phases of bidding, winner agreement, leases, and re-auction after failure. Every decision a drone makes depends only on its own state and on messages it has received.

- Every drone knows all target positions at mission start and keeps a local table `task_id → (status, epoch, owner, bid, lease_step)`. `epoch` starts at 0 and increments each time a task is reopened after its lease expires
- **Capacity:** each drone holds at most one task, matching the centralized strategy
- **Bidding:** each step, a drone without a task computes the shared cost from its current position to every task in its own table that is pending, or held by another drone with a worse `(bid, owner)` in the same epoch, and claims the cheapest one (ties by task ID) by writing `(assigned, epoch, self, cost, step)` into its own table
- **Consensus (max-consensus, `tavares2022`):** each step, a drone sends each current neighbor one `consensus` message with the entries that neighbor is not known to hold, based on what the two drones last exchanged; a new link starts with a full exchange. Receivers keep the entry with the higher priority `(completed, epoch, −bid, −owner, lease_step)`. Because max is idempotent, commutative and associative, all drones in a connected component converge to the same winner for every task
- **Outbid:** a drone whose table no longer names it as the owner of its task drops the task and bids again in the next step
- **Lease renewal:** at each heartbeat an owner updates `lease_step` and lowers its bid to its current cost when smaller (bids never increase, so the renewal keeps winning the max-consensus); the renewed entry spreads by gossip
- **Failure recovery:** a drone that sees an assigned entry whose lease is at least `τ` old marks the task pending with `epoch + 1`, which outranks the stale entry wherever it spreads; any idle drone may then claim it
- **Completion:** the owner completes a task when its pooled evidence reaches the threshold; the completed entry spreads like any other change
- **Evidence:** drones exchange source-tagged cumulative observation summaries with neighbors each step (see open question 3)
- Disconnected components may claim the same task independently; consensus resolves this when they reconnect. Lease expiries of drones that are still alive (disconnections) are counted as false re-auctions rather than suppressed
- Record claims, outbids, re-auctions, false and failure-caused re-auctions, steps with duplicate claims, and recovery latency

## Failure conditions

- **Nominal:** no failure
- **Random:** one drone, selected with `numpy.random.default_rng([seed, 7])`
- **Targeted:** the highest-degree drone in the initial communication graph at `R_c = 8`, with ties broken by the smallest sum of distances to the other drones, then the lowest drone ID. The selection uses only the initial scenario, so every strategy and range loses the same drone in a matched trial
- **Coordinator:** the centralized station fails. Afterwards there are no state reports, central fusion, or station assignments; drones fall back to local fusion of their own observations and can still complete targets. The non-cooperative and decentralized strategies have no coordinator, so this condition equals nominal operation for them. Report it separately from the random-versus-targeted model
- A failed drone stops, leaves the communication graph, and cannot receive tasks
- **Trigger:** each failure is injected at the start of the first step after the trial has recorded `ceil(K/3)` completed tasks, so all strategies are exposed at the same mission progress. A fixed-step trigger remains available for tests and demos
- If a mission never reaches the threshold, the failure is not injected; flag the trial as `failure_injected = false`. The observed injection step and time are recorded
- **Proposed default run limit:** per swarm size, three times the longest nominal completion time in the pilot

## Trial loop

Run each step in this order:

1. Inject the failure if its trigger is due
2. At heartbeat periods: exchange heartbeats, state reports, and lease renewals; run failure detection and lease expiry
3. Set `World.task_targets` from each active drone's current target or hover point
4. Apply velocity damping and call `World.step()`
5. Accumulate distance, check collisions, and record minimum separation
6. Collect observations; for the decentralized strategy, exchange evidence, complete owned tasks, bid, and run one consensus round
7. Stop when every target is complete or the run limit is reached

## Experiment design

- Factors: strategy (3), swarm size (3), failure condition (4), and communication range (3, decentralized only)
- Simulation units: 5 per seed (`non_cooperative`, `centralized`, and `decentralized` at each of three ranges) × 3 sizes × 4 failure conditions
- Main experiment: seeds 0–39, paired across all strategies (`configs/main.json`, 2,400 trials)
- Pilot: seeds 100–104 on all conditions. Use it to tune and freeze movement weights, damping, the run limit, sensing parameters, heartbeat parameters, and `d_max`
- Power check from the research plan: estimate the standard deviation of paired differences for `T_mission`, `C_fail`, and `R_comp`; recompute the seeds needed to detect `d = 0.5` with two-sided α = 0.05 and power 0.80. If more than 30 seeds are needed, increase the count within the compute budget and document the justification
- Sensitivity sweeps: at `N = 10`, nominal and targeted failure, 10 seeds, vary one parameter at a time around the frozen values: `σ`, `R_s`, `τ`, and `seek_weight`. Report them in an appendix

## Recorded data

One CSV row per trial:

- Identifiers: seed, `N`, strategy, `R_c`, failure condition, trigger and threshold, observed failure step and time, failed drone ID, `failure_injected`, code version (Git commit), configuration hash
- `completed`, `T_mission` (empty when incomplete), `R_comp = completed tasks / K`, `D_total` (sum of active-drone path lengths), and the distance and time at the last completion
- Workload CV: sample standard deviation divided by mean of completed tasks per drone active at the end; empty with fewer than two active drones or zero mean
- `M_comm` messages and bytes, total and per task, under both counting conventions, plus counts by message type
- Localization RMSE and the number of tasks contributing to it
- Duplicate local completions after station loss
- Collision count, minimum pairwise distance, safety-layer overrides
- Claims, outbids, re-auctions, false and failure-caused re-auctions, duplicate-claim steps, failure-detection latency, and recovery latency

Time-stamped event logs per trial, as JSON Lines: assignments, claims, outbids, orphaned tasks, observation summaries, completions, messages, heartbeats, failures, and detections. Store trajectories every 5 steps as compressed NumPy files. Event logs and trajectories are regenerable and are not committed.

`C_fail = (T_failure - T_nominal) / T_nominal` is computed during analysis by pairing on strategy, `N`, seed, and `R_c`, only when both runs complete. `D_total` is analyzed, like `T_mission`, only on matched seeds where all compared runs complete.

## Statistical analysis

Follows the research-plan analysis section and the mentor's request to test interactions.

- RQ1: factorial ANOVA per metric on nominal data, with strategy and `N` as factors, all interactions, and seed as a blocking factor
- RQ2: factorial ANOVA per metric on failure data, with strategy, `N`, and failure type (random or targeted) as factors, all interactions, and seed as a block
- Use the decentralized strategy at `R_c = 8` in these models. Analyze the effect of `R_c` separately within the decentralized strategy and for `M_comm`
- Analyze the coordinator condition descriptively and with paired comparisons against nominal, because it is degenerate for two strategies
- Check residual normality and homoscedasticity with Shapiro-Wilk tests and residual plots; log-transform time and distance when needed. If assumptions still fail, use aligned rank transform ANOVA
- For significant interactions, compare strategies pairwise within each `N` and failure-condition cell: paired t-tests when differences are normal, otherwise Wilcoxon signed-rank tests, with Holm correction
- Report partial η² for ANOVA terms, and Cohen's d or rank-biserial correlation with 95% confidence intervals for pairwise comparisons. Interpret main effects only when related interactions are not significant
- After the main batch, check whether 95% confidence intervals are narrow enough to separate strategies
- Incomplete missions: analyze `R_comp` over all trials. Analyze `T_mission` and `C_fail` only on matched seeds where all compared runs complete, and report how many were excluded per cell
- Non-cooperative missions cannot complete after a drone failure, so under random and targeted failure `T_mission`, `D_total`, and `C_fail` compare centralized and decentralized only; non-cooperative resilience is assessed through `R_comp`

### Figures

1. Grouped bar plots of `T_mission` and `D_total` by strategy under nominal, random, targeted, and coordinator failure
2. Box plots of completed tasks per drone, showing workload distribution
3. Scaling curves of total transmitted bytes against `N`, comparing centralized broadcasts and decentralized auction-consensus rounds at each `R_c`

Add a figure for `R_comp` under failure if it is needed to answer RQ2.

## Engineering practices

- Code structure: use a clear class-based scaffolding with strict separation of concerns. Each module owns one responsibility, and components interact through small, typed interfaces (dataclasses for state and configuration, an abstract `AllocationStrategy` base class implemented by each strategy). Keep simulation, allocation, communication, failure, experiment, and analysis code independent so that each can be read and tested in isolation
- Lean testing: tests are wanted and must be part of the deliverable. Write tests for each component alongside or before its implementation, focused on behavior rather than trivial accessors. Do not run the test suite after every small modification; run the relevant tests when a component or self-contained step is complete, and the full suite before committing or reporting a step as done
- Required tests: deterministic runs for the same seed and configuration; identical initial states, noise realizations, and failure selections across strategies; target completion at the observation threshold; unique task ownership after consensus; auction reach limited to the component; deterministic tie-breaking; lease expiry and re-auction; centralized silence detection; coordinator failure behavior; failed drones cannot move or receive tasks; incomplete missions reported as incomplete; message byte counting; collision-free flight in a reference scenario
- Add `.github/workflows/simulator.yml`: on push and pull request, run `uv sync --locked`, the test suite, and a short reference simulation from `simulator/`
- Numba: profile representative trials before moving measured numerical hot spots into `@njit` kernels in a dedicated module. Kernels must remain deterministic, match the reference within floating-point tolerance, and have focused tests. Keep the upstream package unmodified and retain NetworkX for graph semantics. Recheck distances near sensing, communication, and collision thresholds with the original NumPy norm so rounding does not change boundary decisions
- Record the Git commit and configuration hash in every result row

## Project layout

```
simulator/
  pyproject.toml, uv.lock, PLAN.md, README.md, WORK-QUEUE.md
  configs/              pilot, main and example batch configurations
  src/drone_swarm_sim/
    __main__.py         single-trial command line
    sim/                simulation core
      world.py          scenario generation and upstream World integration
      kernels.py        compiled distance and sensing checks
      sensing.py        observations and fusion
      comms.py          graph, flooding, message accounting
      failures.py       failure selection and triggers
      metrics.py        trial metrics
      recording.py      event and trajectory recording
      trial.py          trial loop
    strategies/         base.py, non_cooperative.py, centralized.py, decentralized.py
    experiments/        batch.py (batch runner), pilot.py, sensitivity.py
    analysis/           summary.py (descriptive analysis and figures), inference.py
    visualization/      replay.py and replay.html (browser replay), video.py
    demos/              arrival.py, strike.py (illustrative, not research strategies)
  tests/
  results/              trials.csv, analysis summaries, figures
```

`README.md` documents commands for one trial, browser replay, the pilot, the main experiment, the sensitivity sweeps, and the analysis.

## Implementation sequence

1. Add direct dependencies and a smoke test for seeded scenario creation and `World.step()`
2. Implement scenario generation, the trial loop, movement, collisions, and the hover behavior
3. Implement sensing, fusion, and completion
4. Implement the non-cooperative and centralized strategies with heartbeats and silence detection
5. Implement communication graphs, flooding, message accounting, and the decentralized auction with leases and consensus
6. Implement failure selection and injection for all four conditions
7. Add the experiment runner, event logs, CSV output, and CI workflow
8. Run the pilot, tune and freeze parameters, perform the power check, profile, and record the frozen configuration
9. Run the main experiment and sensitivity sweeps
10. Run the analysis and generate figures
11. Update the final report: method as implemented, results, discussion with validity and limitations, deviations from the research plan, and AI-tool usage

Commit each self-contained step with a conventional commit message, as described in `AGENTS.md`.

## Current status

Updated 2026-11-26 after the simulator fixes:

- The simulator, the three strategies, all failure conditions, recording, the batch runner, and the analysis are implemented; the full test suite passes
- Decisions 10–13 below are implemented: progress-triggered failures, the consensus-based decentralized auction with capacity one, the shared battery-weighted cost, and velocity damping in the movement adapter
- The provisional pilot in `results/pilot-provisional-20261126/` predates these fixes and is superseded; it documents why the fixes were needed
- Pilot settings (movement weights, damping, sensing, heartbeat, timeout, `d_max`, run limits, and seed count) remain provisional until a clean pilot is reviewed and approved
- `WORK-QUEUE.md` lists the remaining validation, pilot, and batch steps

### Numba profiling and timing

Baseline profiles used commit `fd08431`, seed 100, `N = 20`, 200 steps,
default movement and sensing settings, all three strategies, nominal and
targeted failure at step 80, and decentralized radii 8 and 16. The targeted
trials include the nominal reference run needed for failure selection.
`cProfile` identified repeated scalar `numpy.linalg.norm` calls in collision
spacing, sensing, and communication graphs. For example, the nominal
non-cooperative profile spent 0.141 s cumulative in spacing out of 0.229 s;
the nominal centralized profile spent 0.321 s cumulative in norm calls out of
0.768 s. In the nominal decentralized radius-8 profile, JSON encoding used
3.311 s self time out of 7.455 s, while information rounds and heartbeat
handling took 3.283 s and 3.258 s cumulative, respectively. Profile timings
include instrumentation overhead and are not benchmark timings.

The chosen kernels accelerate distances and sensing, while retaining NetworkX,
the existing consensus updates, and exact message accounting. Message
serialization remains the principal decentralized cost; compiling consensus
was not selected because the profiles show that encoding dominates and the
existing ordering and serialized payloads must be preserved. Kernel arithmetic
is compiled without fast math. A NumPy recheck near range and collision
thresholds preserves the original boundary decisions.

The following wall-clock ratios compare the mean of two unprofiled warm runs
against the baseline on the same two-vCPU AMD EPYC 9V74 environment, Python
3.11.18, NumPy 2.4.6 and Numba 0.68.1. Compilation and interpreter startup are
excluded. These short, single-seed engineering measurements are not estimates
of pilot or main-batch performance.

| `N` | Strategy | `R_c` | Nominal speedup | Targeted speedup |
|---|---|---|---|---|
| 5 | Non-cooperative | N/A | 1.19 | 1.23 |
| 5 | Centralized | N/A | 1.50 | 1.40 |
| 5 | Decentralized | 8 | 1.13 | 1.09 |
| 5 | Decentralized | 16 | 1.23 | 1.16 |
| 10 | Non-cooperative | N/A | 1.57 | 1.47 |
| 10 | Centralized | N/A | 2.74 | 1.55 |
| 10 | Decentralized | 8 | 1.10 | 1.06 |
| 10 | Decentralized | 16 | 1.03 | 1.14 |
| 20 | Non-cooperative | N/A | 2.25 | 2.19 |
| 20 | Centralized | N/A | 3.17 | 3.02 |
| 20 | Decentralized | 8 | 1.07 | 1.04 |
| 20 | Decentralized | 16 | 1.05 | 1.06 |

All 24 timed trial results matched the baseline within `1e-12` absolute and
relative tolerance. Six additional trials, up to 1,000 steps, matched in
results, non-message events and sampled trajectories, including a completed
single-drone mission and targeted failures. Message counts and byte totals
were included in the result comparisons. One way to profile an individual
trial from `simulator/` is:

```sh
uv run python -m cProfile -s cumulative -m drone_swarm_sim --seed 100 --drones 20 --steps 200 --strategy decentralized --communication-radius 8 --failure targeted --failure-step 80
```

## Remaining work

See `WORK-QUEUE.md`.

## Known deviations from the research plan

Each must be stated in the final report.

- The simulator builds on an existing open-source package instead of being written from scratch
- Velocity damping is added to the upstream movement model so drones settle at targets instead of orbiting them
- Messages have no loss or latency, and the centralized station reaches every drone regardless of distance
- The decentralized strategy is a single-assignment consensus-based auction (CBAA style) instead of an announce, bid, and award protocol: bids are written locally and winners agreed by neighbor-to-neighbor max-consensus, so no drone uses information it has not received
- Each decentralized drone holds one task at a time, as in the centralized strategy
- Decentralized fusion exchanges versioned, source-specific cumulative observation summaries to reconstruct pooled evidence without double counting
- Failures are triggered by mission progress (after one third of the tasks) rather than at a fixed time
- Only one drone fails in the random condition, rather than several dropouts. This applies to the draft report; harsher failures are planned for the final version (see `WORK-QUEUE.md`)
- Communication radii are 2, 4, and 8 instead of a range up to 16, because the swarm is fully connected at 8 in this arena
- The main experiment uses 40 seeds instead of 30, following the pilot power check (34 pairs for d = 0.5)
- Under drone failure, mission time and failure cost compare only centralized and decentralized, because non-cooperative missions cannot complete
- Targeted failure picks the most central drone in the initial graph, with ties broken by distance spread and ID, rather than by workload
- Battery affects only costs, for both the centralized and decentralized strategies; drones do not run out of energy
- Kernel compilation uses Numba for profiled hot spots; Taichi is not used
- Continuous delivery from tagged versions is not implemented; results are traceable through the recorded commit and configuration hash

## Open questions

Ask the user before relying on these. The defaults let work continue until answered.

1. **Coordinator condition for non-centralized strategies:** decided: treat it as nominal, because these strategies have no coordinator
2. **Behavior after station loss:** decided: drones fall back to local fusion of their own observations and can still complete targets. After finishing its assigned targets, a drone pursues the nearest target it does not know to be completed; duplicated work is allowed and counted
3. **Distributed fusion:** decided and implemented as source-tagged cumulative evidence exchange. Each drone stores per-target cumulative observation sums and counts indexed by observation-source drone. Changed summaries propagate one neighbor hop per simulation step. Recipients replace a source summary only when its count is newer and do not echo it immediately to the sender, preventing repeated messages from double-counting observations. Messages are counted only when they carry changed entries. New links exchange previously learned summaries. A target completes when the owner's pooled information reaches `1 / u*²`; completion spreads through the assignment consensus. Evidence held only by a failed drone is lost unless already shared
4. **Sensing, heartbeat, and battery parameters:** confirm the proposed `R_s`, `σ`, `u*`, `h`, `τ`, `d_max`, and `damping_rate` after the pilot
5. **Smallest effect of interest:** decided: `d = 0.5`, from the research plan
6. **Compute budget:** decided: the main batch may run over full nights on the user's laptop. If that is not enough, fan out trials in parallel on Modal CPU containers. GPU use is considered only if the simulator is rewritten in vectorized form, which is not planned
7. **Aligned rank transform ANOVA:** decided: use R's ARTool package (Wobbrock et al., 2011; Elkin et al., 2021), called from the analysis on exported data. R is needed only if a model reports `rank_fallback_required`
8. **AI prompt log:** decided: keep `ai-log.md` at the repository root with one entry per session: date, tool, purpose, and outcome
9. **Committed results:** decided: commit `trials.csv`, analysis summaries, and figures, but not event logs or trajectories. No experiment-tracking tool such as MLflow is used
10. **Failure timing:** decided (2026-11-26): progress-triggered injection after each trial's own `ceil(K/3)`-th completion, replacing the fixed per-size `T_f`. Targeted ties break by smallest sum of distances to other drones, then lowest ID, without the nominal reference run
11. **Decentralized protocol:** decided (2026-11-26): a single-assignment consensus-based auction (CBAA style) with local bidding, lease gossip and neighbor-to-neighbor max-consensus, replacing announce, routed bid, award and the forest-based consensus that relied on component-wide knowledge
12. **Decentralized capacity:** decided (2026-11-26): one task per drone, matching the centralized strategy; the unlimited route queue is removed from the research configuration
13. **Battery-weighted cost:** decided (2026-11-26): both centralized and decentralized use `distance / max(1 - d_flown / d_max, 0.05)`, with `d_max` calibrated from a pilot run with the battery term disabled

Decisions 10–13 are implemented and described in the sections above.
