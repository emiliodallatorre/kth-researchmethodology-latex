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
- `gerkey2004`, `aziz2022`: MRTA taxonomy and centralized versus decentralized trade-offs
- `reynolds1987`: flocking rules used by the upstream movement model

## Simulated world

### Drones and movement

- Swarm sizes `N ∈ {5, 10, 20}`
- Initial positions from `World.random_swarm(config, N, seed)`, shifted 10 units left. Each drone has a stable integer ID `0..N-1`
- Acceleration combines task seeking with separation, alignment, and cohesion, matching the research-plan model `a = w_t a_task + w_s a_sep + w_a a_align + w_c a_cohesion`. Keep the upstream safety layer
- Tune `seek_weight`, `alignment_weight`, and `cohesion_weight` in the pilot so drones reliably reach targets; freeze them before the main experiment and report them in the appendix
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
- For non-cooperative and central fusion, the fused estimate is the mean of the observations available at the fusion point. Its standard uncertainty is `σ / sqrt(n)`. The task completes when this uncertainty is at most the threshold `u*`, that is, when `n ≥ ceil((σ / u*)²)`. Decentralized information consensus uses the conservative rule below
- **Proposed default:** `R_s = 1.0`, `σ = 0.5`, `u* = 0.1` (25 observations, about 2 s of dwell)
- Fusion point by strategy:
  - Non-cooperative: each drone fuses only its own observations of its own assigned targets
  - Centralized: drones report observations to the station in periodic state broadcasts; the station fuses and declares completion
  - Decentralized: drones fuse observations through iterative source-tagged evidence exchange; see open question 3
- Record the fused estimate at completion and compute localization RMSE against ground truth over completed tasks, reporting the number of tasks included

### Communication graph

- Undirected graph over active drones; an edge exists when distance is at most `R_c`
- `R_c ∈ {4, 8, 16}` for the decentralized strategy; `R_c = 8` is the reference level
- The centralized station reaches every active drone regardless of distance. Range affects only decentralized communication
- Build graphs with NetworkX or an equivalent tested implementation; use breadth-first trees with neighbors visited in ID order for deterministic flooding

### Heartbeats and messages

- Every active drone emits a heartbeat every `h` seconds. A drone or the station declares another drone failed after not hearing from it for `τ` seconds
- **Proposed default:** `h = 0.4 s` (5 steps), `τ = 3h`
- Count every message and its payload size as UTF-8 bytes of compact JSON with sorted keys. Message types: `heartbeat`, `state_report`, `assignment`, `completion`, `announce`, `bid`, `award`, `consensus`, `observation`
- Multi-hop messages count one transmission per graph hop
- Report `M_comm` as total messages and bytes, also normalized per task

## Allocation strategies

### Non-cooperative baseline

- At mission start, assign each target in ID order to the drone with the fewest assigned targets, breaking ties by shortest distance and then lowest drone ID
- Each drone visits its targets in nearest-next order and fuses only its own observations
- No messages, negotiation, failure detection, or reassignment. Targets of a failed drone remain incomplete

### Centralized baseline

- A central station receives a `state_report` from every active drone at each heartbeat period, containing position, status, and new observations
- At each planning event, the station globally matches idle drones to pending targets by Euclidean distance with `linear_sum_assignment`, then sends one `assignment` per matched drone
- Planning events: mission start, a task completion, and a drone declared failed after silence of `τ`
- A failed drone's task returns to the pending set only after the station detects it
- While the station is active it is the only fusion point and declares completions; after station loss drones use their own observations, including observations collected before the loss

### Decentralized auction with consensus

The protocol follows the research plan: task announcement, bid computation, winner selection with a lease, consensus verification, and heartbeat-based failure recovery.

