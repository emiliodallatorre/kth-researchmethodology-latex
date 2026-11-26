# Simulator work queue

Scope: simulator code, experiments, analysis tooling, and generated results only. The final report is out of scope for this queue.

## Why the simulator needs fixes

The provisional pilot (`results/pilot-provisional-20261126/`, dirty code, seeds 100–104) showed four problems that prevent the experiment from answering RQ1 and RQ2:

- **Failure exposure:** the failure step per swarm size is the median one-third-completion step across all strategies. Slow decentralized runs push it late, so centralized missions finished before injection in 4/5 (N=5), 4/5 (N=10) and 1/5 (N=20) seeds. No random or targeted seed was matched across all strategies, so `C_fail` cannot be compared
- **Capacity confound:** decentralized drones append tasks to unlimited route queues and bid the marginal distance from the end of their route. After a drone wins one grid target, adjacent targets are cheap only for it, so one drone collects most tasks (workload CV about 1.1–1.4, mean mission time up to 10× centralized). Centralized gives each idle drone one task at a time. The comparison therefore mixes capacity with decentralization
- **Battery miscalibration:** decentralized bids divide by `max(1 - d_flown / d_max, 0.05)` with `d_max = 100`, while drones fly up to about 353 units, so bids saturate at 20×. Centralized uses no battery term
- **Oracle knowledge in the decentralized protocol:** consensus selects the winner and the forest roots with component-wide knowledge, the announcer is the drone nearest to the task using all positions, and bids and floods use graph-derived paths. Their discovery is never counted, so decentralized communication costs are not valid

Two smaller issues:

- **Distance inflation:** incomplete runs continue to the run limit while idle drones keep moving, so `D_total` grows with the run limit (for example 808 versus 234 for non-cooperative N=5 under random failure versus nominal)
- **One unexplained incomplete mission:** decentralized, targeted failure, N=5, seed 101, `R_c = 8`

## Decisions (taken with the user, 2026-11-26)

1. **Progress-triggered failure:** each failure trial injects its failure at the start of the step after the trial records its `ceil(K/3)`-th completed task, so all strategies are exposed at the same mission progress
2. **Consensus-based auction:** the decentralized strategy becomes a single-assignment consensus-based auction in the style of CBAA. Drones bid locally and agree on winners through neighbor-to-neighbor max-consensus. There is no announcer, no routed bid, and no use of component-wide knowledge
3. **Capacity 1:** each decentralized drone holds at most one task, matching the centralized strategy. The unlimited-queue variant is removed from the research configuration
4. **Shared battery-weighted cost:** both centralized and decentralized use `cost = distance / max(1 - d_flown / d_max, 0.05)`, with `d_max` calibrated from the new pilot

Each decision is a deviation from the research plan and must be reported as one.

## Fix plan

Work in this order: later steps depend on earlier ones, and each step ends with focused tests. Run the full suite at the end of each step and before committing.

### Step 1: progress-triggered failure injection

- [ ] Extend `FailureConfig` with a trigger: `progress` (inject after the trial records `ceil(K/3)` completions) and the existing `step` mode, kept for tests and demos. Make `progress` the research default and validate that exactly one trigger is set
- [ ] In `trial.py`, inject at the start of the step after the threshold completion is recorded, using the same completion record (`estimates`) for all strategies. Record the actual injection step and time in `TrialResult` and the CSV (`failure_step` becomes the observed step)
- [ ] Simplify targeted selection so it is strategy-independent and known before the trial: highest degree in the initial graph at `R_c = 8`, ties broken by smallest sum of distances to the other drones, then lowest drone ID. Remove the nested nominal non-cooperative reference run
- [ ] Keep random selection with `numpy.random.default_rng([seed, 7])`
- [ ] Coordinator loss uses the same progress trigger
- [ ] A mission that never reaches the threshold is not injected and stays flagged `failure_injected = false`; the audit keeps reporting it
- [ ] Update `pilot.py`: drop the candidate failure step, keep the run-limit candidate (three times the longest completed nominal trial per `N`), and report per-strategy one-third-completion times for information
- [ ] Update `experiment.py` config validation (`failure_steps` is no longer required for `progress`) and the configuration hash
- [ ] Update `analysis.py`: pair `C_fail` as before, and add the observed injection time to the failure audit
- [ ] Tests: the injection step equals the step after the threshold completion, for every strategy; the same drone is selected for all strategies in a matched trial; the targeted tie-break is deterministic; missions that end before the threshold are not injected; coordinator loss is triggered by progress

