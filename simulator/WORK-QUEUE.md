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

Steps 1–5 are implemented (commits `dc8d519` to `0ea4596`); the full suite passes. Steps 6–8 remain.

### Steps 1–5: done

- [x] **Restructure (marginal):** modules grouped into `sim/`, `strategies/`, `experiments/`, `analysis/`, `visualization/`, and `demos/`; the decentralized strategy is a package with `auction.py` and `evidence.py`
- [x] **Step 1, progress-triggered failures:** `FailureConfig` takes a fixed `step` or `after_completions`; batches default to `failure_trigger: "progress"` with threshold `ceil(2N/3)`. The observed failure step and time are recorded and audited. Targeted selection uses only the initial scenario (degree, then distance spread, then ID); the nested reference run is gone. `pilot.py` proposes run limits and a `d_max` candidate, and reports one-third-completion times per strategy
- [x] **Step 2, shared cost:** `sim/costs.py` holds the battery-weighted cost used by both strategies; the station uses reported flown distances. `d_max: null` disables the battery term and is the default. Fixed a pre-existing bug: sensitivity configurations dropped `d_max`
- [x] **Step 3, consensus-based auction:** local bidding with capacity one, per-link max-consensus of changed entries, lease renewal by gossip, local lease expiry with epoch increments, and completion by gossip. Announcer, routed bids, floods, and forest consensus are removed. Messages are counted per link and per broadcast transmission. New diagnostics: claims, outbids, re-auctions, false and failure-caused re-auctions, duplicate-claim steps, and recovery latency
- [x] **Step 4, idle motion and distance:** the upstream seek term is an undamped spring; drones orbited targets and idle drones kept moving. This caused both the distance inflation and the previously unexplained incomplete mission: in a diagnostic run (N=10, seed 100, `R_c = 8`), the last drone circled its target at 1.2–2.6 units for over 150 steps with no other drone nearby. A `damping_rate` movement parameter now applies linear drag in the adapter. `D_last_completion` and `T_last_completion` are recorded, and `D_total` is analyzed only on matched completed missions
- [x] **Step 5, documentation:** README rewritten; PLAN sections for movement, messages, strategies, cost, failures, trial loop, recorded data and deviations updated; pilot configurations use damping 1.0 with the battery disabled

Findings from bounded diagnostic runs (seeds 100–101, all sizes, not pilot evidence):

- With damping 0.5–1.5, every mission completed with no collisions. Decentralized mission times were within about ±20% of centralized, compared with up to 10× slower before the fixes
- `R_c = 8` and `R_c = 16` gave identical decentralized results in most runs, because the swarm is fully connected at 8 in this arena. Only `R_c = 4` produced disconnections, false re-auctions and duplicate claims. The range factor may therefore have little contrast above 8
- Decentralized workload CV stayed high (about 0.7–1.3): drones near the target grid reclaim adjacent tasks. This is a property of greedy single-task auctions, not a defect
- Outbids are frequent (about five per task at N=20) because challengers bid their current distance while owners renew their bids only at heartbeats; duplicate claims stay rare
- Per-link decentralized traffic at N=20 is tens of MB, dominated by lease renewals forwarded on every link; per-broadcast traffic is about 10× smaller. The report should state which convention it uses

### Step 6: behavior validation (with the user)

- [x] Clean pilot from commit `f4d1af5` (`results/pilot-20261126/`): 300 trials, no collisions, every applicable failure injected, every centralized and decentralized mission complete, no false re-auctions
- [x] Recovery latency fixed during validation: it is now strategy-independent (time until the failed drone's task is assigned to another drone or completes) and uses the task held at injection
- [x] Analysis no longer aborts when the R fallback is unavailable; affected models are marked `rank_fallback_unavailable`
- [ ] Review recorded replays together (claims, outbids, lease renewal, recovery, component splits); record a few trials with `--record` for this
- [x] Verify the aligned-rank fallback with `Rscript` and `ARTool`: R 4.3.3 and ARTool 0.11.2 ran on the pilot; fixed the ANOVA column name (`F`), separated missing R from failed fits, and marked constant metrics `no_variance`. A test runs the real package when it is installed

### Step 7: decisions before freezing (done, 2026-11-26)

The user accepted the proposed defaults:

- [x] Under random and targeted failure, `T_mission` and `C_fail` compare centralized and decentralized only; non-cooperative is assessed through `R_comp`
- [x] Communication radii 2, 4 and 8 (`R_c = 8` is the reference level). The rerun pilot (`results/pilot-20261126-radii/`) confirmed that `R_c = 2` splits the swarm
- [x] 40 seeds (0–39), above the 34 pairs from the power check for d = 0.5
- [x] Damping 1.0, `d_max = 106.7`, run limits 690, 1089 and 1686 steps
- [x] One failure at one-third progress; its small cost is reported as a finding and a limitation

### Step 8: freeze and run

- [x] `configs/main.json` (2,400 trials), `configs/sensitivity-base.json` and `configs/sensitivity-values.json` committed at `e79c73e`, tagged locally as `sim-main-v1` (the git proxy does not accept tag pushes; every row records the commit)
- [x] Dry run with two seeds accepted by the analysis; `rq2_failure_cost` now fits
- [x] Main batch in `results/main/` (2,400 trials, 26 min 49 s) and the nine sensitivity batches in `results/sensitivity/` (900 trials)
- [x] Checked completeness, single commit and clean code; ran the inferential analysis and power check; results summary in `results/main/RESULTS.md`
- [x] Parallel batch workers (`--workers`) and a one-command local check (`uv run check`) added for future runs

### Planned for the final report: harsher failures

Decided with the user on 2026-11-26. The first draft of the report uses the current results, where one failure after a third of the tasks costs at most about 7% and centralized and decentralized differ by about 1 s. Before the final version, the failure experiment will be made harsher, so RQ2 is tested under real stress. Candidate changes, to be chosen and piloted:

- [ ] Several drones failing (for example a fixed fraction of the swarm, or repeated failures), instead of one
- [ ] Earlier or repeated failure times, not only after one third of the tasks
- [ ] A larger or more spread-out arena, so lost work is costlier and the communication graph is sparser
- [ ] Pilot the chosen variant, rerun the main batch with `--workers`, and update `RESULTS.md` and the report

The draft should say that this extension is planned.

### Remaining for the report

- [x] Summarize the sensitivity batches (`results/main/RESULTS.md`)
- [x] Produce report figures with confidence intervals (`results/report-figures/`)
- [ ] Review recorded replays together, if wanted

### Analysis checks that remain open

- [ ] Review summaries and figures for matched-seed exclusions, incomplete missions, units, labels and uncertainty
- [ ] Test the analysis on complete, incomplete and deliberately insufficient example batches

## Decisions and limits

- Steps 1–7 can be done in this and the following sessions; Step 8 starts only after the user approves the pilot settings
- The provisional pilot in `results/pilot-provisional-20261126/` is superseded by these fixes and must not be used as evidence; keep it only as a record of why the fixes were needed
- Messages remain instantaneous and lossless within the communication graph; the centralized station still reaches every drone regardless of distance. Both are reported limitations
- A disconnection remains indistinguishable from a failure; false re-auctions are now measured instead of hidden
- The final report and LaTeX are not changed in this work. Nothing is pushed unless the user asks