- Every drone knows all target positions at mission start and maintains a local assignment table: `task_id → (status, epoch, owner, bid, lease_renewed_at)`. `epoch` starts at 0 and increments each time the task is re-auctioned after being orphaned
- **Announcement:** at mission start and at each heartbeat period, in each connected component, the active drone nearest to each locally unassigned or orphaned task announces it to its component by flooding
- **Bid computation:** each active drone in the component bids the marginal flight distance of appending the task to its current route: the distance from the end of its route, or its current position when idle, to the task. This includes current workload through route length. Battery enters the bid as decided in Phase 2
- **Winner selection and award:** the announcer selects the lowest bid, breaking ties by lowest drone ID, and floods an `award`. The award is a lease that the owner renews in each heartbeat
- **Consensus verification (max-consensus):** following the winning-bid consensus in `tavares2022`, each table entry is reduced with a max operation over a fixed total order. Entry priority key, compared lexicographically: `(completed, epoch, -bid, -owner_id, lease_renewed_at)`, so completed status dominates, then the newest auction epoch, then the lowest bid, then the lowest drone ID, then the newest lease renewal for the same owner
  - At each heartbeat period, run synchronous max-consensus rounds over deterministic breadth-first forests rooted at the drones that hold each maximum entry. A sender batches only changed entries for its tree children; each transmission advances one graph hop, and unchanged entries are not retransmitted
  - The current implementation selects the maximum and forest roots using component-wide table knowledge without counting how that knowledge is obtained. It is an unresolved communication-accounting limitation, not yet a validated distributed protocol
  - Repeat rounds until no entry changes in a round, which takes at most the diameter of the connected component. Record the number of rounds per heartbeat period
  - Because max is idempotent, commutative, and associative, all drones in a connected component then hold the same winner for every task, which gives conflict-free assignment within the component
  - A drone that is no longer the consensus winner of a task drops that task from its route
- **Failure recovery:** if a task lease is not renewed within `τ`, any drone holding that table entry marks it orphaned, and the task is re-auctioned at the next announcement round with its epoch incremented, so the new award outranks the stale entry in max-consensus
- Disconnected components may assign the same task independently. Consensus resolves these conflicts when components reconnect; count them as conflicts rather than suppressing them
- Process announcements in task ID order within a round
- Record auction rounds, re-auctions, conflicts detected, and conflicts resolved

## Failure conditions

- **Nominal:** no failure
- **Random:** one drone, selected with `numpy.random.default_rng([seed, 7])`, fails at `T_f`
- **Targeted:** the highest-degree drone in the initial communication graph at `R_c = 8` fails at `T_f`, with ties broken by most remaining assigned targets in a nominal non-cooperative reference trial at `T_f`, then lowest drone ID. The common reference preserves paired failure selection across strategies and ranges
- **Coordinator:** the centralized station fails at `T_f`. Afterwards there are no state reports, central fusion, or station assignments; drones fall back to local fusion of their own observations and can still complete targets (see open question 2). The non-cooperative and decentralized strategies have no coordinator, so this condition equals nominal operation for them. Report it separately from the random-versus-targeted model
- The failed drone is the same for every strategy and range in a matched trial. A failed drone stops, leaves the communication graph, and cannot receive tasks
- If the mission finishes before `T_f`, do not inject the failure; flag the trial as `failure_injected = false`
- **Proposed default for `T_f`:** per swarm size, the median time, over pilot nominal runs of all strategies, at which one third of tasks are complete, rounded to a simulation step
- **Proposed default run limit:** per swarm size, three times the longest nominal completion time in the pilot

## Trial loop

Run each step in this order:

1. Inject scheduled failures at the current time
2. At heartbeat periods: exchange heartbeats, state reports, and assignment consensus messages; run failure detection
3. Run allocation events for the strategy
4. Set `World.task_targets` from each active drone's current target or hover point
5. Call `World.step()`
6. Accumulate distance, check collisions, and record minimum separation
7. Collect observations, run one decentralized information consensus round, and mark completions; advance each owner's route
8. Stop when every target is complete or the run limit is reached

## Experiment design

