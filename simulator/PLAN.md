# Drone task-allocation simulator plan

## Goal and scope

Compare fixed, centralized, and decentralized task allocation in a reproducible 2D drone-swarm simulation. The primary outcomes are mission duration and task completion under nominal operation and drone failure.

This is an abstract simulation study, not validation of real flight dynamics, hardware, sensing, or deployment. Reuse the upstream movement model without claiming that it represents physical FPV drone flight.

## Source and environment

- Base simulator: [EmirhanCalik/swarm-drone-sim](https://github.com/EmirhanCalik/swarm-drone-sim)
- License: MIT
- Pinned source commit: `f15e73d7147946f0a63ce03bc63b736f0908489c`
- Reuse its `World`, `SwarmState`, and `SimulationConfig` APIs and seeded 2D movement model
- Keep the upstream package unmodified. Implement task scheduling, the experiment runner, and analysis in this project
- The upstream assignment helpers require equal numbers of drones and targets. Use SciPy's rectangular assignment solver directly for centralized batches, and declare SciPy as a direct project dependency
- The upstream code has no task-completion loop, communication model, or failure recovery
- Manage the environment with uv. Keep the Git dependency pinned in `pyproject.toml` and `uv.lock`, use the Python 3.11 development pin, and keep the project compatible with Python 3.10+
- Declare libraries as direct dependencies whenever project code imports them directly

## Algorithm references

- Use `smith1980` for the Contract Net Protocol, `dias2006` for market-based multi-robot coordination, and `tavares2022` for decentralized auction/consensus methods
- The references are in `research-plan/II2202-research-plan.bib`; verify the sources and cite only the methods actually used

## Experiment specification

- Swarm sizes: 5, 10, and 20 drones
- Tasks: two stationary targets per drone (`K = 2N`) so workload can vary and reallocation after a failure is observable
- Initial states: generate drone positions with `World.random_swarm(config, N, seed)` and shift them 10 units left. Generate `K` deterministic grid targets with the upstream `offsets_for("grid", K, spacing=2.2)` helper and shift them 10 units right so none are initially complete. Reuse the exact same positions and targets for all strategies in a paired trial
- Task completion: a target is complete when an active drone comes within 0.5 simulation units of it
- For each drone, set `World.task_targets` to its current task target. Keep idle drones stationary by setting their target to their current position. Tune task-seeking weights in the pilot while retaining the collision-avoidance safety layer, then freeze the configuration before the main runs
- Strategies:
  - **Fixed greedy:** at mission start, assign each target in ID order to the drone with the fewest assigned tasks, choosing the closest drone among ties. Each drone follows its assigned targets in nearest-next order. Do not reassign tasks after a failure
  - **Centralized Hungarian:** globally match idle drones to pending targets by total travel distance with `scipy.optimize.linear_sum_assignment` whenever assignments are needed. Recompute after task completion or failure
  - **Decentralized auction:** process pending tasks in ID order. The nearest active drone announces each task to its connected component. Eligible idle drones bid their distance to the task; the lowest bid wins, with ties broken by drone ID. A drone may hold only one unfinished task at a time
- Communication graph: undirected; two active drones are neighbors when their distance is at most the communication range. Use ranges 4, 8, and 16 simulation units for auction runs
- Auction reach: only idle drones in the announcer’s connected component may bid. If there is no eligible bidder, leave the task pending and retry at the next allocation event
- Auction announcements flood the connected component over a deterministic breadth-first spanning tree; count each edge transmission once. Use explicit `announce`, `bid`, and `award` payloads with stable JSON serialization
- Failure conditions: no failure, one randomly selected drone failure, and one targeted failure of the highest-degree drone in the initial graph at the reference range of 8 units. Break centrality ties by lowest drone ID. Use the same failed drone for all strategies and auction ranges in a matched trial
- Failure timing and maximum run length: use separate pilot seeds 100–104 to choose these per swarm size; freeze the values before the main experiment and apply them to all strategies and seeds
- Main repetitions: 30 paired seeds, numbered 0–29, per experimental condition
- The coordinator itself is not a failure target in this experiment. Do not claim conclusions about coordinator-loss resilience

## Trial behavior and measures

Implement a local trial loop that assigns tasks, advances `World.step()`, detects task completion, injects failures, and requests reassignment when appropriate. Preserve stable drone IDs when removing failed drones from the active `SwarmState`. A failed drone stops moving and cannot receive tasks; its unfinished tasks return to the pending set for methods that support recovery.

Record one row per trial with the seed, swarm size, strategy, communication range, failure condition, completion status, and:

- Mission-completion time
- Task-completion rate at the run limit, defined as completed tasks divided by `K`
- Total distance traveled, summed over each drone’s path up to task completion or failure
- Failure cost, `(T_failure - T_nominal) / T_nominal`, paired by strategy, swarm size, seed, and auction range when both runs complete
- Workload balance, the sample standard deviation divided by the mean of completed tasks per active drone; report as undefined with fewer than two active drones or when the mean is zero
- Task-allocation message count and byte volume: fixed greedy uses no coordination messages; centralized allocation sends one state report per active drone and one assignment per matched drone at each planning event; auctions count announcements, bids, and awards per transmitted graph hop. Measure payload size as UTF-8 bytes of sorted, compact JSON
- Minimum pairwise distance and collision count as simulation checks

If a mission is incomplete at the run limit, mark it incomplete and report its completion rate. Do not treat the run limit as a successful mission-completion time. Define failure cost only for comparable completed runs and report incomplete cases separately.

## Implementation sequence

1. Inspect the pinned upstream APIs and tests; add a smoke test for seeded scenario creation and `World.step()`
2. Create a `src/drone_swarm_sim` package with separate modules for allocation, trial execution, experiment configuration, and analysis
3. Implement deterministic drone/target generation and a shared interface for the three strategies
4. Implement task completion, per-drone task queues, failure injection, active-drone removal, communication-graph eligibility, and auction message accounting
5. Add unit tests for deterministic runs, unique task ownership, target completion, failure handling, auction reach, tie-breaking, and incomplete missions
6. Run the pilot, select and record fixed failure timing and run limits, then run the paired main experiment
7. Save raw trial data as CSV; generate summary tables and figures from that data
8. Compare strategies across swarm sizes and failure conditions using paired seeds, with seed as a block. Use factorial analysis as planned, check its assumptions, and report effect sizes, 95% confidence intervals, and Holm-corrected pairwise comparisons. Analyze communication-range effects within the auction strategy
9. Update the final report to describe what was implemented and run, including deviations, assumptions, and limitations

## Project outputs

- Reproducible source code and tests under `simulator/`
- Documented commands for one trial, the pilot, the full experiment, and analysis
- Machine-readable raw trial results and analysis summaries under `simulator/results/`
- Figures for mission duration/task completion, failure response, and communication overhead
- A final report whose research questions and conclusions match the collected evidence

## Acceptance criteria

- `uv sync --locked` succeeds from a clean checkout
- A trial is deterministic for the same configuration and seed
- All strategies receive identical initial states, targets, and matched failure selections
- Every task has at most one active owner; failed drones cannot move or receive tasks
- The auction respects communication reach and resolves equal bids deterministically
- Incomplete missions, collisions, and failed allocations are reported explicitly rather than silently treated as success
- Tests cover upstream integration and all allocation/failure behavior introduced here
- Documented commands rerun the experiment and regenerate its results and figures