### Step 2: shared battery-weighted cost

- [ ] Move the cost function into one tested helper, for example `costs.py`: `cost(distance, d_flown, d_max) = distance / max(1 - d_flown / d_max, 0.05)`
- [ ] Centralized: add each drone's cumulative distance to its `state_report`, and use the helper for the `linear_sum_assignment` cost matrix. The station uses the last reported distance, not the true current value
- [ ] Decentralized: use the same helper for bids (from the drone's current position, see Step 3)
- [ ] Make `d_max` a shared trial and batch parameter that applies to both strategies, and include it in the configuration hash
- [ ] Tests: identical costs for identical inputs in both strategies; the floor at 0.05; centralized uses reported rather than true distance

### Step 3: consensus-based decentralized auction (capacity 1, no oracle)

Replace announce, routed bid, award, and forest-based max-consensus with a local consensus-based auction. Every decision a drone makes must depend only on its own state and messages it has received.

- [ ] **Local table:** keep `Entry(status, epoch, owner, bid, lease_step)` and its priority order `(completed, epoch, -bid, -owner, lease_step)`
- [ ] **Bidding (each step, local):** a drone that owns no task in its own table computes its cost (Step 2) from its current position to every task it sees as pending, or as assigned at the same epoch with a worse bid than its own. It claims the cheapest such task by writing `Entry("assigned", epoch, self, bid, step)` into its own table. Ties break by lowest task ID
- [ ] **Orphan detection (local):** a drone that sees an assigned entry whose `lease_step` is at least `timeout_steps` old marks it pending with `epoch + 1`. That entry then outranks the stale one everywhere it spreads
- [ ] **Lease renewal:** at each heartbeat the owner updates `lease_step` in its own entry. The renewed entry spreads by gossip like any other change
- [ ] **Consensus (one gossip round per step):** each drone sends each current neighbor the entries that changed since it last sent them to that neighbor, with the same dirty-set bookkeeping as `information_round`. A new link triggers a full table exchange. Receivers keep the entry with the higher priority
- [ ] **Outbid:** a drone whose table no longer names it as the owner of its task drops the task and may bid again in the next step
- [ ] **Completion:** the owner marks the entry completed when its pooled information reaches the threshold; it spreads through the same gossip. Remove the separate completion flood
- [ ] Remove `_auction_component`, `route`, `flood`, and `breadth_first_forest` from the decentralized path, as well as the component-wide winner computation in `_consensus`, and remove `max_tasks_per_drone` and the route queue. Keep the helpers if the centralized strategy or tests still use them
- [ ] **Message accounting:** count one `consensus` unicast message per (sender, neighbor, step) that carries changed entries, plus heartbeats. Also record broadcast transmissions (one per sender per step with changes), so overhead can be reported under either convention
- [ ] **New diagnostics in the CSV:**
  - steps in which two active drones both believe they own the same task
  - false re-auctions: lease expiries of drones that were still active
  - re-auctions caused by the injected failure
  - steps from a failure until its tasks are reclaimed
- [ ] Check that `timeout_steps` comfortably exceeds the gossip delay (about one hop per step). Report false re-auctions per `R_c` in the pilot and tune `timeout_steps` if they are frequent
- [ ] Update the failure-recovery video and the replay for the new event types (`claim`, `outbid`, `orphaned`). Check that `arrival_demo` and `strike_demo`, which have their own auctions, are unaffected
- [ ] Tests:
  - a disconnected drone receives no assignment information
  - after quiescence, every task in a connected component has exactly one owner
  - no drone owns more than one task
  - an outbid drone drops its task
  - a lease expiry raises the epoch, and the new owner wins over the stale entry
  - after a failure, all of the failed drone's tasks are reclaimed and completed
  - message counts match a hand-computed small example
  - runs are deterministic for the same seed

### Step 4: idle motion and the distance metric

- [ ] Measure idle drone motion in a recorded run: speed of idle drones while hovering, and how much of `D_total` accrues after the last completion
- [ ] If idle drift is substantial, damp idle drones' velocity in the `Scenario` adapter (keep the upstream package unmodified), and record the damping as a movement parameter
- [ ] Add `D_until_last_completion` and record the last completion step. Use `D_total` in analysis only for completed missions, as with `T_mission`
- [ ] Tests: an idle drone stays within a small radius of its hover point; distance stops accruing in the new metric after the last completion

### Step 5: documentation and consistency

- [ ] Update the `PLAN.md` sections Decentralized auction with consensus, Failure conditions, Heartbeats and messages, Experiment design and Known deviations to describe the implementation; remove the oracle limitation once Step 3 passes
- [ ] Update `README.md` commands and the description of the decentralized protocol, failure trigger, cost function and metrics
- [ ] Update `configs/*.example.json` to the new schema
- [ ] Full test suite passes, and the CI workflow still runs the reference simulation

### Step 6: behavior validation (with the user)

- [ ] Record seeds 100–104 for `N ∈ {5, 10, 20}`, all strategies, nominal and each failure condition, `R_c ∈ {4, 8, 16}`
- [ ] Review replays together: claims and outbids, convergence time, lease renewal, re-auction after random, targeted and coordinator failure, behavior when the swarm splits into components
- [ ] Recheck the previous incomplete case (N=5, seed 101, `R_c = 8`, targeted)
- [ ] Check: no collisions for all swarm sizes; all nominal missions complete; every failure trial is injected; no drone holds two tasks after quiescence

### Step 7: clean pilot and calibration

- [ ] Commit all changes; run the pilot only from a clean, committed version
- [ ] **Calibrate `d_max`:** run the nominal pilot with the battery term disabled (`d_max` effectively infinite), set `d_max` to twice the largest per-drone nominal distance, then rerun the nominal pilot with that value. This avoids calibrating `d_max` from runs it influenced
- [ ] Tune movement weights, `R_s`, `σ`, `u*`, `h`, and `τ` only if Step 6 shows a need; record each change and its reason
- [ ] Derive run limits with `drone_swarm_sim.experiments.pilot`
- [ ] Run the failure pilot: random, targeted and coordinator, seeds 100–104, all strategies and ranges
- [ ] Run `analysis --power-check` for `T_mission`, `C_fail` and `R_comp`; recompute the required seeds for `d = 0.5` (the provisional pilot suggested 34)
- [ ] Time one `N = 20` trial per strategy, and estimate the main-batch wall-clock time
- [ ] Record the commit, configuration, completion rates, injection rate and runtime in `results/pilot-<date>/README.md`
- [ ] Check: the user approves the settings and the number of seeds

### Step 8: freeze and run (next sessions)

- [ ] Write `configs/main.json` (seeds 0 to at least 29 or the power-check result, all strategies, sizes, ranges and failure conditions), `configs/sensitivity-base.json` and `configs/sensitivity-values.json`; commit and tag the simulator version
- [ ] Dry-run one seed and check that the analysis accepts it
- [ ] Run the main batch without `--record`, resuming with `--resume` after interruptions; record a small subset separately for replay
- [ ] Run the sensitivity batches, each in its own output directory
- [ ] Check: every planned trial is present, rows share one commit and configuration, and no run is dirty
- [ ] Run the inferential analysis; verify the ARTool fallback in an environment with `Rscript` and `ARTool`, if any model requires it

### Analysis checks that remain open

- [ ] Review summaries and figures for matched-seed exclusions, incomplete missions, units, labels and uncertainty
- [ ] Test the analysis on complete, incomplete and deliberately insufficient example batches

## Decisions and limits

- Steps 1–7 can be done in this and the following sessions; Step 8 starts only after the user approves the pilot settings
- The provisional pilot in `results/pilot-provisional-20261126/` is superseded by these fixes and must not be used as evidence; keep it only as a record of why the fixes were needed
- Messages remain instantaneous and lossless within the communication graph; the centralized station still reaches every drone regardless of distance. Both are reported limitations
- A disconnection remains indistinguishable from a failure; false re-auctions are now measured instead of hidden
- The final report and LaTeX are not changed in this work. Nothing is pushed unless the user asks