- Factors: strategy (3), swarm size (3), failure condition (4), and communication range (3, decentralized only)
- Simulation units: 5 per seed (`non_cooperative`, `centralized`, and `decentralized` at each of three ranges) × 3 sizes × 4 failure conditions
- Main experiment: seeds 0–29, paired across all strategies
- Pilot: seeds 100–104 on all conditions. Use it to tune and freeze movement weights, `T_f`, the run limit, sensing parameters, and heartbeat parameters
- Power check from the research plan: estimate the standard deviation of paired differences for `T_mission`, `C_fail`, and `R_comp`; recompute the seeds needed to detect `d = 0.5` with two-sided α = 0.05 and power 0.80. If more than 30 seeds are needed, increase the count within the compute budget and document the justification
- Sensitivity sweeps: at `N = 10`, nominal and targeted failure, 10 seeds, vary one parameter at a time around the frozen values: `σ`, `R_s`, `τ`, and `seek_weight`. Report them in an appendix

## Recorded data

One CSV row per trial, at `simulator/results/trials.csv`:

- Identifiers: seed, `N`, strategy, `R_c`, failure condition, failed drone ID, `failure_injected`, code version (Git commit), configuration hash
- `completed`, `T_mission` (empty when incomplete), `R_comp = completed tasks / K`, `D_total` (sum of active-drone path lengths up to completion or failure)
- Workload CV: sample standard deviation divided by mean of completed tasks per drone active at the end; empty with fewer than two active drones or zero mean
- `M_comm` messages and bytes, total and per task, plus counts by message type
- Localization RMSE and the number of tasks contributing to it
- Duplicate local completions after station loss
- Collision count, minimum pairwise distance, safety-layer overrides
- Auction rounds, re-auctions, conflicts, and failure-detection latency

Time-stamped event logs per trial, as JSON Lines: task assignments, observations summary, completions, messages, auction events, heartbeats, failures, and detections. Store trajectories every 5 steps as compressed NumPy files. Event logs and trajectories are regenerable and are not committed.

`C_fail = (T_failure - T_nominal) / T_nominal` is computed during analysis by pairing on strategy, `N`, seed, and `R_c`, only when both runs complete.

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

## Local session handoff

The headless simulator, all three allocation strategies, failure conditions,
recording, batch runner, and analysis scaffolding are implemented. The batch
runner supports resuming clean-code batches and the analysis checks completeness
for batches with a `batch.json` descriptor. CI is configured for pushes and pull
requests. These features are an implementation foundation, not validation of
the experiment.

The offline browser replay is implemented; see `README.md` for export
commands. It plays back recorded positions and events without changing the
headless simulator. Use it to assess movement, target localization, allocation,
and failure recovery with the user before tuning the pilot settings.

The remaining experimental work is planned in [Remaining work](#remaining-work).

`configs/pilot-nominal.example.json` is a provisional nominal-only candidate,
not the complete pilot or a frozen configuration. In one exploratory scenario
with seed 100, 20 drones, decentralized range 16, and seek/alignment/cohesion
weights 1.0/0.1/0.05, 37 of 40 tasks completed within 3,000 steps at sensing
radius 1.0, while all 40 completed in 1,904 steps at radius 1.2. This single
comparison does not validate either setting. The cloud pilot was stopped early;
its partial output is outside the repository, is not a completed dataset, and
predates the metadata required for resume. Start a new local pilot.

For long batches, use a committed simulator version and a clean source and
dependency tree. Resume with the same configuration, commit, and recording mode;
an interrupted trial is rerun and its orphaned recordings are retained. Run
outputs are not a substitute for reviewed experimental settings. Information
already shared through decentralized consensus remains with survivors after a
failure or ownership change; information held only by a failed drone is lost.
Network disconnection can still be mistaken for failure.

## Current status

Updated 2026-11-26 after implementing source-tagged fusion and analysis safeguards:

- Station-loss local fallback, source-tagged information fusion, battery-aware decentralized bids with provisional `d_max = 100`, and the targeted-failure workload tie-break are implemented
- The source-tagged fusion implementation is covered by focused tests. It replaces the prior Metropolis averaging because averaging diluted precision as the connected component grew. Neighbors exchange changed cumulative evidence; receivers merge by source and observation count, and suppress immediate reverse echoes, preventing repeated consensus messages from double-counting observations
- Assignment max-consensus sends changed entries over deterministic breadth-first forests, and the full simulator suite passes with 138 tests
- The consensus forest currently relies on unaccounted component-wide winner knowledge. The auction also selects the nearest announcer using component-wide positions and uses graph-derived paths and flood trees without accounting for their discovery. Decentralized communication costs must not be used as validated protocol overhead until these assumptions are resolved
- A bounded N=20 diagnostic completed 40/40 targets in 2,091 steps with no collisions; sparse updates reduced communication from 1.09 GB to 40.3 MB and runtime from 42.4 to 7.9 seconds. This diagnostic is not pilot evidence
- The analysis now excludes scheduled random/targeted/coordinator failures that were not injected, preserves no-coordinator strategies as nominal controls for coordinator loss, audits skipped injections, and supports single-size factorial analyses for the planned sensitivity batches
- The analysis invokes the planned R ARTool mixed-effects fallback when parametric assumptions fail. Running that fallback requires `Rscript` and the `ARTool` R package
- The targeted-failure tie-break counts remaining targets from a nominal non-cooperative reference run up to `T_f`, so every strategy loses the same drone in a matched trial. Report this as a deviation from the plain "most assigned targets" wording
- Unresolved decentralized limitations: information held only by a failed drone is lost, and a disconnection is indistinguishable from a failure
- The committed nominal pilot predates source-tagged fusion. Its 75 trials are useful for diagnosing the prior implementation, not as pilot evidence for the current algorithm
- A later provisional dirty-code nominal pilot completed 75/75 missions with zero recorded collisions. A matched 300-trial pilot also had zero recorded collisions; its decentralized targeted-failure condition had one incomplete mission in 45. These pilots do not validate the current communication accounting
- Candidate failure steps for N=5/10/20 are 198/252/163, with run limits 2514/3633/8028. At those failure steps, centralized missions finished before injection in 4/5, 4/5, and 1/5 seeds respectively. No random or targeted mission-time seed remains fully matched across all strategies, owing to skipped injections and incomplete missions. Review any change to the timing rule before the main batch
- The largest observed nominal per-drone flight distance was about 353, suggesting `d_max` about 706 under the planned twice-maximum rule versus the provisional 100. This change affects bids and requires renewed pilot validation
- The paired power check suggests 34 pairs for a standardized effect of 0.5 in a simple paired test, compared with the planned 30 seeds. Nominal completion-rate cells have zero variance, so their required seed count cannot be estimated from these data
- Prior quick check, nominal, seeds 100–101, 1500 steps, `R_s = 1.2`, completion rate under Metropolis averaging:

| `N` | Centralized | Decentralized before Phase 2 | Decentralized after Phase 2 |
|---|---|---|---|
| 5 | 1.0 | 0.0 | 0.0 |
| 10 | 0.85–0.95 | 0.0 | 0.0 |
| 20 | 1.0 | 0.45–0.50 | 0.20–0.40 |

- Remaining Phase 1 checks: investigate the incomplete decentralized failure case and establish an implementable, accounted-for decentralized communication protocol before a clean repeat pilot
- Numba is implemented ahead of the pilot: compiled pairwise distances support collision and communication checks, and a compiled range kernel supports sensing. Tests compare against scalar references and recorded trials were compared with the pre-Numba implementation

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

This section covers the simulator, experiment, and statistical work still needed to answer RQ1 and RQ2. Report work, including figures and the interpretation of H1 and H2, is out of scope here. Each phase ends with a check; do not start the next phase until the check passes or the user accepts the deviation.

### Phase 1: validate behavior with the replay

- Record nominal trials with seeds 100–104 for `N ∈ {5, 10, 20}` and all three strategies, using the provisional settings in `configs/pilot-nominal.example.json`
- Review representative replays with the user: movement toward targets, hovering when idle, sensing and localization, allocation changes, and recovery after random, targeted, and coordinator failure
- Investigate and fix any behavior that looks wrong before tuning; add a focused test for each fixed bug
- Check: nominal missions complete without collisions for all three swarm sizes, which is the research-plan milestone that remains open

### Phase 2: resolve open decisions

- The [open questions](#open-questions) that affect the code are answered; implement decisions 2 and 3: the station-loss local fallback in the centralized strategy and explicit consensus fusion in the decentralized strategy, each with focused tests
- Close the two deviations the user chose to fix, with focused tests:
  - Battery in bids (formula confirmed by the user): each drone tracks a battery fraction `b = 1 - d_flown / D_max`, where `d_flown` is its cumulative flight distance and `D_max` is a nominal flight range. Decentralized bids become marginal distance divided by `max(b, 0.05)`. Drones never stop because of battery. `D_max` is a configuration parameter with a provisional default of 100 distance units; the pilot sets it to twice the longest per-drone flight distance in nominal runs, and it is frozen with the other parameters
  - Targeted failure: keep the highest-degree drone in the initial graph at `R_c = 8`, and break ties by most assigned targets at `T_f`, then lowest drone ID
- Several random dropouts stay out of scope
- Review the decentralized limitations listed in the handoff: fused observations not transferred after an ownership change, buffered observations lost on failure, and disconnection mistaken for failure
- Check: every decision is recorded in this plan, and the code and tests match it

### Phase 3: pilot

- Tune movement weights, `R_s`, `σ`, `u*`, `h`, `τ`, and `D_max` so missions complete reliably without collisions; record each change and its reason
- Run the nominal pilot from a clean, committed version, then derive candidate failure steps and run limits with `drone_swarm_sim.experiments.pilot`
- Run the failure pilot with random, targeted, and coordinator conditions on seeds 100–104
- Profile one `N = 20` trial with Numba enabled and estimate the main-batch wall-clock time against the agreed compute budget
- Run the power check with `drone_swarm_sim.analysis.summary --power-check` on the pilot data for `T_mission`, `C_fail`, and `R_comp`
- Check: the number of seeds is justified, the batch fits the compute budget, and the user approves the settings

### Phase 4: freeze the configuration

- Write `configs/main.json` with seeds 0 to at least 29, all strategies, swarm sizes, communication ranges, and failure conditions, and the tuned parameters
- Write `configs/sensitivity-base.json` and `configs/sensitivity-values.json` around the frozen values
- Commit the configurations and tag the simulator version used for the main batch
- Check: a short dry run of the main configuration with one seed completes and passes the analysis completeness check

### Phase 5: main experiment and sensitivity sweeps

- Run the main batch from the tagged, clean version without `--record`; resume with `--resume` after interruptions
- Record a small subset of trials separately for replay inspection of surprising results
- Generate and run the sensitivity configurations with `drone_swarm_sim.experiments.sensitivity`, each in its own output directory
- Check: every planned trial is present, all rows share one commit and configuration, and no run is dirty

### Phase 6: statistical analysis

- Run `drone_swarm_sim.analysis.summary` with `--inferential` on the main batch and on each sensitivity batch
- If any model violates parametric assumptions, the analysis runs the chosen ARTool aligned-rank mixed-effects ANOVA; verify the fallback against an environment with R and ARTool installed
- Check: the 95% confidence intervals are narrow enough to separate the strategies; if not, discuss adding seeds with the user

## Known deviations from the research plan

Each must be stated in the final report.

- The simulator builds on an existing open-source package instead of being written from scratch
- Messages have no loss or latency
- Decentralized fusion now exchanges versioned, source-specific cumulative information summaries to reconstruct pooled observation evidence without double counting. Changed summaries propagate one neighbor hop per simulation step; direct reverse echoes and empty messages are suppressed. This replaces the earlier conservative Metropolis-average implementation and changes communication payloads and experimental outcomes
- Assignment max-consensus sends changed table entries over deterministic breadth-first forests instead of retransmitting full tables over every edge. The winner and synchronous hop-by-hop convergence are preserved, but selecting the forest requires unaccounted component-wide knowledge, so communication measurements are not yet validated
- Only one drone fails in the random condition, rather than several dropouts
- Targeted failure picks the most central drone, using workload in a common nominal non-cooperative reference only to break ties, rather than allowing either criterion alone or using each strategy's own workload
- Battery affects only bids; drones do not run out of energy
- Kernel compilation uses Numba for profiled hot spots; Taichi is not used
- Continuous delivery from tagged versions is not implemented; results are traceable through the recorded commit and configuration hash

## Open questions

Ask the user before relying on these. The defaults let work continue until answered.

1. **Coordinator condition for non-centralized strategies:** decided: treat it as nominal, because these strategies have no coordinator
2. **Behavior after station loss:** decided: drones fall back to local fusion of their own observations and can still complete targets. After finishing its assigned targets, a drone pursues the nearest target it does not know to be completed; duplicated work is allowed and counted
3. **Distributed fusion:** decided and implemented as source-tagged cumulative evidence exchange. Each drone stores per-target cumulative information matrices and vectors indexed by observation-source drone, along with each source's observation count. Changed summaries propagate one neighbor hop per simulation step. Recipients replace a source summary only when its count is newer and do not echo it immediately to the sender, preventing repeated messages from double-counting observations. Messages are counted only when they carry changed entries. New links exchange previously learned summaries. A target completes when the owner's pooled information reaches `1 / u*²`; completion is flooded. Evidence held only by a failed drone is lost unless already shared
4. **Sensing, heartbeat, and battery parameters:** confirm the proposed `R_s`, `σ`, `u*`, `h`, `τ`, and `D_max` after the pilot
5. **Smallest effect of interest:** decided: `d = 0.5`, from the research plan
6. **Compute budget:** decided: the main batch may run over full nights on the user's laptop. If that is not enough, fan out trials in parallel on Modal CPU containers. GPU use is considered only if the simulator is rewritten in vectorized form, which is not planned
7. **Aligned rank transform ANOVA:** decided: use R's ARTool package (Wobbrock et al., 2011; Elkin et al., 2021), called from the analysis on exported data. R is needed only if a model reports `rank_fallback_required`
8. **AI prompt log:** decided: keep `ai-log.md` at the repository root with one entry per session: date, tool, purpose, and outcome
9. **Committed results:** decided: commit `trials.csv`, analysis summaries, and figures, but not event logs or trajectories. No experiment-tracking tool such as MLflow is used
10. **Failure timing:** decided (2026-11-26): progress-triggered injection after each trial's own `ceil(K/3)`-th completion, replacing the fixed per-size `T_f`. Targeted ties break by smallest sum of distances to other drones, then lowest ID, without the nominal reference run
11. **Decentralized protocol:** decided (2026-11-26): a single-assignment consensus-based auction (CBAA style) with local bidding, lease gossip and neighbor-to-neighbor max-consensus, replacing announce, routed bid, award and the forest-based consensus that relied on component-wide knowledge
12. **Decentralized capacity:** decided (2026-11-26): one task per drone, matching the centralized strategy; the unlimited route queue is removed from the research configuration
13. **Battery-weighted cost:** decided (2026-11-26): both centralized and decentralized use `distance / max(1 - d_flown / d_max, 0.05)`, with `d_max` calibrated from a pilot run with the battery term disabled

The fixes that implement decisions 10–13 are planned step by step in `WORK-QUEUE.md`. Until they are implemented, the sections above describe the previous implementation.
